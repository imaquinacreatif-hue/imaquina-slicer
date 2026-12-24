"""040: secuencia de las alertas de la IA, imagen señalada, «No es un fallo» y falsas alarmas. Sin red ni impresoras."""
import base64, json, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import cv2, numpy as np
import alerta_ia as ai, avisos, failure_guard as fg, vision, vision_feedback, creator_support

JPG = cv2.imencode('.jpg', np.full((360, 640, 3), 120, np.uint8))[1].tobytes()
REGION = dict(x=.4, y=.4, w=.2, h=.2)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.b = mock.Mock(); self.b.DATA = Path(self.tmp.name); self.p = dict(id='p', name='P', visionEnabled=True)
        self.b.printers.return_value = [self.p]; self.b.printer.side_effect = lambda i: self.p; self.b.gcode_info.return_value = dict(updated=1); self.lee('printing')
        self.s = dict(job='j', raised=set(), piece=None); fg.STATE.clear(); fg.STATE['p'] = self.s; vision.INCIDENTS.clear(); avisos.RECENT.clear(); ai.STORE = None; ai.store(self.b)
        self.parches = [mock.patch.object(vision, 'current_job', lambda b, pid: 'j'), mock.patch.object(vision, 'Incident', vision.Incident), mock.patch.object(vision_feedback, 'save', vision_feedback.save), mock.patch.object(creator_support, 'notice_messages', creator_support.notice_messages)]
        for x in self.parches: x.start()
        self.b.vision.current_job.return_value = 'j'

    def tearDown(self):
        for x in self.parches: x.stop()
        vision.INCIDENTS.clear(); fg.STATE.clear(); ai.STORE = None; self.tmp.cleanup()

    def lee(self, estado):
        self.b.READINGS = {'p': dict(ok=True, status=estado, timestamp=time.time() * 1000)}

    def alerta(self, kind='lost', look=None):
        fg.alarm(self.b, self.p, 'j', self.s, kind, JPG, REGION, look); ai.follow(self.b); return vision.INCIDENTS['p'], ai.STORE.rows[-1]


