"""039: opciones al imprimir, consumo en vivo, Telegram, cama tapada y las dos redes juntas. Sin red ni impresoras."""
import json, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import cv2, numpy as np
import avisos, bed_tracker as bt, bobinas, consumo_vivo as cv, failure_guard as fg, impresion_opciones as io, print_transport as pt


def base(d, **r):
    b = mock.Mock(); b.DATA = Path(d); (b.DATA / 'modelos').mkdir(exist_ok=True)
    b.READINGS = {'p': dict(dict(ok=True, status='printing', timestamp=time.time() * 1000, filename='a.gcode', slots=[dict(slot=1, material='PLA'), dict(slot=2, material='PLA')]), **r)}
    b.vision.current_job.return_value = 'run-1'; b.gcode_info.return_value = dict(jobId='run-1', jobFilename='a.gcode', updated=1)
    b.printers.return_value = [dict(id='p', protocol='moonraker')]; b.printer.side_effect = lambda i: dict(id='p', name='X') if i == 'p' else None
    return b


class Opciones(unittest.TestCase):
    OP = dict(timelapse=True, flow=True, level=False)

    def test_que_admite_cada_una(self):
        s = io.support
        self.assertEqual(s(dict(model='U1', protocol='moonraker')), dict(timelapse='printer', flow=True, level=True))
        self.assertTrue(s(dict(model='AD5X', protocol='flashforge'))['flow']); self.assertFalse(s(dict(model='Adventurer 5M', protocol='flashforge'))['flow'])
        self.assertEqual(s(dict(model='Voron', protocol='moonraker', camera='http://x'))['timelapse'], 'program'); self.assertIsNone(s(dict(model='Voron', protocol='moonraker'))['timelapse'])
        self.assertEqual(io.clean(dict(timelapse=True, flow='si', level=1)), dict(timelapse=True, flow=False, level=False)); self.assertIsNone(io.clean(None))
        self.assertFalse(io.clean(dict(level=True), dict(model='Voron', protocol='moonraker'))['level'])

    def enviar(self, printer, options, start=True):
        llamadas = []
        def request(url, headers, data=None, **k):
            llamadas.append((url.split('/', 3)[3], data)); return {'result': {'item': {'path': 'f.gcode'}}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pt, 'request', request), mock.patch('fleet_transport.ip', lambda v: v):
            f = Path(d) / 'f.gcode'; f.write_bytes(b'G1')
            pt.transfer(dict(printer, ip='10.0.0.2'), f, 'f.gcode', start, dict(activeSlots=[1, 3], **({'printOptions': options} if options else {})))
        return llamadas

    def test_u1(self):
        c = self.enviar(dict(model='U1', protocol='moonraker'), self.OP)
        self.assertEqual([x[0] for x in c], ['server/files/upload', 'printer/gcode/script', 'printer/print/start'])
        self.assertEqual(json.loads(c[1][1])['script'], 'SET_PRINT_PREFERENCES BED_LEVEL=0 FLOW_CALIBRATE=1 TIME_LAPSE_CAMERA=1 FLOW_CALIBRATE_EXTRUDERS=0,2')
        self.assertEqual(len(self.enviar(dict(model='U1', protocol='moonraker'), None)), 2); self.assertEqual(len(self.enviar(dict(model='U1', protocol='moonraker'), self.OP, False)), 1)
        self.assertEqual(len(self.enviar(dict(model='Voron', protocol='moonraker'), self.OP)), 2)

    def test_u1_si_no_acepta_no_inicia(self):
        visto = []
        def request(url, headers, data=None, **k):
            visto.append(url)
            if 'script' in url:
                raise ValueError('HTTP 400')
            return {'result': {'item': {'path': 'f.gcode'}}}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(pt, 'request', request), mock.patch('fleet_transport.ip', lambda v: v):
            f = Path(d) / 'f.gcode'; f.write_bytes(b'G1')
            with self.assertRaisesRegex(ValueError, 'no se inició'):
                pt.transfer(dict(model='U1', protocol='moonraker', ip='1'), f, 'f.gcode', True, dict(printOptions=self.OP))
        self.assertFalse([u for u in visto if 'print/start' in u])

    def test_flashforge(self):
        for options, want in ((None, ('false', 'false', 'false')), (dict(timelapse=True, flow=True, level=True), ('true', 'true', 'true'))):
            h = {}
            with tempfile.TemporaryDirectory() as d, mock.patch.object(pt, 'ff_upload', lambda u, p, n, headers, c: (h.update(headers), dict(code=0))[1]), mock.patch.object(pt, 'flashforge_confirm', lambda *a, **k: dict(found=True, names=[])), mock.patch('fleet_transport.ip', lambda v: v):
                f = Path(d) / 'f.3mf'; f.write_bytes(b'x'); pt.transfer(dict(model='AD5X', protocol='flashforge', ip='1'), f, 'f.3mf', True, dict(printOptions=options) if options else {})
            self.assertEqual((h['timeLapseVideo'], h['flowCalibration'], h['levelingBeforePrint']), want)

    def test_se_recuerda(self):
        with tempfile.TemporaryDirectory() as d:
            b = base(d); p = dict(id='p', model='U1', protocol='moonraker'); self.assertFalse(any(io.ask(b, p)['values'].values())); io.keep(b, 'p', self.OP); self.assertEqual(io.ask(b, p)['values'], self.OP)
            self.assertTrue(io.ask(b, dict(id='z', model='P1S', protocol='bambu'))['values']['level'])

    def test_timelapse_del_programa(self):
        import camera
        jpg = cv2.imencode('.jpg', np.full((90, 121, 3), 120, np.uint8))[1].tobytes()
        with tempfile.TemporaryDirectory() as d, mock.patch.object(camera, 'hub'), mock.patch.object(io, 'folder', lambda: Path(d) / 'Videos'):
            b = base(d); io.ACTIVE.clear(); io.request(b, dict(id='p', name='X'), 'pieza'); t = time.time() + 5
            for i in range(14):
                b.READINGS['p']['timestamp'] = t * 1000
                with mock.patch.object(camera, 'snapshot_with_timestamp', lambda h: (jpg, t)):
                    io.tick(b, t)
                t += 4
            row = dict(io.ACTIVE['p']); self.assertEqual(row['job'], 'run-1'); self.assertGreaterEqual(row['frames'], 12)
            out = io.finish(b, 'p', row); self.assertTrue(out and out.is_file() and out.stat().st_size > 500); cap = cv2.VideoCapture(str(out)); self.assertGreaterEqual(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)), 12); cap.release(); self.assertFalse(io.work(b, 'p').exists()); io.ACTIVE.clear()


