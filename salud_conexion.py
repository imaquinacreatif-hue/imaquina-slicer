"""042: salud de la conexión con cada impresora (todas las marcas, actuales y futuras), y una sola consulta de estado en la U1.

- Cada 20 s se mide si la impresora responde en la red y cuánto tarda (ping), sin depender de su protocolo. Con 5 minutos de
  medidas se dice si la conexión es buena, inestable o está caída. Si se vuelve inestable, se avisa una vez cada 30 minutos con
  qué hacer.
- En las impresoras con Moonraker se mira además cuánto envía su wifi: si alguien ve su cámara desde otro equipo (Fluidd en el
  celular, por ejemplo), lo que envía se dispara y la conexión se resiente.
- Los colores de las bobinas de la U1 se piden en la misma consulta que el Monitor ya hace cada pocos segundos, en lugar de una
  consulta aparte. monitor_core no cambia."""
import os
import re
import statistics
import subprocess
import threading
import time
from collections import deque

EVERY = 20.; WINDOW = 300.; RATE_EVERY = 60.; QUIET = 1800.
LOCK = threading.Lock(); SAMPLES = {}; UPLOAD = {}; RATES = {}; STATE = {}; LAST_NOTICE = {}; PALETTE = {}; LIVE = {}
TIME = re.compile(r'(?:tiempo|time|temps|durée|Zeit)[=<]\s*(\d+)\s*ms', re.I)
EXTRA = 'print_task_config&filament_detect&machine_state_manager'  # 059: + estado propio de la U1 (homing, calentar cama, nivelar…)


