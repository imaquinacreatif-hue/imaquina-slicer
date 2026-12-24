"""039: lo que la persona elige al mandar a imprimir: grabar timelapse, calibrar flujo y calibrar cama (todas las marcas).

Si la impresora sabe hacerlo, se le pide a ella. El timelapse, si la impresora no lo hace, lo graba el programa con la cámara que
ya usa el Monitor. Nada de esto retrasa ni cancela una impresión."""
import json
import re
import shutil
import threading
import time
from pathlib import Path

KEYS = ('timelapse', 'flow', 'level'); LOCK = threading.RLock(); ACTIVE = {}; MAX_FRAMES = 1800; FPS = 24


def support(printer, reading=None):
    """Qué puede hacer cada equipo: timelapse 'printer' | 'program' | None, flujo y cama."""
    from profile_catalog import canonical
    model = canonical(printer.get('model', '')); protocol = printer.get('protocol'); family = printer.get('flashforgeFamily')
    camera = printer.get('cameraEnabled', True) and bool(printer.get('camera') or (reading or {}).get('cameraReported'))
    record = 'program' if camera else None
    if protocol == 'moonraker' and model in ('snapmakeru1', 'u1'):
        return dict(timelapse='printer', flow=True, level=True)
    if protocol == 'bambu':
        return dict(timelapse='printer', flow=True, level=True)
    if protocol == 'flashforge':
        five = 'creator5' in model or family == 'creator5'; ad5x = 'ad5x' in model
        return dict(timelapse='printer' if five or ad5x or model.endswith('5mpro') else record, flow=five or ad5x, level=True)
    return dict(timelapse=record, flow=False, level=False)


def clean(options, printer=None, reading=None):
    """Solo lo que la persona marcó y el equipo admite. None: no se dijo nada (no se toca la configuración del equipo)."""
    if not isinstance(options, dict):
        return None
    can = support(printer, reading) if printer else None
    return {k: options.get(k) is True and (can is None or bool(can[k])) for k in KEYS}


def path(b):
    return Path(b.DATA) / 'opciones_impresion.json'


def saved(b):
    try:
        found = json.loads(path(b).read_text(encoding='utf8'))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def ask(b, printer):
    """Para la ventana de envío: qué admite y qué eligió la última vez en esa impresora."""
    can = support(printer, b.READINGS.get(printer['id'], {}))
    # Las Bambu Lab ya nivelaban siempre al imprimir: se conserva marcado hasta que la persona lo cambie.
    last = saved(b).get(printer['id']) or dict(level=printer.get('protocol') == 'bambu')
    return dict(ok=True, support=can, values={k: bool(last.get(k)) and bool(can[k]) for k in KEYS})


def keep(b, pid, options):
    with LOCK:
        rows = saved(b); rows[pid] = options; target = path(b); tmp = target.with_suffix('.tmp')
        try:
            tmp.write_text(json.dumps(rows), encoding='utf8'); tmp.replace(target)
        except OSError:
            pass


def u1_command(options, slots=()):
    """Instrucción de la propia Snapmaker U1 (la misma que usa su programa oficial). Va justo antes de iniciar."""
    text = 'SET_PRINT_PREFERENCES BED_LEVEL=%d FLOW_CALIBRATE=%d TIME_LAPSE_CAMERA=%d' % (options['level'], options['flow'], options['timelapse'])
    heads = sorted({int(s) - 1 for s in slots or () if 1 <= int(s) <= 4})
    return text + (' FLOW_CALIBRATE_EXTRUDERS=' + ','.join(map(str, heads)) if options['flow'] and heads else '')


# ---- timelapse grabado por el programa
def folder():
    return Path.home() / 'Videos' / 'Imaquina Slicer'


def work(b, pid):
    return Path(b.DATA) / 'timelapse' / re.sub(r'[^\w-]', '_', pid)


def request(b, printer, title):
    """Deja pedida la grabación: empieza cuando la impresora confirme que está imprimiendo."""
    d = work(b, printer['id'])
    with LOCK:
        old = ACTIVE.pop(printer['id'], None)
        if old and old.get('job'):
            finish(b, printer['id'], old)
        shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True, exist_ok=True)
        row = dict(printer=printer['id'], title=str(title or '')[:80], asked=time.time(), job=None, every=4., frames=0, last=0., quiet=None)
        ACTIVE[printer['id']] = row; store(b, row)


def store(b, row):
    try:
        (work(b, row['printer']) / 'estado.json').write_text(json.dumps(row), encoding='utf8')
    except OSError:
        pass


