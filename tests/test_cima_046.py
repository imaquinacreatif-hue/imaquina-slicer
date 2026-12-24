"""046: vigilancia de lo más alto de la impresión y de la torre de purga, con imágenes simuladas (sin cámara ni impresora)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import cima  # noqa: E402

W, H = 640, 360


def rect(x0, y0, x1, y1, z):
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    return [(a[0], a[1], b[0], b[1], z) for a, b in zip(p, p[1:])]


def layers(tower_until=1e9):
    out = []
    for i in range(1, 400):
        z = round(.2 * i, 2); tower = rect(200, 200, 220, 210, z) if z <= tower_until else []; part = rect(40, 60, 70, 80, z)
        out.append(dict(z=z, segments=np.array(part + tower, np.float32).reshape(-1, 5), towerSegments=np.array(tower, np.float32).reshape(-1, 5),
                        otherSegments=np.array(part + tower, np.float32).reshape(-1, 5)))
    return out


class Piece:
    turn = 0

    def __init__(self, tower_until=1e9):
        self.layers = layers(tower_until)

    @staticmethod
    def _turned(xy, turn, shift=None):
        return xy


def track(anchor=(1., 0., 20)):
    # x de la imagen = 50 + 2·x; y de la imagen = 330 − y; 3 píxeles hacia arriba por milímetro de altura.
    return SimpleNamespace(anchor=anchor, shape=(H, W), H=np.array([[2., 0, 50], [0, -1, 330], [0, 0, 1]]), up=np.array([0., -3, 0]))


BACK = np.clip(np.random.default_rng(1).normal(110, 6, (H, W, 3)), 0, 255).astype(np.uint8)
BACK = cv2.GaussianBlur(BACK, (0, 0), 2)
COLORS = [(40, 40, 210), (210, 60, 40)]


def frame(t, rng, tower=True, color=None, part=True):
    image = BACK.copy()
    if tower:   # la torre: su parte de arriba siempre a la altura de la boquilla (y 120); el resto baja con la cama
        c = color or COLORS[int(t // 90) % 2]
        cv2.rectangle(image, (450, 120), (490, 330), (60, 60, 60), -1); cv2.rectangle(image, (452, 120), (488, 160), c, -1)
    if part:
        cv2.rectangle(image, (130, 250), (190, 330), (230, 230, 230), -1)
    if rng.random() < .2:       # el cabezal que pasa
        cv2.circle(image, (int(rng.uniform(380, 560)), int(rng.uniform(80, 200))), 22, (20, 20, 20), -1)
    image = cv2.add(image, rng.integers(0, 4, image.shape, dtype=np.uint8))
    return image


def run(minutes, change_at=None, change=None, blind=True, piece=None, tr=None):
    rng = np.random.default_rng(7); top = cima.Top(); piece = piece or Piece(); tr = tr or track(); hits = []
    for i in range(int(minutes * 60 / 4)):
        t = i * 4.; kwargs = change if change_at is not None and t >= change_at * 60 else {}
        done = 30 + int(t // 12)
        for kind, box, held in top.add(frame(t, rng, **kwargs), tr, piece, done, blind, now=1000. + t):
            if held >= cima.KEEP[kind]:
                hits.append((t / 60, kind))
    return top, hits


class Cima(unittest.TestCase):
    def test_zones_where_the_nozzle_is(self):
        tr = track(); p = Piece(); m = cima.footprint(tr, p, 100, 'tower')
        ys, xs = np.nonzero(m)
        self.assertTrue(445 <= xs.min() <= 452 and 488 <= xs.max() <= 494, (xs.min(), xs.max()))
        self.assertTrue(117 <= ys.min() <= 123 and 135 <= ys.max() <= 152, (ys.min(), ys.max()))
        # Más arriba en la impresión, la torre se sigue viendo en el mismo sitio (la cama bajó lo mismo que subió la pieza).
        self.assertEqual((cima.footprint(tr, p, 300, 'tower') != m).sum(), 0)

    def test_needs_the_bed_height(self):
        self.assertIsNone(cima.footprint(track(None), Piece(), 100, 'tower'))
        self.assertIsNone(cima.footprint(track((1., 0., 5)), Piece(), 100, 'tower'))

    def test_no_tower_on_top_no_tower_zone(self):
        self.assertIsNone(cima.footprint(track(), Piece(tower_until=10), 200, 'tower'))
        self.assertIsNotNone(cima.footprint(track(), Piece(tower_until=10), 200, 'top'))

    def test_quiet_print_with_color_bands(self):
        _, hits = run(40)
        self.assertEqual(hits, [])

    def test_tower_falls(self):
        _, hits = run(32, change_at=25, change=dict(tower=False))
        self.assertTrue(hits, 'no avisó')
        self.assertEqual(hits[0][1], 'tower')
        self.assertTrue(25 < hits[0][0] <= 29, hits[0])

    def test_new_color_is_not_a_fall(self):
        _, hits = run(35, change_at=20, change=dict(color=(40, 190, 40)))
        self.assertEqual(hits, [])

    def test_part_falls_only_when_bed_hidden(self):
        _, hits = run(32, change_at=25, change=dict(part=False), blind=True)
        self.assertIn('top', [k for _, k in hits])
        _, hits = run(32, change_at=25, change=dict(part=False), blind=False)
        self.assertNotIn('top', [k for _, k in hits])

    def test_accept_makes_it_normal(self):
        rng = np.random.default_rng(3); top = cima.Top(); p = Piece(); tr = track(); seen = []
        for i in range(int(40 * 60 / 4)):
            t = i * 4.; out = top.add(frame(t, rng, tower=t < 25 * 60), tr, p, 30 + int(t // 12), True, now=1000. + t)
            if any(k == 'tower' and h >= cima.KEEP[k] for k, _, h in out):
                seen.append(t / 60)
                if len(seen) == 1:
                    top.accept(now=1000. + t)
        self.assertTrue(seen)
        self.assertEqual(len(seen), 1, seen)


class Cama(unittest.TestCase):
    def test_lineas_fijas_no_cambian_como_se_mueve_la_cama(self):
        """Con la cama fuera de la imagen, los rieles votaban «la cama no baja»; la U1 real acabó guardando eso."""
        from collections import deque
        import bed_tracker as bt
        t = object.__new__(bt.Tracker); t.anchor = None; t.votes = deque(maxlen=60); peak = {}
        t.matrix = lambda pose: None

        def lines(image, reach):
            return np.where(np.abs(reach - peak['at']) < .5, 1., .1)
        t._lines = lines
        for i in range(40):                 # primeros 8 mm: se ve la cama, que baja lo mismo que sube la pieza
            z = i * .2; peak['at'] = round(16 - z); t._anchored(None, z)
        self.assertEqual(t.anchor[0], 1.)
        for i in range(120):                # después solo se ven líneas fijas (rieles) a la misma altura
            z = 8 + i * .5; peak['at'] = 29; t._anchored(None, z)
        self.assertEqual(t.anchor[0], 1.); self.assertAlmostEqual(t.anchor[1], 16, delta=1)


class Conectada(unittest.TestCase):
    def test_avisa_y_no_es_un_fallo(self):
        import alerta_ia, failure_guard as fg
        for k in ('tower', 'top'):
            self.assertIn(k, alerta_ia.WHY); self.assertIn(k, fg.TEXT); self.assertEqual(alerta_ia.kind_of('guard-' + k), k)
        tr = track(); tr.lens = SimpleNamespace(curved=lambda q: q); st = dict(job='j', raised=set())
        falso = mock.Mock(); falso.add.return_value = [('tower', (64, 36, 192, 108), 200.)]; st['top'] = falso
        with mock.patch.object(fg, 'alarm') as alarm:
            fg.top(mock.Mock(), dict(id='x'), 'j', st, tr, Piece(), 50, BACK, b'', True)
        self.assertEqual(alarm.call_args[0][4], 'tower'); self.assertAlmostEqual(alarm.call_args[0][6]['w'], .2)
        # Antes de tiempo, las redes miran de cerca la zona: si lo ven claro, se avisa ya.
        falso.add.return_value = [('tower', (64, 36, 192, 108), (__import__('cima').LOOK + __import__('cima').KEEP['tower']) / 2)]; falso.zones = {'tower': SimpleNamespace(netAt=0., crop=lambda im: im[36:108, 64:192])}
        with mock.patch.object(fg, 'alarm') as alarm, mock.patch.object(alerta_ia, 'examine', return_value=dict(strong=False)) as ex:
            fg.top(mock.Mock(), dict(id='x'), 'j', st, tr, Piece(), 50, BACK, b'', True)
        ex.assert_called_once(); alarm.assert_not_called(); self.assertEqual(ex.call_args[0][2].shape[1], 640)
        falso.zones['tower'].netAt = 0.
        with mock.patch.object(fg, 'alarm') as alarm, mock.patch.object(alerta_ia, 'examine', return_value=dict(strong=True)):
            fg.top(mock.Mock(), dict(id='x'), 'j', st, tr, Piece(), 50, BACK, b'', True)
        self.assertEqual(alarm.call_args[0][4], 'tower')
        st['top'] = mock.Mock(); item = SimpleNamespace(job='j', captureReason='guard-tower')
        with mock.patch.dict(fg.STATE, {'x': st}):
            alerta_ia.relax('x', item, 60)
        st['top'].accept.assert_called_once()


if __name__ == '__main__':
    unittest.main()
