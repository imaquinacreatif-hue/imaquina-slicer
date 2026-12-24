"""Elevated receive-only helper, separate from the desktop and its controls.

It receives IP packets on routed interfaces. It never sends, replays, modifies
or blocks packets. Only configured FlashForge HTTP flows enter reconstruction.
"""
import ctypes, hashlib, ipaddress, json, os, select, socket, sys, time, uuid
from pathlib import Path
from lan_stream import Engine
import lan_protocol
import lan_files
import lan_camera
from lan_resync import RecoveringEngine


def root():
    return Path(os.environ['LOCALAPPDATA'])/'ImaquinaPrint'/'lan-reception'


def atomic(path, value):
    return lan_files.atomic(path,value)


def targets(value):
    result = []
    for p in value.get('printers', [])[:32]:
        try:
            ip = ipaddress.IPv4Address(p['ip'])
            if not any(ip in ipaddress.ip_network(n) for n in
                       ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
                continue
            if int(p.get('port', 8898)) != 8898 or not isinstance(p['id'], str):
                continue
            result.append(dict(id=p['id'][:128], ip=str(ip), port=8898,
                               baselineJob=p.get('baselineJob'),cameraEnabled=p.get('cameraEnabled',True)))
            if isinstance(p.get('serial'),str) and len(p['serial'])<=100:result[-1]['serial']=p['serial']
        except (ValueError, KeyError, TypeError):
            continue
    # Ambiguous duplicate addresses must not bind one file to multiple machines.
    return [p for p in result if sum(x['ip']==p['ip'] for x in result)==1]


def run(session):
    if os.name != 'nt' or not ctypes.windll.shell32.IsUserAnAdmin():
        return 1
    if len(session) != 32 or any(c not in '0123456789abcdef' for c in session):
        return 2
    folder = root()/session
    if not folder.is_dir():
        return 3
    count = 0
    sockets = {}
    running = True
    phase = 'initialize'
    def emit(event):
        nonlocal count, running, phase
        phase = 'publish-event'
        # The monitor must drain this queue. Do not fill disk if it stopped.
        if lan_files.queue_size(folder) > 400_000_000:
            raise OSError('Límite de cola de recepción')
        count += 1
        stem = '%08d'%count
        payload = event.pop('data', None)
        if payload is not None:
            path = folder/(stem+'.payload')
            tmp = path.with_suffix('.tmp')
            lan_files.retry(lambda:tmp.write_bytes(payload))
            lan_files.retry(lambda:tmp.replace(path))
            event.update(payloadFile=path.name, bytes=len(payload))
        # No authentication headers, LAN codes or whole telemetry bodies exported.
        atomic(folder/(stem+'.event'), event)
    def picture(p,data,stamp,count):
        name=lan_camera.stem(p['id']);target=folder/(name+'.jpg');temp=folder/(name+'.pending')
        lan_files.retry(lambda:temp.write_bytes(data));lan_files.retry(lambda:temp.replace(target))
        atomic(folder/(name+'.json'),dict(printer=p['id'],ip=p['ip'],source='local-slicer',timestamp=stamp,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),frames=count))
    cameras=lan_camera.CameraEngine(picture)
    engine = RecoveringEngine(emit)
    refresh = updated = 0
    current = []
    try:
        while running:
            now = time.time()
            if now-refresh >= 1:
                phase = 'read-config'
                config = lan_files.read_json(folder/'config.json')
                if not config.get('enabled') or not 0 <= now-config.get('heartbeat',0) < 20:
                    break
                current = targets(config)
                needed = set()
                for p in current:
                    phase = 'select-interface'
                    # UDP connect performs route selection locally; there is no send.
                    route = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    try:
                        route.connect((p['ip'],8898)); needed.add(route.getsockname()[0])
                    except OSError:
                        pass
                    finally:
                        route.close()
                for address in set(sockets)-needed:
                    sockets.pop(address).close()
                for address in needed-set(sockets):
                    phase = 'open-raw-socket'
                    raw = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IP)
                    try:
                        phase = 'configure-receive-buffer'
                        raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4_000_000)
                        phase = 'bind-interface'
                        raw.bind((address, 0))
                        phase = 'enable-ip-reception'
                        raw.ioctl(socket.SIO_RCVALL, 3) # RCVALL_IPLEVEL, no promiscuous NIC mode.
                        raw.setblocking(False); sockets[address] = raw
                    except Exception:
                        raw.close(); raise
                refresh = now
            phase = 'wait-for-packets'
            ready = select.select(list(sockets.values()), [], [], .1)[0] if sockets else []
            if not sockets:
                time.sleep(.1)
            for raw in ready:
                phase = 'receive-packet'
                try:
                    packet = raw.recv(262144)
                except BlockingIOError:
                    continue # The ready notification can race with socket state.
                # Only target TCP packets are retained; all other bytes are discarded.
                try:
                    item = lan_protocol.tcp(101, packet, allow_host_offload=True)
                except ValueError:
                    engine.stats['unsupportedPackets'] += 1
                    continue
                cameras.feed(item,current,time.time())
                engine.feed(item, current, time.time())
            if now-updated >= 1:
                engine.expire(now)
                state = ('active' if engine.stats['requests'] and engine.stats['responses'] else 'listening') if sockets else 'waiting-interface'
                phase = 'publish-status'
                atomic(folder/'status.json', dict(state=state,
                    timestamp=now*1000, interfaces=len(sockets), printers=len(current),
                    packets=engine.stats['packets'], stats=dict(engine.stats)))
                updated = now
    except Exception as error:
        failure = dict(state='error', timestamp=time.time()*1000,
            message='No se pudo mantener la recepción LAN ('+type(error).__name__+').',
            **lan_files.error_fields(error,phase))
        try:
            atomic(folder/'status.json',failure)
        except OSError:
            # If status itself is locked, publish the failure under a new name.
            atomic(folder/'failure.json',failure)
        return 4
    finally:
        for raw in sockets.values():
            try:
                raw.ioctl(socket.SIO_RCVALL, socket.RCVALL_OFF)
            except OSError:
                pass
            raw.close()
    atomic(folder/'status.json', dict(state='stopped', timestamp=time.time()*1000))
    return 0
