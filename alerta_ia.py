# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""040: lo que pasa cuando la vigilancia ve un posible fallo, igual para todas las impresoras, actuales y futuras.

1. Avisa en cualquier pantalla del programa, con el sitio señalado en la imagen y el porqué.
2. Si nadie responde, vuelve a mirar la impresión durante 3 minutos. Si ya no lo ve, lo dice y no hace nada más.
3. Si lo sigue viendo, avisa 5 veces, una cada 20 segundos; después del quinto aviso sin respuesta pide la pausa. Nunca cancela.
4. La pausa queda apuntada («Máquina pausada por posible fallo de: …») hasta que alguien la atienda, aunque se cierre el programa.

«No es un fallo» cierra siempre el aviso y enseña a la vigilancia: nunca deja una zona sin vigilar."""
import base64
import io
import json
import threading
import time
from collections import deque
from pathlib import Path

import cv2
import numpy as np

import alerts

REVIEW = 180.; RINGS = 5; GAP = 20.; SHORT = 5; SHORT_GAP = 3.
LOCK = threading.RLock(); STORE = None

# Motivo -> (nombre corto del fallo, por qué se cree que es un fallo)
WHY = dict(
    lost=('pieza suelta de la cama', 'Una pieza que ya se veía en su sitio dejó de estar ahí.'),
    stray=('plástico fuera de la pieza', 'Apareció plástico donde el archivo no imprime nada.'),
    missing=('pieza fuera de su lugar', 'No se ve la pieza donde debería estar según el archivo.'),
    stalled=('falta de plástico', 'El cabezal sigue avanzando, pero la pieza no crece.'),
    spaghetti=('plástico enredado', 'Dentro de la marca se ven hilos enredados que no parecen parte de la pieza.'),
    blobbing=('acumulación de plástico', 'Dentro de la marca se ve una bola o un exceso de plástico.'),
    stringing=('hilos entre piezas', 'Dentro de la marca se ven hilos que cruzan entre las piezas.'),
    warping=('bordes levantados', 'Dentro de la marca parece que el borde de la pieza se levanta de la cama.'),
    changed=('pieza caída u objeto extraño', 'Una zona grande de la imagen cambió y se quedó así: algo se cayó o apareció un objeto que no estaba.'),
    tower=('torre de purga caída', 'La torre de purga dejó de verse como antes justo donde se está imprimiendo: puede haberse caído o movido.'),
    top=('pieza caída', 'Lo más alto de la pieza, donde se está imprimiendo, cambió de golpe y se quedó así: puede haberse soltado o caído.'),
    other=('algo raro en la pieza', 'Lo que se ve dentro de la marca no coincide con lo que debería haber ahí.'))
WHY['layer shift'] = ('capas desplazadas', 'Dentro de la marca las capas parecen corridas hacia un lado.')
WHY['under extrusion'] = WHY['stalled'][0], 'Dentro de la marca parece que sale poco plástico.'
PAUSED = 'Máquina pausada por posible fallo de: '


def kind_of(reason):
    """El motivo que guarda el Monitor o la vigilancia, llevado a uno de los de arriba."""
    r = str(reason or '').removeprefix('guard-').removeprefix('network2-')
    return r if r in WHY else 'spaghetti' if r in ('neural', 'model-and-current-gcode') else 'other'


class Incident(alerts.Incident):
    """La del Monitor con la secuencia nueva. Las pruebas simuladas conservan la suya (15 segundos)."""

    def __init__(self, printer, job, now, simulated=False):
        super().__init__(printer, job, now, simulated)
        self.phase = 'watch'; self.votes = deque(maxlen=200); self.ringAt = None; self.ring = 0
        if not simulated:
            self.reviewAt = now + REVIEW; self.deadline = now + REVIEW + RINGS * GAP

    def vote(self, seen, now):
        """Un vistazo más: True lo sigue viendo, False no, None no se pudo saber."""
        if seen is not None:
            self.votes.append((now, bool(seen)))

    def confirmed(self, now):
        rows = [v for t, v in self.votes if now - t <= 120]
        return len(rows) >= 4 and sum(rows) >= .5 * len(rows)

    def tick(self, now):
        if self.simulated:
            return super().tick(now)
        if self.status != 'alerting':
            return False
        if self.phase == 'watch':
            if now < self.reviewAt:
                return False
            if not self.confirmed(now):
                self.blind = sum(now - t <= 120 for t, _ in self.votes) < 4; self.status = 'closed'; self.outcome = 'dropped'
                return False
            self.phase = 'insist'; self.ringAt = now; self.deadline = now + RINGS * GAP
        self.ring = min(RINGS, 1 + int(max(0, now - self.ringAt) // GAP)); self.count = min(3, self.ring)
        if now >= self.deadline:
            self.status = 'pausing'
            return True
        return False

    def beeps(self, now):
        """Cambia de número en cada pitido: 5 al avisar (uno cada 3 s) y uno por cada aviso de la insistencia."""
        if self.simulated:
            return min(SHORT, 1 + int(max(0, now - self.started) // SHORT_GAP))
        return SHORT + self.ring if self.phase == 'insist' else min(SHORT, 1 + int(max(0, now - self.started) // SHORT_GAP))


def mark(jpeg, region):
    """Rodea y señala con una flecha el sitio del posible fallo; lo demás queda algo más oscuro."""
    image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if image is None or not region:
        return jpeg
    h, w = image.shape[:2]; t = max(3, w // 260); pad = max(6, w // 90)
    x0, y0 = max(0, int(region['x'] * w) - pad), max(0, int(region['y'] * h) - pad)
    x1, y1 = min(w - 1, int((region['x'] + region['w']) * w) + pad), min(h - 1, int((region['y'] + region['h']) * h) + pad)
    out = (image * .62).astype(np.uint8); out[y0:y1 + 1, x0:x1 + 1] = image[y0:y1 + 1, x0:x1 + 1]
    long = max(40, w // 9); left = (x0 + x1) / 2 > w / 2; up = y0 > h * .3
    tip = (x0 if left else x1, y0 if up else y1); tail = (int(np.clip(tip[0] + (-long if left else long), 0, w - 1)), int(np.clip(tip[1] + (-long if up else long) * .8, 0, h - 1)))
    for color, width in (((255, 255, 255), t + 3), ((40, 40, 255), t)):
        cv2.rectangle(out, (x0, y0), (x1, y1), color, width, cv2.LINE_AA); cv2.arrowedLine(out, tail, tip, color, width, cv2.LINE_AA, tipLength=.3)
    ok, data = cv2.imencode('.jpg', out, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return data.tobytes() if ok else jpeg


class Store:
    """Los avisos de la vigilancia, en disco: quedan aunque se cierre el programa."""
    KEEP = 30

    def __init__(self, data):
        self.path = Path(data) / 'vigilancia.json'; self.photos = Path(data) / 'vigilancia'
        try:
            saved = json.loads(self.path.read_text(encoding='utf8'))
            self.rows = [r for r in saved.get('rows', []) if isinstance(r, dict) and r.get('id')]; self.learned = dict(saved.get('learned') or {})
        except (OSError, ValueError, AttributeError):
            self.rows, self.learned = [], {}
        for r in self.rows:            # al volver a abrir, lo único que sigue pendiente es una pausa sin atender
            if r['state'] in ('alert', 'insist'):
                r.update(state='gone', open=False)
            elif r['state'] == 'pausing':
                r['state'] = 'paused'

    def save(self):
        with LOCK:
            for old in self.rows[:-self.KEEP]:
                try:
                    (self.photos / (old['id'] + '.jpg')).unlink(missing_ok=True)
                except OSError:
                    pass
            self.rows = self.rows[-self.KEEP:]; temp = self.path.with_suffix('.tmp')
            try:
                temp.write_text(json.dumps(dict(rows=self.rows, learned=self.learned), ensure_ascii=False), encoding='utf8'); temp.replace(self.path)
            except OSError:
                pass

    def get(self, uid):
        return next((r for r in self.rows if r['id'] == uid), None)

    def paused(self, pid):
        """La pausa que pidió la IA en esta impresora y que sigue vigente."""
        return next((r for r in reversed(self.rows) if r['printer'] == pid and r['state'] in ('pausing', 'paused')), None)

    def photo(self, uid):
        try:
            return (self.photos / (self.get(uid)['id'] + '.jpg')).read_bytes()
        except (OSError, TypeError):
            return None


def store(b=None):
    global STORE
    if b is not None and (STORE is None or STORE.path.parent != Path(b.DATA)):
        STORE = Store(b.DATA)
    return STORE


# ---- Lo aprendido de «No es un fallo»: no excluye ninguna zona, solo pide pruebas más fuertes para algo igual.
def portrait(image, box):
    """Huella de la forma que hay en el recuadro (bordes y su dirección), sin depender de la luz."""
    h, w = image.shape[:2]; x0, y0, x1, y1 = [int(round(float(v))) for v in (box[0] * w, box[1] * h, box[2] * w, box[3] * h)]
    patch = image[max(0, y0):min(h, y1), max(0, x0):min(w, x1)]
    if min(patch.shape[:2], default=0) < 6:
        return None
    v = cv2.HOGDescriptor((64, 32), (16, 16), (8, 8), (8, 8), 9).compute(cv2.resize(cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY), (64, 32))).ravel()
    v = v - v.mean(); n = float(np.linalg.norm(v))          # sin la media: si no, dos texturas cualquiera se parecerían
    return (v / n) if n > 1e-6 else None


def iou(a, b):
    w, h = min(a[2], b[2]) - max(a[0], b[0]), min(a[3], b[3]) - max(a[1], b[1]); both = max(0., w) * max(0., h)
    return both / max(1e-9, (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both)


def extra(pid, job, image, box):
    """Cuánto más seguras tienen que estar las redes en ese sitio: el nivel que ya dieron cuando dijiste que no era un fallo."""
    level = 0.
    if STORE and box is not None:
        mine = portrait(image, box)
        for e in STORE.learned.get(pid, ()):
            same = e.get('job') == job and iou(e['box'], box) > .3
            if same or mine is not None and len(e.get('look', ())) == len(mine) and float(mine @ np.asarray(e['look'])) > .7:
                level = max(level, float(e['level']))
    return level


def learn(pid, job, look):
    if not STORE or not look or look.get('box') is None:
        return False
    print_ = portrait(look['image'], look['box'])
    with LOCK:
        rows = STORE.learned.setdefault(pid, []); rows.append(dict(job=job, box=[round(float(v), 4) for v in look['box']], level=round(float(look['level']), 3), look=[] if print_ is None else [round(float(v), 3) for v in print_]))
        del rows[:-20]
    return True


def net1(image):
    """(confianza, recuadro x0 y0 x1 y1 de 0 a 1) de la primera red."""
    from native_detector import DETECTOR
    with DETECTOR.lock:
        DETECTOR.load()
        tensor = cv2.cvtColor(cv2.resize(image, (416, 416), interpolation=cv2.INTER_LINEAR), cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None].astype(np.float32) / 255
        out = DETECTOR.session.run(None, {DETECTOR.session.get_inputs()[0].name: tensor})
    values = out[1].reshape(-1); i = int(values.argmax())
    return float(values[i]), np.clip(out[0].reshape(-1, 4)[i].astype(float), 0, 1)


def net2(image):
    """(confianza, tipo, recuadro) de la segunda red: lo más claro que no sea «normal»."""
    from failure_detector import DETECTOR
    rows = [d for d in DETECTOR.analyze(cv2.imencode('.jpg', image, [cv2.IMWRITE_JPEG_QUALITY, 95])[1].tobytes())['detections'] if d['label'] != 'normal']
    if not rows:
        return 0., None, None
    d = max(rows, key=lambda v: v['confidence']); r = d['region']
    return float(d['confidence']), d['label'], np.array([r['x'], r['y'], r['x'] + r['w'], r['y'] + r['h']])


# Medido con una impresión normal de la U1 (rejilla del relleno a la vista, soportes curvos, reflejos): la primera red llegó a .27 y la
# segunda a .18 con la imagen sin curvatura. Con un enredo simulado dan casi siempre más de .40 y .36 a la vez.
def strong(a, c, level=0.):
    if level:
        return a >= max(.5, level + .15) or c >= max(.6, level + .15) or a >= max(.4, level + .1) and c >= .45
    return a >= .5 or c >= .6 or a >= .25 and c >= .3


def examine(pid, job, image, lens=None):
    """Mira una imagen (640 de ancho) con las dos redes, ya sin la curvatura de la lente: lo recto se ve recto."""
    flat = lens.flat(image) if lens is not None else image
    a, box1 = net1(flat); c, label, box2 = net2(flat)
    box = box1 if box2 is None or a >= .25 and a >= c else box2; level = extra(pid, job, flat, box); fault = label or 'spaghetti'
    if a >= .25 and c < .6:
        fault = 'spaghetti'
    q = np.array([[box[0], box[1]], [box[2], box[1]], [box[2], box[3]], [box[0], box[3]]])
    if lens is not None and lens.k:
        q = lens.curved(q)
    lo, hi = np.clip(q.min(0), 0, 1), np.clip(q.max(0), 0, 1)
    return dict(strong=strong(a, c, level), a=a, c=c, kind=fault, box=box, image=flat, level=max(a, c),
                region=dict(x=float(lo[0]), y=float(lo[1]), w=float(max(.02, hi[0] - lo[0])), h=float(max(.02, hi[1] - lo[1]))))


# ---- Seguimiento
def describe(item):
    kind = getattr(item, 'fault', None) or kind_of(getattr(item, 'captureReason', None)); name, why = WHY[kind]
    if kind == 'other' and getattr(item, 'captureNote', None):
        why = item.captureNote
    return kind, name, why


def fresh_start(b, s, fleet):
    """063: una impresión nueva, una vigilancia nueva. Si la impresora ya imprime otro trabajo, la alerta del anterior
    (abierta, atendida o cerrada, con su captura) deja de enseñarse en el Monitor y en el programa. El registro se conserva."""
    import vision
    changed = False; jobs = {}
    def job_of(pid):
        if pid not in jobs:
            try:
                jobs[pid] = vision.current_job(b, pid)
            except Exception:
                jobs[pid] = None
        return jobs[pid]
    for pid, item in list(vision.INCIDENTS.items()):
        if item.simulated or not item.job or pid not in fleet:
            continue
        now = job_of(pid)
        if now and now != item.job and vision.INCIDENTS.get(pid) is item:
            vision.INCIDENTS.pop(pid, None); changed = True
    for row in s.rows:
        if not row.get('open') and row['state'] not in ('alert', 'insist', 'paused', 'pausing', 'pause-error'):
            continue
        now = job_of(row['printer']) if row['printer'] in fleet else None
        if now and row.get('job') and now != row['job']:
            row.update(open=False, state='resolved' if row['state'] in ('paused', 'pausing', 'pause-error') else 'gone'); changed = True
    return changed


def follow(b):
    """Cada medio segundo: apunta en el registro lo que va pasando con cada alerta y lo cuenta."""
    import avisos, vision
    s = store(b); changed = False; fleet = {p['id']: p for p in b.printers()}
    if time.time() - getattr(s, 'freshAt', 0) >= 5:       # 063: cada 5 s basta (consulta la base de datos)
        s.freshAt = time.time(); changed = fresh_start(b, s, fleet)
    for pid, item in list(vision.INCIDENTS.items()):
        if item.simulated:
            continue
        row = s.get(item.id); p = fleet.get(pid)
        if row is None:
            if item.status not in ('alerting', 'pausing', 'pause-requested', 'paused'):
                continue
            kind, name, why = describe(item); photo = getattr(item, 'capture', None)
            region = getattr(item, 'captureRegion', None)
            region_ok = isinstance(region, dict) and all(isinstance(region.get(k), (int, float)) for k in 'xywh')
            # 066: una anomalía «other» de part_motion cuya región es más pequeña que el mínimo fiable del detector
            # (0.02 de lado, el mismo suelo que usa examine()) es ruido de cámara —reflejo o sombra de la cama de la U1
            # al moverse, como la falsa «posible desprendimiento» de una zona de ~1 % de alto que el usuario marcó «ok»—:
            # no se levanta la alerta visible en su PRIMER aviso. Las demás clases (spaghetti/lost/changed/tower/top) y
            # cualquier escalada a pausa (pausing/paused) pasan igual. La vigilancia sigue; si el área crece, vuelve a avisar.
            if kind == 'other' and item.status == 'alerting' and region_ok and (region['w'] < .02 or region['h'] < .02):
                continue
            row = dict(id=item.id, printer=pid, job=item.job, kind=kind, name=name, why=why, at=int(item.started * 1000), state='alert', open=True, answer=None, photo=False)
            if region_ok:
                row['region'] = {k: float(region[k]) for k in 'xywh'}       # 063: para «Es parte de la máquina»
            if photo:
                try:
                    s.photos.mkdir(exist_ok=True); (s.photos / (item.id + '.jpg')).write_bytes(base64.b64decode(photo.split(',', 1)[-1])); row['photo'] = True
                except (OSError, ValueError):
                    pass
            with LOCK:
                s.rows.append(row)
            changed = True
        now = dict(alerting='insist' if item.phase == 'insist' else 'alert', pausing='pausing').get(item.status, item.status)
        if row['state'] == now or row['state'] in ('resolved', 'dropped', 'gone'):
            continue
        if now == 'insist':
            avisos.emit(b, p, 'ia', 'La IA volvió a mirar y sigue viendo un posible fallo de: ' + row['name'] + '. Si nadie responde, se pausará la impresión', s.photo(row['id']), pause=True)
        elif now in ('pausing', 'pause-requested', 'paused'):
            now = 'paused' if now == 'paused' else 'pausing'
            if row['state'] == now and row.get('pausedAt'):
                continue
            if not row.get('pausedAt'):          # 041: el aviso queda desde que se pide la pausa, también en «pausing»
                row.update(pausedAt=int(time.time() * 1000), open=True); avisos.emit(b, p, 'ia', PAUSED + row['name'], s.photo(row['id']), pause=True)
        elif now == 'pause-error':
            row['open'] = True; avisos.emit(b, p, 'ia', 'La IA pidió pausar la impresión y la impresora no lo confirmó. Revísala', s.photo(row['id']), pause=True)
        elif now == 'acknowledged':
            if row['state'] in ('paused', 'pausing'):
                now = 'resolved'; row['open'] = False          # la impresión siguió
            elif row['answer'] is None:                         # atendida desde el Monitor
                row.update(open=False, answer='seen')
        elif now == 'closed':
            if getattr(item, 'outcome', None) == 'dropped':
                now = 'dropped'; row['open'] = False; text = 'La IA no pudo volver a ver bien la impresión: revisa que todo esté bien' if getattr(item, 'blind', False) else 'La IA revisó la impresión durante 3 minutos y ya no ve el posible fallo'
                avisos.emit(b, p, 'ia', text, s.photo(row['id'])); relax(pid, item, 300)
            else:
                now = 'gone' if row['state'] not in ('paused', 'pausing') else row['state']; row['open'] = row['open'] and now != 'gone'
        row['state'] = now; changed = True
    for row in s.rows:                # pausas: siguen hasta que la impresora, ya en pausa, vuelve a imprimir o termina
        if row['state'] in ('paused', 'pausing', 'pause-error'):
            r = b.READINGS.get(row['printer'], {}); age = time.time() * 1000 - (row.get('pausedAt') or row['at'])
            if r.get('ok') and r.get('status') == 'paused' and not row.get('sawPaused'):
                row['sawPaused'] = True; changed = True
            # 041: antes, si la impresora aún decía «imprimiendo» al pedir la pausa, el aviso se daba por resuelto y desaparecía.
            if row['printer'] not in fleet or row.get('sawPaused') and r.get('ok') and r.get('status') in ('printing', 'idle', 'completed', 'cancelled', 'standby') and age > 10000:
                row.update(state='resolved', open=False); changed = True
            elif row['state'] == 'pausing' and not row.get('sawPaused') and age > 120000 and r.get('ok') and r.get('status') == 'printing':
                row.update(state='pause-error', open=True); changed = True
                avisos.emit(b, fleet.get(row['printer']), 'ia', 'La IA pidió pausar la impresión y la impresora no lo confirmó. Revísala', s.photo(row['id']), pause=True)
    if changed:
        s.save(); b.notify()


def relax(pid, item, seconds, accept=True):
    """La alerta terminó sin fallo: la vigilancia sigue, y si más tarde vuelve a ver algo, vuelve a avisar."""
    import failure_guard as fg
    state = fg.STATE.get(pid)
    if not state or state.get('job') != item.job:
        return
    reason = str(getattr(item, 'captureReason', '') or ''); kind = reason.removeprefix('guard-')
    if reason.startswith('guard-'):
        state['raised'].discard((item.job, kind)); state.setdefault('quiet', {})[kind] = time.time() + seconds
        if accept and kind == 'changed' and state.get('scene') is not None:
            state['scene'].accept()          # 042: la escena de ahora pasa a ser lo normal
        elif accept and kind in ('tower', 'top'):
            if state.get('top') is not None:
                state['top'].accept()        # 046: lo que se ve ahora arriba también es normal
        elif accept and state.get('piece') is not None:
            state['piece'].accept(kind)


MARGIN = .02          # 063: margen alrededor de lo que marcó la IA
MOST = 1 / 3          # 063: más de un tercio de la imagen sería quedarse a ciegas
BED = .5              # 063: ni la mayor parte de la cama de la calibración


def machine_zone(b, row):
    """063 «Es parte de la máquina»: la zona que se dejaría de vigilar (lo marcado por la IA con un margen), o None si no se
    puede ofrecer sin restar vigilancia: sin zona marcada, demasiado grande, sobre la mayor parte de la cama o sin sitio."""
    r = row.get('region') if row else None
    if not r:
        return None
    x0, y0 = max(0., r['x'] - MARGIN), max(0., r['y'] - MARGIN); x1, y1 = min(1., r['x'] + r['w'] + MARGIN), min(1., r['y'] + r['h'] + MARGIN)
    zone = dict(x=round(x0, 4), y=round(y0, 4), w=round(x1 - x0, 4), h=round(y1 - y0, 4))
    if zone['w'] < .01 or zone['h'] < .01 or zone['w'] * zone['h'] > MOST:
        return None
    try:
        import failure_guard
        p = b.printer(row['printer'])
        if not p:
            return None
        bed = failure_guard.bed_area(b, p)
        if bed is not None and failure_guard.share(bed, zone) >= BED:
            return None
        old = list(p.get('visionZones') or [])
        if len(old) >= 8 or sum(z['w'] * z['h'] for z in old) + zone['w'] * zone['h'] > .70:
            return None
    except Exception:
        return None
    return zone


def keep_machine(b, row):
    """063: guarda la zona como exclusión permanente de esa impresora (la de «Excluir zonas IA» del Monitor), y también en las
    zonas propias de la impresión en curso si las tiene, para que valga desde ahora."""
    import vision, vision_regions
    zone = machine_zone(b, row)
    if not zone:
        raise ValueError('Esta zona no se puede excluir sin dejar de vigilar la impresión')
    p = b.printer(row['printer']); job = vision.current_job(b, p['id']); cfg = vision_regions.settings(b, p, job)
    vision_regions.save(b, p, list(cfg['permanent']) + [zone], 'permanent', None, bool(p.get('visionDockExcluded', False)))
    if cfg['hasTemporary'] and job:
        vision_regions.save(b, b.printer(p['id']), list(cfg['temporary']) + [zone], 'job', job, bool(cfg['dock']))
    return zone


def answer(b, uid, what, teach=True):
    """what: 'ok' no es un fallo · 'fault' sí lo es · 'seen' la persona ya está pendiente · 'machine' (063) es parte de la máquina."""
    import vision
    s = store(b); row = s.get(uid)
    if not row or what not in ('ok', 'fault', 'seen', 'machine'):
        raise ValueError('La alerta ya no está activa')
    if what == 'machine':
        zone = keep_machine(b, row); out = answer(b, uid, 'ok', teach); row['machineZone'] = zone; s.save()
        return dict(out, machine=True, zone=zone)
    item = vision.INCIDENTS.get(row['printer']); item = item if item and item.id == uid else None
    row.update(answer=what, open=False); learned = False
    if item:
        if item.status in ('alerting', 'pause-error'):
            item.status = 'acknowledged'
        if what != 'seen':
            item.reviewed = what == 'fault'
        if what == 'seen':
            relax(row['printer'], item, 900, accept=False)
        if what == 'ok':
            import vision_feedback
            learned = learn(row['printer'], item.job, getattr(item, 'look', None)); relax(row['printer'], item, 120)
            try:
                if teach and vision.current_job(b, row['printer']) == item.job and b.printer(row['printer']):
                    (getattr(vision_feedback, 'imaquina_save', None) or vision_feedback.save)(b, b.printer(row['printer']), item, False)
            except (ValueError, KeyError, OSError, TypeError, AttributeError):
                pass
    if row['state'] in ('alert', 'insist'):
        row['state'] = 'acknowledged'
    s.save(); b.notify()
    return dict(ok=True, learned=learned)


def pending(b):
    """Para la ventana del programa: lo que está esperando respuesta, lo más urgente primero."""
    import vision
    s = store(b); now = time.time(); out = []
    for row in s.rows:
        if not row.get('open'):
            continue
        item = vision.INCIDENTS.get(row['printer']); live = item if item and item.id == row['id'] else None
        out.append(dict({k: row[k] for k in ('id', 'printer', 'job', 'name', 'why', 'state', 'at')}, hasPhoto=bool(row.get('photo')), zone=machine_zone(b, row) if row.get('photo') else None, ring=live.ring if live else 0, rings=RINGS, text=row['name'],
                        status=b.READINGS.get(row['printer'], {}).get('status'), reviewAt=int(live.reviewAt * 1000) if live and not live.simulated else 0, deadline=int(live.deadline * 1000) if live else 0))
    order = dict(insist=0, alert=1)
    for pid, item in list(vision.INCIDENTS.items()):       # pruebas simuladas del Monitor
        if item.simulated and item.status == 'alerting':
            out.append(dict(id=item.id, printer=pid, job=item.job, name='prueba simulada', why='Prueba pedida desde el Monitor.', state='insist', at=int(item.started * 1000), hasPhoto=False, ring=0, rings=0, text='prueba simulada', status='printing', reviewAt=0, deadline=int(item.deadline * 1000), simulated=True))
    return sorted(out, key=lambda r: (order.get(r['state'], 2), r['at']))


def install(b):
    """Al arrancar: todas las alertas (las de la vigilancia y las del Monitor) siguen la misma secuencia. monitor_core no cambia."""
    import creator_support, vision, vision_feedback
    store(b); vision.Incident = Incident
    vision_feedback.imaquina_save = save = vision_feedback.save

    def saved(bb, p, item, is_failure):
        """«No es un fallo» en el Monitor: se registra siempre y la ventana se cierra."""
        try:
            result = save(bb, p, item, is_failure)
        except ValueError:
            if is_failure is not False:
                raise
            result = dict(saved=False, learned=False)
        row = store(bb).get(item.id)
        if row is not None:
            answer(bb, item.id, 'fault' if is_failure else 'ok', teach=False)
        return result if is_failure else dict(result, saved=True, learned=True)

    vision_feedback.save = saved
    notices = creator_support.notice_messages

    def notice_messages(detail, p=None):
        rows = notices(detail, p); row = STORE.paused(p.get('id')) if STORE and isinstance(p, dict) else None
        if row and not rows and b.READINGS.get(p['id'], {}).get('status') != 'printing':
            return [('ia:' + row['id'], '', PAUSED + row['name'], 'state')]
        return rows

    creator_support.notice_messages = notice_messages
