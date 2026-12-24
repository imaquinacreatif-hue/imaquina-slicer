# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""043: lo que cuesta cada impresión mientras se imprime (todas las marcas, actuales y futuras).

No es un cotizador ni usa el ERP: se toma la misma idea de costo por hora de máquina.
  desgaste      = valor de la máquina / vida útil (horas)
  luz           = consumo (W) / 1000 × precio del kWh
  mantenimiento = valor × % de mantenimiento / vida útil
  refacciones   = valor × % de refacciones / vida útil
El filamento: los gramos gastados de cada ranura (consumo_vivo) × el precio por gramo de la bobina puesta (precio / peso nuevo)."""
import json
import re
import threading
import time
from pathlib import Path

LOCK = threading.RLock()
DEFAULTS = dict(price=0., lifeHours=3000., watts=160., kwh=.11, maintenancePct=15., partsPct=15.)
LIMITS = dict(price=(0, 1e7), lifeHours=(1, 1e6), watts=(0, 1e5), kwh=(0, 1e3), maintenancePct=(0, 1000), partsPct=(0, 1000))


def path(b):
    return Path(b.DATA) / 'costos.json'


def load(b):
    with LOCK:
        try:
            data = json.loads(path(b).read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                raise ValueError
        except (OSError, ValueError):
            data = {}
        data.setdefault('currency', '$'); data.setdefault('machines', {})
        return data


def machine(data, pid):
    saved = data['machines'].get(pid) or {}
    return {k: float(saved.get(k, v)) for k, v in DEFAULTS.items()} | dict(saved=bool(saved))


def hourly(m):
    """Costo por hora de la máquina, por rubro."""
    life = max(1., m['lifeHours']); price = max(0., m['price'])
    return dict(wear=price / life, power=max(0., m['watts']) / 1000 * max(0., m['kwh']),
                maintenance=price * max(0., m['maintenancePct']) / 100 / life, parts=price * max(0., m['partsPct']) / 100 / life)


def save(b, payload):
    pid = str(payload.get('printer') or '')
    if not b.printer(pid):
        raise ValueError('Selecciona una impresora registrada')
    values = {}
    for key, (low, high) in LIMITS.items():
        try:
            v = float(payload.get(key))
        except (TypeError, ValueError):
            raise ValueError('Escribe un número en cada casilla')
        if not low <= v <= high or v != v:
            raise ValueError('Hay un número fuera de rango')
        values[key] = v
    with LOCK:
        data = load(b); data['machines'][pid] = values
        currency = str(payload.get('currency') or data['currency']).strip()[:6]
        data['currency'] = currency or '$'
        tmp = path(b).with_suffix('.tmp'); tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8'); tmp.replace(path(b))
    return dict(ok=True)


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def seconds(r):
    for key in ('elapsed', 'printDuration', 'print_duration'):
        v = r.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0:
            return float(v)
    return None


def view(b, engines):
    """Ajustes de cada máquina y, para las que imprimen, el costo de ahora y el previsto al terminar."""
    import bobinas, consumo_vivo
    data = load(b); store = bobinas.open_store(b.DATA).view(); spools = {s['id']: s for s in store.get('spools', [])}
    with engines.lock:
        jobs = [dict(id=j.get('id'), stats=j.get('stats')) for j in engines.jobs.values()]
    try:
        live = consumo_vivo.current(b, jobs)
    except Exception:
        live = {}
    machines, printing = {}, {}
    for p in b.printers():
        pid = p['id']; m = machine(data, pid); rate = hourly(m); machines[pid] = dict(m, hourly=rate)
        rows = [(slot, row) for (who, slot), row in sorted(live.items()) if who == pid]
        if not rows:
            continue
        r = b.READINGS.get(pid, {}); filament = []
        for slot, row in rows:
            s = spools.get(store.get('slots', {}).get('%s|%d' % (pid, slot)))
            per = s['price'] / s['initial'] if s and s.get('price') and s.get('initial') else None
            filament.append(dict(slot=slot, grams=row.get('grams'), total=row.get('total'), color=(s or {}).get('color') or next((v.get('color') for v in r.get('slots') or [] if v.get('slot') == slot), None),
                                 spool=s and dict(number=s.get('number'), brand=s.get('brand'), material=s.get('material'), finish=s.get('finish'), name=s.get('name')),
                                 material=next((v.get('material') for v in r.get('slots') or [] if v.get('slot') == slot), None), perGram=per, startLayer=row.get('startLayer'),
                                 cost=per * row['grams'] if per is not None and row.get('grams') is not None else None,
                                 costTotal=per * row['total'] if per is not None and row.get('total') else None))
        elapsed = seconds(r); remaining = r.get('remaining') if isinstance(r.get('remaining'), (int, float)) and r.get('remaining') >= 0 else None
        hours = (elapsed or 0) / 3600; whole = None if elapsed is None or remaining is None else (elapsed + remaining) / 3600
        time_now = {k: v * hours for k, v in rate.items()}; time_end = None if whole is None else {k: v * whole for k, v in rate.items()}
        fil_now = sum(f['cost'] or 0 for f in filament); fil_end = sum(f['costTotal'] or 0 for f in filament)
        printing[pid] = dict(name=p.get('name'), file=_shown(r.get('filename'), _titles(engines)), status=r.get('status'), elapsed=elapsed, remaining=remaining, filament=filament,
                             priced=all(f['perGram'] is not None for f in filament), time=time_now, timeEnd=time_end,
                             now=fil_now + sum(time_now.values()), end=None if time_end is None else fil_end + sum(time_end.values()),
                             # 055: avance, capa y temperaturas de la última lectura (la misma que ya usa el Monitor; no se pide nada nuevo).
                             progress=_num(r.get('progress')), layer=_num(r.get('layer')), layers=_num(r.get('layers')), readAt=_num(r.get('timestamp')),
                             thermals=[dict(name=str(t.get('name') or '')[:40], actual=_num(t.get('actual')), target=_num(t.get('target'))) for t in (r.get('thermals') or [])[:6] if isinstance(t, dict) and _num(t.get('actual')) is not None])
    return dict(ok=True, currency=data['currency'], machines=machines, printing=printing, at=time.time())


# ---------------------------------------------------------------------------------------------------------------
# 044: costo de cada impresión al terminar y acumulado del mes (todas las impresoras, actuales y futuras).
# Al terminar una impresión se guarda su costo con las tarifas de ese momento («history» en costos.json). Las
# impresiones del historial que no tienen costo guardado (anteriores a la 044) se recalculan con las tarifas actuales
# y se marcan como «recalculadas»; así se sabe qué meses son exactos.
ENDED = ('completed', 'cancelled', 'failed', 'error', 'unknown', 'stopped', 'aborted')
KEYS = ('filament', 'wear', 'power', 'maintenance', 'parts')


def _month(ms):
    return time.strftime('%Y-%m', time.localtime((ms or 0) / 1000))


def _ended(run):
    return run.get('status') in ENDED and bool(run.get('finished') or run.get('duration'))


def run_cost(run, jobs, ledger, spools, rates, readings=None):
    """Costo de una impresión: filamento de cada ranura (bobina puesta y su precio) + tiempo de la máquina."""
    import bobinas
    use = bobinas.usage(run, jobs); slots = {int(s['slot']): s for s in run.get('slots') or [] if isinstance(s.get('slot'), int)}
    filament = []
    for slot, (grams, estimated) in sorted(use.items()):
        row = ledger.get('%s|%d' % (run.get('id'), slot)); s = spools.get(row['spool']) if row else None
        per = s['price'] / s['initial'] if s and s.get('price') and s.get('initial') else None
        color = (s or {}).get('color') or (slots.get(slot) or {}).get('color')
        filament.append(dict(slot=slot, grams=round(grams, 2), estimated=bool(estimated), color=color, perGram=per, cost=None if per is None else per * grams,
                             material=(s or {}).get('material') or (slots.get(slot) or {}).get('material'), spool=(s or {}).get('number')))
    # 064 (render CC): con MultiACE+ se agrupa por Cabezales / ACE n; lo repartido por cabezal se marca; torre de purga aparte.
    found = __import__('re').match(r'Imaquina_([0-9a-f]{12})', str(run.get('name') or ''))
    job = next((j for j in jobs if found and str(j.get('id', '')).startswith(found[1])), None) or {}
    ma = ((job.get('accessories') or {}).get('multiace') or {})
    multiace = dict(on=True, mode=ma.get('mode'), heads=ma.get('heads')) if ma.get('on') else None
    if multiace:
        for f in filament:
            f['split'] = bool(f['estimated'] and any(x['slot'] > 4 for x in filament))
    tower = (job.get('stats') or {}).get('towerG')
    seconds_ = run.get('duration') or run.get('lastElapsed') or 0
    hours = max(0., float(seconds_)) / 3600
    parts = {k: v * hours for k, v in rates.items()}
    parts['filament'] = sum(f['cost'] or 0 for f in filament)
    return dict(id=run.get('id'), printer=run.get('printer'), name=str(run.get('name') or '')[:160], status=run.get('status'),
                at=run.get('finished') or run.get('lastSeen') or run.get('firstSeen'), started=run.get('firstSeen'), hours=hours,
                grams=round(sum(f['grams'] or 0 for f in filament), 2), filament=filament, unpriced=sum(1 for f in filament if f['perGram'] is None and (f['grams'] or 0) > 0),
                rates=rates, breakdown=parts, total=sum(parts.values()), multiace=multiace, towerG=tower)


def _rgb(c):
    m = re.fullmatch(r'#?([0-9a-fA-F]{6})', str(c or '').strip())
    return tuple(int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4)) if m else None


def fill_prices(c, spools):
    """059: colores sin bobina anotada (impresiones de antes de asignar bobinas a las ranuras): se usa el precio de la bobina
    con precio del mismo material y el color más parecido, y se marca «precio estimado». Antes contaban 0."""
    if not c or not c.get('unpriced'):
        return c
    priced = [s for s in spools.values() if s.get('price') and s.get('initial')]
    if not priced:
        return c
    filament = []
    for f in c.get('filament') or []:
        if f.get('perGram') is None and (f.get('grams') or 0) > 0:
            mat = str(f.get('material') or '').upper(); rgb = _rgb(f.get('color'))
            def score(s):
                other = _rgb(s.get('color')); dist = sum((a - b) ** 2 for a, b in zip(rgb, other)) ** .5 if rgb and other else 500
                return (0 if mat and str(s.get('material') or '').upper() == mat else 1, dist)
            s = min(priced, key=score); per = s['price'] / s['initial']
            f = dict(f, perGram=per, cost=per * f['grams'], priceEstimated=True, priceFrom=s.get('number'))
        filament.append(f)
    breakdown = dict(c.get('breakdown') or {}); breakdown['filament'] = sum(f.get('cost') or 0 for f in filament)
    return dict(c, filament=filament, breakdown=breakdown, total=sum(breakdown.values()),
                unpriced=sum(1 for f in filament if f.get('perGram') is None and (f.get('grams') or 0) > 0),
                priceEstimated=sum(1 for f in filament if f.get('priceEstimated')))


def _context(b, engines):
    import bobinas
    store = bobinas.open_store(b.DATA)
    with store.lock:
        ledger = dict(store.data.get('ledger', {}))
    spools = {s['id']: s for s in store.view().get('spools', [])}
    with engines.lock:
        jobs = [dict(id=j.get('id'), stats=j.get('stats')) for j in engines.jobs.values()]
    return bobinas.runs(b), jobs, ledger, spools


def _titles(engines):
    """050: nombre real del trabajo por id de laminado. La impresora informa el nombre con que se envió
    («Imaquina_<id>.gcode»), que no dice qué se imprimió; se muestra el archivo del usuario (y la placa)."""
    out = {}
    if engines is None or not hasattr(engines, 'jobs'):
        return out
    with engines.lock:
        items = list(engines.jobs.values())
    for j in items:
        uid, name = str(j.get('id') or ''), str(j.get('name') or '').strip()
        if len(uid) < 12 or not name:
            continue
        title = re.sub(r'\.(3mf|stl|obj|step|stp|gcode)$', '', name, flags=re.I)
        rep = j.get('report') or {}
        if rep.get('scope') == 'plate' and len(rep.get('plates') or []) > 1 and rep.get('plateName'):
            title += ' · ' + str(rep['plateName'])
        out[uid[:12]] = title[:160]
    return out


def _shown(name, titles):
    found = re.match(r'Imaquina_([0-9a-f]{12})', str(name or ''))
    return titles.get(found[1], name) if found else name


def record(b, engines):
    """Guarda el costo de las impresiones que acaban de terminar (con las tarifas de ese momento). Nunca reescribe uno guardado."""
    runs, jobs, ledger, spools = _context(b, engines)
    with LOCK:
        data = load(b); history = data.setdefault('history', {}); added = 0; fresh = 'since' not in data
        since = data.setdefault('since', int(time.time() * 1000))
        for run in runs:
            if not run.get('id') or run['id'] in history or not _ended(run):
                continue
            # Solo las que terminaron después de instalar la 044: las anteriores se recalculan al consultar.
            if (run.get('finished') or 0) < since:
                continue
            history[run['id']] = dict(fill_prices(run_cost(run, jobs, ledger, spools, hourly(machine(data, run.get('printer')))), spools), stored=int(time.time() * 1000))
            added += 1
        if added or fresh:
            tmp = path(b).with_suffix('.tmp'); tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8'); tmp.replace(path(b))
    return added


def month(b, engines, wanted=None):
    """Acumulado del mes por máquina y del taller; incluye lo que va de las impresiones en curso (si es el mes actual)."""
    data = load(b); runs, jobs, ledger, spools = _context(b, engines); history = data.get('history', {}); titles = _titles(engines)
    now_month = time.strftime('%Y-%m'); wanted = wanted if isinstance(wanted, str) and len(wanted) == 7 else now_month
    printers = {p['id']: p for p in b.printers()}
    rows, months = [], {}
    for run in runs:
        if not run.get('id') or not (_ended(run) or run.get('status') in ('printing', 'paused', 'heating')):
            continue
        ended = _ended(run); m = _month(run.get('finished') if ended else run.get('lastSeen') or run.get('firstSeen'))
        stored = history.get(run['id'])
        info = months.setdefault(m, dict(month=m, prints=0, stored=0, recalculated=0, live=0))
        if not ended:
            info['live'] += 1
        elif stored:
            info['stored'] += 1
        else:
            info['recalculated'] += 1
        info['prints'] += 1 if ended else 0
        if m != wanted:
            continue
        if ended:
            c = fill_prices(stored, spools) if stored else dict(fill_prices(run_cost(run, jobs, ledger, spools, hourly(machine(data, run.get('printer')))), spools), recalculated=True)
            rows.append(c)
    # Impresiones en curso: lo que llevan gastado ahora (mismo cálculo que «Impresión en curso»).
    live = {}
    if wanted == now_month:
        try:
            live = view(b, engines).get('printing', {})
        except Exception:
            live = {}
    def empty():
        return dict(total=0., prints=0, hours=0., grams=0., breakdown={k: 0. for k in KEYS}, unpriced=0, recalculated=0, live=0.)
    shop = empty(); per = {pid: empty() for pid in printers}
    for c in rows:
        for target in (shop, per.setdefault(c['printer'], empty())):
            target['total'] += c['total']; target['prints'] += 1; target['hours'] += c['hours']; target['grams'] += c['grams']
            target['unpriced'] += c.get('unpriced', 0); target['recalculated'] += 1 if c.get('recalculated') else 0
            for k in KEYS:
                target['breakdown'][k] += c['breakdown'].get(k, 0)
    for pid, v in live.items():
        t = v.get('time') or {}; fil = sum(f.get('cost') or 0 for f in v.get('filament') or [])
        for target in (shop, per.setdefault(pid, empty())):
            target['live'] += v.get('now') or 0; target['total'] += v.get('now') or 0; target['hours'] += (v.get('elapsed') or 0) / 3600
            target['grams'] += sum(f.get('grams') or 0 for f in v.get('filament') or []); target['breakdown']['filament'] += fil
            for k in ('wear', 'power', 'maintenance', 'parts'):
                target['breakdown'][k] += t.get(k, 0)
    y, mo = map(int, wanted.split('-')); prev = '%04d-%02d' % ((y - 1, 12) if mo == 1 else (y, mo - 1)); nxt = '%04d-%02d' % ((y + 1, 1) if mo == 12 else (y, mo + 1))
    previous = 0.
    for run in runs:
        if run.get('id') and _ended(run) and _month(run.get('finished')) == prev:
            c = fill_prices(history.get(run['id']) or run_cost(run, jobs, ledger, spools, hourly(machine(data, run.get('printer')))), spools)
            previous += c['total']
    machines = {}
    for pid, v in per.items():
        p = printers.get(pid) or {}; m = machine(data, pid)
        machines[pid] = dict(v, name=p.get('name') or pid, model=p.get('model'), registered=pid in printers, share=v['total'] / shop['total'] if shop['total'] else 0,
                             perHour=v['total'] / v['hours'] if v['hours'] else None, hourly=sum(hourly(m).values()), missingValue=not m['saved'] or not m['price'])
    first = min(months) if months else None
    # 059: costo por hora del taller (todo lo gastado / horas de máquina) y el de solo las máquinas (sin filamento), ponderado por horas.
    shop['perHour'] = shop['total'] / shop['hours'] if shop['hours'] else None
    shop['hourly'] = (sum(m['hourly'] * (m['hours'] or 0) for m in machines.values()) / shop['hours']) if shop['hours'] else (sum(m['hourly'] for m in machines.values()) / len(machines) if machines else None)
    return dict(ok=True, currency=data['currency'], month=wanted, current=wanted == now_month, prev=prev, next=nxt if wanted < now_month else None,
                shop=shop, previous=previous if first and prev >= first else None, machines=machines,
                prints=sorted([dict({k: c.get(k) for k in ('id', 'printer', 'name', 'status', 'at', 'hours', 'grams', 'total', 'unpriced')}, name=_shown(c.get('name'), titles), file=c.get('name'), recalculated=bool(c.get('recalculated'))) for c in rows], key=lambda c: -(c['at'] or 0))[:200],
                months=[months[k] for k in sorted(months, reverse=True)], firstMonth=first)


# ---------------------------------------------------------------------------------------------------------------
# 048: historial de impresiones de UNA máquina (todas las marcas, actuales y futuras): la semana actual, un mes o un año,
# con barras por día / semana / mes y el detalle de cada impresión (gramos y costo de cada color). Se calcula del registro de
# impresiones y de los costos guardados al terminar; las que no tienen costo guardado se recalculan y se marcan.
DAY = 86400


def _local(ms):
    return time.localtime((ms or 0) / 1000)


def _midnight(y, m, d):
    return time.mktime((y, m, d, 0, 0, 0, 0, 0, -1))


def _week_start(ts):
    t = time.localtime(ts); start = _midnight(t.tm_year, t.tm_mon, t.tm_mday) - t.tm_wday * DAY
    s = time.localtime(start + 3 * 3600)        # cambio de horario: se vuelve a la medianoche de ese lunes
    return _midnight(s.tm_year, s.tm_mon, s.tm_mday)


def _span(kind, value, now):
    """(inicio, fin, barras) en segundos locales. Barras: [(clave, inicio, fin)]."""
    if kind == 'month':
        y, m = map(int, value.split('-')); start = _midnight(y, m, 1); end = _midnight(y + (m == 12), 1 if m == 12 else m + 1, 1)
        bars, w = [], _week_start(start)
        while w < end:
            n = time.localtime(w + 7 * DAY + 3 * 3600); nxt = _midnight(n.tm_year, n.tm_mon, n.tm_mday)
            bars.append((time.strftime('%Y-%m-%d', time.localtime(w)), max(w, start), min(nxt, end))); w = nxt
        return start, end, bars
    if kind == 'year':
        y = int(value); start = _midnight(y, 1, 1); end = _midnight(y + 1, 1, 1)
        return start, end, [('%04d-%02d' % (y, m), _midnight(y, m, 1), _midnight(y + (m == 12), 1 if m == 12 else m + 1, 1)) for m in range(1, 13)]
    start = _week_start(now if not value else time.mktime(time.strptime(value, '%Y-%m-%d')))
    bars = []
    for i in range(7):
        a = time.localtime(start + i * DAY + 3 * 3600); b_ = time.localtime(start + (i + 1) * DAY + 3 * 3600)
        bars.append((time.strftime('%Y-%m-%d', a), _midnight(a.tm_year, a.tm_mon, a.tm_mday), _midnight(b_.tm_year, b_.tm_mon, b_.tm_mday)))
    return start, bars[-1][2], bars


def _previous(kind, value, start):
    if kind == 'month':
        y, m = map(int, value.split('-')); return '%04d-%02d' % ((y - 1, 12) if m == 1 else (y, m - 1))
    if kind == 'year':
        return str(int(value) - 1)
    p = time.localtime(start - 3 * DAY); return time.strftime('%Y-%m-%d', p)


def history(b, engines, printer, kind='week', value=None):
    kind = kind if kind in ('week', 'month', 'year') else 'week'
    if kind == 'month' and not (isinstance(value, str) and len(value) == 7):
        raise ValueError('Mes no válido')
    if kind == 'year' and not (isinstance(value, str) and value.isdigit() and len(value) == 4):
        raise ValueError('Año no válido')
    if kind == 'week' and value and len(value) != 10:
        raise ValueError('Semana no válida')
    data = load(b); runs, jobs, ledger, spools = _context(b, engines); stored = data.get('history', {})
    by_number = {s.get('number'): s for s in spools.values()}
    printers = {p['id']: p for p in b.printers()}
    now = time.time(); start, end, bars = _span(kind, value, now)
    pstart, pend, _ = _span(kind, _previous(kind, value, start), now)
    mine = [r for r in runs if r.get('id') and r.get('printer') == printer and _ended(r)]
    years = sorted({_local(r.get('finished') or r.get('lastSeen')).tm_year for r in mine} | {_local(now * 1000).tm_year}, reverse=True)

    def cost(run):
        c = stored.get(run['id'])
        return dict(fill_prices(c, spools), recalculated=False) if c else dict(fill_prices(run_cost(run, jobs, ledger, spools, hourly(machine(data, printer))), spools), recalculated=True)
    rows, previous = [], 0.
    for run in mine:
        at = (run.get('finished') or run.get('lastSeen') or run.get('firstSeen') or 0) / 1000
        if start <= at < end:
            rows.append(cost(run))
        elif pstart <= at < pend:
            previous += cost(run)['total']
    def total(items):
        out = dict(total=0., prints=len(items), hours=0., grams=0., breakdown={k: 0. for k in KEYS})
        for c in items:
            out['total'] += c['total']; out['hours'] += c['hours']; out['grams'] += c['grams']
            for k in KEYS:
                out['breakdown'][k] += c['breakdown'].get(k, 0)
        return out
    def at(c):
        return (c.get('at') or 0) / 1000
    def spool(f):
        s = by_number.get(f.get('spool')) if f.get('spool') is not None else None
        return s and dict(number=s.get('number'), brand=s.get('brand'), material=s.get('material'), finish=s.get('finish'), name=s.get('name'))
    prints = []; titles = _titles(engines)
    for c in sorted(rows, key=lambda c: -(c.get('at') or 0)):
        prints.append(dict({k: c.get(k) for k in ('id', 'name', 'status', 'at', 'hours', 'grams', 'total', 'breakdown', 'unpriced')}, name=_shown(c.get('name'), titles), file=c.get('name'), recalculated=bool(c.get('recalculated')), priceEstimated=bool(c.get('priceEstimated')),
                           filament=[dict(slot=f.get('slot'), grams=f.get('grams'), estimated=f.get('estimated'), color=f.get('color'), material=f.get('material'),
                                          perGram=f.get('perGram'), cost=f.get('cost'), spool=spool(f), priceEstimated=bool(f.get('priceEstimated')), priceFrom=f.get('priceFrom')) for f in c.get('filament') or []]))
    has_previous = any(pstart <= ((r.get('finished') or r.get('lastSeen') or 0) / 1000) < pend for r in mine) or bool(mine and min((r.get('finished') or r.get('lastSeen') or 0) for r in mine) / 1000 < pstart)
    p = printers.get(printer) or {}
    return dict(ok=True, currency=data['currency'], printer=printer, name=p.get('name') or printer, kind=kind, value=value,
                start=start * 1000, end=end * 1000, now=now * 1000, summary=total(rows), previous=previous if has_previous else None,
                bars=[dict(dict(key=k, start=a * 1000, end=z * 1000), **total([c for c in rows if a <= at(c) < z])) for k, a, z in bars],
                prints=prints, years=years, recalculated=sum(1 for c in rows if c.get('recalculated')))


def install(b, engines):
    def loop():
        while True:
            time.sleep(30)
            try:
                record(b, engines)
            except Exception:
                pass
    threading.Thread(target=loop, daemon=True, name='costos').start()
