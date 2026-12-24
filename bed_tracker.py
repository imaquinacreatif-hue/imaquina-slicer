"""036: localiza la cama en la imagen por sus bordes, sin necesitar las esquinas (todas las impresoras con cámara calibrada).

El Monitor buscaba cuatro recortes pequeños, uno por esquina; con el cabezal o la pieza delante, o con la cama más abajo,
no los encontraba y toda la vigilancia quedaba parada. Aquí se comparan muchas tiras cortas alrededor de los cuatro bordes y
se busca el desplazamiento de la cama (X, Y y altura) que mejor coincide con la foto de calibración.

039: con otra luz la foto ya no se parece. Entonces se buscan las líneas de los bordes (`_lines`), probando alturas, y deben
coincidir varias imágenes. La altura de impresión dice cuánto ha bajado la cama: una vez ubicada, se sigue aunque la pieza o
el cabezal tapen casi todo."""
import json
import threading
from collections import deque
from itertools import product

import cv2
import numpy as np

WIDTH = 640
GOOD = .62        # coincidencia mínima para dar la cama por localizada
SEEN = .55        # 043: coincidencia mínima donde se supone la cama para decir que se ve (las alarmas falsas de la U1 daban ≤ .45)
LOCK = threading.RLock(); CACHE = {}


def scaled(image):
    h, w = image.shape[:2]
    return cv2.resize(image, (WIDTH, round(h * WIDTH / w)), interpolation=cv2.INTER_AREA if w > WIDTH else cv2.INTER_LINEAR) if w != WIDTH else image


def decode(jpeg):
    image = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError('Imagen de cámara no válida')
    return scaled(image)


def gray(image):
    return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (3, 3), 0).astype(np.float32)


def vertical(H, shape):
    """Dirección de «hacia arriba» deducida de la propia perspectiva de la cama, y su error (0 = perfecta)."""
    h, w = shape; C = np.array([[1, 0, -w / 2], [0, 1, -h / 2], [0, 0, 1.]]) @ H; best = None
    for f in np.geomspace(.4 * w, 3 * w, 240):
        k = np.array([1 / f, 1 / f, 1]); a, b = C[:, 0] * k, C[:, 1] * k; na, nb = np.linalg.norm(a), np.linalg.norm(b)
        error = abs(a @ b) / na / nb + abs(np.log(na / nb))
        if best is None or error < best[0]:
            best = (error, f, a / na, b / nb, (na + nb) / 2)
    error, f, a, b, scale = best; n = np.cross(a, b); n /= np.linalg.norm(n)
    up = np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]]) @ (n * scale)
    return up, float(error)


