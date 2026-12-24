"""049: la torre reserva su huella real (no un cuadrado de 60-66 mm) y cabe en huecos donde antes no cabía."""
import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tower_layout as tl

RIB = {'enable_prime_tower': '1', 'prime_tower_width': '30', 'prime_tower_brim_width': '5', 'wipe_tower_wall_type': 'rib',
       'wipe_tower_extra_rib_length': '8', 'prime_volume': '45'}


def caja(x0, y0, x1, y1, h=10): return dict(vertices=[[x0, y0, 0], [x1, y1, h]])


class TorreReal(unittest.TestCase):
    def test_reserva_es_la_huella_real(self):
        r = tl.reserve(RIB, 120, 2)
        # 050: con nervios la base es un cuadrado de max(ancho, fondo) + 0,3·nervio, más borde y holgura.
        lado = max(30, tl.depth(RIB, 120, 2)) + .3 * 8
        self.assertAlmostEqual(r['extent'], lado + 2 * (5 + 2))
        self.assertAlmostEqual(r['depthExtent'], lado + 2 * (5 + 2))
        self.assertLess(r['depthExtent'], 66)

    def test_fondo_crece_con_colores_y_altura(self):
        self.assertGreater(tl.depth(RIB, 120, 8), tl.depth(RIB, 120, 2))
        # 050: con un cabezal por color no hay mínimo por altura (medido en el G-code real).
        self.assertEqual(tl.depth(RIB, 50, 2), tl.depth(RIB, 300, 2))

    def test_cabe_en_hueco_que_antes_no_bastaba(self):
        # Cama 270 con piezas alrededor: queda un hueco de 70 × 70 mm en el centro (sin la separación de 7 mm de cada pieza).
        partes = [caja(0, 0, 270, 93), caja(0, 177, 270, 270), caja(0, 93, 93, 177), caja(177, 93, 270, 177)]
        data = dict(dimensions=[270, 270, 120], parts=partes)
        s = dict(RIB); r = tl.position(data, s, [270, 270, 270], None, 2)
        self.assertIsNotNone(r)
        self.assertTrue(100 <= r['x'] and r['x'] + 30 <= 170 and 100 <= r['y'] <= 170, r)

    def test_desactivada(self):
        self.assertIsNone(tl.reserve({'enable_prime_tower': '0'}, 100))


if __name__ == '__main__':
    unittest.main()
