"""036: vigilancia de la pieza que no depende de ver las esquinas de la cama (todas las impresoras, actuales y futuras).

Cada pocos segundos toma la imagen que ya usa el Monitor, localiza la cama por sus bordes (bed_tracker) y compara lo que se ve
con el G-code. Avisa si una pieza que ya estaba se suelta, si aparece plástico donde no debe, si la pieza no está donde tocaba
o si el cabezal se mueve y la pieza no crece. También escucha a las dos redes neuronales aunque falte la comparación visual.
037: antes de avisar vuelve a mirar 5 segundos después. 040: lo que pasa desde el aviso hasta la pausa está en alerta_ia.py.
Nunca cancela."""
import base64
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import cv2
import numpy as np

import alerta_ia
import bed_tracker

# 062: una imagen cada 2 s y menos vistazos seguidos: «pieza suelta» llega en unos 20 s (antes cerca de un minuto).
EVERY = 2.; FRAMES = 6; HOLD = 2; LONG_HOLD = 8; FLAT_HOLD = 4
LOCK = threading.RLock(); STATE = {}; STATUS = {}; BUSY = set()
K = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))

TEXT = dict(
    watching='Vigilando la pieza con la cama localizada',
    learning='Las redes neuronales vigilan. Cama ubicada: reconociendo la pieza',
    searching='Las redes neuronales vigilan. Ubicando la cama para comparar la pieza',
    uncalibrated='Cámara sin calibrar: solo vigilan las redes neuronales',
    nogcode='Sin el G-code de este trabajo: solo vigilan las redes neuronales',
    waiting='Las redes neuronales vigilan. Cama ubicada: esperando las primeras capas',
    light='Cambió la luz: esperando una imagen estable',
    lost='Una pieza se soltó de la cama o cambió de sitio',
    stray='Hay plástico fuera del lugar de la pieza',
    missing='La pieza no está donde debería: revisa la impresión y, si está bien, vuelve a calibrar la cámara',
    stalled='El cabezal se mueve pero la pieza no crece: puede que no esté saliendo filamento',
    calib='La cámara no coincide con la cama: vuelve a calibrarla. Mientras tanto se corrige sola',
    checking='Posible fallo: revisando de nuevo antes de alertar',
    neural='La red neuronal ve un fallo en varias imágenes seguidas',
    changed='Algo cambió en la impresión y sigue así: una pieza o torre caída, o un objeto que no debería estar',
    tower='La torre de purga ya no se ve como antes donde se está imprimiendo: puede haberse caído o movido',
    top='Lo más alto de la pieza cambió de golpe y sigue así: puede haberse soltado o caído',
)


