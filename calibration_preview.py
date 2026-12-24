"""035: en la calibración, la pieza del G-code se ve como es (forma, relieve y orientación), semitransparente sobre la foto.

El Monitor pintaba todo el volumen del mismo verde y parecía una mancha. Aquí se dibuja capa a capa con la misma proyección
calibrada, se calcula qué cara se ve en cada punto y se ilumina. Vale para cualquier impresora: solo usa el G-code y la
calibración. Sin modificar monitor_core: se sustituye su función al arrancar. No cambia lo que se guarda ni cómo se vigila."""
import base64
import io
import time
import uuid

import cv2
import numpy as np
from PIL import Image

OPACITY = .75
COLORS = np.array([(0, 0, 0), (255, 150, 45), (250, 225, 120), (150, 120, 255)], dtype=np.float32)  # pieza, soportes, torre
BLUE = (40, 150, 255)
MAX_SEGMENTS = 1_500_000
MESSAGE = ('Naranja: la pieza tal como debe quedar, al 75 %, para ver la foto a través de ella. Amarillo: soportes. Morado: torre de purga. '
           'Azul: borde de la cama. Las flechas X e Y marcan la orientación. Comprueba posición, tamaño, giro y altura; '
           'esta vista previa no certifica por sí sola la calibración.')


def matrix(corners, bed, projective):
    """Proyección 3×4: (X, Y, Z, 1) de la cama → foto (0 a 1)."""
    import layer_geometry
    H = layer_geometry.homography(corners, bed)
    return np.column_stack((H[:, 0], H[:, 1], np.asarray(projective, dtype=float), H[:, 2]))


def camera(P):
    """Posición de la cámara en milímetros, o None si está en el infinito."""
    c = np.linalg.svd(P)[2][-1]
    return c[:3] / c[3] if abs(c[3]) > 1e-9 * np.linalg.norm(c[:3]) else None


def paint(layers, P, shape):
    """Capa visible (1, 2, 3…; 0 = nada) y clase (1 pieza, 2 soportes, 3 torre) en cada píxel."""
    h, w = shape
    seen = np.zeros((h, w), np.uint16); kind = np.zeros((h, w), np.uint8)
    cam = camera(P)
    order = list(range(min(len(layers), 65000)))
    step = max(1, int(np.ceil(sum(len(l['segments']) for l in layers) / MAX_SEGMENTS)))
    order = [i for i in order if i % step == 0 or i == order[-1]]
    # Cada capa tapa a las que quedan más lejos de la cámara: de abajo arriba, y al revés lo que esté por encima de ella.
    if cam is not None and cam[2] > 0:
        order = [i for i in order if layers[i]['z'] <= cam[2]] + [i for i in reversed(order) if layers[i]['z'] > cam[2]]

    def flat(rows, points):
        v = points.astype(float) @ P[:, :2].T + rows[:, 4:5] * P[:, 2] + P[:, 3]
        if np.any(v[:, 2] <= 1e-8):
            raise ValueError('Geometría fuera de la perspectiva calibrada')
        return v[:, :2] / v[:, 2:3] * (w, h)
    for i in order:
        thick = 0
        for number, key in ((1, 'segments'), (2, 'supportSegments'), (3, 'towerSegments')):
            rows = layers[i].get(key)
            if rows is None or not len(rows):
                continue
            a, b = flat(rows, rows[:, :2]), flat(rows, rows[:, 2:4])
            if not thick:
                mm = np.linalg.norm(rows[:, 2:4] - rows[:, :2], axis=1).sum(); px = np.linalg.norm(b - a, axis=1).sum()
                thick = max(2, min(40, int(round(px / max(mm, 1e-6) * .5 * step))))
            lines = list(np.clip(np.rint(np.stack((a, b), 1)), -30000, 30000).astype(np.int32))
            if number == 1:
                cv2.polylines(seen, lines, False, int(i + 1), thick)
            cv2.polylines(kind, lines, False, number, thick)
    return seen, kind


def blur(image, mask, sigma):
    weight = cv2.GaussianBlur(mask.astype(np.float32), (0, 0), sigma)
    value = cv2.GaussianBlur(image * mask[..., None].astype(np.float32), (0, 0), sigma)
    return value / np.maximum(weight, 1e-6)[..., None]


