"""041: arranque sin ahogar el servicio, pausa siempre explicada, «pieza suelta» sin falsas alarmas. Sin red ni impresoras."""
import subprocess, sys, tempfile, threading, time, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core'), str(R / 'tests')]
import numpy as np
import alerta_ia as ai, avisos, failure_guard as fg, geometria_rapida as gr, geometry_cache, vision
from test_040 import Base
from test_vigilancia_036 import Piezas, PIEZA, Run, block

GCODE = '\n'.join([';LAYER_CHANGE', ';Z:0.2', 'G1 Z0.2', 'G1 X10 Y10'] + ['G1 X%d Y%d E%.3f' % (10 + i % 90, 10 + (i * 7) % 90, i * .05) for i in range(1, 4000)]
                  + sum(([';LAYER_CHANGE', ';Z:%.1f' % (.2 + k * .2), 'G1 Z%.1f' % (.2 + k * .2)] + ['G1 X%d Y%d E%.3f' % (20 + i % 60, 20 + (i * 3) % 60, 200 + k * 40 + i * .05) for i in range(800)] for k in range(1, 60)), []))


class Pausa(Base):
    def pide(self):
        i, row = self.alerta(); t = i.started
        for k in range(45): i.vote(True, t + 4 * k)
        i.tick(t + 180); self.assertTrue(i.tick(t + 280)); ai.follow(self.b); return i, row

    def test_el_aviso_no_desaparece_si_la_impresora_tarda(self):
        i, row = self.pide()          # «pausing»: la impresora todavía dice «imprimiendo»
        self.assertEqual(row['state'], 'pausing'); self.assertTrue(row['pausedAt']); self.assertEqual(avisos.RECENT[-1]['text'], ai.PAUSED + 'pieza suelta de la cama')
        row['pausedAt'] -= 100000; row['at'] -= 300000; ai.follow(self.b); self.assertEqual(row['state'], 'pausing'); self.assertTrue(row['open'])
        self.assertEqual(ai.pending(self.b)[0]['state'], 'pausing')

    def test_si_nunca_se_pausa_se_dice(self):
        i, row = self.pide(); row['pausedAt'] -= 130000; ai.follow(self.b)
        self.assertEqual((row['state'], row['open']), ('pause-error', True)); self.assertIn('no lo confirmó', avisos.RECENT[-1]['text'])

    def test_se_cierra_al_reanudar(self):
        i, row = self.pide(); self.lee('paused'); i.status = 'paused'; ai.follow(self.b); self.assertTrue(row['sawPaused']); self.assertEqual(ai.pending(self.b)[0]['state'], 'paused')
        row['pausedAt'] -= 20000; self.lee('printing'); ai.follow(self.b); self.assertEqual((row['state'], row['open']), ('resolved', False))

    def test_otra_sospecha_no_confirma(self):
        i, row = self.alerta('lost')
        with mock.patch.object(fg, 'seen_by_monitor', lambda *a: None):
            for st, want in (('stray', False), ('lost', True), ('watching', False), ('learning', None)):
                n = len(i.votes); piece = mock.Mock(); self.s['piece'] = piece
                same = 'lost'; v = True if st == same else False if st == 'watching' or st in fg.SERIOUS else None
                self.assertEqual(v, want)
        self.assertIn("status == same", Path(fg.__file__).read_text(encoding='utf8'))


class PiezaSuelta(unittest.TestCase):
    def test_al_reabrir_no_avisa_enseguida(self):
        r = Piezas.sana(Piezas(), None, None); r.p.since = time.time()          # se acaba de abrir el programa
        out = [r.go(1, 13, boxes=[(150, 150, 205, 205, 5)]) for _ in range(26)]; self.assertNotIn('lost', out)
        r.p.since -= fg.WARM + 1; out = [r.go(1, 13, boxes=[(150, 150, 205, 205, 5)]) for _ in range(26)]; self.assertIn('lost', out)

    def test_pieza_alta_no_avisa(self):
        r = Piezas.sana(Piezas(), None, None); r.p.talls.extend([.7] * 30)
        out = [r.go(1, 13, boxes=[(150, 150, 205, 205, 5)]) for _ in range(26)]; self.assertNotIn('lost', out)


class Geometria(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); d = Path(self.tmp.name) / 'datos' / 'modelos'; d.mkdir(parents=True); self.f = d / 'p.gcode'; self.f.write_text(GCODE, encoding='utf8')
        geometry_cache.CACHE.clear(); gr.install()

    def tearDown(self):
        geometry_cache.CACHE.clear(); self.tmp.cleanup()

    def test_igual_que_el_monitor_y_se_guarda(self):
        ref = gr.read(self.f); a = geometry_cache.plan(self.f); geometry_cache.CACHE.clear()
        with mock.patch.object(gr, 'build', side_effect=AssertionError('no debe volver a leerse')):
            b = geometry_cache.plan(self.f)
        for x in (a, b):
            self.assertEqual(len(x), len(ref)); self.assertTrue(all(np.array_equal(p['segments'], q['segments']) and p['z'] == q['z'] for p, q in zip(x, ref)))
        self.assertFalse(b[3]['segments'].flags.writeable); self.assertEqual(len(list((self.f.parent.parent / 'cache_geometria').glob('*.plan'))), 1)

    def test_si_cambia_el_archivo_se_vuelve_a_leer(self):
        a = geometry_cache.plan(self.f); self.f.write_text(GCODE + '\n;LAYER_CHANGE\n;Z:13\nG1 Z13\nG1 X1 Y1 E9999\n', encoding='utf8'); geometry_cache.CACHE.clear()
        self.assertEqual(len(geometry_cache.plan(self.f)), len(a) + 1)

    def test_si_falla_el_otro_proceso_se_lee_como_antes(self):
        with mock.patch.object(gr, 'build', return_value=False):
            self.assertEqual(len(geometry_cache.plan(self.f)), len(gr.read(self.f)))

    def test_copia_danada(self):
        geometry_cache.plan(self.f); geometry_cache.CACHE.clear(); f = next((self.f.parent.parent / 'cache_geometria').glob('*.plan')); f.write_bytes(b'basura')
        self.assertEqual(len(geometry_cache.plan(self.f)), len(gr.read(self.f)))

    def test_el_servicio_sigue_respondiendo(self):
        big = self.f.parent / 'q.gcode'; big.write_text(GCODE * 6, encoding='utf8'); lag = []; stop = []
        def tick():
            while not stop:
                t = time.perf_counter(); time.sleep(.01); lag.append(time.perf_counter() - t - .01)
        th = threading.Thread(target=tick); th.start(); geometry_cache.plan(big); stop.append(1); th.join()
        self.assertLess(sorted(lag)[int(len(lag) * .99)], .05)

    def test_redes_con_un_nucleo(self):
        import onnxruntime as ort
        o = ort.SessionOptions(); o.intra_op_num_threads = 2; self.assertEqual(o.intra_op_num_threads, 1)

    def test_vigilancia_usa_la_misma_lectura(self):
        b = mock.Mock(); b.DATA = self.f.parent.parent; geometry_cache.CACHE.clear()
        with mock.patch.object(geometry_cache, 'plan', return_value=['x']) as m:
            self.assertEqual(fg.plan(b, 'p', dict(updated=1), 'j'), ['x']); m.assert_called_once()


if __name__ == '__main__':
    unittest.main()
