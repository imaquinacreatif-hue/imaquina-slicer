"""062: el aviso de pieza suelta o quitada (comparación con el G-code) y el de lo más alto de la pieza o la torre llegan en
unos 15-20 s. La vigilancia de la escena (sin ver la cama) se queda como en 061: con esperas cortas daba falsas alarmas."""
import sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / 'monitor_core'))


class Tiempos(unittest.TestCase):
    def test_pieza_suelta_en_unos_20_s(self):
        import failure_guard as fg
        # imágenes para que la pieza deje de verse + vistazos seguidos + nueva comprobación con imágenes nuevas (1 por segundo)
        total = fg.EVERY * (fg.FRAMES - 1) + fg.EVERY * fg.HOLD + fg.RECHECK
        self.assertLessEqual(total, 20)
        self.assertGreaterEqual(fg.FLAT_HOLD, 4)          # «la pieza no crece» conserva su espera: no da falsas alarmas

    def test_cima_y_torre_en_menos_de_20_s(self):
        import cima
        self.assertLessEqual(max(cima.KEEP.values()) + cima.SPAN / 2, 20)
        self.assertLess(cima.LOOK, min(cima.KEEP.values()))

    def test_la_escena_igual_que_antes(self):
        import escena
        self.assertEqual((escena.SPAN, escena.KEEP, escena.KEEP_PATH), (60., 60., 600.))


if __name__ == '__main__':
    unittest.main()
