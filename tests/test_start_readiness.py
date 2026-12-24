"""Disponibilidad para iniciar (024): Klipper listo tras imprimir, cancelar o fallar; motivos concretos. Sin red."""
import sys, time, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'monitor_core'))
import print_transport as T


class B:
    def __init__(self, reading=None): self.READINGS = {'u1': reading} if reading is not None else {}


U1 = dict(id='u1', name='U1', protocol='moonraker', ip='192.0.2.11', port=7125)
AD5X = dict(id='u1', name='AD5X', protocol='flashforge', ip='192.0.2.12')
now = lambda: int(time.time() * 1000)


class Readiness(unittest.TestCase):
    def tearDown(self): T.moonraker_state = ORIGINAL

    def fake(self, wh, ps):
        T.moonraker_state = lambda p, timeout=3: (wh, ps)

    def test_klipper_listo_tras_cancelar_o_error(self):
        for st in ('standby', 'complete', 'cancelled', 'error'):
            self.fake({'state': 'ready'}, {'state': st})
            self.assertIsNone(T.start_readiness(B({'ok': True, 'timestamp': 0, 'status': st}), U1), st)

    def test_consulta_directa_no_depende_de_la_lectura_del_monitor(self):
        self.fake({'state': 'ready'}, {'state': 'standby'})
        self.assertIsNone(T.start_readiness(B(), U1))

    def test_imprimiendo_o_klipper_no_listo_bloquea_con_motivo(self):
        self.fake({'state': 'ready'}, {'state': 'printing'})
        self.assertIn('imprimiendo', T.start_readiness(B(), U1))
        self.fake({'state': 'shutdown', 'state_message': 'MCU error'}, {'state': 'standby'})
        self.assertIn('shutdown', T.start_readiness(B(), U1))

    def test_sin_respuesta_directa_usa_la_lectura_y_explica(self):
        def falla(p, timeout=3): raise OSError('sin red')
        T.moonraker_state = falla
        self.assertIsNone(T.start_readiness(B({'ok': True, 'timestamp': now(), 'status': 'cancelled'}), U1))
        self.assertIn('tiene', T.start_readiness(B({'ok': True, 'timestamp': now() - 60000, 'status': 'idle'}), U1))
        self.assertIn('falló', T.start_readiness(B({'ok': False, 'error': 'timeout', 'timestamp': now()}), U1))
        self.assertIn('Aún no hay lectura', T.start_readiness(B(), U1))

    def test_otros_protocolos_por_lectura(self):
        self.assertIsNone(T.start_readiness(B({'ok': True, 'timestamp': now(), 'status': 'ready'}), AD5X))
        self.assertIn('imprimiendo', T.start_readiness(B({'ok': True, 'timestamp': now(), 'status': 'printing'}), AD5X))


class MoonrakerLocal(unittest.TestCase):
    """Moonraker simulado en 127.0.0.1 (no es una impresora): consulta HTTP real, subida e inicio en orden."""
    def test_cancelada_klipper_listo_permite_iniciar_y_ordena_consulta_subida_inicio(self):
        import http.server, json, tempfile, threading
        import fleet_transport
        calls = []
        estado = {'webhooks': {'state': 'ready'}, 'print_stats': {'state': 'cancelled', 'filename': 'anterior.gcode'}}
        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def reply(self, obj):
                b = json.dumps(obj).encode(); self.send_response(200); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
            def do_GET(self):
                calls.append(('GET', self.path)); self.reply({'result': {'status': estado}})
            def do_POST(self):
                n = int(self.headers.get('Content-Length') or 0); body = self.rfile.read(n); calls.append(('POST', self.path))
                if self.path.startswith('/server/files/upload'):
                    name = body.split(b'filename="')[1].split(b'"')[0].decode(); self.reply({'result': {'item': {'path': name}}})
                else: self.reply({'result': 'ok'})
        srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
        original_ip = fleet_transport.ip; fleet_transport.ip = lambda v: str(v)
        try:
            printer = dict(id='u1', name='U1', protocol='moonraker', ip='127.0.0.1', port=srv.server_address[1])
            self.assertIsNone(T.start_readiness(B({'ok': True, 'timestamp': 0, 'status': 'cancelled'}), printer))
            estado['print_stats']['state'] = 'printing'
            self.assertIn('imprimiendo', T.start_readiness(B(), printer))
            estado['print_stats']['state'] = 'cancelled'
            with tempfile.TemporaryDirectory() as d:
                f = Path(d) / 'x.gcode'; f.write_bytes(b'G28 ; prueba')
                def check():
                    r = T.start_readiness(B(), printer)
                    if r: raise ValueError(r)
                res = T.transfer(printer, f, 'Imaquina_prueba.gcode', True, {}, check)
            self.assertEqual(res['status'], 'start-requested')
            orden = [c[1].split('?')[0] for c in calls]
            self.assertEqual(orden[-3:], ['/server/files/upload', '/printer/objects/query', '/printer/print/start'])
        finally:
            fleet_transport.ip = original_ip; srv.shutdown()


ORIGINAL = T.moonraker_state
if __name__ == '__main__':
    unittest.main()
