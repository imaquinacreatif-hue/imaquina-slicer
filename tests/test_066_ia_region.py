"""066: una anomalía «other» de part_motion con una región más pequeña que el mínimo fiable del detector
(0.02 de lado) es ruido de cámara de la U1 (reflejo/sombra de la cama al moverse) y NO debe levantar una
alerta visible en su primer aviso. Región real de la falsa detección marcada «ok» por el usuario:
w=0.0299, h=0.0128 (vigilancia.json 2026-12-23). Una región normal sí alerta."""
import sys, tempfile, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import alerta_ia, vision


def backend(tmp):
    return SimpleNamespace(DATA=tmp, printers=lambda: [dict(id='u1')], notify=lambda: None, READINGS={})


def incidente(region):
    return SimpleNamespace(simulated=False, id='inc1', job='job1', started=1.0, status='alerting', phase=None,
                           capture=None, captureRegion=region, fault='other', captureReason=None, captureNote=None)


class RegionTinyGate(unittest.TestCase):
    def correr(self, region):
        with tempfile.TemporaryDirectory() as tmp:
            alerta_ia.STORE = None
            b = backend(tmp)
            with mock.patch.dict(vision.INCIDENTS, {'u1': incidente(region)}, clear=True), \
                    mock.patch.object(vision, 'current_job', return_value='job1'):
                alerta_ia.follow(b)
                return list(alerta_ia.store(b).rows)

    def test_region_minuscula_no_alerta(self):
        rows = self.correr(dict(x=0.4296, y=0.3894, w=0.0299, h=0.0128))   # la falsa real (alto ~1.3%)
        self.assertEqual(rows, [], 'una anomalía «other» por debajo del mínimo del detector no debe alertar')

    def test_region_estrecha_tampoco(self):
        self.assertEqual(self.correr(dict(x=.5, y=.5, w=.5, h=.01)), [])   # altísima pero finísima

    def test_region_normal_si_alerta(self):
        rows = self.correr(dict(x=.4, y=.4, w=.08, h=.06))                 # desprendimiento creíble
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['kind'], 'other')
        self.assertIn('region', rows[0])

    def test_sin_region_si_alerta(self):
        self.assertEqual(len(self.correr(None)), 1)                        # sin región no se puede juzgar: pasa


if __name__ == '__main__':
    unittest.main()