class Lens:
    """039: las cámaras de gran angular curvan la imagen y la pieza calculada caía a varios centímetros de la real. La curvatura se
    deduce de la propia calibración: es la que hace que las cuatro esquinas formen de verdad un rectángulo visto en perspectiva."""

    def __init__(self, corners, bed, shape, image=None):
        import layer_geometry
        self.k = 0.; self.shape = h, w = shape; self.maps = None; errors = []
        for k in np.arange(0, .46, .02):
            self.k = float(k)
            try:
                errors.append((vertical(np.diag([w, h, 1.]) @ layer_geometry.homography(self.straight(corners).tolist(), bed), shape)[1], float(k)))
            except (ValueError, np.linalg.LinAlgError):
                errors.append((9., float(k)))
        best = min(errors); self.k = best[1] if errors[0][0] > .1 and best[0] < .45 * errors[0][0] and 0 < best[1] < .45 else 0.
        # Unas esquinas marcadas a ojo también podrían «pedir» curvatura: solo vale si los bordes de la cama de la foto quedan más nítidos.
        if self.k and image is not None:
            bent, flat = self._edges(image, corners, self.k), self._edges(image, corners, 0.)
            if bent < 1.2 * flat:
                self.k = 0.

    def _edges(self, image, corners, k):
        keep, self.k = self.k, k; self.maps = None; h, w = self.shape
        g = np.log(cv2.GaussianBlur(cv2.cvtColor(self.flat(image), cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32) + 12); gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
        q = self.straight(corners) * [w, h]; total = 0.; T = np.linspace(.05, .95, 80)[:, None]
        for i in range(4):
            d = q[(i + 1) % 4] - q[i]; n = np.array([-d[1], d[0]]) / max(1e-6, np.hypot(*d)); best = 0.
            for o in range(-2, 3):
                p = (q[i] + d * T + n * o).astype(np.float32); ok = ((p > 2) & (p < np.array([w, h]) - 3)).all(1)
                if ok.sum() > 20:
                    read = lambda m: cv2.remap(m, p[None, :, 0], p[None, :, 1], cv2.INTER_LINEAR)[0]
                    best = max(best, abs(float((read(gx) * n[0] + read(gy) * n[1])[ok].mean())))
            total += best
        self.k = keep; self.maps = None
        return total

    def _unit(self):
        h, w = self.shape
        return np.array([2., 2. * h / w])      # de 0..1 a radios: 1 = medio ancho de la imagen

    def straight(self, points):
        """De la foto (0 a 1) a la imagen sin curvatura."""
        q = (np.asarray(points, float) - .5) * self._unit(); r2 = (q ** 2).sum(-1, keepdims=True)
        return q * (1 - self.k) / np.maximum(.2, 1 - self.k * r2) / self._unit() + .5

    def curved(self, points):
        """Lo contrario: dónde se ve en la foto un punto de la imagen sin curvatura."""
        if not self.k:
            return np.asarray(points, float)
        q = (np.asarray(points, float) - .5) * self._unit() / (1 - self.k); r = np.sqrt((q ** 2).sum(-1, keepdims=True))
        return q * np.where(r > 1e-9, (np.sqrt(1 + 4 * self.k * r * r) - 1) / np.maximum(1e-9, 2 * self.k * r * r), 1.) / self._unit() + .5

    def flat(self, image):
        if not self.k or image.shape[:2] != self.shape:
            return image
        if self.maps is None:
            h, w = self.shape; y, x = np.mgrid[0:h, 0:w]; q = self.curved(np.stack([(x + .5) / w, (y + .5) / h], -1)) * [w, h] - .5
            self.maps = q[..., 0].astype(np.float32), q[..., 1].astype(np.float32)
        return cv2.remap(image, *self.maps, cv2.INTER_LINEAR)


class Tracker:
    """Trabaja en milímetros de cama y píxeles de una imagen de 640 de ancho."""

    def __init__(self, reference, corners, bed, projective=None, turn=0):
        import layer_geometry
        self.bed = tuple(float(v) for v in (bed if isinstance(bed, (list, tuple)) else (bed, bed)))
        self.reference = scaled(reference); self.shape = self.reference.shape[:2]; h, w = self.shape
        self.lens = Lens(corners, self.bed, self.shape, self.reference); self.reference = self.lens.flat(self.reference)
        corners = self.lens.straight(corners).tolist() if self.lens.k else corners
        self.H = np.diag([w, h, 1.]) @ layer_geometry.homography(corners, self.bed)
        self.up, self.error = vertical(self.H, self.shape)
        marked = None if projective is None else np.diag([w, h, 1.]) @ np.asarray(projective, float)
        middle = self.H @ [self.bed[0] / 2, self.bed[1] / 2, 1]
        lift = lambda p: (middle + 20 * p)[1] / (middle + 20 * p)[2] - middle[1] / middle[2]
        # Si la perspectiva no es fiable, se usa la altura marcada por la persona.
        if marked is not None and (self.error > .3 or lift(self.up) > -4):
            self.up = marked
        self.pose = None; self.score = 0.; self.votes = deque(maxlen=60); self.anchor = None; self.saved = None
        G = self._strips(); self.count, self.samples = G.shape[:2]
        self.hom = np.concatenate([G, np.ones((self.count, self.samples, 1))], 2)
        R = self._norm(self._sample(gray(self.reference), self.H)); self.ok = np.isfinite(R).all(1); self.R = R[self.ok]
        self.hom = self.hom[self.ok]; self.count = int(self.ok.sum())

    def _strips(self, n=36, m=15, half=9., run=12., k=5):
        bw, bd = self.bed; out = []; offsets = np.linspace(-half, half, m)
        for a, b, normal in (((0, 0), (bw, 0), (0, 1)), ((bw, 0), (bw, bd), (1, 0)), ((bw, bd), (0, bd), (0, 1)), ((0, bd), (0, 0), (1, 0))):
            a, b = np.array(a, float), np.array(b, float); d = (b - a) / np.linalg.norm(b - a)
            for t in np.linspace(.03, .97, n):
                base = a + (b - a) * t
                out.append([base + d * u + np.array(normal) * o for u in np.linspace(-run / 2, run / 2, k) for o in offsets])
        return np.array(out)

    def _sample(self, image, M):
        q = self.hom @ M.T; z = q[..., 2]; xy = q[..., :2] / np.where(z > 1e-6, z, np.nan)[..., None]
        return cv2.remap(image, xy[..., 0].astype(np.float32), xy[..., 1].astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=float('nan'))

    @staticmethod
    def _norm(v):
        v = v - v.mean(1, keepdims=True); s = np.sqrt((v * v).sum(1, keepdims=True))
        with np.errstate(invalid='ignore', divide='ignore'):
            return np.where(s > 25, v / s, np.nan)

    def matrix(self, pose):
        M = self.H.copy(); M[:, 2] = self.H[:, 2] + pose[0] * self.H[:, 0] + pose[1] * self.H[:, 1] + pose[2] * self.up
        return M

    def _value(self, image, pose):
        c = (self.R * self._norm(self._sample(image, self.matrix(pose)))).sum(1)
        c = np.sort(np.where(np.isfinite(c), c, 0.))[::-1]
        return float(c[:max(1, int(len(c) * .7))].mean())   # el 30 % peor puede estar tapado

    def _climb(self, image, pose, score, step):
        step = np.array(step, float)
        for _ in range(5):
            moved = True
            while moved:
                moved = False
                for d in product((-1, 0, 1), repeat=3):
                    if d == (0, 0, 0):
                        continue
                    q = pose + step * d; v = self._value(image, q)
                    if v > score + 1e-5:
                        pose, score, moved = q, v, True
            step /= 2
        return pose, score

    # ---- 039: por las líneas de los bordes y la altura de impresión
    REACH = np.arange(-40., 41., 1.)

    def _lines(self, image, reach):
        """Para cada altura posible, cuánto se parece lo que se ve a los cuatro bordes de la cama (0 a 1)."""
        g = np.log(cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (0, 0), 1.5).astype(np.float32) + 12)
        gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1); h, w = self.shape; bw, bd = self.bed
        P = np.array([[0, 0, 1], [bw, 0, 1], [bw, bd, 1], [0, bd, 1]], float); seg, n = 14, 8; T = np.linspace(.04, .96, seg * n); rows = []
        for z in reach:
            q = P @ self.matrix((0, 0, z)).T
            if (q[:, 2] <= 1e-6).any():
                rows.append([np.nan] * 4); continue
            q = q[:, :2] / q[:, 2:]; row = []
            for i in range(4):
                a, d = q[i], q[(i + 1) % 4] - q[i]; L = np.hypot(*d) or 1.; pts = (a + d * T[:, None]).astype(np.float32)
                ok = ((pts > 2) & (pts < [w - 3, h - 3])).all(1).reshape(seg, n)
                v = cv2.remap(gx, pts[None, :, 0], pts[None, :, 1], cv2.INTER_LINEAR)[0] * (-d[1] / L) + cv2.remap(gy, pts[None, :, 0], pts[None, :, 1], cv2.INTER_LINEAR)[0] * (d[0] / L)
                part = np.abs(v.reshape(seg, n).mean(1))[ok.all(1)]
                row.append(np.minimum(part, 1.2).mean() if len(part) >= 3 else np.nan)
            rows.append(row)
        R = np.array(rows); R = R[:, np.isfinite(R).mean(0) > .3]
        if R.shape[1] < 2:
            return None
        R = R / np.maximum(.3, np.nanmax(R, 0)); left = np.isfinite(R).sum(1)
        return np.where(left >= 2, np.nansum(R, 1) / np.maximum(1, left), 0.)

    def _fit(self):
        """¿La cama baja al imprimir (altura = c − z) o está fija (altura = c)? Gana lo que mejor explica los vistazos."""
        v = np.array(self.votes); best = None
        for k in (1., 0.):
            c = v[:, 1] + k * v[:, 0]; m = float(np.median(c)); near = np.abs(c - m) <= 2.5
            row = (int(near.sum()), k, float(np.median(c[near])))
            if best is None or row[0] > best[0]:
                best = row
        return best

    def _anchored(self, image, z):
        """Altura de la cama por sus líneas: hace falta que coincidan varias imágenes."""
        z = 0. if z is None else float(z); reach = self.REACH
        if self.anchor:      # la cama puede haber bajado mucho: se mira también alrededor de lo previsto
            reach = np.unique(np.concatenate([reach, np.arange(-8., 9.) + round(self.anchor[1] - self.anchor[0] * z)]))
        S = self._lines(image, reach)
        if S is not None:
            i = int(np.argmax(S)); far = np.abs(reach - reach[i]) > 4
            held = getattr(self, 'held', None)
            # 046: si ya se comprobó cómo se mueve la cama, una línea lejos de lo previsto es otra cosa (rieles, la pared): con la cama
            # fuera de la imagen, esas líneas fijas votaban «la cama no baja» y se perdía dónde estaba lo impreso.
            if S[i] >= .5 and S[i] >= 1.1 * S[far].max() and (held is None or abs(reach[i] - (held[1] - held[0] * z)) <= 4):
                self.votes.append((z, float(reach[i])))
        if len(self.votes) >= 5:
            count, k, c = self._fit()
            if count >= 5 and count >= .6 * len(self.votes):
                self.anchor = (k, c, count); heights = [v[0] for v in self.votes if abs(v[1] - (c - k * v[0])) <= 2.5]
                if count >= 12 and max(heights) - min(heights) >= 6:
                    self.held = (k, c)      # 046: comprobado con al menos 6 mm de altura: así se mueve la cama de esta impresora
        if not self.anchor:
            return None
        k, c, count = self.anchor; tz = c - k * z
        if S is not None:      # afinar cerca de lo previsto, sin dejarse llevar por otro borde
            near = np.abs(reach - tz) <= 2
            if near.any() and S[near].max() >= .5:
                tz = float(reach[near][np.argmax(S[near])])
        return np.array([0., 0., tz])

    def locate(self, image, z=None):
        """z: altura que se está imprimiendo, si se conoce."""
        sure = bool(self.anchor and self.anchor[2] >= 12)      # ya se sabe dónde está: no hace falta la búsqueda larga con la foto
        # 043: «sighted» dice si en ESTA imagen se vio la cama: se parece a la foto de calibración donde se la busca. Las líneas solas no
        # bastan (rieles y ranuras de la pared también son líneas). Si solo se supone por la altura (pieza alta, la cama bajó fuera
        # de la imagen), no sirve para decir que una pieza se soltó.
        self.sighted = False
        pose, score = (None, 0.) if sure else self._match(image)
        if pose is not None:
            self.sighted = True
        if pose is not None or self.count < 24 or image.shape[:2] != self.shape:
            return pose, score
        found = self._anchored(image, z)
        if found is None:
            return None, score
        self.score = .75
        try:
            self.sighted = self._value(gray(image), found) >= SEEN
        except Exception:
            self.sighted = False
        return found, .75      # sin tocar self.pose: es de la comparación con la foto

    def _match(self, image):
        if self.count < 24 or image.shape[:2] != self.shape:
            return None, 0.
        g = gray(image); start = np.zeros(3) if self.pose is None else self.pose; fine = (2, 2, 1)
        pose, score = self._climb(g, start, self._value(g, start), fine)
        if score < .8:   # puede ser un parecido engañoso: se busca por toda la zona posible
            rows = []
            for tz in np.arange(-60, 61, 3.):
                for tx, ty in product((-6, 0, 6), repeat=2):
                    q = np.array([tx, ty, tz]); rows.append((self._value(g, q), q))
            for ty in np.arange(-self.bed[1] * .6, self.bed[1] * .6, 4.):   # camas que se mueven en Y
                q = np.array([start[0], ty, start[2]]); rows.append((self._value(g, q), q))
            for value, q in sorted(rows, key=lambda r: -r[0])[:3]:
                q, value = self._climb(g, q, value, fine)
                if value > score:
                    pose, score = q, value
        if score < GOOD:
            return None, score
        self.pose, self.score = pose, score
        return pose, score


