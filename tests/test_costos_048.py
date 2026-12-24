"""048: historial de impresiones de una máquina en Costos (semana, mes, año, detalle por color). Sin impresoras ni red."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import costos  # noqa: E402


def ms(y, m, d, h=12):
    return int(time.mktime((y, m, d, h, 0, 0, 0, 0, -1)) * 1000)


class Historial(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.b = SimpleNamespace(DATA=self.tmp.name, printers=lambda: [dict(id='u1', name='Snapmaker U1'), dict(id='ad5x', name='AD5X')])
        spools = {'s1': dict(id='s1', number=12, brand='Imaquina', material='PLA', finish='Matte', name='Magenta', price=500., initial=1000., color='#e51982')}
        self.runs = [
            dict(id='r1', printer='u1', name='Llaveros', status='completed', finished=ms(2026, 12, 9), duration=3600, slots=[dict(slot=1, grams=20.), dict(slot=2, grams=10.)]),
            dict(id='r2', printer='u1', name='Tapa', status='cancelled', finished=ms(2026, 12, 12), duration=1800, slots=[dict(slot=1, grams=5.)]),
            dict(id='r3', printer='u1', name='Anterior', status='completed', finished=ms(2026, 12, 3), duration=7200, slots=[dict(slot=1, grams=40.)]),
            dict(id='r4', printer='u1', name='Noviembre', status='completed', finished=ms(2026, 11, 20), duration=3600, slots=[dict(slot=1, grams=8.)]),
            dict(id='r5', printer='ad5x', name='Otra máquina', status='completed', finished=ms(2026, 12, 10), duration=3600, slots=[dict(slot=1, grams=99.)]),
            dict(id='r6', printer='u1', name='Imprimiendo', status='printing', lastSeen=ms(2026, 12, 13)),
        ]
        ledger = {'r1|1': dict(spool='s1'), 'r2|1': dict(spool='s1'), 'r3|1': dict(spool='s1'), 'r4|1': dict(spool='s1')}
        self.ctx = mock.patch.object(costos, '_context', return_value=(self.runs, [], ledger, spools)); self.ctx.start()
        now = time.mktime((2026, 12, 13, 15, 0, 0, 0, 0, -1)); self.clock = mock.patch.object(costos.time, 'time', return_value=now); self.clock.start()

    def tearDown(self):
        self.ctx.stop(); self.clock.stop(); self.tmp.cleanup()

    def test_semana_actual_de_una_maquina(self):
        h = costos.history(self.b, None, 'u1')
        self.assertEqual(h['kind'], 'week'); self.assertEqual(len(h['bars']), 7)
        self.assertEqual([p['id'] for p in h['prints']], ['r2', 'r1'])          # solo esta semana, de esta máquina, terminadas; recientes primero
        self.assertEqual(time.localtime(h['start'] / 1000).tm_wday, 0)           # empieza en lunes
        self.assertEqual(h['bars'][2]['prints'], 1); self.assertEqual(h['bars'][5]['prints'], 1)   # miércoles 9 y sábado 12
        self.assertAlmostEqual(h['summary']['grams'], 35.)
        self.assertIsNotNone(h['previous']); self.assertGreater(h['previous'], 0)               # la semana anterior (r3)

    def test_detalle_por_color(self):
        r1 = next(p for p in costos.history(self.b, None, 'u1')['prints'] if p['id'] == 'r1')
        t1, t2 = sorted(r1['filament'], key=lambda f: f['slot'])
        self.assertAlmostEqual(t1['cost'], 10.); self.assertEqual(t1['spool']['brand'], 'Imaquina'); self.assertEqual(t1['spool']['number'], 12)
        self.assertTrue(t2.get('priceEstimated')); self.assertIsNotNone(t2['cost']); self.assertIsNone(t2['spool'])   # 059: sin bobina anotada: precio de la bobina más parecida, marcado
        self.assertIn('estimated', t1)
        self.assertAlmostEqual(r1['total'], sum(r1['breakdown'].values()))

    def test_mes_por_semanas_y_año_por_meses(self):
        m = costos.history(self.b, None, 'u1', 'month', '2026-12')
        self.assertEqual({p['id'] for p in m['prints']}, {'r1', 'r2', 'r3'}); self.assertGreaterEqual(len(m['bars']), 5)
        self.assertAlmostEqual(sum(b['total'] for b in m['bars']), m['summary']['total'])
        y = costos.history(self.b, None, 'u1', 'year', '2026')
        self.assertEqual(len(y['bars']), 12); self.assertEqual(y['bars'][10]['prints'], 1); self.assertEqual(y['bars'][11]['prints'], 3)
        self.assertIn(2026, y['years'])

    def test_costo_guardado_manda_y_lo_demas_se_marca_recalculado(self):
        Path(self.tmp.name, 'costos.json').write_text(json.dumps(dict(history=dict(r1=dict(id='r1', printer='u1', name='Llaveros', status='completed', at=ms(2026, 12, 9), hours=1.,
            grams=30., filament=[], breakdown=dict(filament=7.), total=7.)))), encoding='utf-8')
        h = costos.history(self.b, None, 'u1')
        r1, r2 = (next(p for p in h['prints'] if p['id'] == k) for k in ('r1', 'r2'))
        self.assertEqual(r1['total'], 7.); self.assertFalse(r1['recalculated']); self.assertTrue(r2['recalculated']); self.assertEqual(h['recalculated'], 1)

    def test_valores_no_validos(self):
        for kind, value in (('month', '2026'), ('year', 'x'), ('week', '2026-1')):
            with self.assertRaises(ValueError):
                costos.history(self.b, None, 'u1', kind, value)


if __name__ == '__main__':
    unittest.main(verbosity=2)