class Secuencia(Base):
    def test_no_se_confirma_no_se_pausa(self):
        i, row = self.alerta()
        for k in range(45): i.vote(k < 20, i.started + 4 * k)
        self.assertFalse(i.tick(i.started + 179)); self.assertFalse(i.tick(i.started + 181)); self.assertEqual(i.status, 'closed'); ai.follow(self.b)
        self.assertEqual((row['state'], row['open']), ('dropped', False)); self.assertIn('ya no ve', avisos.RECENT[-1]['text']); self.assertFalse(i.tick(i.started + 900))
        self.assertNotIn(('j', 'lost'), self.s['raised'])          # si más tarde vuelve a pasar, vuelve a avisar

    def test_sin_poder_ver_no_se_pausa_y_se_dice(self):
        i, row = self.alerta(); i.tick(i.started + 200); ai.follow(self.b); self.assertEqual(i.status, 'closed'); self.assertIn('no pudo volver a ver', avisos.RECENT[-1]['text'])

    def test_confirmada_insiste_y_pausa(self):
        i, row = self.alerta(); t = i.started; i.started -= 0
        for k in range(45): i.vote(True, t + 4 * k)
        self.assertFalse(i.tick(t + 180)); self.assertEqual((i.phase, i.ring), ('insist', 1)); ai.follow(self.b); self.assertEqual(row['state'], 'insist'); self.assertIn('sigue viendo', avisos.RECENT[-1]['text'])
        self.assertFalse(i.tick(t + 262)); self.assertEqual(i.ring, 5); self.assertFalse(i.tick(t + 279)); self.assertTrue(i.tick(t + 280)); self.assertEqual(i.status, 'pausing')
        i.status = 'pause-requested'; ai.follow(self.b); self.assertEqual(avisos.RECENT[-1]['text'], 'Máquina pausada por posible fallo de: pieza suelta de la cama'); n = len(avisos.RECENT)
        self.lee('paused'); i.status = 'paused'; ai.follow(self.b); ai.follow(self.b); self.assertEqual(len(avisos.RECENT), n)      # una sola vez
        self.assertEqual(ai.pending(self.b)[0]['state'], 'paused'); self.assertTrue(ai.STORE.photo(row['id']).startswith(b'\xff\xd8'))
        ai.STORE = None; vision.INCIDENTS.clear(); self.assertEqual(ai.store(self.b).rows[-1]['state'], 'paused'); self.assertEqual(len(ai.pending(self.b)), 1)      # sigue ahí al volver a abrir el programa
        ai.STORE.rows[-1]['pausedAt'] -= 60000; self.lee('printing'); ai.follow(self.b); self.assertEqual(ai.pending(self.b), [])

    def test_atendida_se_para_todo(self):
        i, row = self.alerta(); ai.answer(self.b, row['id'], 'seen'); self.assertFalse(i.tick(i.started + 900)); self.assertEqual((i.status, ai.pending(self.b)), ('acknowledged', []))

    def test_las_del_monitor_siguen_lo_mismo(self):
        ai.install(self.b); i = vision.Incident('p', 'j', time.time()); self.assertIsInstance(i, ai.Incident); self.assertFalse(i.tick(i.started + 60))
        s = vision.Incident('p', 'j', time.time(), simulated=True); self.assertTrue(s.tick(s.started + 16))      # la prueba simulada conserva sus 15 s

    def test_el_aviso_de_la_impresora_dice_quien_la_pauso(self):
        ai.install(self.b); i, row = self.alerta(); i.status = 'pause-requested'; ai.follow(self.b); self.lee('paused')
        self.assertIn('pausada por posible fallo de: pieza suelta', creator_support.notice_messages({}, self.p)[0][2]); self.lee('printing'); self.assertEqual(creator_support.notice_messages({}, self.p), [])
        w = avisos.Watcher(); w.incidents = set(); w.last['p'] = dict(status='printing', file='', progress=1); self.lee('paused'); n = len(avisos.RECENT); w.tick(self.b); self.assertEqual(len(avisos.RECENT), n)

    def test_una_pausa_normal_se_avisa_como_siempre(self):
        w = avisos.Watcher(); w.incidents = set(); w.last['p'] = dict(status='printing', file='', progress=1); self.lee('paused'); w.tick(self.b); self.assertEqual(avisos.RECENT[-1]['kind'], 'pausa')


class NoEsFallo(Base):
    def test_se_cierra_siempre_desde_el_monitor(self):
        ai.install(self.b); i, row = self.alerta(); vision.acknowledge(self.b, 'p', i.id); r = vision.review_alert(self.b, 'p', i.id, False)
        self.assertTrue(r['learned']); self.assertEqual((i.reviewed, row['answer'], row['open']), (False, 'ok', False)); self.assertIn(i.status, ('acknowledged', 'closed'))

    def test_confirmar_el_fallo(self):
        ai.install(self.b); i, row = self.alerta(); vision.acknowledge(self.b, 'p', i.id); r = vision.review_alert(self.b, 'p', i.id, True); self.assertFalse(r['learned']); self.assertEqual(row['answer'], 'fault')

    def test_sigue_vigilando(self):
        i, row = self.alerta('stray'); ai.answer(self.b, row['id'], 'ok'); self.assertNotIn(('j', 'stray'), self.s['raised']); fg.raise_event(self.b, self.p, 'j', self.s, 'stray', JPG, None); self.assertNotIn('recheck', self.s)
        self.s['quiet']['stray'] = 0; fg.raise_event(self.b, self.p, 'j', self.s, 'stray', JPG, None); self.assertIn('recheck', self.s)

    def test_aprende_sin_excluir(self):
        rng = np.random.default_rng(1); im = rng.integers(0, 255, (360, 640, 3), np.uint8); box = np.array([.4, .4, .6, .55])
        i, row = self.alerta('neural', dict(strong=True, a=.52, c=.2, kind='spaghetti', box=box, image=im, level=.52, region=REGION)); self.assertTrue(ai.answer(self.b, row['id'], 'ok')['learned'])
        with mock.patch.object(ai, 'net2', lambda x: (.2, 'spaghetti', box)):
            for a, espera in ((.55, False), (.9, True)):      # lo mismo ya no avisa; algo claramente más fuerte sí
                with mock.patch.object(ai, 'net1', lambda x, a=a: (a, box)): self.assertEqual(ai.examine('p', 'j', im)['strong'], espera)
            with mock.patch.object(ai, 'net1', lambda x: (.55, np.array([.05, .05, .2, .2]))): self.assertTrue(ai.examine('p', 'j', im)['strong'])      # en otro sitio, igual que antes
        ai.STORE = None; self.assertEqual(len(ai.store(self.b).learned['p']), 1)


