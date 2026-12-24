"""036: la vigilancia encuentra la cama sin esquinas, detecta piezas sueltas y no da falsas alarmas (imágenes simuladas)."""
import sys, time, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import cv2, numpy as np
import bed_tracker as bt, failure_guard as fg

W, H = 640, 480
BED = (220, 220)
CORNERS = [[.25, .93], [1.09, .40], [.62, .165], [.06, .26]]
rng = np.random.default_rng(3)
TEX = cv2.GaussianBlur(rng.normal(0, 14, (460, 460, 3)).astype(np.float32), (0, 0), 1.2) + (95, 112, 128)
NOISE = cv2.GaussianBlur(rng.normal(0, 60, (H, W, 3)).astype(np.float32), (0, 0), 6)


def base():
    import layer_geometry
    return np.diag([W, H, 1.]) @ layer_geometry.homography(CORNERS, BED)


H0 = base(); UP = bt.vertical(H0, (H, W))[0]


def matrix(tz):
    M = H0.copy(); M[:, 2] += tz * UP
    return M


def scene(tz=0., boxes=(), head=None, gain=1., color=(20, 20, 20), seed=0):
    """La cama, con piezas (x0,y0,x1,y1,z) y el cabezal tapando lo que quiera."""
    img = np.full((H, W, 3), (70, 66, 60), np.float32) + NOISE; M = matrix(tz)
    S = np.array([[220 / 460, 0, 0], [0, 220 / 460, 0], [0, 0, 1.]])
    warp = cv2.warpPerspective(TEX, M @ S, (W, H)); mask = cv2.warpPerspective(np.full((460, 460), 255, np.uint8), M @ S, (W, H)) > 0
    img[mask] = warp[mask]
    for x0, y0, x1, y1, z in boxes:
        for k in range(0, int(z * 2) + 1):
            q = np.array([[x0, y0, 1], [x1, y0, 1], [x1, y1, 1], [x0, y1, 1]], float) @ M.T + (k / 2) * UP
            cv2.fillPoly(img, [np.int32(q[:, :2] / q[:, 2:])], tuple(float(c) + 8 * (k % 2) for c in color))
    if head:
        cv2.rectangle(img, (head[0], head[1]), (head[0] + 110, head[1] + 90), (200, 205, 210), -1)
    img = img * gain + np.random.default_rng(seed).normal(0, 3, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def block(x0, y0, x1, y1, n=60, h=.4):
    rows = []
    for i in range(n):
        z = h * (i + 1); s = [(x0, y, x1, y, z) for y in np.arange(y0, y1 + .1, 2.)] + [(x0, y0, x0, y1, z), (x1, y0, x1, y1, z)]
        rows.append(dict(layer=i + 1, z=z, height=h, segments=np.array(s, np.float32)))
    return rows


def merge(a, b):
    return [dict(p, segments=np.vstack((p['segments'], q['segments']))) for p, q in zip(a, b)]


HEADS = [(260, 20), (330, 60), (200, 40), (300, 110), (380, 50), (150, 70), (290, 30), (350, 90)]


class Run:
    def __init__(self, layers, turn=0):
        self.t = bt.Tracker(scene(), CORNERS, BED); self.p = fg.Piece(self.t, layers); self.n = 0; self.seen = []

    def go(self, ticks, completed, **kw):
        out = None; first = completed if callable(completed) else (lambda i: completed)
        for i in range(ticks):
            self.n += 1; img = scene(head=HEADS[self.n % 8], seed=self.n, **{k: (v(i) if callable(v) else v) for k, v in kw.items()})
            pose, score = self.t.locate(img)
            if pose is None or not self.p.add(img, pose):
                out = 'searching'
            else:
                out, box = self.p.step(first(i)); self.box = box
            self.seen.append(out)
        return out


PIEZA = (80, 70, 140, 130)


class Cama(unittest.TestCase):
    def setUp(self):
        self.t = bt.Tracker(scene(), CORNERS, BED)

    def test_cama_mas_baja_y_esquinas_tapadas(self):
        for tz in (-30, -12, 9, 24):
            self.t.pose = None
            pose, score = self.t.locate(scene(tz, head=(330, 40)))
            self.assertIsNotNone(pose, (tz, score)); q = np.array([[x, y, 1] for x in (20, 200) for y in (20, 200)], float); f = lambda M: (q @ M.T)[:, :2] / (q @ M.T)[:, 2:]
            self.assertLess(np.abs(f(self.t.matrix(pose)) - f(matrix(tz))).max(), 8, (tz, pose))

    def test_sin_cama_no_inventa(self):
        pose, score = self.t.locate(np.clip(NOISE + 90, 0, 255).astype(np.uint8)); self.assertIsNone(pose, score)

    def test_otro_tamano(self):
        self.assertEqual(self.t.locate(np.zeros((360, 640, 3), np.uint8))[0], None)


class Piezas(unittest.TestCase):
    def test_impresion_normal_sin_avisos(self):
        r = Run(block(*PIEZA)); r.go(8, 1, boxes=[(*PIEZA, .4)])
        for c in range(4, 56, 2):
            r.go(2, c, boxes=[(*PIEZA, c * .4)], tz=-c * .1)
        self.assertTrue(r.p.healthy); self.assertEqual(r.seen[-1], 'watching'); self.assertFalse(set(r.seen) & {'lost', 'stray', 'missing', 'stalled'}, r.seen)

    def sana(self, layers=None, boxes=None):
        r = Run(layers or block(*PIEZA)); r.go(8, 1, boxes=[(*b, .4) for b in (boxes or [PIEZA])]); r.go(16, 12, boxes=[(*b, 4.8) for b in (boxes or [PIEZA])])
        self.assertTrue(r.p.healthy, r.seen); r.p.since -= fg.WARM + 1; return r      # 041: ya lleva un rato comparando bien

    def test_pieza_suelta_y_desplazada(self):
        r = self.sana(); out = [r.go(1, 13, boxes=[(150, 150, 205, 205, 5)]) for _ in range(26)]
        self.assertIn('lost', out); self.assertLess(out.index('lost'), 16)

    def test_una_de_dos_piezas(self):
        a, b = (40, 60, 85, 105), (130, 60, 175, 105); r = self.sana(merge(block(*a), block(*b)), [a, b])
        out = [r.go(1, 13, boxes=[(*a, 5.2)]) for _ in range(26)]; self.assertIn('lost', out)

    def test_plastico_fuera(self):
        r = self.sana(); out = [r.go(1, 13, boxes=[(*PIEZA, 5), (20, 170, 60, 200, 2)]) for _ in range(26)]
        self.assertIn('stray', out); self.assertNotIn('lost', out)

    def test_no_crece(self):
        r = self.sana(block(*PIEZA, n=160)); out = []
        for c in range(13, 120, 3):
            out.append(r.go(1, c, boxes=[(*PIEZA, 5.2)]))
        self.assertIn('stalled', out); self.assertNotIn('lost', out)

    def test_nunca_estuvo_en_su_sitio(self):
        r = Run(block(*PIEZA)); r.go(8, 1); out = [r.go(1, 14, boxes=[(165, 160, 210, 205, 4)]) for _ in range(26)]
        self.assertIn('missing', out); self.assertNotIn('lost', out)

    def test_luz_distinta_no_avisa(self):
        r = self.sana(); out = [r.go(1, 13, boxes=[(*PIEZA, 5)], gain=.72) for _ in range(24)]
        self.assertFalse(set(out) & {'lost', 'stray', 'stalled', 'missing'}, out)

    def test_calibracion_girada(self):
        a = (20, 60, 70, 180); real = (fg.Piece(bt.Tracker(scene(), CORNERS, BED), block(*a)))._turned(np.array([[a[0], a[1]], [a[2], a[3]]], float), 1)
        x0, y0 = real.min(0); x1, y1 = real.max(0); box = (x0, y0, x1, y1)
        r = Run(block(*a)); out = [r.go(1, 1, boxes=[(*box, .4)]) for _ in range(8)] + [r.go(1, 16, boxes=[(*box, 6)]) for _ in range(26)]
        self.assertFalse(set(out) & {'lost', 'stalled', 'stray'}, out)


class Redes(unittest.TestCase):
    def test_insistencia(self):
        now = time.time(); s = {}
        for i in range(4):
            self.assertIsNone(fg.neural(s, dict(confidence=.6, timestamp=(now - 10 + i) * 1000), {}, now))
        self.assertEqual(fg.neural(s, dict(confidence=.6, timestamp=now * 1000), {}, now), 'pause')

    def test_una_sola_vez_no(self):
        now = time.time(); s = {}
        for i in range(8):
            out = fg.neural(s, dict(confidence=.9 if i == 3 else .01, timestamp=(now - 10 + i) * 1000), {}, now)
        self.assertIsNone(out)

    def test_segunda_red(self):
        now = time.time(); s = {}
        for i in range(8):
            out = fg.neural(s, {}, dict(timestamp=(now - 10 + i) * 1000, detections=[dict(label='spaghetti', confidence=.7), dict(label='normal', confidence=.9)]), now)
        self.assertEqual(out, 'notice')


class Conectada(unittest.TestCase):
    def test_de_la_camara_al_aviso(self):
        """Todo el camino, con una impresora inventada: cámara → pieza suelta → alerta con foto, y las miradas siguientes confirman que sigue ahí."""
        import tempfile
        from unittest import mock
        import avisos, camera, vision
        with tempfile.TemporaryDirectory() as d, mock.patch.object(fg, 'WARM', 0.):      # 041: sin esperar los 10 minutos
            data = Path(d); (data / 'camera_profiles').mkdir(); (data / 'modelos').mkdir(); jpg = lambda im: cv2.imencode('.jpg', im, [1, 92])[1].tobytes()
            (data / 'camera_profiles' / 'p.jpg').write_bytes(jpg(scene())); rows = ['G90', 'M83']
            for l in block(*PIEZA):
                rows += [';LAYER_CHANGE', ';Z:%.2f' % l['z'], 'G1 Z%.2f' % l['z']]
                for x0, y0, x1, y1, z in l['segments']:
                    rows += ['G0 X%.2f Y%.2f' % (x0, y0), 'G1 X%.2f Y%.2f E1' % (x1, y1)]
            (data / 'modelos' / 'p.gcode').write_text('\n'.join(rows)); b = mock.Mock(); b.DATA = data; b.READINGS = {}
            p = dict(id='p', name='Prueba', visionEnabled=True, layerCameraCalibration=dict(id='c', corners=CORNERS, bedSize=list(BED), projective=None, vertical=[0, 0], metricHeight=False))
            b.gcode_info.return_value = dict(jobId='j', jobFilename='f', updated=1); now = [time.time()]; frame = {}
            fg.STATE.clear(); fg.STATUS.clear(); vision.INCIDENTS.clear(); avisos.RECENT.clear()
            with mock.patch.object(camera, 'hub'), mock.patch.object(camera, 'snapshot_with_timestamp', lambda h: (frame['jpeg'], now[0])), mock.patch('vision_regions.effective', lambda *a: []):
                def ver(n, layer, boxes):
                    for i in range(n):
                        now[0] = time.time() + i * .001; frame['jpeg'] = jpg(scene(boxes=boxes, head=HEADS[i % 8], seed=i)); fg.look(b, p, 'j', dict(filename='f', layer=layer, layers=60)); time.sleep(.01)
                ver(8, 2, [(*PIEZA, .4)]); ver(14, 13, [(*PIEZA, 4.8)]); self.assertEqual(fg.STATUS['p']['status'], 'watching', fg.STATUS); self.assertFalse(vision.INCIDENTS)
                ver(16, 14, [(150, 150, 205, 205, 5)]); self.assertFalse(vision.INCIDENTS); self.assertIn('recheck', fg.STATE['p'])      # 037: primero solo avisa
                fg.STATE['p']['recheck']['at'] -= 6; ver(8, 14, [(150, 150, 205, 205, 5)]); item = vision.INCIDENTS.get('p'); self.assertIsNotNone(item, fg.STATUS)
                self.assertEqual((item.job, item.captureNote), ('j', fg.TEXT['lost'])); self.assertTrue(item.capture.startswith('data:image/jpeg')); self.assertFalse(item.tick(item.started + 16)); n = len(item.votes); ver(4, 14, [(150, 150, 205, 205, 5)]); self.assertGreater(len(item.votes), n); self.assertTrue(all(v for _, v in item.votes))
                w = avisos.Watcher(); w.incidents = set(); b.printers.return_value = [p]; item.status = 'alerting'; w.tick(b); w.tick(b)
                self.assertEqual([(r['kind'], r['text']) for r in avisos.RECENT], [('ia', 'Posible fallo de: pieza suelta de la cama. Una pieza que ya se veía en su sitio dejó de estar ahí.')])
                vision.INCIDENTS.clear(); item2 = fg.look(b, p, 'j', dict(filename='otro', layer=14, layers=60)); now[0] += 1; fg.look(b, p, 'j', dict(filename='otro', layer=14, layers=60)); self.assertEqual(fg.STATUS['p']['status'], 'nogcode')
            vision.INCIDENTS.clear()


if __name__ == '__main__':
    unittest.main(verbosity=2)
