"""046: vigilancia de lo más alto de la impresión y de la torre de purga, aunque la cama ya no se vea (todas las impresoras con
cámara calibrada, actuales y futuras).

En las impresiones altas la cama baja tanto que sale de la imagen, y la comparación con el G-code (failure_guard.Piece) se apaga:
donde «estaba» la pieza se ve la pared del fondo. Pero lo que se está imprimiendo sigue a la vista: está a la altura de la boquilla.
bed_tracker ya sabe cuánto baja la cama por cada milímetro impreso (su «anchor»), así que se sabe dónde se ve en la imagen la franja
de arriba de cada pieza y de la torre de purga (los últimos milímetros del G-code), aunque la cama no se vea.

Para cada zona (la torre, y lo más alto de las piezas) se guarda cómo se ha visto en los últimos minutos (medianas de un minuto: el
cabezal que pasa no cuenta). Se avisa cuando una buena parte de la zona se ve de una forma que no se ha visto en esos minutos y se
queda así: la torre o la pieza se cayó. Los colores que la torre va cambiando capa a capa se repiten y no cuentan; a la torre además
se le pide que pierda su contorno (si solo cambia de color, el contorno sigue).

Sin red ni impresora: se prueba con imágenes. Nunca pausa por sí sola: el aviso sigue el camino de las demás (alerta_ia)."""
import time
from collections import deque

import cv2
import numpy as np

DEPTH = 6.                      # milímetros por debajo de la boquilla que se vigilan
# 062: aviso en 15-20 s (antes 2-3 minutos). Si el cabezal tapa la zona, no se opina (ver Zone.add).
SPAN = 12.                      # mediana corta: el cabezal que pasa no cuenta
EVERY = 30.                     # cada cuánto se guarda en la memoria cómo se ve la zona
MEMORY = 720.                   # se recuerda cómo se vio la zona en los últimos 12 minutos
FRESH = 15.                     # lo de estos últimos segundos no sirve para comparar: podría ser ya lo caído
WARM = 300.                     # no avisa hasta haber visto la zona al menos 5 minutos
LIMIT = 28.                     # diferencia de color que cuenta como cambio
STILL = 14.                     # dentro de la mediana, el punto tiene que estar quieto
KEEP = dict(tower=8., top=8.)   # el cambio tiene que seguir ahí al menos este tiempo
SHARE = dict(tower=.4, top=.5)  # parte de la zona que tiene que haber cambiado
EDGE = .5                       # la torre caída pierde al menos la mitad de la nitidez de su contorno
SMALL = 80                      # zona mínima en píxeles (imagen de 640 de ancho)
LOOK = 4.                       # tras este tiempo de cambio, las redes neuronales miran de cerca la zona
REZONE = 20.                    # cada cuánto se vuelve a calcular dónde está la zona
HIDDEN = .8                     # 048: la pieza solo se vigila aquí si la cama faltó en al menos el 80 % de las imágenes del último minuto
DEBUG = None
K = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def lab(image):
    return cv2.cvtColor(cv2.GaussianBlur(image, (0, 0), 1.2), cv2.COLOR_BGR2LAB).astype(np.float32)


def distance(a, b):
    d = a - b
    d -= np.median(d.reshape(-1, 3), 0)                     # la luz que cambia en toda la zona
    return np.sqrt((d[..., 0] * .7) ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2)


def sharpness(median, ring):
    g = median[..., 0]; m = np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1))
    return float(m[ring].mean()) if ring.any() else 0.


