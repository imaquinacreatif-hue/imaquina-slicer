"""047: cámara sin cola de vídeo (la imagen más reciente, una tras otra) para la U1 y cualquier impresora Moonraker; si la foto no
responde, el lector original de transmisión continua. Cámara falsa en 127.0.0.1: no se toca ninguna impresora."""
import http.server, sys, threading, time, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import u1_camera

JPEG = lambda n: b'\xff\xd8' + n.to_bytes(4, 'big') + b'\x00' * 2000 + b'\xff\xd9'


class Camara(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    snapshot = True; count = 0; stream_hits = 0; connections = set()
    def log_message(self, *a): pass
    def do_GET(self):
        type(self).connections.add(self.client_address)
        if '/stream' in self.path or 'action=stream' in self.path:
            type(self).stream_hits += 1
            self.send_response(200); self.send_header('Content-Type', 'multipart/x-mixed-replace; boundary=b'); self.send_header('Connection', 'close'); self.end_headers()
            try:
                for i in range(40):
                    f = JPEG(10000 + i); self.wfile.write(b'--b\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n' % len(f) + f + b'\r\n'); self.wfile.flush(); time.sleep(.02)
            except OSError: pass
            self.close_connection = True; return
        if not type(self).snapshot:
            self.send_response(404); self.send_header('Content-Length', '0'); self.end_headers(); return
        type(self).count += 1; body = JPEG(type(self).count)
        self.send_response(200); self.send_header('Content-Type', 'image/jpeg'); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)


class Hub:
    def __init__(self, p):
        self.p = p; self.stopped = threading.Event(); self.used = time.monotonic(); self.frame = None; self.updated = 0; self.response = None; self.message = ''
        self.condition = threading.Condition()


class Prueba(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Camara); cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()
    def setUp(self): Camara.snapshot = True; Camara.count = 0; Camara.stream_hits = 0; Camara.connections = set()

    def test_direcciones_de_foto(self):
        ip = '127.0.0.1'
        f = lambda url: u1_camera.latest_snapshots(dict(ip=ip, camera=url))
        self.assertEqual(f(f'http://{ip}:8080/?action=stream'), [f'http://{ip}:8080/?action=snapshot'])
        self.assertEqual(f(f'http://{ip}/webcam/stream.mjpg'), [f'http://{ip}/webcam/snapshot.jpg'])
        self.assertEqual(f(f'http://{ip}/webcam/stream'), [f'http://{ip}/webcam/snapshot'])
        self.assertEqual(f('http://192.0.2.99/webcam/stream.mjpg'), [])            # otra máquina: nunca
        self.assertEqual(f(f'http://u:c@{ip}/webcam/stream.mjpg'), [])             # credenciales en la dirección: nunca
        self.assertEqual(f(f'http://{ip}/webcam/webrtc'), [])

    def test_imagen_mas_reciente_sin_cola(self):
        hub = Hub(dict(ip='127.0.0.1')); got = []
        def receive(frame, kind, url): got.append((frame, time.time())); hub.frame = frame
        stop_at = time.monotonic() + 1.5
        n = u1_camera.pull_latest(hub, f'http://127.0.0.1:{self.port}/webcam/snapshot.jpg', 15, hub.p, lambda: time.monotonic() < stop_at, receive, 'x')
        self.assertGreaterEqual(n, 15); self.assertLessEqual(n, 25)                # como mucho 15 por segundo
        self.assertEqual(len({g[0] for g in got}), len(got))                        # cada una es nueva
        self.assertEqual(len(Camara.connections), 1)                                # una sola conexión que se mantiene

    def test_sin_foto_vuelve_a_la_transmision(self):
        import moonraker_camera as mc
        u1_camera.install_moonraker(); Camara.snapshot = False
        p = dict(id='p', ip='127.0.0.1', port=7125, camera=f'http://127.0.0.1:{self.port}/webcam/stream.mjpg', model='Otro', brand='Otra')
        hub = mc.MoonrakerCameraHub.__new__(mc.MoonrakerCameraHub)
        hub.p = p; hub.stopped = threading.Event(); hub.used = time.monotonic(); hub.frame = None; hub.updated = 0; hub.response = None; hub.message = ''; hub.condition = threading.Condition(); hub.lastActivation = 0
        t = threading.Thread(target=hub.run, daemon=True); t.start()
        deadline = time.time() + 6
        while time.time() < deadline and not (hub.frame and hub.frame[2:6] >= (10000).to_bytes(4, 'big')): time.sleep(.05)
        hub.stopped.set(); t.join(5)
        self.assertGreaterEqual(Camara.stream_hits, 1); self.assertEqual(getattr(hub, 'sourceKind', None), 'multipart')

    def test_moonraker_usa_la_foto_si_responde(self):
        import moonraker_camera as mc
        u1_camera.install_moonraker()
        p = dict(id='p', ip='127.0.0.1', port=7125, camera=f'http://127.0.0.1:{self.port}/webcam/stream.mjpg', model='Otro', brand='Otra')
        hub = mc.MoonrakerCameraHub.__new__(mc.MoonrakerCameraHub)
        hub.p = p; hub.stopped = threading.Event(); hub.used = time.monotonic(); hub.frame = None; hub.updated = 0; hub.response = None; hub.message = ''; hub.condition = threading.Condition(); hub.lastActivation = 0
        t = threading.Thread(target=hub.run, daemon=True); t.start(); time.sleep(1.2); hub.stopped.set(); t.join(5)
        self.assertEqual(Camara.stream_hits, 0); self.assertGreaterEqual(Camara.count, 8); self.assertEqual(hub.sourceKind, 'snapshot-fallback')


if __name__ == '__main__':
    unittest.main()
