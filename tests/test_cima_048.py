"""048: la vigilancia de lo más alto de la pieza no avisa si la cama solo se pierde de vista a ratos (la cama de la U1 sube y baja
deprisa al imprimir), y la foto marca solo lo que cambió. Imágenes simuladas, sin cámara ni impresora."""
import unittest

import numpy as np

from test_cima_046 import Piece, cima, frame, track


def run(minutes, change_at, change, blind_of):
    rng = np.random.default_rng(7); top = cima.Top(); piece = Piece(); tr = track(); hits = []
    for i in range(int(minutes * 60 / 4)):
        t = i * 4.; kwargs = change if t >= change_at * 60 else {}
        for kind, box, held in top.add(frame(t, rng, **kwargs), tr, piece, 30 + int(t // 12), blind_of(i), now=1000. + t):
            if held >= cima.KEEP[kind]:
                hits.append((kind, box))
    return top, hits


class CamaAratos(unittest.TestCase):
    def test_cama_perdida_a_ratos_no_avisa_de_la_pieza(self):
        # Una de cada tres imágenes pilla la cama a medio movimiento y no se reconoce: la cama sigue a la vista.
        _, hits = run(32, 25, dict(part=False), lambda i: i % 3 == 0)
        self.assertNotIn('top', [k for k, _ in hits])

    def test_cama_fuera_de_vista_de_verdad_si_avisa(self):
        # Casi todas las imágenes sin cama (alguna suelta sí la reconoce): la pieza se vigila aquí y su caída se avisa.
        _, hits = run(32, 25, dict(part=False), lambda i: i % 10 != 0)
        self.assertIn('top', [k for k, _ in hits])

    def test_la_foto_marca_solo_lo_que_cambio(self):
        top, hits = run(32, 25, dict(part=False), lambda i: True)
        box = next(b for k, b in hits if k == 'top'); zone = top.zones['top'].box
        x0, y0, x1, y1 = box; zx0, zy0, zx1, zy1 = zone
        self.assertTrue(zx0 <= x0 < x1 <= zx1 and zy0 <= y0 < y1 <= zy1, (box, zone))
        self.assertLess((x1 - x0) * (y1 - y0), (zx1 - zx0) * (zy1 - zy0))
        self.assertTrue(x0 <= 160 <= x1, box)   # la pieza que desapareció (x 130–190) queda dentro de lo marcado


if __name__ == '__main__':
    unittest.main(verbosity=2)
