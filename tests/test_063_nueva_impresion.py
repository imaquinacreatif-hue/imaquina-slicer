"""063: una impresión nueva, una vigilancia nueva. Al empezar otro trabajo, la alerta de la IA del anterior deja de verse."""
import sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import alerta_ia, vision


class NuevaImpresion(unittest.TestCase):
    def setUp(self):
        self.saved = dict(vision.INCIDENTS); vision.INCIDENTS.clear()

    def tearDown(self):
        vision.INCIDENTS.clear(); vision.INCIDENTS.update(self.saved)

    def caso(self, actual):
        item = SimpleNamespace(simulated=False, job='run-viejo', status='closed', id='a1')
        vision.INCIDENTS['ad'] = item
        s = SimpleNamespace(rows=[dict(id='a1', printer='ad', job='run-viejo', state='alert', open=True),
                                  dict(id='a2', printer='ad', job='run-viejo', state='paused', open=True),
                                  dict(id='a3', printer='ad', job='run-viejo', state='gone', open=False)])
        with mock.patch.object(vision, 'current_job', return_value=actual):
            changed = alerta_ia.fresh_start(object(), s, {'ad': dict(id='ad')})
        return changed, s.rows

    def test_otra_impresion_quita_la_alerta_anterior(self):
        changed, rows = self.caso('run-nuevo')
        self.assertTrue(changed); self.assertNotIn('ad', vision.INCIDENTS)
        self.assertEqual([(r['state'], r['open']) for r in rows], [('gone', False), ('resolved', False), ('gone', False)])

    def test_la_misma_impresion_la_conserva(self):
        changed, rows = self.caso('run-viejo')
        self.assertFalse(changed); self.assertIn('ad', vision.INCIDENTS); self.assertTrue(rows[0]['open'])

    def test_sin_impresion_en_curso_la_conserva(self):
        changed, rows = self.caso(None)
        self.assertFalse(changed); self.assertIn('ad', vision.INCIDENTS)

    def test_la_pantalla_quita_las_tarjetas_al_empezar(self):
        src = (R / 'web' / 'taller.js').read_text(encoding='utf-8')
        self.assertIn("n.kind==='inicio')clearPrinterAlerts(n.printer)", src)


if __name__ == '__main__':
    unittest.main()