GCODE = '\n'.join(['M83', 'T0', ';LAYER_CHANGE', 'G1 E-2', 'G1 E2', 'G1 X1 Y1 E100', ';LAYER_CHANGE', 'T1', 'G1 X2 Y1 E50 ; E999', ';LAYER_CHANGE', 'T0', 'G2 X1 I1 E100', 'G1 X5', 'T255', ''])


class Consumo(unittest.TestCase):
    def test_suma(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'a.gcode'; f.write_text(GCODE)
            with mock.patch.object(cv, 'STEP', 17):
                t = cv.build(f)
            self.assertEqual(t['sums'][-1], {0: 200., 1: 50.}); self.assertEqual(cv.at(t, layer=2), {0: 100.}); self.assertEqual(cv.at(t, layer=3), {0: 100., 1: 50.}); self.assertEqual(cv.at(t, position=10 ** 6), {0: 200., 1: 50.})
            f.write_text('M82\nT1\nG92 E0\nG1 X1 E5\nG1 X2 E8\nG92 E0\nG1 X3 E4\n'); self.assertEqual(cv.build(f)['sums'][-1], {1: 12.})

    def test_en_vivo_y_descuento(self):
        with tempfile.TemporaryDirectory() as d:
            b = base(d, progress=100., displaySlot=2); (b.DATA / 'modelos' / 'p.gcode').write_text(GCODE); cv.TABLES.clear()
            run = dict(id='run-1', printer='p', name='a.gcode', status='printing', progress=10, planned=[dict(tool=0, grams=4.), dict(tool=1, grams=1.)])
            for _ in range(60):
                v = cv.current(b, [], [run])
                if not v[('p', 1)]['estimated']:
                    break
                time.sleep(.05)
            self.assertEqual((v[('p', 1)]['grams'], v[('p', 1)]['percent'], v[('p', 1)]['meters']), (4., 100., .2)); self.assertTrue(v[('p', 2)]['active'] and not v[('p', 1)]['active'])
            b.READINGS['p']['status'] = 'idle'; self.assertEqual(cv.current(b, [], [run]), {})

    def test_lo_medido_manda(self):
        with tempfile.TemporaryDirectory() as d:
            s = bobinas.Store(Path(d) / 'b.json'); sid = s.save(dict(material='PLA', color='#ff0000', initial=1000))['id']; s.load(dict(printer='p', slot=1, spool=sid), [dict(id='p')])
            now = int(time.time() * 1000) + 1000; run = dict(id='r', printer='p', name='a', status='printing', progress=50, firstSeen=now, lastSeen=now, planned=[dict(tool=0, grams=100.)])
            s.sync([run], [], {'r': {1: 12.}}); self.assertEqual(s.remaining(sid), 988.); s.sync([dict(run, status='cancelled')], []); self.assertEqual(s.remaining(sid), 988.)
            s.sync([dict(run, status='completed')], []); self.assertEqual(s.remaining(sid), 900.)


class Telegram(unittest.TestCase):
    KEY = '123456789:' + 'A' * 35

    def test_sin_cuerpo_vacio(self):
        visto = []
        with mock.patch.object(avisos, 'request', lambda url, data=None, headers=None, method=None, timeout=20: (visto.append((data, method)), (200, b'{"ok":true,"result":{"username":"b"}}'))[1]):
            avisos.telegram(self.KEY, 'getMe'); avisos.telegram(self.KEY, 'sendMessage', dict(text='x'))
        self.assertEqual(visto[0], (None, None)); self.assertEqual(visto[1][1], 'POST'); self.assertIn(b'name="text"', visto[1][0])

    def test_clave_pegada_con_texto(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(avisos, 'CONFIG', avisos.Config(Path(d))), mock.patch.object(avisos, 'telegram', return_value=dict(username='b')) as t, mock.patch.object(avisos, 'qr', return_value=''):
            avisos.action(None, dict(action='telegram', token='Use this token:\n ' + self.KEY[:20] + '\n' + self.KEY[20:] + ' ')); self.assertEqual(t.call_args[0][0], self.KEY)


class Redes(unittest.TestCase):
    def neural(self, a, c):
        now = time.time(); s = {}
        for i in range(4):
            stamp = (now - 10 + i) * 1000; out = fg.neural(s, dict(confidence=a, timestamp=stamp), dict(timestamp=stamp, detections=[dict(label='spaghetti', confidence=c)]), now)
        return out

    def test_juntas_confirman(self):
        self.assertEqual(self.neural(.22, .3), 'pause'); self.assertIsNone(self.neural(.22, .1)); self.assertIsNone(self.neural(.02, .3)); self.assertIsNone(self.neural(0., 0.))

    def test_lo_de_siempre_no_cuenta(self):
        s = {}; now = time.time()
        for i in range(120):
            out = fg.neural(s, dict(confidence=.2, timestamp=(now + i) * 1000), {}, now + i)
        self.assertIsNone(out)

    def test_mensaje_sincero(self):
        import layer_camera, vision
        with mock.patch.object(layer_camera, '_registered', layer_camera._registered), mock.patch.object(vision, 'snapshot', lambda: {'p': dict(status='limited', message='m', confidence=.0, timestamp=STAMP[0], layerAnalysis=dict(status='registration-pending', message='Cama parcialmente oculta'))}):
            b = base(tempfile.gettempdir()); b.READINGS['p']['status'] = 'printing'; STAMP = [time.time() * 1000]; fg.install(b, False); fg.STATUS['p'] = dict(status='searching', message=fg.TEXT['searching'], timestamp=time.time() * 1000)
            r = vision.snapshot()['p']; self.assertEqual(r['status'], 'monitoring'); self.assertEqual(r['layerAnalysis']['status'], 'guarding'); self.assertNotIn('oculta', r['layerAnalysis']['message'])
            STAMP[0] -= 120000; self.assertEqual(vision.snapshot()['p']['status'], 'limited'); fg.STATUS.pop('p')      # si las redes no miran, no se dice que miran


class Cama(unittest.TestCase):
    def test_curvatura(self):
        lens = bt.Lens.__new__(bt.Lens); lens.k = .3; lens.shape = (360, 640); lens.maps = None; p = np.array([[.1, .2], [.5, .5], [.97, .8]])
        self.assertLess(np.abs(lens.straight(lens.curved(p)) - p).max(), 1e-6); lens.k = 0.; self.assertTrue((lens.flat(np.zeros((360, 640, 3), np.uint8)) == 0).all())

    def test_con_poca_luz_y_tapada(self):
        """La foto se tomó con otra luz y la cama más baja: se encuentra por sus bordes y la altura de impresión."""
        from tests import test_vigilancia_036 as v
        import bed_tracker
        t = bt.Tracker(v.scene(), v.CORNERS, v.BED); self.assertEqual(t.lens.k, 0.); vistas = 0
        with mock.patch.object(bt.Tracker, '_match', lambda self, g: (None, .4)):
            for i in range(14):
                z = 1 + i * .3; pose, _ = t.locate(v.scene(tz=9 - z, head=v.HEADS[i % 8], gain=.6, seed=i), z)
                if pose is not None:
                    vistas += 1; self.assertLess(abs(pose[2] - (9 - z)), 3.1)
        self.assertGreaterEqual(vistas, 6)


if __name__ == '__main__':
    unittest.main(verbosity=2)