def tracker(b, p, image_shape=None):
    """El de esta impresora y su calibración actual (None si no está calibrada)."""
    cfg = p.get('layerCameraCalibration')
    if not cfg or cfg.get('cameraSignature') is not None and cfg['cameraSignature'] != [p.get('serial'), p.get('camera'), p.get('catalogId')]:
        return None
    with LOCK:
        found = CACHE.get(p['id'])
        if not found or found[0] != cfg.get('id'):
            path = b.DATA / 'camera_profiles' / (p['id'] + '.jpg')
            if not path.is_file():
                return None
            found = CACHE[p['id']] = (cfg.get('id'), Tracker(decode(path.read_bytes()), cfg['corners'], cfg.get('bedSize', 256), cfg.get('projective')), threading.Lock())
            try:
                old = json.loads((b.DATA / 'camera_profiles' / (p['id'] + '.cama.json')).read_text(encoding='utf8'))
                if old.get('calibration') == cfg.get('id'):
                    found[1].anchor = (float(old['mode']), float(old['at']), 12)
            except (OSError, ValueError, KeyError, TypeError):
                pass
        return found[1:]


def remember(b, p, track):
    """Guarda dónde estaba la cama (solo con esta calibración), para no volver a buscarla en cada impresión."""
    heights = [v[0] for v in track.votes]
    if not track.anchor or track.anchor[2] < 12 or not heights or max(heights) - min(heights) < 6 or track.saved == track.anchor[:2]:
        return
    path = b.DATA / 'camera_profiles' / (p['id'] + '.cama.json'); tmp = path.with_suffix('.tmp')
    try:
        tmp.write_text(json.dumps(dict(calibration=(p.get('layerCameraCalibration') or {}).get('id'), mode=track.anchor[0], at=track.anchor[1])), encoding='utf8'); tmp.replace(path); track.saved = track.anchor[:2]
    except OSError:
        pass
