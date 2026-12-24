"""063 (render Y): «Es parte de la máquina» guarda la zona marcada como exclusión permanente de esa impresora, sin dejar a la IA a ciegas."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import alerta_ia, failure_guard, vision, vision_regions

CAMA = [[.3, .4], [.8, .4], [.85, .9], [.25, .9]]


class Maquina(unittest.TestCase):
    def b(self, zones=()):
        p = dict(id='ad', visionZones=list(zones)); return SimpleNamespace(printer=lambda pid: p if pid == 'ad' else None), p

    def zona(self, region, zones=(), cama=CAMA):
        b, _ = self.b(zones)
        with mock.patch.object(failure_guard, 'bed_area', return_value=cama):
            return alerta_ia.machine_zone(b, dict(printer='ad', region=region))

    def test_bisagra_fuera_de_la_cama_se_ofrece_con_margen(self):
        z = self.zona(dict(x=.02, y=.3, w=.1, h=.3))
        self.assertEqual(z, dict(x=0.0, y=.28, w=.14, h=.34))

    def test_no_se_ofrece_si_deja_a_la_ia_a_ciegas(self):
        self.assertIsNone(self.zona(None))
        self.assertIsNone(self.zona(dict(x=0, y=0, w=.7, h=.6)))                       # más de un tercio de la imagen
        self.assertIsNone(self.zona(dict(x=.25, y=.38, w=.45, h=.5)))                  # la mayor parte de la cama
        self.assertIsNotNone(self.zona(dict(x=.25, y=.38, w=.45, h=.5), cama=None))   # sin calibrar: solo el límite de tamaño
        self.assertIsNone(self.zona(dict(x=.02, y=.3, w=.1, h=.3), zones=[dict(x=.34, y=0, w=.66, h=1)]))   # ya casi todo excluido
        self.assertIsNone(self.zona(dict(x=.02, y=.3, w=.1, h=.3), zones=[dict(x=0, y=0, w=.01, h=.01)] * 8))

    def test_se_guarda_permanente_y_en_la_impresion_en_curso(self):
        b, p = self.b([dict(x=.9, y=.9, w=.05, h=.05)]); row = dict(printer='ad', region=dict(x=.02, y=.3, w=.1, h=.3))
        cfg = dict(permanent=p['visionZones'], temporary=[dict(x=.5, y=0, w=.1, h=.1)], hasTemporary=True, dock=False, job='j1')
        with mock.patch.object(failure_guard, 'bed_area', return_value=CAMA), mock.patch.object(vision, 'current_job', return_value='j1'), \
                mock.patch.object(vision_regions, 'settings', return_value=cfg), mock.patch.object(vision_regions, 'save') as save:
            zone = alerta_ia.keep_machine(b, row)
        (a1, k1), (a2, k2) = [c.args[2:4] for c in save.call_args_list]
        self.assertEqual((k1, a1[-1]), ('permanent', zone)); self.assertEqual(len(a1), 2)
        self.assertEqual((k2, a2[-1]), ('job', zone)); self.assertEqual(len(a2), 2)

    def test_parte_de_la_cama(self):
        self.assertAlmostEqual(failure_guard.share([[0, 0], [1, 0], [1, 1], [0, 1]], dict(x=0, y=0, w=.5, h=1)), .5, places=1)
        self.assertEqual(failure_guard.share(CAMA, dict(x=0, y=0, w=.1, h=.1)), 0.)

    def test_la_ventana_pide_confirmar(self):
        src = (R / 'web' / 'taller.js').read_text(encoding='utf-8')
        self.assertIn("a.zone?button('machine','Es parte de la máquina')", src)
        self.assertIn("b.dataset.guard==='machine'?machineAsk(d,a)", src)


if __name__ == '__main__':
    unittest.main()
