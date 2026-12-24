"""034: calibración de la cama en cámaras que no alcanzan a ver todas las esquinas (todas las impresoras).

El Monitor rechazaba los puntos a menos de 1,5 % del borde de la imagen. Aquí se aceptan hasta el mismo borde, y también
las esquinas calculadas que quedan fuera de la foto. Al vigilar, una esquina fuera de la foto nunca se busca en ella.
Sin modificar monitor_core: se sustituyen sus funciones al arrancar."""
import math

import numpy as np

OUTSIDE = 1.0   # una esquina calculada puede quedar como mucho a una imagen de distancia
EDGE = 4        # píxeles: menos que esto de margen y no hay imagen suficiente para reconocer la esquina


def points(values):
    if not isinstance(values, list) or len(values) != 4:
        raise ValueError('Selecciona las cuatro esquinas de la cama')
    result = []
    for i, pair in enumerate(values):
        if not isinstance(pair, list) or len(pair) != 2 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in pair):
            raise ValueError('La esquina %d no es válida: vuelve a marcarla' % (i + 1))
        if any(not -OUTSIDE <= v <= 1 + OUTSIDE for v in pair):
            raise ValueError('La esquina %d queda demasiado lejos de la imagen: revisa los puntos de sus bordes' % (i + 1))
        result.append([float(v) for v in pair])
    a = np.asarray(result); v = np.roll(a, -1, axis=0) - a
    cross = v[:, 0] * np.roll(v[:, 1], -1) - v[:, 1] * np.roll(v[:, 0], -1)
    if not (np.all(cross > 1e-5) or np.all(cross < -1e-5)):
        raise ValueError('Las esquinas se cruzan: márcalas en orden, dando la vuelta a la cama')
    if abs(np.dot(a[:, 0], np.roll(a[:, 1], -1)) - np.dot(a[:, 1], np.roll(a[:, 0], -1))) < .03:
        raise ValueError('Las esquinas están demasiado juntas: deben abarcar toda la cama')
    return result


def visible(corner, shape):
    H, W = shape
    return EDGE <= corner[0] * W <= W - EDGE and EDGE <= corner[1] * H <= H - EDGE


def install():
    import creator_optics as optics
    import layer_camera
    layer_camera.points = points
    select = layer_camera.select_registration

    def select_registration(candidates, corners, shape):
        """Tres esquinas o más, como siempre. Si la foto solo alcanza dos, se sigue con esas dos, más exigente."""
        seen = [i for i, rows in enumerate(candidates) if rows]
        inside = [i for i, c in enumerate(corners) if visible(c, shape)]
        if len(seen) != 2 or len(inside) != 2:
            return select(candidates, corners, shape)
        rows = [max(candidates[i], key=lambda r: r[1]) for i in seen]
        if min(r[1] for r in rows) < .88:
            return None
        H, W = shape; z = lambda p: complex(p[0] * W, p[1] * H)
        a, b = (z(corners[i]) for i in seen); c, d = (z(r[0]) for r in rows)
        if abs(b - a) < 8:
            return None
        turn = (d - c) / (b - a)
        if not .85 < abs(turn) < 1.18 or abs(math.atan2(turn.imag, turn.real)) > .2:
            return None
        moved = [c + turn * (z(p) - a) for p in corners]
        detected = [[m.real / W, m.imag / H] for m in moved]
        try:
            points(detected)
        except ValueError:
            return None
        scores = [0.] * 4
        for i, row in zip(seen, rows):
            scores[i] = row[1]
        return detected, scores, seen

    registered = layer_camera._registered
    gate = layer_camera.threading.local()

    class Optics:
        """creator_optics, sin buscar los recortes de una esquina que no está en la foto de referencia."""
        def __getattr__(self, name):
            return getattr(optics, name)

        @staticmethod
        def ncc(image, template):
            order = getattr(gate, 'order', None)
            if order is not None:
                i = gate.index; gate.index += 1
                if i < len(order) and not order[i]:
                    return None
            if min(image.shape[:2]) < 4 or min(template.shape[:2]) < 4:
                return None
            return optics.ncc(image, template)

    def _registered(b, p, image, zones):
        cfg = p.get('layerCameraCalibration') or {}
        gate.order = [visible(c, image.shape[:2]) for c in cfg.get('corners') or []]
        gate.index = 0
        try:
            return registered(b, p, image, zones)
        finally:
            gate.order = None

    layer_camera.optics = Optics()
    layer_camera.select_registration = select_registration
    layer_camera._registered = _registered