def forget(b, pid):
    with LOCK:
        ACTIVE.pop(pid, None)
    shutil.rmtree(work(b, pid), ignore_errors=True)


def resume(b):
    """El programa se cerró a mitad: se sigue donde iba, o se monta el video si ya terminó."""
    for f in (Path(b.DATA) / 'timelapse').glob('*/estado.json'):
        try:
            row = json.loads(f.read_text(encoding='utf8')); ACTIVE.setdefault(row['printer'], row)
        except (OSError, ValueError, KeyError):
            continue


def thin(d, row):
    """Demasiadas imágenes: se deja una de cada dos y se tarda el doble en tomar la siguiente."""
    shots = sorted(d.glob('*.jpg'))
    for f in shots[1::2]:
        f.unlink(missing_ok=True)
    row['every'] *= 2


def tick(b, now=None):
    import camera
    now = now or time.time()
    for pid, row in list(ACTIVE.items()):
        p = b.printer(pid); r = b.READINGS.get(pid, {}); d = work(b, pid)
        if not p:
            forget(b, pid); continue
        fresh = r.get('ok') and 0 <= now - r.get('timestamp', 0) / 1000 < 20; job = b.vision.current_job(b, pid); status = r.get('status')
        if row['job'] is None:
            if fresh and status == 'printing' and job and now - row['asked'] > 3:
                row['job'] = job; store(b, row)
            elif now - row['asked'] > 3600:      # nunca empezó
                forget(b, pid)
            continue
        if fresh and (job != row['job'] or status in ('completed', 'idle', 'error', 'cancelled')):
            row['quiet'] = row.get('quiet') or now
            if now - row['quiet'] >= 6:      # una lectura suelta no basta para darla por terminada
                ACTIVE.pop(pid, None); threading.Thread(target=finish, args=(b, pid, row), daemon=True).start()
            continue
        row['quiet'] = None
        if not fresh or status != 'printing' or now - row['last'] < row['every']:
            continue
        hub = camera.hub(dict(p, cameraReported=r.get('cameraReported', ''))); jpeg, stamp = camera.snapshot_with_timestamp(hub)
        if not jpeg or now - stamp > 6 or not jpeg.startswith(b'\xff\xd8'):
            continue
        d.mkdir(parents=True, exist_ok=True); (d / ('%015d.jpg' % int(now * 1000))).write_bytes(jpeg)
        row['last'] = now; row['frames'] += 1
        if row['frames'] % 25 == 0:
            store(b, row)
            if len(list(d.glob('*.jpg'))) >= MAX_FRAMES:
                thin(d, row)


def finish(b, pid, row, target=None):
    """Monta el video. Devuelve su ruta, o None si no había imágenes."""
    import cv2
    import numpy as np
    d = work(b, pid); shots = sorted(d.glob('*.jpg')); p = b.printer(pid) or {}; out = None
    if len(shots) >= 8:
        base = re.sub(r'[^\w \-()áéíóúñÁÉÍÓÚÑ]', '', '%s - %s' % (p.get('name') or p.get('model') or 'Impresora', row.get('title') or 'impresión')).strip()[:90]
        name = base + time.strftime(' %Y-%m-%d %H%M') + '.mp4'; tmp = d / 'video.mp4'; writer = None; size = None
        try:
            for f in shots:
                image = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
                if image is None:
                    continue
                if writer is None:
                    size = (image.shape[1] // 2 * 2, image.shape[0] // 2 * 2); writer = cv2.VideoWriter(str(tmp), cv2.VideoWriter_fourcc(*'mp4v'), FPS, size)
                writer.write(image if image.shape[1::-1] == size else cv2.resize(image, size))
            if writer is not None:
                writer.release(); target = Path(target or folder()); target.mkdir(parents=True, exist_ok=True); out = target / name; shutil.move(str(tmp), str(out))
        except (OSError, cv2.error):
            out = None
            if writer is not None:
                writer.release()
    if out:
        try:
            import avisos
            avisos.emit(b, p, 'timelapse', 'Timelapse guardado en {a}'.replace('{a}', str(out)))
        except Exception:
            pass
    if out or len(shots) < 8:
        shutil.rmtree(d, ignore_errors=True)
    return out


def install(b, workers=True):
    if not workers:
        return
    resume(b)

    def loop():
        while True:
            try:
                tick(b)
            except Exception:
                pass
            time.sleep(1)
    threading.Thread(target=loop, daemon=True, name='timelapse').start()
