"""034: al buscar impresoras, reconoce las que ya están registradas aunque hayan cambiado de dirección.

Vale para todas las marcas. Una impresora es la misma si coincide su número de serie, la identidad que ella misma publica
o la tarjeta de red (MAC) aprendida cuando se conectó. Si coincide y se puede comprobar, su dirección se actualiza sola;
si solo se parece (mismo modelo y la registrada no responde) se pregunta: nunca se decide por el modelo o el nombre.
No envía órdenes a ninguna impresora ni modifica monitor_core (envuelve su búsqueda al arrancar)."""
import asyncio
import logging
import re
import threading

import idiomas

LOCAL = threading.local()
TEXT = {'es': ('ya registrada: ', 'parece ser '), 'en': ('already registered: ', 'looks like '), 'fr': ('déjà enregistrée : ', 'semble être ')}


def _flat(value):
    return re.sub(r'[^a-z0-9]', '', str(value or '').lower())


def _contradicts(p, row, mac, anchor):
    """Datos seguros que demuestran que es OTRA impresora, aunque tenga la dirección guardada."""
    if p.get('protocol') == row.get('protocol'):
        if p.get('serial') and row.get('serial') and p['serial'] != row['serial']:
            return True
        if p.get('discoveryIdentity') and row.get('identity') and p['discoveryIdentity'] != row['identity']:
            return True
    return bool(mac and anchor and mac != anchor)


def owners(machines, row, at_ip, anchors):
    """(impresora, prueba) registrada que corresponde a lo encontrado. Pruebas: serial, identity, mac, ip."""
    mac = at_ip.get(row.get('ip'))
    for proof in ('serial', 'identity', 'mac', 'ip'):
        found = []
        for p in machines:
            same = p.get('protocol') == row.get('protocol')
            if proof == 'serial':
                hit = same and row.get('serial') and p.get('serial') == row['serial']
            elif proof == 'identity':
                hit = same and row.get('identity') and p.get('discoveryIdentity') == row['identity']
            elif proof == 'mac':
                hit = mac and anchors.get(p['id']) == mac
            else:
                hit = p.get('ip') and p['ip'] == row.get('ip') and not _contradicts(p, row, mac, anchors.get(p['id']))
            if hit:
                found.append(p)
        if len(found) == 1:
            return found[0], proof
        if len(found) > 1:
            same = [p for p in found if p.get('protocol') == row.get('protocol')]
            if len(same) == 1:
                return same[0], proof
            return None, None
    return None, None


def locate(neighbors):
    """MAC única de cada dirección; una MAC en varias direcciones no localiza nada."""
    ips, macs = {}, {}
    for r in neighbors:
        if r.get('mac'):
            ips.setdefault(r['ip'], set()).add(r['mac']); macs.setdefault(r['mac'], set()).add(r['ip'])
    return {ip: next(iter(m)) for ip, m in ips.items() if len(m) == 1 and len(macs[next(iter(m))]) == 1}


async def _move(b, p, ip):
    import network_recovery as recovery
    if not await asyncio.to_thread(recovery.verify, b, p, ip):
        return False
    async with b.POLL_LOCKS.setdefault(p['id'], asyncio.Lock()):
        if b.READINGS.get(p['id'], {}).get('ok') or not recovery.commit(b, p, ip):
            return False
        client = b.CLIENTS.pop(p['id'], None)
        if client:
            try:
                await client.dispose()
            except Exception:
                pass
        b.camera.stop(p['id'])
        b.READINGS.pop(p['id'], None)
    return True


def move(b, p, ip):
    try:
        if b.LOOP.is_running():
            return b.run_async(_move(b, p, ip))
        import network_recovery as recovery
        return bool(recovery.verify(b, p, ip) and recovery.commit(b, p, ip))
    except Exception:
        logging.info('La dirección de una impresora registrada queda pendiente de confirmar', exc_info=True)
        return False


def annotate(b, rows):
    import network_recovery as recovery
    machines = b.printers()
    if not rows or not machines:
        return rows
    at_ip, anchors = locate(recovery.neighbors()), {p['id']: recovery.anchor(p) for p in machines}
    words = TEXT[idiomas.current(b.DATA)]
    seen = set()
    for row in rows:
        p, _ = owners(machines, row, at_ip, anchors)
        if not p:
            continue
        seen.add(p['id'])
        state = 'here'
        if p.get('ip') != row['ip']:
            state = 'other-route'
            if p.get('protocol') == row.get('protocol'):
                old = p.get('ip')
                state = 'updated' if move(b, p, row['ip']) else 'confirm'
                if state == 'updated':
                    p['ip'] = row['ip']
                    row['previousIp'] = old
        row['registered'] = dict(id=p['id'], name=p.get('name') or p['id'], state=state)
    # Sin prueba segura: mismo modelo y la registrada no responde. Solo se sugiere.
    for row in rows:
        if row.get('registered') or not row.get('protocol') or row.get('support') == 'pending':
            continue
        key = {k for k in (_flat(row.get('catalogId')), _flat(row.get('model')), _flat(row.get('name'))) if k}
        likely = [p for p in machines if p['id'] not in seen and p.get('protocol') == row['protocol'] and p.get('ip') != row['ip']
                  and not b.READINGS.get(p['id'], {}).get('ok') and not _contradicts(p, row, at_ip.get(row['ip']), anchors[p['id']])
                  and key & {_flat(p.get('catalogId')), _flat(p.get('model')), _flat(str(p.get('brand') or '') + str(p.get('model') or ''))} - {''}]
        if len(likely) == 1:
            row['registered'] = dict(id=likely[0]['id'], name=likely[0].get('name') or likely[0]['id'], state='maybe')
    for row in rows:  # también se lee en la tabla del Monitor
        if row.get('registered'):
            row['foundName'] = row.get('name')
            row['name'] = (row.get('name') or row['ip']) + ' · ' + words[row['registered']['state'] == 'maybe'] + row['registered']['name']
    return rows


def install(b):
    import fleet_discovery
    import network_access
    scan, pair, matches = fleet_discovery.scan, fleet_discovery.pair, network_access.owner_matches

    def scan_known(bridge, payload=None):
        result = scan(bridge, payload)
        try:
            annotate(b, result.get('printers') or [])
        except Exception:
            logging.exception('No se pudieron reconocer las impresoras ya registradas')
        if any((r.get('registered') or {}).get('state') == 'updated' for r in result.get('printers') or []):
            b.notify()
        return result

    def pair_known(bridge, payload):
        payload = dict(payload)
        owner = payload.pop('owner', '')
        LOCAL.owner = owner if isinstance(owner, str) else ''
        try:
            result = pair(bridge, payload)
        finally:
            LOCAL.owner = ''
        if result.get('existing') and result.get('id') and b.LOOP.is_running():
            try:
                b.camera.stop(result['id'])
                b.run_async(b.reset_client(result['id']))
            except Exception:
                logging.info('La conexión se renovará en la siguiente lectura', exc_info=True)
        return result

    def owner_matches(machines, protocol, ip, port, identity):
        """La persona confirmó que es una impresora suya; el alta sigue comprobando identidad, modelo y acceso."""
        found = matches(machines, protocol, ip, port, identity)
        pid = getattr(LOCAL, 'owner', '')
        return found if found or not pid else [p for p in machines if p.get('id') == pid and p.get('protocol') == protocol]

    fleet_discovery.scan, fleet_discovery.pair, network_access.owner_matches = scan_known, pair_known, owner_matches