class Redes(Base):
    def mirar(self, looks, k=0):
        self.s['recheck'] = dict(kind='neural', at=time.time() - 6); it = iter(looks)
        with mock.patch.object(ai, 'examine', lambda *a: dict(strong=next(it), a=.4, c=.4, kind='spaghetti', box=None, image=None, level=.4, region=REGION)):
            for _ in looks:
                if 'recheck' in self.s: fg.again(self.b, self.p, 'j', self.s, JPG)

    def test_insistente_avisa_con_el_sitio(self):
        self.mirar([True, False, True, True, True]); i = vision.INCIDENTS['p']; self.assertEqual((i.captureRegion, i.fault), (REGION, 'spaghetti')); ai.follow(self.b); self.assertIn('hilos', ai.STORE.rows[-1]['why'])

    def test_suelta_no_avisa(self):
        self.mirar([True, False, False, True, False, False, False, True]); self.assertFalse(vision.INCIDENTS); self.assertNotIn('recheck', self.s)

    def test_reglas_medidas(self):
        for a, c, espera in ((.27, .18, False), (.02, .25, False), (.45, .1, False), (.3, .35, True), (.55, 0, True), (.1, .65, True)): self.assertEqual(ai.strong(a, c), espera, (a, c))

    def test_sin_modelos_no_se_inventa(self):
        self.s['recheck'] = dict(kind='neural', at=time.time() - 6)
        with mock.patch.object(ai, 'examine', side_effect=ValueError): fg.again(self.b, self.p, 'j', self.s, JPG)
        self.assertFalse(vision.INCIDENTS)

    def test_votos_de_los_tres_minutos(self):
        i, _ = self.alerta('lost'); fg.again(self.b, self.p, 'j', self.s, JPG, None, 'lost'); fg.again(self.b, self.p, 'j', self.s, JPG, None, 'watching'); fg.again(self.b, self.p, 'j', self.s, JPG, None, 'light'); self.assertEqual([v for _, v in i.votes], [True, False])


class Imagen(unittest.TestCase):
    def test_marca(self):
        out = cv2.imdecode(np.frombuffer(ai.mark(JPG, REGION), np.uint8), 1); rojo = (out[..., 2].astype(int) - out[..., 0] > 90); self.assertGreater(rojo.sum(), 300); y, x = np.where(rojo)
        self.assertLess(abs(int(out[170, 320].mean()) - 120), 8); self.assertLess(out[20, 20].mean(), 90); self.assertEqual(ai.mark(JPG, None), JPG)

    def test_todo_motivo_se_explica(self):
        for r in ('guard-lost', 'guard-stray', 'guard-missing', 'guard-stalled', 'guard-neural', 'model-and-current-gcode', 'network2-warping', 'cualquiera', None): self.assertTrue(all(ai.WHY[ai.kind_of(r)]))
        import idiomas
        for name, why in ai.WHY.values():
            for l in ('en', 'fr'):
                self.assertNotEqual(idiomas.translate(name, l), name); self.assertNotEqual(idiomas.translate(why, l), why); self.assertNotIn('osible fallo', idiomas.translate('Posible fallo de: %s. %s' % (name, why), l)); self.assertNotIn('áquina', idiomas.translate(ai.PAUSED + name, l))


if __name__ == '__main__':
    unittest.main(verbosity=2)