def footprint(track, piece, done, kind):
    """Máscara (en la imagen de 640 sin curvatura) de los últimos milímetros de la torre o de las piezas, a la altura donde se ven ahora."""
    if not track.anchor or track.anchor[2] < 12 or done < 1:
        return None
    k, c = track.anchor[:2]; layers = piece.layers[:done]; top = float(layers[-1]['z']); picks = []
    for layer in reversed(layers):
        if top - float(layer['z']) > DEPTH:
            break
        picks.append(layer)
    picks = picks[::max(1, len(picks) // 6)]
    key = 'towerSegments' if kind == 'tower' else 'otherSegments'
    rows = [np.asarray(l.get(key, ()), np.float32).reshape(-1, 5) for l in picks]
    s = np.concatenate(rows) if rows else np.zeros((0, 5), np.float32)
    if kind == 'tower' and (len(s) < 4 or not len(rows[0])):
        return None                     # sin torre arriba (ya terminó o no hay): no se vigila
    if not len(s):
        return None
    s = s[::max(1, len(s) // 20000)]; h, w = track.shape; pad = 200; mask = np.zeros((h + 2 * pad, w + 2 * pad), np.uint8); ends = []
    for a in (0, 2):
        xy = piece._turned(s[:, a:a + 2], piece.turn)
        q = np.column_stack((xy, np.ones(len(xy)))) @ track.H.T + (c - k * top + s[:, 4:5]) * track.up
        if (q[:, 2] <= 1e-6).any():
            return None
        ends.append(q[:, :2] / q[:, 2:])
    lines = np.stack(ends, 1) + pad
    if (np.abs(lines) > 1e5).any():
        return None
    if kind == 'tower':
        cv2.fillConvexPoly(mask, cv2.convexHull(np.rint(lines.reshape(-1, 2)).astype(np.int32)), 1)
    else:
        cv2.polylines(mask, list(np.rint(lines).astype(np.int32)[:, :, None, :]), False, 1, 3)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, K(6))
    total = int(mask.sum()); inside = mask[pad:pad + h, pad:pad + w] > 0
    if total < SMALL or inside.sum() < .85 * total:
        return None                     # fuera de la imagen: no se puede vigilar
    return inside


class Zone:
    def __init__(self, kind, mask, shape):
        self.kind = kind; h, w = shape; ys, xs = np.nonzero(mask); x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        m = max(24, int(.6 * max(x1 - x0, y1 - y0)))
        self.box = (max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m))
        self.frames = deque(); self.memory = deque(); self.since = None; self.state = None; self.netAt = 0.; self.median = None
        self.hit = None                  # 048: caja de lo que cambió (para marcar solo eso en la foto)
        self.set(mask)

    def set(self, mask):
        x0, y0, x1, y1 = self.box; self.mask = mask[y0:y1, x0:x1].copy()
        self.ring = (cv2.dilate(self.mask.astype(np.uint8), K(2)) > 0) & ~(cv2.erode(self.mask.astype(np.uint8), K(2)) > 0)

    def holds(self, mask):
        x0, y0, x1, y1 = self.box; inner = mask[y0:y1, x0:x1].sum()
        old = self.mask.sum(); return inner >= .97 * mask.sum() and .6 * old <= mask.sum() <= 1.6 * old

    def crop(self, image):
        x0, y0, x1, y1 = self.box
        return image[y0:y1, x0:x1]

    def add(self, image, now):
        """Devuelve True si la zona cambió, False si se ve como siempre, None si todavía no se puede saber."""
        self.frames.append((now, lab(self.crop(image))))
        while self.frames and now - self.frames[0][0] > SPAN:
            self.frames.popleft()
        while self.memory and now - self.memory[0][0] > MEMORY:
            self.memory.popleft()
        if len(self.frames) < 4 or now - self.frames[0][0] < .6 * SPAN:
            return None
        stack = np.stack([f for _, f in self.frames]); median = np.median(stack, 0); self.median = median
        spread = np.median(np.abs(stack - median).max(-1), 0)
        old = [m for t, m, _ in self.memory if now - t >= FRESH]
        if not old or now - self.memory[0][0] < WARM:
            self.remember(now, median); return None
        d = np.min(np.stack([distance(median, m) for m in old]), 0); quiet = spread < STILL
        moved = (d > LIMIT) & quiet
        if moved.mean() > .6:            # cambió casi todo: la luz o la cámara, no la pieza
            self.since = None; self.state = None; return None
        seen = (self.mask & quiet).sum()
        if seen < .5 * self.mask.sum():
            return None                  # tapada (el cabezal parado delante): no se sabe; no se olvida lo que ya cambió
        changed = cv2.morphologyEx((moved & self.mask).astype(np.uint8), cv2.MORPH_OPEN, K(1)) > 0; share = changed.sum() / seen
        going = self.since is not None   # ya estaba cambiada: basta con algo menos para seguir así (las imágenes varían)
        hit = share >= SHARE[self.kind] * (.6 if going else 1.)
        edge = sharpness(median, self.ring); usual = float(np.median([e for _, _, e in self.memory]))
        if hit and self.kind == 'tower':
            hit = usual > 4 and edge < EDGE * (1.2 if going else 1.) * usual
        if DEBUG is not None:
            DEBUG.append((now, self.kind, round(float(share), 2), round(float(seen / self.mask.sum()), 2), round(edge, 1), round(usual, 1), bool(hit)))
        if not hit:
            self.since = None; self.state = 'clear'
            if share < .1:
                self.remember(now, median)   # solo lo que se ve claramente como siempre (no a medio cambiar)
            return False
        self.since = now if self.since is None else self.since; self.state = 'changed'
        ys, xs = np.nonzero(changed); x0, y0, x1, y1 = self.box; m = 10
        self.hit = (max(x0, x0 + int(xs.min()) - m), max(y0, y0 + int(ys.min()) - m), min(x1, x0 + int(xs.max()) + 1 + m), min(y1, y0 + int(ys.max()) + 1 + m)) if len(xs) else self.box
        return True

    def remember(self, now, median):
        if not self.memory or now - self.memory[-1][0] >= EVERY:
            self.memory.append((now, median, sharpness(median, self.ring)))

    def accept(self, now):
        """«No es un fallo»: lo que se ve ahora también es normal."""
        if self.median is not None:
            self.memory.append((now - FRESH, self.median, sharpness(self.median, self.ring)))
        self.since = None; self.state = None


class Top:
    """Las zonas de una impresión. add() devuelve una lista de (tipo, caja x0, y0, x1, y1 en la imagen de 640, segundos que lleva cambiada)."""

    def __init__(self):
        self.zones = {}; self.at = 0.; self.views = deque()

    def add(self, image, track, piece, done, blind, now=None):
        now = time.time() if now is None else now
        if image.shape[:2] != track.shape:
            return []
        if now - self.at >= REZONE:
            self.at = now
            for kind in ('tower', 'top'):
                mask = footprint(track, piece, done, kind)
                if kind == 'top' and mask is not None and 'tower' in self.zones:
                    z = self.zones['tower']; x0, y0, x1, y1 = z.box; tower = np.zeros(mask.shape, np.uint8)
                    tower[y0:y1, x0:x1] = z.mask; mask &= ~(cv2.dilate(tower, K(6)) > 0)
                    mask = mask if mask.sum() >= SMALL else None
                zone = self.zones.get(kind)
                if mask is None:
                    self.zones.pop(kind, None)
                elif zone is not None and zone.holds(mask):
                    zone.set(mask)
                else:
                    self.zones[kind] = Zone(kind, mask, track.shape)
        # 048: en la U1 la cama sube y baja deprisa al imprimir: una imagen suelta en la que no se reconoce la cama no quiere decir que
        # ya no se vea. Lo más alto de la pieza solo se vigila aquí si la cama faltó en casi todas las imágenes del último minuto.
        self.views.append((now, bool(blind)))
        while self.views and now - self.views[0][0] > SPAN:
            self.views.popleft()
        hidden = len(self.views) >= 4 and sum(v for _, v in self.views) >= HIDDEN * len(self.views)
        out = []
        for kind, zone in list(self.zones.items()):
            if zone.add(image, now) and (kind == 'tower' or hidden):
                out.append((kind, zone.hit or zone.box, now - zone.since))
            elif kind == 'top' and not hidden:
                zone.since = None       # con la cama a la vista, de las piezas se encarga la comparación con el G-code
        return out

    def now(self, kind):
        zone = self.zones.get(kind)
        return zone.state if zone else None

    def accept(self, now=None):
        now = time.time() if now is None else now
        for zone in self.zones.values():
            zone.accept(now)
