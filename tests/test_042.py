"""042: salud de la conexión y consulta común de la U1. Sin red ni impresoras."""
import sys, time, types, unittest
from pathlib import Path
from unittest import mock
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import salud_conexion as sc, printer_palette, avisos

U1 = dict(id='u1', name='lava', model='U1', protocol='moonraker', ip='192.0.2.11', port=7125)
AD = dict(id='ad', name='AD5X', model='AD5X', protocol='flashforge', ip='192.0.2.12', port=8898)


class Juicio(unittest.TestCase):
    def filas(self, valores):
        t = time.time(); return [(t - 20 * i, v) for i, v in enumerate(valores)]

    def test_buena(self):
        self.assertEqual(sc.judge(self.filas([6, 8, 5, 9, 7, 6, 8]))['level'], 'good')

    def test_inestable_por_perdidas_o_lentitud(self):
        h = sc.judge(self.filas([None, 300, None, 290, 20, None, 400, 250])); self.assertEqual((h['level'], h['loss']), ('unstable', 38))
        self.assertEqual(sc.judge(self.filas([300, 290, 250, 400, 310]))['level'], 'unstable')

    def test_caida_y_pocas_medidas(self):
        self.assertEqual(sc.judge(self.filas([None] * 6))['level'], 'down'); self.assertEqual(sc.judge(self.filas([5, 5]))['level'], 'unknown')

    def test_las_viejas_no_cuentan(self):
        t = time.time(); self.assertEqual(sc.judge([(t - 900, None)] * 10 + [(t - i, 5) for i in range(6)])['level'], 'good')

    def test_consejo(self):
        txt = sc.advice(U1, dict(level='unstable', loss=40, ms=290, upload=3.2))
        self.assertIn('lava', txt); self.assertIn('40 %', txt); self.assertIn('3.2 MB', txt); self.assertIn('Fluidd', txt)
        self.assertNotIn('MB por segundo', sc.advice(U1, dict(level='unstable', loss=40, ms=290, upload=.03)))
        self.assertIn('no responde', sc.advice(AD, dict(level='down', loss=100, ms=None)))

    def test_ping_lee_la_respuesta(self):
        salida = types.SimpleNamespace(stdout='Respuesta desde 192.0.2.11: bytes=32 tiempo=23ms TTL=64'.encode())
        with mock.patch('subprocess.run', return_value=salida):
            self.assertEqual(sc.ping('192.0.2.11'), 23)
        with mock.patch('subprocess.run', return_value=types.SimpleNamespace(stdout=b'Tiempo de espera agotado')):
            self.assertIsNone(sc.ping('192.0.2.11'))


class Aviso(unittest.TestCase):
    def setUp(self):
        sc.SAMPLES.clear(); sc.STATE.clear(); sc.LAST_NOTICE.clear(); avisos.RECENT.clear()
        self.b = mock.Mock(); self.b.printers.return_value = [AD]

    def test_avisa_una_vez(self):
        with mock.patch.object(sc, 'ping', return_value=None), mock.patch.object(avisos, 'emit') as emit:
            for _ in range(8): sc.round_(self.b)
            self.assertEqual(sc.view(self.b)['ad']['level'], 'down'); self.assertFalse(emit.called)        # aún no lleva un minuto así
            sc.STATE['ad']['since'] -= 61; sc.round_(self.b); sc.round_(self.b); self.assertEqual(emit.call_count, 1); self.assertEqual(emit.call_args[0][2], 'conexion')

    def test_buena_no_avisa(self):
        with mock.patch.object(sc, 'ping', return_value=6), mock.patch.object(avisos, 'emit') as emit:
            for _ in range(8): sc.round_(self.b)
            self.assertEqual(sc.view(self.b)['ad']['level'], 'good'); self.assertFalse(emit.called)

    def test_mide_lo_que_envia(self):
        n = [0]
        def http(url, key='', timeout=7):
            n[0] += 1; return dict(result=dict(network=dict(lo=dict(tx_bytes=9e12), wlan0=dict(tx_bytes=1e9 + n[0] * 64e6))))
        self.b.http_json = http; sc.UPLOAD.clear(); sc.RATES.clear()
        with mock.patch.object(sc.time, 'time', side_effect=[1000., 1020.]):
            self.assertIsNone(sc.upload_rate(self.b, U1)); self.assertAlmostEqual(sc.upload_rate(self.b, U1), 3.2e6)
        self.b.printers.return_value = [U1]; sc.RATES['u1'] = (time.time(), 3.2e6)
        with mock.patch.object(sc, 'ping', return_value=300):
            for _ in range(6): sc.round_(self.b)
        self.assertEqual(sc.view(self.b)['u1']['upload'], 3.2)