class Piece:
    """Comparación en la perspectiva de la foto de calibración. Sin red ni impresora: se puede probar con imágenes."""

    def __init__(self, tracker, layers):
        self.t = tracker; self.layers = layers; self.h, self.w = tracker.shape; self.frames = deque(maxlen=FRAMES)
        bw, bd = tracker.bed; q = np.array([[4, 4, 1], [bw - 4, 4, 1], [bw - 4, bd - 4, 1], [4, bd - 4, 1]], float) @ tracker.H.T
        self.bed = np.zeros((self.h, self.w), np.uint8); cv2.fillPoly(self.bed, [np.int32(q[:, :2] / q[:, 2:])], 1); self.bed = self.bed > 0
        self.lab = self._lab(tracker.reference); self.grain = self._grain(tracker.reference); self.inner = cv2.erode(self.bed.astype(np.uint8), K(4)) > 0; self.masks = {}
        # Lo que había sobre la cama en la foto de calibración (la referencia de altura) no es una pieza: ahí no se opina.
        area = self.bed[..., None].astype(np.float32); mean = cv2.GaussianBlur(self.lab * area, (0, 0), 40) / (cv2.GaussianBlur(self.bed.astype(np.float32), (0, 0), 40) + 1e-3)[..., None]
        odd = cv2.morphologyEx(((np.linalg.norm(self.lab - mean, axis=2) > 32) & self.bed).astype(np.uint8), cv2.MORPH_OPEN, K(2))
        self.blind = cv2.dilate(odd, K(7)) > 0
        if self.blind.sum() > .3 * max(1, self.bed.sum()):
            self.blind[:] = False
        self.last = None; self.turn = 0; self.shift = (0., 0.); self.tries = []; self.seen = np.zeros((self.h, self.w), bool); self.ignore = np.zeros((self.h, self.w), bool)
        self.healthy = 0; self.counts = {}; self.heights = []; self.grew = False; self.cells = {}; self.over = 0; self.cut = 0.; self.blocked = False; self.since = None; self.talls = deque(maxlen=30)
        self.hits = np.zeros((self.h, self.w), np.uint16); self.bases = {}      # 042: cuántas veces se vio bien cada punto de la pieza; su base
        self.sights = deque(maxlen=FRAMES)      # 043: en cuáles de las últimas imágenes se vio la cama de verdad

    @staticmethod
    def _lab(image):
        return cv2.cvtColor(cv2.GaussianBlur(image, (0, 0), 1.5), cv2.COLOR_BGR2LAB).astype(np.float32)

    @staticmethod
    def _grain(image):
        """039: relieve de la imagen. Lo impreso tiene líneas y bordes y la cama es lisa: se reconoce aunque la luz sea otra que al calibrar."""
        g = cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), .8); m = cv2.GaussianBlur(g, (0, 0), 3)
        return np.sqrt(np.maximum(0, cv2.GaussianBlur(g * g, (0, 0), 3) - m * m)) / (m + 12)

    def _turned(self, xy, turn, shift=None):
        bw, bd = self.t.bed; x, y = xy[:, 0], xy[:, 1]
        for _ in range(turn):
            x, y = (bd - y) * bw / bd, x * bd / bw
        sx, sy = self.shift if shift is None else shift
        return np.column_stack((x + sx, y + sy))

    def expected(self, completed, turn=0):
        """Silueta de la pieza hasta la capa terminada (se va completando: no se repite trabajo)."""
        done, mask = self.masks.get(turn, (0, None))
        if mask is None or done > completed:
            done, mask = 0, np.zeros((self.h, self.w), np.uint8)
        for layer in self.layers[done:completed]:
            s = layer['segments']
            for i in range(0, len(s), 20000):
                part = s[i:i + 20000]; ends = []
                for a, c in ((0, 2), (2, 4)):
                    xy = self._turned(part[:, a:c], turn)
                    q = np.column_stack((xy, np.ones(len(xy)))) @ self.t.H.T + part[:, 4:5] * self.t.up
                    ends.append(np.where(q[:, 2:] > 1e-6, q[:, :2] / np.where(q[:, 2:] > 1e-6, q[:, 2:], 1), -9999))
                lines = np.stack(ends, 1); good = (np.abs(lines) < 4000).all((1, 2))
                cv2.polylines(mask, list(np.rint(lines[good]).astype(np.int32)[:, :, None, :]), False, 1, 2)
        self.masks[turn] = (completed, mask)
        return mask > 0

    def base(self, turn=0):
        """042: dónde toca la pieza la cama (las 3 primeras capas). Una pieza suelta deja ver la cama justo ahí."""
        if turn not in self.bases:
            mask = np.zeros((self.h, self.w), np.uint8)
            for layer in self.layers[:3]:
                s = layer['segments']; ends = []
                for a, c in ((0, 2), (2, 4)):
                    xy = self._turned(s[:, a:c], turn)
                    q = np.column_stack((xy, np.ones(len(xy)))) @ self.t.H.T + s[:, 4:5] * self.t.up
                    ends.append(np.where(q[:, 2:] > 1e-6, q[:, :2] / np.where(q[:, 2:] > 1e-6, q[:, 2:], 1), -9999))
                if not len(s):
                    continue
                lines = np.stack(ends, 1); good = (np.abs(lines) < 4000).all((1, 2))
                cv2.polylines(mask, list(np.rint(lines[good]).astype(np.int32)[:, :, None, :]), False, 1, 2)
            self.bases[turn] = cv2.dilate(mask, K(4)) > 0
        return self.bases[turn]

    def _outline(self, completed, turn, shift, scale=.25):
        """Silueta rápida a un cuarto de resolución, para probar posiciones."""
        picks = sorted({int(i) for i in np.linspace(0, completed - 1, min(4, completed))}); mask = np.zeros((round(self.h * scale), round(self.w * scale)), np.uint8)
        for k in picks:
            part = self.layers[k]['segments']; part = part[::max(1, len(part) // 250)]; ends = []
            for a, c in ((0, 2), (2, 4)):
                q = np.column_stack((self._turned(part[:, a:c], turn, shift), np.ones(len(part)))) @ self.t.H.T + part[:, 4:5] * self.t.up
                ends.append(np.where(q[:, 2:] > 1e-6, q[:, :2] / np.where(q[:, 2:] > 1e-6, q[:, 2:], 1), -9999) * scale)
            lines = np.stack(ends, 1); good = (np.abs(lines) < 4000).all((1, 2))
            cv2.polylines(mask, list(np.rint(lines[good]).astype(np.int32)[:, :, None, :]), False, 1, 2)
        return cv2.morphologyEx(mask, cv2.MORPH_CLOSE, K(2)) > 0

    def _align(self, still, completed):
        """¿La pieza se ve entera, pero girada o corrida? Entonces lo que falla es la calibración, no la impresión."""
        size = (round(self.w * .25), round(self.h * .25)); small = lambda m: cv2.resize(m.astype(np.uint8), size, interpolation=cv2.INTER_NEAREST) > 0
        seen = cv2.morphologyEx(small(still).astype(np.uint8), cv2.MORPH_CLOSE, K(3)) > 0; bed = small(self.bed & ~self.blind)
        seen &= bed
        count, label, stats, _ = cv2.connectedComponentsWithStats(seen.astype(np.uint8))      # fuera la línea de purga y las motas
        if count > 1:
            seen = np.isin(label, [i for i in range(1, count) if stats[i, 4] >= .12 * stats[1:, 4].max()])
        if seen.sum() < 15:
            return

        def score(turn, shift):
            e = self._outline(completed, turn, shift) & bed
            return float((e & seen).sum() / max(1, (e | seen).sum()))
        now = score(self.turn, self.shift)
        # 039: si casi todo lo que se ve cae dentro de la silueta, la cámara está bien puesta; lo que falta solo está oscuro o tapado.
        inside = cv2.dilate(self._outline(completed, self.turn, self.shift).astype(np.uint8), K(1)) > 0
        if now > .4 or (inside & seen).sum() >= .6 * seen.sum():
            self.tries.clear(); return
        self.waited = getattr(self, 'waited', 0) + 1
        if self.waited % 2 == 0:
            return
        best = (0., 0, (0., 0.))
        for turn in range(4):
            for x in range(-40, 41, 10):
                for y in range(-40, 41, 10):
                    v = score(turn, (x, y)) - .0003 * (abs(x) + abs(y))
                    if v > best[0]:
                        best = (v, turn, (float(x), float(y)))
        for step in (5, 2.5):
            v0, turn, (x0, y0) = best
            for x in (-step, 0, step):
                for y in (-step, 0, step):
                    v = score(turn, (x0 + x, y0 + y)) - .0003 * (abs(x0 + x) + abs(y0 + y))
                    if v > best[0]:
                        best = (v, turn, (x0 + x, y0 + y))
        if best[0] < .38 or best[0] < max(1.5 * now, now + .14) or best[1] == self.turn and max(map(abs, best[2])) <= 10:
            self.tries.clear(); return
        self.tries.append(best); last = self.tries[-3:]
        if len(last) == 3 and len({t for _, t, _ in last}) == 1 and max(np.ptp([s[i] for _, _, s in last]) for i in (0, 1)) <= 10:
            self.turn, self.shift = best[1], best[2]; self.masks.clear(); self.counts.clear(); self.ignore[:] = False; self.tries.clear()

    @property
    def off(self):
        return bool(self.turn or max(map(abs, self.shift)) > 12)

    def add(self, image, pose, sighted=True):
        A = self.t.H @ np.linalg.inv(self.t.matrix(pose)); size = (self.w, self.h)
        flat = cv2.warpPerspective(image, A, size); valid = cv2.warpPerspective(np.full((self.h, self.w), 255, np.uint8), A, size) > 250
        lab = self._lab(flat); area = valid & self.bed
        if area.sum() < .25 * max(1, self.bed.sum()):
            return False
        d = lab - self.lab; weight = cv2.GaussianBlur(area.astype(np.float32), (0, 0), 40) + 1e-3
        d -= cv2.GaussianBlur(d * area[..., None], (0, 0), 40) / weight[..., None]   # quita el cambio general de luz
        D = np.sqrt((d[..., 0] * .8) ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2); values = D[area]; m = float(np.median(values))
        limit = max(22., m + 5 * 1.48 * float(np.median(np.abs(values - m))))
        self.frames.append((D > min(limit, 45.), area, (self._grain(flat) - self.grain > .12) & area & self.inner)); self.flat = flat; self.sights.append(bool(sighted))
        return True

    def step(self, completed, exclude=None):
        """Un vistazo con varias imágenes: devuelve (estado, región o None)."""
        if len(self.frames) < 5:
            return 'learning', None
        hits = np.stack([f[0] for f in self.frames]); area = np.stack([f[1] for f in self.frames]); n = np.maximum(1, area.sum(0))
        usable = (area.mean(0) >= .75) & ~self.blind
        if exclude is not None:
            usable &= ~exclude
        rate = (hits & area).sum(0) / n
        # 039: donde toca la pieza también vale el relieve; fuera de ahí, solo el cambio de color (para no confundir una sombra con plástico).
        grain = (np.stack([f[2] for f in self.frames]) | hits) & area; zone = cv2.dilate(self.expected(completed, self.turn).astype(np.uint8), K(14)) > 0
        plain = cv2.morphologyEx(((rate >= .8) & usable).astype(np.uint8), cv2.MORPH_OPEN, K(1)) > 0     # para medir alturas: el relieve agranda el borde
        rate = np.where(zone, grain.sum(0) / n, rate)
        still = (rate >= .8) & usable; none = (rate <= .25) & usable            # lo que se mueve (cabezal) no es ni lo uno ni lo otro
        still = cv2.morphologyEx(still.astype(np.uint8), cv2.MORPH_OPEN, K(1)) > 0
        if still.sum() > .45 * max(1, (usable & self.bed).sum()):
            self.counts.clear(); return 'light', None
        pick = lambda t: self.expected(completed, t) & self.bed
        if self._hold('flat', self._flat(plain, usable, completed)) >= FLAT_HOLD:
            return 'stalled', self._largest(still & self.bed & ~self.ignore)[1]
        if not self.healthy and completed >= 4:
            self._align(still, completed)            # calibración girada o corrida: se reconoce y se corrige sola
        expected = pick(self.turn); wide = cv2.dilate(expected.astype(np.uint8), K(14)) > 0; near = cv2.dilate(expected.astype(np.uint8), K(5)) > 0
        if completed < 2:
            self.ignore |= cv2.dilate((still & ~near).astype(np.uint8), K(8)) > 0   # línea de purga y lo que ya estaba
            return 'waiting', None
        size = int((expected & usable).sum())
        if expected.sum() < 120 or size < .4 * expected.sum():
            return 'learning' if not self.healthy else 'watching', None
        clear = expected & (still | none)            # lo que no tapa el cabezal
        cover = (still & expected).sum() / max(1, clear.sum()); readable = clear.sum() >= .35 * size
        rest = still & ~wide & ~self.ignore; self.last = (still, rest, expected)
        blob, box = self._largest(rest); stray = blob >= max(130, .06 * expected.sum())
        if not self.healthy:
            # Con poca luz se ve solo una parte: basta si casi todo lo visible está justo donde debe.
            tidy = (still & wide).sum() >= .8 * max(1, (still & ~self.ignore).sum())
            if readable and (cover >= .5 or cover >= .3 and tidy) and blob < .6 * (still & expected).sum():
                if self._hold('healthy', True) >= 3:
                    self.start = expected.copy(); self.healthy = completed; self.since = time.time(); self.ignore |= cv2.dilate(rest.astype(np.uint8), K(8)) > 0; self.seen = still & near
                return 'learning', None
            self.counts['healthy'] = 0
            odd = readable and cover < .2 and rest.sum() >= max(150, .05 * expected.sum()) and completed >= 5
            return ('missing', box) if self._hold('missing', odd) >= LONG_HOLD else ('learning', None)
        # 1) Una pieza que ya se veía y ya no está.
        gone = None
        # 042: solo cuenta lo que se vio como pieza muchas veces seguidas, y solo su base (donde toca la cama): un borde de arriba que
        # cae sobre la estructura de la máquina, el cabezal pasando o unas primeras capas finas y oscuras no son una pieza suelta.
        firm = self.seen & (self.hits >= STEADY); base = self.base(self.turn)
        count, label = cv2.connectedComponents((cv2.dilate(firm.astype(np.uint8), K(3)) > 0).astype(np.uint8))
        for i in range(1, count):
            c = (label == i) & firm; foot = c & base; total = foot.sum(); seen = foot & (still | none)
            if c.sum() >= 90 and total >= 60 and seen.sum() >= .5 * total and (foot & none).sum() >= .6 * seen.sum():
                gone = foot if gone is None else gone | foot
        # 041: nada de «pieza suelta» ni «plástico fuera» hasta llevar WARM segundos comparando bien con el G-code (al abrir el
        # programa a mitad de una impresión se empieza de cero), ni cuando la pieza ya sobresale de la cama en la imagen, ni si lo que «falta» queda fuera de la cama.
        ready = self.since is not None and time.time() - self.since >= WARM and self.tall < .5
        # 043: y solo si en todas las imágenes que se comparan se vio la cama de verdad (no supuesta por la altura): con la cama fuera
        # de la imagen, donde «estaba» la pieza se ve la pared del fondo o el cabezal, y eso no es una pieza suelta.
        ready = ready and len(self.sights) >= len(self.frames) and all(list(self.sights)[len(self.sights) - len(self.frames):])
        if gone is not None and (gone & self.bed).sum() < .7 * gone.sum():
            gone = None
        if self._hold('lost', ready and gone is not None) >= HOLD:
            return 'lost', self._box(gone) or box
        # 2) Plástico nuevo donde no debe.
        if self._hold('stray', ready and stray) >= LONG_HOLD:
            return 'stray', box
        # 3) La pieza deja de crecer.
        grown = not self.off and self._growth(expected, still, none)
        if self._hold('stalled', grown) >= LONG_HOLD:
            return 'stalled', self._box(expected)
        if not stray and gone is None:
            self.seen |= still & near; self.talls.append(self.cut)      # 041: lo alta que se ve la pieza mientras todo va bien
            np.add(self.hits, (still & near) & (self.hits < 60000), out=self.hits, casting='unsafe')
        return 'watching', None

    @property
    def tall(self):
        return float(np.median(self.talls)) if self.talls else 0.

    def accept(self, kind):
        """040: lo que hay ahora está bien (lo dijo la persona o se descartó). Solo se da por bueno eso, píxel a píxel: lo nuevo se sigue vigilando."""
        self.counts.clear(); self.heights.clear()
        if self.last is None:
            return
        still, rest, expected = self.last
        if kind == 'lost':
            keep = cv2.dilate(still.astype(np.uint8), K(3)) > 0; self.seen &= keep
            self.hits[~keep] = 0; self.hits[keep] = np.minimum(self.hits[keep], STEADY // 2)     # 042: hay que volver a verla bien un rato
        elif kind == 'stray':
            self.ignore |= cv2.dilate(rest.astype(np.uint8), K(2)) > 0
        elif kind == 'stalled':
            self.start = expected.copy()

    def _tops(self, still, usable):
        """Borde de arriba de lo impreso en cada columna de la imagen: -1 no hay nada, -2 no se puede saber (tapado o fuera de la cama)."""
        mask = cv2.morphologyEx((still & self.bed & ~self.ignore).astype(np.uint8), cv2.MORPH_CLOSE, K(4)); n, label, stats, _ = cv2.connectedComponentsWithStats(mask)
        if n < 2 or stats[1:, 4].max() < 90:
            return None, None, 0
        keep = np.isin(label, [i for i in range(1, n) if stats[i, 4] >= .15 * stats[1:, 4].max()]); any_ = keep.any(0); top = np.where(any_, keep.argmax(0), -1); free = usable & self.bed
        cut = int(sum(top[x] < 6 or not self.bed[top[x] - 6:top[x], x].all() for x in np.where(any_)[0]))
        self.cut = cut / max(1, int(any_.sum()))      # parte de la pieza que ya sobresale de la cama en la imagen
        for x in np.where(any_)[0]:
            if top[x] < 6 or not free[top[x] - 6:top[x], x].all():
                top[x] = -2
        ys, xs = np.where(keep)
        return top, (float(np.median(xs)), float(np.percentile(ys, 85))), int(keep.sum())

    def _cells(self, first, last):
        """Planta (casillas de 2 mm) de las capas first..last."""
        grid = np.zeros((int(self.t.bed[1] / 2) + 2, int(self.t.bed[0] / 2) + 2), np.uint8)
        for k in sorted({int(i) for i in np.linspace(first, last - 1, min(8, max(1, last - first)))}):
            seg = np.rint(self.layers[k]['segments'][:, :4] / 2).astype(np.int32)
            if len(seg):
                cv2.polylines(grid, list(seg.reshape(-1, 2, 2)), False, 1)
        return int(cv2.morphologyEx(grid, cv2.MORPH_CLOSE, K(2)).sum())

    def _flat(self, still, usable, completed):
        """037: imprimiendo al aire. El G-code ya subió varios milímetros y lo impreso sigue igual de alto en la imagen. No depende
        de que la calibración esté bien puesta: solo se usa para saber, más o menos, cuántos píxeles es un milímetro."""
        if completed < 4 or not len(self.layers[completed - 1]['segments']):
            return False
        z = float(self.layers[completed - 1]['z']); top, base, size = self._tops(still, usable)
        if self.heights and z < self.heights[-1][0] - .5:
            self.heights.clear()                  # pieza por pieza: se empieza de nuevo
        if top is None:
            return False
        q = np.linalg.inv(self.t.H) @ [base[0], base[1], 1]; floor = self.t.H @ (q / q[2])

        def rise(dz):
            v = floor + self.t.up * dz
            return float(floor[1] / floor[2] - v[1] / v[2]) if v[2] > 1e-6 else 0.

        def stuck(old):
            known = old[2] >= 0; need = max(4., .3 * rise(z - old[0])); same = known & (top >= 0) & (old[2] - top < need)
            return known.sum(), same.sum()
        self.over = self.over + 1 if self.cut >= .6 else 0
        if self.over >= 6:
            self.blocked = True                   # ya es más alta que lo que se ve de la cama: desde aquí no se puede medir
        # La pieza no puede encoger: si antes se vio claramente más alta, la imagen de ahora no es de fiar.
        shrunk = sum(k >= 15 and low >= .4 * k for k, low in ((((o[2] >= 0) & (top >= 0)).sum(), ((o[2] >= 0) & (top >= 0) & (top - o[2] > 8)).sum()) for o in self.heights[-25:])) >= 3
        if self.blocked or shrunk:
            return False
        flat = False
        for old in reversed(self.heights):
            dz = z - old[0]; up = rise(dz)
            if up < 10 or dz < 2:
                continue
            known, same = stuck(old)
            if known >= 15 and same < .4 * known:
                self.grew = True
            if dz < (4 if self.grew else 6):
                continue
            key = (old[1], completed)
            if key not in self.cells:
                self.cells.clear(); whole = max(1, self._cells(0, old[1])); self.cells[key] = (self._cells(old[1], completed) / whole)
            flat = bool(known >= 15 and same >= .6 * known and self.cells[key] >= .7 and size >= .3 * old[3])
            break
        if not flat and (not self.heights or z - self.heights[-1][0] >= .8) and (top >= 0).sum() >= 15:
            self.heights.append((z, completed, top, int(self.expected(completed, self.turn).sum()))); del self.heights[:-60]
        return flat

    def _growth(self, expected, still, none):
        """Lo que ya se vio sigue ahí, pero de lo que debería haber crecido desde entonces no se ve casi nada."""
        band = expected & ~(cv2.dilate(self.seen.astype(np.uint8), K(5)) > 0) & ~self.start; read = band & (still | none); old = self.seen & (still | none)
        return bool(band.sum() >= max(250, .25 * expected.sum()) and read.sum() >= .3 * band.sum()
                    and (band & still).sum() < .15 * read.sum() and (old & still).sum() >= .6 * max(1, old.sum()))

    def _hold(self, key, active):
        self.counts[key] = self.counts.get(key, 0) + 1 if active else max(0, self.counts.get(key, 0) - 2)
        return self.counts[key]

    @staticmethod
    def _largest(mask):
        n, label, stats, _ = cv2.connectedComponentsWithStats(cv2.morphologyEx(mask.astype(np.uint8), cv2.MORPH_CLOSE, K(3)))
        if n < 2:
            return 0, None
        i = 1 + int(np.argmax(stats[1:, 4])); area = int((mask & (label == i)).sum())
        return area, Piece._box(label == i)

    @staticmethod
    def _box(mask):
        if mask is None:
            return None
        y, x = np.where(mask)
        return (int(x.min()), int(y.min()), int(x.max()), int(y.max())) if len(x) else None

    def region(self, box, pose):
        """De la foto de calibración a la imagen de ahora (0 a 1)."""
        if box is None:
            return None
        x0, y0, x1, y1 = box; A = self.t.matrix(pose) @ np.linalg.inv(self.t.H); q = np.array([[x0, y0, 1], [x1, y0, 1], [x1, y1, 1], [x0, y1, 1]], float) @ A.T
        q = self.t.lens.curved(q[:, :2] / q[:, 2:] / [self.w, self.h]); a = np.clip(q.min(0), 0, 1); c = np.clip(q.max(0), 0, 1)
        return dict(x=float(a[0]), y=float(a[1]), w=float(max(.01, c[0] - a[0])), h=float(max(.01, c[1] - a[1])))


def neural(s, vision_status, watch_status, now):
    """Las redes, aunque no haya comparación: hace falta que insistan. Devuelve 'pause', 'notice' o None."""
    def feed(key, status, value):
        stamp = status.get('timestamp', 0); rows = s.setdefault(key, deque(maxlen=8)); normal = s.setdefault(key + '-normal', deque(maxlen=200))
        if stamp and (not rows or rows[-1][0] != stamp) and now - stamp / 1000 < 30:
            # 039: lo que esa red da siempre con esta cámara (un cable, un reflejo) no cuenta: solo lo que sube por encima.
            usual = float(np.median(normal)) if len(normal) >= 20 else 0.
            rows.append((stamp, value if usual < .1 or value > usual + .12 else 0.))
            if len(normal) < 20 or value < .35 or value <= usual + .12:
                normal.append(value)
        return [v for t, v in rows if now - t / 1000 < 90]
    a = feed('spaghetti', vision_status, float(vision_status.get('confidence') or 0))
    found = [float(d.get('confidence', 0)) for d in watch_status.get('detections') or [] if d.get('label') in ('spaghetti', 'blobbing') or d.get('label') not in (None, 'normal') and float(d.get('confidence', 0)) >= .45]
    c = feed('classes', watch_status, max(found, default=0.))
    if sum(v >= .2 for v in a) >= 3 and sum(v >= .25 for v in c) >= 3:
        return 'pause'      # 039: las dos redes a la vez
    if sum(v >= .35 for v in a) >= 5:
        return 'pause'
    if sum(v >= .6 for v in c) >= 6 or sum(v >= .15 for v in a) >= 6:
        return 'notice'
    return None


def plan(b, pid, meta, job):
    """041: la misma lectura que usa el Monitor (geometry_cache, guardada en disco por geometria_rapida): nunca dos veces."""
    import geometry_cache, layer_inspection
    found = layer_inspection.PLANS.get((pid, meta.get('updated'), job))
    return found or geometry_cache.plan(b.DATA / 'modelos' / (pid + '.gcode'))


def completed(r, layers):
    layer, total = r.get('layer'), r.get('layers')
    if isinstance(layer, bool) or not isinstance(layer, (int, float)) or layer < 1:
        return 0
    n = int(layer) - 1
    if isinstance(total, (int, float)) and not isinstance(total, bool) and total > 0 and abs(total - len(layers)) > 2:
        n = int(n * len(layers) / total)
    return max(0, min(n, len(layers)))


def publish(b, pid, status, **extra):
    old = STATUS.get(pid, {}).get('status')
    STATUS[pid] = dict(status=status, message=TEXT[status], timestamp=int(time.time() * 1000), **extra)
    if old != status:
        b.notify()


RECHECK = 5.; SERIOUS = ('lost', 'stray', 'missing', 'stalled'); WARM = 600.; STEADY = 8


def picture(jpeg, region):
    if region:
        jpeg = alerta_ia.mark(jpeg, region)
    return 'data:image/jpeg;base64,' + base64.b64encode(jpeg).decode()


def notice(b, p, kind, capture):
    try:
        import avisos
        avisos.emit(b, p, 'ia', TEXT[kind], capture)
    except Exception:
        pass
    b.notify()


def raise_event(b, p, job, s, kind, jpeg, region):
    """Primera sospecha, todavía en silencio: se mira otra vez, con imágenes nuevas, durante al menos 5 segundos más."""
    if s.get('recheck') or (job, kind) in s['raised'] or time.time() < s.get('quiet', {}).get(kind, 0):
        return
    s['recheck'] = dict(kind=kind, at=time.time())
    if s.get('piece'):
        s['piece'].frames.clear()
    b.notify()


def zones_of(b, p, job):
    """063: las zonas que la persona excluyó para esta impresora o esta impresión («Excluir zonas IA»)."""
    try:
        import vision_regions
        return vision_regions.effective(b, p, job) or []
    except Exception:
        return []


def covered(zones, region):
    """Qué parte de la zona marcada cae dentro de las excluidas (0 a 1)."""
    if not zones or not region:
        return 0.
    n = 200; grid = np.zeros((n, n), bool)
    for z in zones:
        try:
            grid[int(z['y'] * n):int(np.ceil((z['y'] + z['h']) * n)), int(z['x'] * n):int(np.ceil((z['x'] + z['w']) * n))] = True
        except (KeyError, TypeError, ValueError):
            pass
    x0, y0 = int(region['x'] * n), int(region['y'] * n); x1 = max(x0 + 1, int(np.ceil((region['x'] + region['w']) * n))); y1 = max(y0 + 1, int(np.ceil((region['y'] + region['h']) * n)))
    box = grid[max(0, y0):min(n, y1), max(0, x0):min(n, x1)]
    return float(box.mean()) if box.size else 0.


def alarm(b, p, job, s, kind, jpeg, region, look=None):
    """Segunda confirmación: se avisa. Lo que sigue (volver a mirar, insistir, pausar) lo lleva alerta_ia.Incident."""
    import vision
    if covered(zones_of(b, p, job), region) >= .6:
        s.pop('recheck', None); return      # 063: lo vio dentro de una zona que la persona excluyó: no se avisa
    pid = p['id']; s.pop('recheck', None); s['raised'].add((job, kind)); current = vision.INCIDENTS.get(pid)
    if current and current.job == job and current.status not in ('closed', 'acknowledged'):
        return
    item = alerta_ia.Incident(pid, job, time.time()); item.capture = picture(jpeg, region); item.captureNote = TEXT[kind]
    item.captureRegion = region; item.captureReason = 'guard-' + kind; item.feedbackEvidence = None
    if look:
        item.look = look; item.fault = look['kind']
    vision.INCIDENTS[pid] = item
    b.notify()


def calm(b, s):
    """La segunda mirada no lo confirma: no se molesta más, y ese aviso no puede repetirse en dos minutos."""
    r = s.pop('recheck', None)
    if r:
        s.setdefault('quiet', {})[r['kind']] = time.time() + 120
        b.notify()


def recheck(b, p, job, s, status, jpeg, region):
    """status: lo que se ve ahora con imágenes posteriores al aviso; None si todavía no se puede opinar."""
    r = s.get('recheck')
    if not r or time.time() - r['at'] < RECHECK:
        return
    if r['kind'] != 'neural' and status in SERIOUS:
        alarm(b, p, job, s, status, jpeg, region)
    elif r['kind'] != 'neural' and status is not None:
        r['clean'] = r.get('clean', 0) + 1      # un vistazo con el cabezal delante no basta para descartarlo
        if r['clean'] >= 3:
            calm(b, s)
    elif time.time() - r['at'] > 60:
        calm(b, s)


# ---- Los pitidos los da Windows (DesktopAudio), aunque la ventana esté detrás o minimizada.
def alerts(now=None):
    """Lo que escucha el sonido de Windows: cambia de número en cada pitido."""
    import vision
    now = now or time.time()
    return {pid: SimpleNamespace(id=i.id, status=i.status, count=i.beeps(now) if hasattr(i, 'beeps') else i.count) for pid, i in list(vision.INCIDENTS.items())}


def seen_by_monitor(pid, job, now):
    """Lo que dicen ahora las comparaciones del Monitor: True fallo, False todo bien, None no se sabe."""
    import failure_watch, layer_inspection, nozzle_attachment, part_motion
    rows = [m.STATUS.get(pid, {}) for m in (layer_inspection, nozzle_attachment, part_motion, failure_watch)]
    rows = [r for r in rows if r.get('job', job) == job and now - (r.get('timestamp') or 0) / 1000 < 30]
    return True if any(r.get('status') == 'anomaly' for r in rows) else False if any(r.get('geometryVerified') for r in rows) else None


def again(b, p, job, s, jpeg, track=None, status=None):
    """040: la segunda mirada de las redes (antes de avisar) y las de los 3 minutos siguientes al aviso."""
    import vision
    pid = p['id']; now = time.time(); pending = s.get('recheck'); item = vision.INCIDENTS.get(pid)
    item = item if item and item.job == job and item.status == 'alerting' and not item.simulated and hasattr(item, 'vote') else None
    suspect = pending and pending['kind'] == 'neural' and now - pending['at'] >= RECHECK
    nets = item and alerta_ia.kind_of(getattr(item, 'captureReason', None)) not in ('lost', 'stray', 'missing', 'stalled', 'changed', 'tower', 'top', 'other', 'warping', 'layer shift', 'under extrusion')
    look = None
    if suspect or nets:
        try:
            look = alerta_ia.examine(pid, job, bed_tracker.decode(jpeg), track and track.lens)
        except Exception as error:
            s['netError'] = type(error).__name__
    if suspect:
        if look:
            pending.setdefault('looks', []).append(look)
        rows = pending.get('looks', []); good = [v for v in rows if v['strong']]
        if len(good) >= 4 and len(good) >= .6 * len(rows):
            best = max(good, key=lambda v: v['level']); alarm(b, p, job, s, 'neural', jpeg, (look if look and look['strong'] else best)['region'], best)
        elif len(rows) - len(good) >= 5 or now - pending['at'] > 60:
            calm(b, s)
    if item:
        # 041: solo cuenta como «lo sigue viendo» el mismo fallo; otra sospecha distinta no confirma esta.
        same = str(getattr(item, 'captureReason', '')).removeprefix('guard-')
        piece = True if status == same else False if status == 'watching' or status in SERIOUS else None
        if same == 'changed':          # 042: lo decide la vigilancia de la escena
            piece = {'changed': True, 'clear': False}.get(getattr(s.get('scene'), 'now', None))
        elif same in ('tower', 'top'):       # 046: lo decide la vigilancia de lo más alto
            piece = {'changed': True, 'clear': False}.get(s['top'].now(same) if s.get('top') else None)
        if nets:
            item.vote(look['strong'] if look else None, now)
        elif str(getattr(item, 'captureReason', '')).startswith('guard-'):
            item.vote(piece, now)
        else:
            monitor = seen_by_monitor(pid, job, now); item.vote(piece if monitor is None else monitor, now)


def look(b, p, job, r):
    import camera, vision, vision_regions, failure_watch, creator_optics
    pid = p['id']; s = STATE.get(pid)
    if not s or s['job'] != job:
        s = STATE[pid] = dict(job=job, raised=set(), piece=None, key=None)
    hub = camera.hub(dict(p, cameraReported=r.get('cameraReported', '')))
    jpeg, stamp = camera.snapshot_with_timestamp(hub)
    if stamp <= s.get('stamp', 0) or time.time() - stamp > 6:
        return
    s['stamp'] = stamp; va, wa = vision.STATUS.get(pid, {}), failure_watch.STATUS.get(pid, {}); pending = s.get('recheck')
    if neural(s, va, wa, time.time()):
        raise_event(b, p, job, s, 'neural', jpeg, None)
    scene(b, p, job, s, jpeg)
    found = bed_tracker.tracker(b, p)
    if not found:
        again(b, p, job, s, jpeg)
        return publish(b, pid, 'uncalibrated')
    meta = b.gcode_info(pid)
    if not meta or meta.get('jobId') != job or meta.get('jobFilename') != r.get('filename'):
        again(b, p, job, s, jpeg, found[0])
        return publish(b, pid, 'nogcode')
    track, lock = found; key = (meta.get('updated'), (p.get('layerCameraCalibration') or {}).get('id'))
    if s['key'] != key:
        s['piece'] = Piece(track, plan(b, pid, meta, job)); s['key'] = key
    piece = s['piece']; image = track.lens.flat(bed_tracker.decode(jpeg))
    done = completed(r, piece.layers); height = float(piece.layers[max(0, done - 1)]['z']) if piece.layers else None
    with lock:
        pose, score = track.locate(image, height)
        bed_tracker.remember(b, p, track)
    top(b, p, job, s, track, piece, done, image, jpeg, pose is None or not getattr(track, 'sighted', True))
    if pose is None or not piece.add(image, pose, getattr(track, 'sighted', True)):
        recheck(b, p, job, s, None, jpeg, None); again(b, p, job, s, jpeg, track)
        return publish(b, pid, 'searching', score=round(score, 2))
    zones = vision_regions.effective(b, p, job); exclude = None
    if zones:      # zonas que la persona excluyó, llevadas a la perspectiva de la calibración
        A = track.H @ np.linalg.inv(track.matrix(pose)); m = track.lens.flat(creator_optics.exclusion(image.shape[:2], zones).astype(np.uint8))
        exclude = cv2.warpPerspective(m, A, (piece.w, piece.h)) > 0
    import layer_reference
    try:
        r = layer_reference.reading(b, p, r, piece.layers, meta)
    except Exception:
        pass
    status, box = piece.step(completed(r, piece.layers), exclude); s['height'] = height; s['healthy'] = bool(piece.healthy) and not piece.off; region = piece.region(box, pose)
    if piece.off and (job, 'calib') not in s['raised']:
        s['raised'].add((job, 'calib')); notice(b, p, 'calib', picture(jpeg, None))
    again(b, p, job, s, jpeg, track, status); pending = s.get('recheck')
    if pending and pending['kind'] != 'neural':
        recheck(b, p, job, s, None if len(piece.frames) < 5 or status == 'light' else status, jpeg, region)
    elif status in SERIOUS and (status in ('lost', 'stalled') or not piece.off):      # con la cámara descuadrada, lo demás no es de fiar
        raise_event(b, p, job, s, status, jpeg, region)
    publish(b, pid, 'checking' if s.get('recheck') else status, score=round(score, 2), turned=piece.turn, shift=list(piece.shift))


def bed_area(b, p):
    """063: la cama de la calibración (polígono en proporción de la imagen), o None sin calibrar."""
    try:
        found = bed_tracker.tracker(b, p)
        if not found:
            return None
        track = found[0]; bw, bd = track.bed; h, w = track.shape; pts = []
        for x, y in ((0, 0), (bw, 0), (bw, bd), (0, bd)):
            q = track.H @ np.array([x, y, 1.])
            if q[2] <= 1e-6:
                return None
            pts.append(q[:2] / q[2])
        pts = np.asarray(pts) / [w, h]
        return (track.lens.curved(pts) if getattr(track.lens, 'k', 0) else pts).tolist()
    except Exception:
        return None


def share(poly, zone, n=200):
    """063: qué parte del polígono cae dentro de la zona (x, y, w, h)."""
    m = np.zeros((n, n), np.uint8); cv2.fillPoly(m, [np.round(np.asarray(poly, float) * n).astype(np.int32)], 1)
    total = int(m.sum())
    if not total:
        return 0.
    x0, y0 = int(zone['x'] * n), int(zone['y'] * n); x1, y1 = int(np.ceil((zone['x'] + zone['w']) * n)), int(np.ceil((zone['y'] + zone['h']) * n))
    return float(m[max(0, y0):y1, max(0, x0):x1].sum()) / total


def print_box(b, p, s):
    """063: dónde puede estar lo que se imprime, en proporción de la imagen, sacado de la calibración de la cámara: la cama con
    la pieza a cualquier altura, la cama subiendo o bajando y la cama corriéndose en Y. Lo de fuera (bisagras, marco, lo que hay
    fuera de la máquina) no es la impresión. Sin calibración, con la cámara descuadrada o si la cuenta no es fiable: None, se
    mira toda la imagen como antes."""
    try:
        found = bed_tracker.tracker(b, p)
    except Exception:
        return None
    piece = s.get('piece')
    if not found or piece is not None and getattr(piece, 'off', False):
        return None
    track = found[0]
    if s.get('boxOf') is track:
        return s.get('box')
    box = None
    try:
        bw, bd = track.bed; reach = 1.2 * max(bw, bd); h, w = track.shape; pts = []
        for x, y in ((0, 0), (bw, 0), (bw, bd), (0, bd)):
            for tz in (-reach, 0., reach):
                for ty in (-.6 * bd, 0., .6 * bd):
                    q = track.H @ np.array([x, y + ty, 1.]) + tz * np.asarray(track.up, float)
                    if not np.isfinite(q).all() or q[2] <= 1e-6:
                        raise ValueError('detrás de la cámara')
                    pts.append(q[:2] / q[2])
        pts = np.asarray(pts) / [w, h]
        if getattr(track.lens, 'k', 0):
            pts = track.lens.curved(pts)
        hull = cv2.convexHull(np.clip(pts, -1, 2).astype(np.float32))[:, 0]
        if cv2.contourArea(hull) >= .05:      # una caja minúscula sería una calibración rara: no se recorta
            box = hull.tolist()
    except Exception:
        box = None
    s['boxOf'] = track; s['box'] = box
    return box


def scene(b, p, job, s, jpeg):
    """042: vigila la escena tal cual, aunque no se vea la cama (pieza alta, cámara sin calibrar o sin G-code)."""
    import escena
    watch = s.get('scene')
    if watch is None:
        watch = s['scene'] = escena.Scene()
    hit = watch.add(bed_tracker.decode(jpeg), exclude=zones_of(b, p, job), box=print_box(b, p, s))
    if hit and not s.get('recheck') and (job, 'changed') not in s['raised'] and time.time() >= s.get('quiet', {}).get('changed', 0):
        (x0, y0, x1, y1), _ = hit; alarm(b, p, job, s, 'changed', jpeg, dict(x=x0, y=y0, w=x1 - x0, h=y1 - y0))


def top(b, p, job, s, track, piece, done, image, jpeg, blind):
    """046: lo más alto de la pieza y la torre de purga, a la altura de la boquilla: se vigila aunque la cama ya no se vea."""
    import cima
    watch = s.get('top')
    if watch is None:
        watch = s['top'] = cima.Top()
    for kind, box, held in watch.add(image, track, piece, done, blind):
        if s.get('recheck') or (job, kind) in s['raised'] or time.time() < s.get('quiet', {}).get(kind, 0):
            continue
        x0, y0, x1, y1 = box; h, w = track.shape
        q = track.lens.curved(np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], float) / [w, h]); a, c = np.clip(q.min(0), 0, 1), np.clip(q.max(0), 0, 1)
        region = dict(x=float(a[0]), y=float(a[1]), w=float(max(.01, c[0] - a[0])), h=float(max(.01, c[1] - a[1])))
        if held >= cima.KEEP[kind]:
            return alarm(b, p, job, s, kind, jpeg, region)
        zone = watch.zones[kind]
        if held >= cima.LOOK and time.time() - zone.netAt >= 10:
            # Las redes miran de cerca solo esa zona (ampliada): si ven el fallo, se avisa sin esperar más.
            zone.netAt = time.time(); crop = zone.crop(image); f = 640 / max(1, crop.shape[1])
            try:
                seen = alerta_ia.examine(p['id'], job, cv2.resize(crop, (640, max(1, round(crop.shape[0] * f))), interpolation=cv2.INTER_CUBIC), None)
            except Exception as error:
                s['netError'] = type(error).__name__; seen = None
            if seen and seen['strong']:
                return alarm(b, p, job, s, kind, jpeg, region)


def eligible(b, p, now):
    import vision_phase
    r = b.READINGS.get(p['id'], {})
    return bool(p.get('visionEnabled') and p.get('cameraEnabled', True) and r.get('ok') and r.get('status') == 'printing'
                and now - r.get('timestamp', 0) / 1000 < 15 and vision_phase.allows(r))


def loop(b):
    import vision
    pool = ThreadPoolExecutor(3, thread_name_prefix='guard'); due = {}

    def run(p, job, r):
        try:
            look(b, p, job, r)
        except Exception as error:
            due[p['id']] = time.time() + 15
            STATUS[p['id']] = dict(STATUS.get(p['id'], {}), error=type(error).__name__)
        finally:
            BUSY.discard(p['id'])
    while True:
        try:
            alerta_ia.follow(b)
        except Exception:
            pass
        try:
            now = time.time()
            for p in b.printers():
                pid = p['id']
                if pid in BUSY or now < due.get(pid, 0) or not eligible(b, p, now):
                    continue
                job = vision.current_job(b, pid)
                if job:
                    BUSY.add(pid); due[pid] = now + (1. if (STATE.get(pid) or {}).get('recheck') else EVERY); pool.submit(run, dict(p), job, dict(b.READINGS.get(pid, {})))
        except Exception:
            pass
        time.sleep(.5)


def install(b, workers=True):
    """Al arrancar: añade la vigilancia y desbloquea la del Monitor cuando solo le faltaban esquinas. monitor_core no cambia."""
    import layer_camera, layer_geometry, vision
    alerta_ia.install(b)
    registered = layer_camera._registered

    def _registered(bb, p, image, zones):
        result, reason = registered(bb, p, image, zones)
        if result is None and 'esquinas' in str(reason):
            reason = 'Las redes neuronales vigilan; la cama no se ve entera, se ubica por sus bordes'
        s = STATE.get(p['id']) or {}
        # Solo con la pieza ya reconocida en este trabajo: así una calibración equivocada no puede dar falsas alarmas.
        if result is not None or not s.get('healthy') or not (STATUS.get(p['id'], {}).get('timestamp', 0) > time.time() * 1000 - 15000):
            return result, reason
        found = bed_tracker.tracker(bb, p); cfg = p.get('layerCameraCalibration') or {}
        if not found:
            return result, reason
        track, lock = found
        if track.lens.k:      # la comparación del Monitor no conoce la curvatura de esta cámara y vería fallos donde no los hay: la pieza la vigila este módulo
            return result, reason
        bgr = cv2.cvtColor(np.clip(image, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR); h, w = image.shape[:2]
        small = track.lens.flat(bed_tracker.scaled(bgr))
        with lock:
            pose, score = track.locate(small, s.get('height')) if small.shape[:2] == track.shape else (None, 0.)
        if pose is None or score < .7:
            return result, reason
        bw, bd = track.bed; q = np.array([[0, 0, 1], [bw, 0, 1], [bw, bd, 1], [0, bd, 1]], float) @ track.matrix(pose).T
        corners = track.lens.curved(q[:, :2] / q[:, 2:] / [track.shape[1], track.shape[0]]).tolist(); projective = cfg.get('projective')
        if projective is not None:
            a = layer_geometry.homography(cfg['corners'], track.bed); c = layer_geometry.homography(corners, track.bed)
            projective = (np.asarray(projective) * float((c[:, :2] * a[:, :2]).sum() / (a[:, :2] ** 2).sum())).tolist()
        reference = layer_camera.CACHE[p['id']]['image']
        return dict(corners=corners, bedSize=cfg.get('bedSize', 256), reference=reference, referenceCorners=cfg['corners'], projective=projective,
                    vertical=cfg['vertical'], metricHeight=cfg['metricHeight'], registration=score, observedCorners=2,
                    resolutionMm=4. / max(1e-9, float(np.hypot(cfg['vertical'][0] * w, cfg['vertical'][1] * h))) if cfg['metricHeight'] else None), 'Cama registrada'

    layer_camera._registered = _registered
    # La segunda red guarda también sus sospechas débiles: por sí solas no avisan, pero confirman a la primera.
    import failure_detector
    decode = failure_detector.decode
    failure_detector.decode = lambda output, transform, threshold=.2: decode(output, transform, threshold)
    snapshot = vision.snapshot

    def guarded():
        result = snapshot(); now = time.time() * 1000
        for pid, status in list(STATUS.items()):
            row = result.setdefault(pid, dict(incident=None)); row['guard'] = status; net = row.get('neuralAnalysis') or {}
            # Solo se dice que las redes vigilan si de verdad acaban de mirar.
            nets = row.get('confidence') is not None and now - row.get('timestamp', 0) < 30000 or net.get('status') == 'monitoring' and now - net.get('timestamp', 0) < 30000
            alive = nets or status['status'] in ('watching', 'light', 'checking') + SERIOUS
            if now - status['timestamp'] < 30000 and row.get('status') in (None, 'limited', 'unavailable', 'monitoring'):
                r = b.READINGS.get(pid, {})
                if r.get('status') == 'printing' and alive:
                    row['message'] = status['message']; row['timestamp'] = max(row.get('timestamp', 0), status['timestamp'])
                    row['status'] = 'monitoring'; area = row.get('layerAnalysis')
                    if nets and 'pendiente' in str(net.get('message')):
                        row['neuralAnalysis'] = dict(net, message='Segunda red neuronal vigilando')
                    if area and area.get('status') in ('registration-pending', 'waiting-gcode', 'unavailable', 'stale') and status['status'] not in ('uncalibrated', 'nogcode'):
                        row['layerAnalysis'] = dict(area, status='guarding', message=status['message'])
        return result

    vision.snapshot = guarded
    if workers:
        threading.Thread(target=loop, args=(b,), daemon=True, name='vigilancia').start()
