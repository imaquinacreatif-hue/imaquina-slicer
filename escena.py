# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""042: vigilancia de la escena, sin necesidad de ver la cama (todas las impresoras con cámara, actuales y futuras).

Cuando la pieza es alta, en muchas impresoras la cama baja tanto que la cámara ya no la ve y la vigilancia de la pieza no puede
comparar nada. Esta otra mira la imagen tal cual: guarda cómo se veía la escena unos minutos antes, quitando lo que se mueve
(el cabezal, los cables) con la mediana de varias imágenes, y avisa cuando una zona grande cambia y se queda cambiada: una torre
de purga o una pieza que cae, o un objeto que aparece (cinta, una herramienta). Lo que crece despacio (la pieza al imprimirse) o
la luz que cambia en toda la imagen no cuenta.

«No es un fallo» acepta la escena tal como está ahora: pasa a ser la referencia. No se excluye ninguna zona.
063: lo que cae dentro de las zonas que la persona excluyó («Excluir zonas IA» del Monitor) no cuenta."""
import time
from collections import deque

import cv2
import numpy as np

W, H = 256, 144                 # se compara en pequeño: rápido y sin detalles que no importan
SPAN = 60.                      # segundos de imágenes para la mediana (quita lo que se mueve)
AGO = 240.                      # se compara con cómo se veía hace 4 minutos
KEEP = 60.                      # el cambio tiene que seguir ahí al menos este tiempo...
KEEP_PATH = 600.                # ...o este, donde pasó el cabezal en los últimos 10 minutos (puede quedarse un rato quieto)
PATH = 600.
SUDDEN = 90.                    # solo cuenta lo que cambió de golpe: comparado con hace 90 s (la cama que baja cambia despacio)
LIMIT = 30.                     # diferencia de color que cuenta como cambio
AREA = .012                     # tamaño mínimo de la zona que cambió (fracción de la imagen)
STILL = 12.                     # dentro de la mediana, la zona tiene que estar quieta (no es el cabezal pasando)
WARM = 600.                     # no empieza hasta llevar 10 minutos imprimiendo


def small(image):
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    lab = cv2.cvtColor(cv2.resize(image, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
    return cv2.GaussianBlur(lab, (0, 0), 1.2)


def masked(zones):
    """063: zonas excluidas por la persona (x, y, w, h en proporción de la imagen), en el tamaño de la comparación."""
    m = np.zeros((H, W), bool)
    for z in zones or ():
        try:
            x0, y0 = int(z['x'] * W), int(z['y'] * H); x1, y1 = int(np.ceil((z['x'] + z['w']) * W)), int(np.ceil((z['y'] + z['h']) * H))
        except (KeyError, TypeError, ValueError):
            continue
        m[max(0, y0):min(H, y1), max(0, x0):min(W, x1)] = True
    return m


def inside(box, margin=.06):
    """063: la caja de impresión (polígono en proporción de la imagen, de la calibración) con margen. Fuera: máquina y exterior."""
    m = np.zeros((H, W), np.uint8)
    try:
        pts = np.asarray(box, float)
    except (TypeError, ValueError):
        return None
    if pts.ndim != 2 or pts.shape[1:] != (2,) or len(pts) < 3 or not np.isfinite(pts).all():
        return None
    pts = np.round(pts * [W, H]).astype(np.int32)
    cv2.fillPoly(m, [pts], 1); k = max(3, int(margin * W) * 2 + 1)
    return cv2.dilate(m, np.ones((k, k), np.uint8)) > 0


def distance(a, b):
    d = a - b
    d -= np.median(d.reshape(-1, 3), 0)                       # la luz que cambia en toda la imagen
    d -= cv2.GaussianBlur(d, (0, 0), 30)                      # y la que cambia despacio de un lado a otro
    return np.sqrt((d[..., 0] * .7) ** 2 + d[..., 1] ** 2 + d[..., 2] ** 2)


class Scene:
    def __init__(self, started=None):
        self.started = time.time() if started is None else started
        self.frames = deque(); self.past = deque(); self.last = None; self.ref = None
        self.since = np.full((H, W), np.inf); self.path = np.full((H, W), -np.inf); self.away = None
        self.now = None                 # lo que dijo la última comparación: 'changed', 'clear' o None (aún no se puede)

    def add(self, image, now=None, exclude=None, box=None):
        """Una imagen nueva. Devuelve None o (caja x0, y0, x1, y1 en proporción de la imagen, fracción de imagen que cambió)."""
        now = time.time() if now is None else now; img = small(image)
        if self.last is not None and np.abs(img - self.last).mean() < .05:
            return None                                        # la misma foto repetida
        self.last = img; self.frames.append((now, img))
        while self.frames and now - self.frames[0][0] > SPAN:
            self.frames.popleft()
        if len(self.frames) < 3 or now - self.frames[0][0] < .6 * SPAN:
            return None
        stack = np.stack([f for _, f in self.frames]); median = np.median(stack, 0)
        spread = np.median(np.abs(stack - median).max(-1), 0)       # lo que se mueve dentro de la mediana
        if not self.past or now - self.past[-1][0] >= SPAN / 2:
            self.past.append((now, median))
        while len(self.past) > 2 and now - self.past[1][0] >= AGO:
            self.past.popleft()
        if now - self.past[0][0] < AGO and self.ref is None:
            return None
        # Referencia: cómo se veía hace 4 minutos; donde algo cambió, se queda fija hasta decidir si avisar.
        base = self.past[0][1] if now - self.past[0][0] >= AGO else self.ref
        frozen = now - self.since < KEEP_PATH + 2 * SPAN
        self.ref = base.copy() if self.ref is None else np.where(frozen[..., None], self.ref, base)
        away = distance(img, self.ref) > LIMIT                  # por dónde pasa lo que se mueve (cabezal, cables): cambia y luego
        if self.away is not None:                                # vuelve a verse como antes. Lo que cae o aparece no vuelve.
            self.path[self.away & ~away] = now
        self.away = away
        if now - self.started < WARM:
            self.since[:] = np.inf; return None
        changed = (distance(median, self.ref) > LIMIT) & (spread < STILL)
        if changed.mean() > .35:                               # cambió casi todo: es la luz o la cámara, no un objeto
            self.since[:] = np.inf; self.now = None; return None
        self.now = 'clear'
        if exclude:
            changed &= ~masked(exclude)                         # 063: zonas excluidas por la persona
        keep = inside(box) if box is not None else None
        if keep is not None:
            changed &= keep                                    # 063: lo de fuera de la caja de impresión no es la impresión
        recent = next((m for t, m in reversed(self.past) if now - t >= SUDDEN), self.past[0][1])
        changed &= (self.since < np.inf) | (distance(median, recent) > .6 * LIMIT)
        changed = cv2.morphologyEx(changed.astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) > 0
        self.since[~changed] = np.inf; self.since[changed] = np.minimum(self.since[changed], now)
        need = np.where(now - self.path < PATH, KEEP_PATH, KEEP)
        both = cv2.morphologyEx((now - self.since >= need).astype(np.uint8), cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
        count, label, stats, _ = cv2.connectedComponentsWithStats(both)
        big = [i for i in range(1, count) if stats[i, cv2.CC_STAT_AREA] >= AREA * W * H
               and min(stats[i, cv2.CC_STAT_WIDTH], stats[i, cv2.CC_STAT_HEIGHT]) >= 10]
        if not big:
            return None
        both = np.isin(label, big); self.now = 'changed'
        ys, xs = np.nonzero(both)
        return (xs.min() / W, ys.min() / H, (xs.max() + 1) / W, (ys.max() + 1) / H), float(both.mean())

    def accept(self, now=None):
        """«No es un fallo»: lo que se ve ahora es lo normal."""
        now = time.time() if now is None else now
        if self.frames:
            median = np.median(np.stack([f for _, f in self.frames]), 0); self.ref = median.copy(); self.past.clear(); self.past.append((now, median))
        self.since[:] = np.inf; self.now = None