class Consulta(unittest.TestCase):
    def setUp(self):
        self.urls = []; self.b = types.SimpleNamespace(printers=lambda: [U1, AD])
        def http(url, key='', method='GET', payload=None, timeout=7):
            self.urls.append(url); return dict(result=dict(status=dict(print_stats=dict(state='printing'), print_task_config=dict(filament_type=['PLA']), filament_detect=dict(info=[]))))
        self.b.http_json = http; sc.PALETTE.clear()
        self.parche = mock.patch.object(printer_palette, 'read', printer_palette.read); self.parche.start(); sc.install(self.b, workers=False)

    def tearDown(self):
        self.parche.stop()

    def test_la_u1_trae_sus_bobinas_en_la_misma_consulta(self):
        self.b.http_json('http://192.0.2.11:7125/printer/objects/query?print_stats&toolhead', '')
        self.assertTrue(self.urls[-1].endswith('&' + sc.EXTRA)); self.assertIn('u1', sc.PALETTE)
        with mock.patch.object(printer_palette, 'u1_palette', return_value=[dict(slot=1, color='#FF0000')]) as pal:
            r = printer_palette.read(self.b, U1); self.assertTrue(r['available']); pal.assert_called_once()
        self.assertEqual(len(self.urls), 1)          # sin consulta aparte

    def test_otras_impresoras_igual_que_antes(self):
        self.b.http_json('http://192.0.2.12:7125/printer/objects/query?print_stats', ''); self.assertNotIn(sc.EXTRA, self.urls[-1])
        self.b.http_json('http://192.0.2.11:7125/server/files', ''); self.assertNotIn(sc.EXTRA, self.urls[-1])

    def test_sin_datos_recientes_pregunta_como_antes(self):
        sc.PALETTE['u1'] = (time.time() - 60, {}); self.assertIsNone(sc.palette(self.b, U1))


class Escena(unittest.TestCase):
    """La vigilancia de la escena (sin ver la cama): imágenes sintéticas con un cabezal que se mueve."""
    def imagen(self, t, cambio=None):
        import numpy as np, cv2
        im = np.full((360, 640, 3), 70, np.uint8); cv2.rectangle(im, (200, 150), (420, 360), (40, 40, 40), -1)      # la pieza
        cv2.rectangle(im, (100, 200), (140, 360), (150, 150, 150), -1)                                                # la torre
        x = int(320 + 250 * np.sin(t / 7.)); cv2.rectangle(im, (x - 50, 20), (x + 50, 150), (235, 235, 235), -1)       # el cabezal
        if cambio == 'caida':
            cv2.rectangle(im, (100, 200), (140, 360), (70, 70, 70), -1); cv2.rectangle(im, (60, 320), (170, 360), (150, 150, 150), -1)
        elif cambio == 'cinta':
            cv2.rectangle(im, (460, 200), (600, 330), (60, 230, 215), -1)
        im = im.astype(np.int16) + np.random.default_rng(int(t)).integers(-4, 5, im.shape); return np.clip(im, 0, 255).astype(np.uint8)

    def correr(self, cambio=None, luz=None):
        import escena
        s = escena.Scene(started=-escena.WARM); hits = []
        for i in range(240):
            t = i * 4.; im = self.imagen(t, cambio if t >= 480 else None)
            if luz and t >= 480: im = (im * .6).astype('uint8')
            r = s.add(im, t)
            if r: hits.append((t, r))
        return s, hits

    def test_normal_sin_avisos(self):
        self.assertEqual(self.correr()[1], [])

    def test_torre_caida(self):
        s, hits = self.correr('caida'); self.assertTrue(hits); self.assertLess(hits[0][0] - 480, 120)
        x0, y0, x1, y1 = hits[0][1][0]; self.assertLess(x0, 170 / 640); self.assertGreater(y1, 300 / 360)

    def test_cinta(self):
        s, hits = self.correr('cinta'); self.assertTrue(hits); self.assertGreater(hits[0][1][0][0], 400 / 640)

    def test_luz_no_avisa(self):
        self.assertEqual(self.correr(luz=True)[1], [])

    def test_no_es_un_fallo_acepta_lo_de_ahora(self):
        import escena
        s = escena.Scene(started=-escena.WARM); n = 0
        for i in range(400):
            t = i * 4.; r = s.add(self.imagen(t, 'cinta' if t >= 480 else None), t)
            if r and n == 0: s.accept(t); n = 1
            elif r: n += 1
        self.assertEqual(n, 1)                                 # después de aceptarlo no vuelve a avisar por lo mismo

    def test_la_misma_foto_repetida_no_cuenta(self):
        import escena
        s = escena.Scene(started=-escena.WARM); im = self.imagen(0)
        for i in range(120): self.assertIsNone(s.add(im, i * 4.))
        self.assertEqual(len(s.frames), 1)

    def test_conectada_a_la_alerta(self):
        import failure_guard as fg, alerta_ia, numpy as np, cv2
        self.assertIn('changed', alerta_ia.WHY); self.assertIn('changed', fg.TEXT)
        st = dict(job='j', raised=set()); jpeg = cv2.imencode('.jpg', self.imagen(0))[1].tobytes()
        falso = mock.Mock(); falso.add.return_value = ((.1, .5, .3, .9), .05); st['scene'] = falso
        with mock.patch.object(fg, 'alarm') as alarm:
            fg.scene(mock.Mock(), dict(id='x'), 'j', st, jpeg)
        self.assertEqual(alarm.call_args[0][4], 'changed'); self.assertAlmostEqual(alarm.call_args[0][6]['w'], .2)
        st['scene'] = mock.Mock(); item = types.SimpleNamespace(job='j', captureReason='guard-changed')
        with mock.patch.dict(fg.STATE, {'x': st}):
            alerta_ia.relax('x', item, 60)
        st['scene'].accept.assert_called_once()


if __name__ == '__main__':
    unittest.main()