def shade(seen, kind, layers, P):
    """Color de cada píxel de la pieza, iluminada, con sus aristas."""
    h, w = seen.shape; mask = seen > 0
    v, u = np.nonzero(mask); number = seen[v, u].astype(int) - 1
    heights = np.array([l['z'] for l in layers], dtype=float)
    inverse = np.linalg.inv(np.stack([np.column_stack((P[:, 0], P[:, 1], P[:, 3] + z * P[:, 2])) for z in heights]))
    flat = np.einsum('nij,nj->ni', inverse[number], np.column_stack(((u + .5) / w, (v + .5) / h, np.ones(len(u)))))
    position = np.zeros((h, w, 3), np.float32)
    position[v, u] = np.column_stack((flat[:, :2] / flat[:, 2:3], heights[number]))
    smooth = blur(position, mask, 1.6)
    du, dv = np.gradient(smooth, axis=1), np.gradient(smooth, axis=0)
    normal = np.cross(du, dv); normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-9)
    cam = camera(P)
    center = position[v, u].mean(0); view = (cam - center) if cam is not None else np.array([0., 0., 1.])
    view = view / max(np.linalg.norm(view), 1e-9)
    normal[(normal @ view) < 0] *= -1
    normal = blur(normal.astype(np.float32), mask, 1.); normal /= np.maximum(np.linalg.norm(normal, axis=2, keepdims=True), 1e-9)
    right = np.cross([0., 0., 1.], view); right /= max(np.linalg.norm(right), 1e-9)
    light = np.array([0., 0., 1.]) * .8 - right * .55 + view * .25; light /= np.linalg.norm(light)
    power = .30 + .75 * np.clip(normal @ light, 0, 1)
    color = COLORS[kind] * power[..., None]
    # Aristas: saltos de profundidad y cambios bruscos de cara.
    along = np.where(mask, position @ view.astype(np.float32), -1e6)
    size = float(np.ptp(heights)) + float(np.ptp(position[v, u, :2], axis=0).max())
    jump = np.zeros((h, w), bool)
    for axis in (0, 1):
        depth = np.abs(np.diff(along, axis=axis)) > max(1.5, size * .02)
        turn = (np.take(normal, range(1, normal.shape[axis]), axis) * np.take(normal, range(normal.shape[axis] - 1), axis)).sum(2) < .80
        edge = depth | (turn & (np.diff(mask.astype(np.int8), axis=axis) == 0))
        jump[(slice(0, -1), slice(None)) if axis == 0 else (slice(None), slice(0, -1))] |= edge
    color[jump & mask] *= .45
    inner = mask & ~cv2.erode(mask.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    color[inner] = (70, 25, 0)
    return np.clip(color, 0, 255), mask


def render(photo, layers, cfg):
    """Foto (RGB) con la pieza encima, al 75 %."""
    h, w = photo.shape[:2]; P = matrix(cfg['corners'], cfg['bedSize'], cfg['projective'])
    width, depth = cfg['bedSize'] if isinstance(cfg['bedSize'], (list, tuple)) else (cfg['bedSize'],) * 2
    out = photo.copy()

    def point(x, y, z=0.):
        q = P @ (x, y, z, 1.)
        return tuple(int(n) for n in np.clip(np.rint(q[:2] / q[2] * (w, h)), -30000, 30000))
    cv2.polylines(out, [np.array([point(0, 0), point(width, 0), point(width, depth), point(0, depth)], np.int32)], True, BLUE, 2, cv2.LINE_AA)
    seen, kind = paint(layers, P, (h, w))
    if seen.any():
        # Cierra los huecos de un píxel entre trazos.
        for image in (seen, kind):
            image[:] = np.where(image > 0, image, cv2.morphologyEx(image, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
        color, mask = shade(seen, kind, layers, P)
        a = out.astype(np.float32); a[mask] = a[mask] * (1 - OPACITY) + color[mask] * OPACITY
        out = np.rint(a).astype(np.uint8)
    for end, text, tone in ((point(width * .3, 0), 'X', (255, 70, 70)), (point(0, depth * .3), 'Y', (70, 230, 90))):
        start = point(0, 0)
        for thick, ink in ((6, (0, 0, 0)), (3, tone)):
            cv2.arrowedLine(out, start, end, ink, thick, cv2.LINE_AA, tipLength=.16)
        for thick, ink in ((5, (0, 0, 0)), (2, tone)):
            cv2.putText(out, text, (end[0] + 8, end[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, .8, ink, thick, cv2.LINE_AA)
    return out


def preview(b, p, payload):
    import geometry_cache
    import layer_camera
    import layer_geometry
    import projection_check as check
    cfg, jpeg = layer_camera.prepare(p, payload)
    if not cfg['metricHeight']:
        raise ValueError('Selecciona la base y dos marcas verticales medidas para calibrar XYZ')
    raw, digest = check.model(b, p); layers = geometry_cache.plan(b.DATA / 'modelos' / (p['id'] + '.gcode'))
    image = Image.open(io.BytesIO(jpeg)).convert('RGB'); image.thumbnail((960, 720)); w, h = image.size
    # La misma comprobación que hará la vigilancia: si la calibración no sirve, avisa aquí.
    layer_geometry.raster(layers, len(layers), cfg['corners'], (h, w), cfg['vertical'], projective=cfg['projective'], bed=cfg['bedSize'])
    out = io.BytesIO(); Image.fromarray(render(np.asarray(image), layers, cfg)).save(out, 'PNG')
    token = uuid.uuid4().hex; now = time.monotonic()
    with check.LOCK:
        for key in list(check.PREVIEWS):
            if check.PREVIEWS[key]['expires'] < now:
                check.PREVIEWS.pop(key, None)
        if len(check.PREVIEWS) > 64:
            check.PREVIEWS.pop(next(iter(check.PREVIEWS)))
        check.PREVIEWS[token] = dict(pid=p['id'], signature=check.signature(payload), gcode=digest, expires=now + 900)
    return dict(token=token, image='data:image/png;base64,' + base64.b64encode(out.getvalue()).decode(), layers=len(layers), height=layers[-1]['z'], message=MESSAGE)


def install():
    import projection_check
    projection_check.preview = preview