def ping(ip, timeout_ms=1000):
    """Milisegundos o None si no responde."""
    if not ip:
        return None
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0) if os.name == 'nt' else 0
    cmd = ['ping', '-n', '1', '-w', str(timeout_ms), ip] if os.name == 'nt' else ['ping', '-c', '1', '-W', str(max(1, timeout_ms // 1000)), ip]
    try:
        out = subprocess.run(cmd, capture_output=True, timeout=timeout_ms / 1000 + 3, creationflags=flags).stdout.decode('utf8', 'replace')
    except (OSError, subprocess.SubprocessError):
        return None
    m = TIME.search(out)
    return int(m[1]) if m else None


def judge(rows, upload=None):
    """{'level': good|unstable|down|unknown, 'loss': %, 'ms': mediana, 'upload': MB/s}."""
    now = time.time(); rows = [v for t, v in rows if now - t <= WINDOW]
    if len(rows) < 5:
        return dict(level='unknown', samples=len(rows))
    got = [v for v in rows if v is not None]; loss = round(100 * (1 - len(got) / len(rows))); ms = int(statistics.median(got)) if got else None
    level = 'down' if not got else 'unstable' if loss >= 20 or ms >= 150 else 'good'
    out = dict(level=level, loss=loss, ms=ms, samples=len(rows))
    if upload is not None:
        out['upload'] = round(upload / 1e6, 2)
    return out


def advice(p, h):
    name = p.get('name') or p.get('model') or 'la impresora'
    if h['level'] == 'down':
        return 'Se perdió la conexión con %s: no responde en la red. Revisa que esté encendida y conectada al wifi' % name
    text = 'La conexión con %s es inestable: pierde el %d %% de los mensajes y tarda %s ms' % (name, h['loss'], h['ms'] if h['ms'] is not None else '—')
    if (h.get('upload') or 0) >= 1:
        text += '. Está enviando %.1f MB por segundo: probablemente alguien ve su cámara desde otro equipo (Fluidd en un celular, por ejemplo)' % h['upload']
    return text + '. Cierra las aplicaciones que la estén viendo desde otros equipos y, si sigue igual, reinicia el wifi o la impresora'


def view(b):
    with LOCK:
        return {pid: dict(s) for pid, s in STATE.items()}


def moonraker(p):
    return p.get('protocol') == 'moonraker'


def is_u1(p):
    return moonraker(p) and re.sub('[^a-z0-9]', '', str(p.get('model', '')).lower()) in ('u1', 'snapmakeru1')


def upload_rate(b, p):
    """Bytes por segundo que envía su wifi (Moonraker), o None."""
    try:
        from moonraker_transport import endpoint
        data = b.http_json(endpoint(p) + '/machine/proc_stats', p.get('apiKey', ''), timeout=5)['result']['network']
        sent = sum(v.get('tx_bytes', 0) for k, v in data.items() if k != 'lo' and isinstance(v, dict))
    except Exception:
        return None
    now = time.time(); old = UPLOAD.get(p['id']); UPLOAD[p['id']] = (now, sent)
    if not old or now - old[0] < 10 or sent < old[1]:
        return None
    return (sent - old[1]) / (now - old[0])


def round_(b):
    import avisos
    for p in list(b.printers()):
        pid = p['id']; ms = ping(p.get('ip'))
        with LOCK:
            rows = SAMPLES.setdefault(pid, deque(maxlen=40)); rows.append((time.time(), ms))
        if moonraker(p) and time.time() - RATES.get(pid, (0, None))[0] >= RATE_EVERY:
            rate = upload_rate(b, p)
            if rate is not None:
                RATES[pid] = (time.time(), rate)
        at, rate = RATES.get(pid, (0, None))
        with LOCK:
            old = STATE.get(pid, {}); h = judge(list(rows), rate if time.time() - at <= 3 * RATE_EVERY else None)
            h['name'] = p.get('name') or p.get('model'); h['since'] = old.get('since') if old.get('level') == h['level'] else time.time()
            STATE[pid] = h
        if h['level'] in ('unstable', 'down') and time.time() - h['since'] >= 60 and time.time() - LAST_NOTICE.get(pid, 0) >= QUIET:
            LAST_NOTICE[pid] = time.time()
            try:
                avisos.emit(b, p, 'conexion', advice(p, h))
            except Exception:
                pass


def worker(b, stop):
    while not stop.is_set():
        try:
            round_(b)
        except Exception:
            pass
        stop.wait(EVERY)


def palette(b, p):
    """Lo que trajo la consulta común (si es reciente), en el mismo formato que la consulta aparte."""
    with LOCK:
        row = PALETTE.get(p['id'])
    if row and time.time() - row[0] < 15:
        return dict(result=dict(status=row[1]))
    return None


def install(b, workers=True):
    """El Monitor pide el estado de la U1 cada pocos segundos: se añaden ahí sus bobinas."""
    if getattr(b.http_json, 'imaquina', False):
        return
    original = b.http_json

    def http_json(url, key='', method='GET', payload=None, timeout=7):
        target = None
        if method == 'GET' and '/printer/objects/query?' in url and 'print_stats' in url and EXTRA not in url:
            for p in b.printers():
                if is_u1(p) and p.get('ip') and '//%s:' % p['ip'] in url:
                    target = p; url = url + '&' + EXTRA; break
        data = original(url, key, method, payload, timeout)
        if target is not None:
            try:
                status = data['result']['status']
                with LOCK:
                    PALETTE[target['id']] = (time.time(), {k: status[k] for k in ('print_task_config', 'filament_detect') if k in status})
                    msm = status.get('machine_state_manager') or {}; tool = (status.get('toolhead') or {}).get('extruder')
                    LIVE[target['id']] = dict(at=time.time(), main=msm.get('main_state'), action=msm.get('action_code'), extruder=tool if isinstance(tool, str) else None)
            except (KeyError, TypeError):
                pass
        return data

    http_json.imaquina = True; b.http_json = http_json
    import printer_palette
    if not getattr(printer_palette.read, 'imaquina', False):
        read = printer_palette.read

        def shared(bb, p):
            if is_u1(p):
                data = palette(bb, p)
                if data is not None:
                    slots = printer_palette.u1_palette(data['result']['status'])
                    if slots:
                        return dict(ok=True, available=True, slots=slots, source='Snapmaker U1 · datos actuales de la impresora', timestamp=int(time.time() * 1000))
            return read(bb, p)

        shared.imaquina = True; printer_palette.read = shared
    if workers:
        stop = threading.Event(); b.health_stop = stop
        threading.Thread(target=worker, args=(b, stop), name='Imaquina-salud-conexion', daemon=True).start()


def live():
    """059: lo último que dijo cada U1 de sí misma (estado de la máquina y cabezal activo), con su antigüedad en segundos.
    Sale de la consulta que el Monitor ya hace; no se pide nada nuevo a la impresora."""
    now = time.time()
    with LOCK:
        return {pid: dict(v, age=round(now - v['at'], 1)) for pid, v in LIVE.items() if now - v['at'] < 30}

