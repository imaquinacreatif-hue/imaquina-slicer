"""034: puntos hasta el borde, esquinas fuera de la foto y registro de la cama al vigilar."""
import sys, tempfile, types, unittest
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import layer_camera
import bed_calibration
bed_calibration.install()


def foto(w=640, h=480):
    rng = np.random.default_rng(3)
    a = Image.fromarray(rng.integers(0, 255, (h, w, 3), dtype=np.uint8)).filter(ImageFilter.GaussianBlur(2))
    return a


def mover(img, dx, dy):
    import io
    import creator_optics
    out = io.BytesIO(); Image.fromarray(np.roll(np.asarray(img), (dy, dx), (0, 1))).save(out, "JPEG", quality=95)
    return creator_optics.decode(out.getvalue())


class Puntos(unittest.TestCase):
    def test_en_el_borde(self):
        c = [[.1, .992], [.989, .9], [.9, .2], [0.0, 0.0]]
        self.assertEqual(layer_camera.points(c), c)

    def test_fuera_de_la_imagen(self):
        c = [[.1, 1.08], [.9, .9], [1.1, .2], [.2, .1]]
        self.assertEqual(layer_camera.points(c), c)

    def test_motivo_concreto(self):
        for malo, texto in (([[.1, .9], [.9, .9], [5, .2], [.1, .2]], 'esquina 3'), ([[.1, .9], [.9, .2], [.9, .9], [.1, .2]], 'cruzan'),
                            ([[.1, .1], [.12, .1], [.12, .12], [.1, .12]], 'juntas')):
            with self.assertRaisesRegex(ValueError, texto): layer_camera.points(malo)


class Registro(unittest.TestCase):
    def vigilar(self, corners, dx=0, dy=0):
        with tempfile.TemporaryDirectory() as t:
            b = types.SimpleNamespace(DATA=Path(t)); (b.DATA / 'camera_profiles').mkdir()
            img = foto(); img.save(b.DATA / 'camera_profiles' / 'p.jpg', quality=95)
            cfg = dict(id='x', corners=corners, aspect=640 / 480, bedSize=[220, 220], vertical=[0, -.005], metricHeight=True, projective=[0, -.005, 0.0])
            layer_camera.CACHE.clear()
            return layer_camera.registered(b, dict(id='p', layerCameraCalibration=cfg), mover(img, dx, dy), [])

    def test_una_esquina_fuera(self):
        for c in ([[.1, .9], [.9, .9], [1.08, .2], [.2, .2]], [[.1, 1.05], [.9, .9], [.85, .2], [.2, .2]], [[.1, .9], [.9, .9], [.9, .2], [-.2, -.15]], [[.1, .9], [.9, .9], [.9, .2], [.2, -.6]]):
            r, m = self.vigilar(c, 6, 4)
            self.assertIsNotNone(r, (c, m)); self.assertEqual(r['observedCorners'], 3)
            np.testing.assert_allclose(np.array(r['corners']), np.array(c) + [6 / 640, 4 / 480], atol=.006)

    def test_dos_esquinas_fuera(self):
        c = [[-.1, .9], [1.1, .9], [.85, .2], [.2, .2]]
        r, m = self.vigilar(c, 5, 3); self.assertIsNotNone(r, m); self.assertEqual(r['observedCorners'], 2)
        np.testing.assert_allclose(np.array(r['corners']), np.array(c) + [5 / 640, 3 / 480], atol=.012)

    def test_cuatro_visibles_como_siempre(self):
        c = [[.1, .9], [.9, .9], [.85, .2], [.2, .2]]
        r, _ = self.vigilar(c); self.assertEqual(r['observedCorners'], 4); np.testing.assert_allclose(r['corners'], c, atol=.004)


if __name__ == '__main__':
    unittest.main()
