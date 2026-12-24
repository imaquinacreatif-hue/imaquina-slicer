"""034: reconocer impresoras registradas que cambiaron de dirección (todas las marcas) y no traer datos antiguos sin preguntar."""
import json, os, sqlite3, sys, tempfile, threading, types, unittest
from contextlib import contextmanager
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import network_recovery as recovery
import printer_recognition as pr
import startup_recovery as sr

PROTOCOLS = ('flashforge', 'moonraker', 'creality', 'octoprint', 'prusalink', 'bambu', 'sdcp', 'snapmaker-sacp')
MAC = 'aa:bb:cc:dd:ee:01'


class Puente:
    def __init__(self, machines):
        self.m = machines; self.LOCK = threading.RLock(); self.READINGS = {}; self.DATA = tempfile.mkdtemp()
        self.LOOP = types.SimpleNamespace(is_running=lambda: False)

    def printers(self): return [dict(p) for p in self.m]
    def printer(self, pid): return next((dict(p) for p in self.m if p['id'] == pid), None)

    @contextmanager
    def connect(self): yield None

    def write(self, c, kind, p): self.m[:] = [p if x['id'] == p['id'] else x for x in self.m]


def maquina(protocol, **k):
    p = dict(id='p1', name='Mía', brand='Marca', model='Modelo X', protocol=protocol, ip='192.168.0.30', port=80, serial='S1' if protocol == 'flashforge' else '', code='c', catalogId='cat-x')
    p['networkIdentityMac'] = MAC; p['networkIdentityProfile'] = recovery.anchor_profile(p)
    return {**p, **k}


class Reconocer(unittest.TestCase):
    def setUp(self):
        self.old = (recovery.neighbors, recovery.verify)
        recovery.neighbors = lambda strict=False: [dict(ip='192.168.0.191', mac=MAC)]
        recovery.verify = lambda b, p, ip: True

    def tearDown(self): recovery.neighbors, recovery.verify = self.old

    def test_direccion_nueva_en_todas_las_marcas(self):
        for proto in PROTOCOLS:
            with self.subTest(proto):
                b = Puente([maquina(proto)])
                row = dict(ip='192.168.0.191', port=80, protocol=proto, name='Encontrada', **({'serial': 'S1'} if proto == 'flashforge' else {}))
                pr.annotate(b, [row])
                self.assertEqual(row['registered']['state'], 'updated')
                self.assertEqual(b.m[0]['ip'], '192.168.0.191')
                self.assertIn('ya registrada: Mía', row['name'])

    def test_sin_comprobar_no_cambia_y_se_confirma(self):
        recovery.verify = lambda b, p, ip: False
        for proto in PROTOCOLS:
            b = Puente([maquina(proto)]); row = dict(ip='192.168.0.191', port=80, protocol=proto, name='E')
            pr.annotate(b, [row])
            self.assertEqual((row['registered']['state'], b.m[0]['ip']), ('confirm', '192.168.0.30'))

    def test_solo_parecida_se_pregunta(self):
        recovery.neighbors = lambda strict=False: []
        b = Puente([maquina('moonraker', networkIdentityMac=None)]); row = dict(ip='192.168.0.191', port=80, protocol='moonraker', name='E', catalogId='cat-x')
        pr.annotate(b, [row]); self.assertEqual((row['registered']['state'], b.m[0]['ip']), ('maybe', '192.168.0.30'))
        b.READINGS['p1'] = dict(ok=True); row = dict(ip='192.168.0.191', port=80, protocol='moonraker', name='E', catalogId='cat-x')
        pr.annotate(b, [row]); self.assertNotIn('registered', row)  # la registrada responde: es otra

    def test_otra_impresora_con_la_direccion_antigua(self):
        recovery.neighbors = lambda strict=False: [dict(ip='192.168.0.30', mac='aa:bb:cc:dd:ee:99')]
        b = Puente([maquina('flashforge')]); row = dict(ip='192.168.0.30', port=8898, protocol='flashforge', serial='OTRA', name='E')
        pr.annotate(b, [row]); self.assertNotIn('registered', row)

    def test_misma_direccion(self):
        recovery.neighbors = lambda strict=False: []
        b = Puente([maquina('creality')]); row = dict(ip='192.168.0.30', port=9999, protocol='creality', name='E')
        pr.annotate(b, [row]); self.assertEqual(row['registered']['state'], 'here')


class Anteriores(unittest.TestCase):
    def test_nunca_se_traen_sin_preguntar(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            t = Path(t); old = os.environ.get('LOCALAPPDATA'); os.environ['LOCALAPPDATA'] = str(t)
            try:
                src = t / 'ImaquinaPrint/datos'; src.mkdir(parents=True); (src / 'calibracion.json').write_text('{}')
                c = sqlite3.connect(src / 'taller.sqlite3'); c.execute('CREATE TABLE records(id TEXT PRIMARY KEY,kind TEXT,data TEXT)')
                c.execute('INSERT INTO records VALUES(?,?,?)', ('p1', 'printer', json.dumps(dict(id='p1', name='U1')))); c.commit(); c.close()
                dst = t / 'ImaquinaSlicer/datos'
                sr.ensure_import(dst)
                self.assertFalse((dst / 'taller.sqlite3').exists())
                self.assertEqual(sr.legacy_printers(dst), ['U1'])
                b = types.SimpleNamespace(DATA=dst, LOCK=threading.RLock(), connect=lambda: sqlite3.connect(dst / 'taller.sqlite3'))
                c = b.connect(); c.execute('CREATE TABLE records(id TEXT PRIMARY KEY,kind TEXT,data TEXT)'); c.commit(); c.close()
                sr.bring_legacy(b)
                self.assertEqual([r[0] for r in sr._records(dst / 'taller.sqlite3')], ['p1'])
                self.assertTrue((dst / 'calibracion.json').exists() and (src / 'taller.sqlite3').exists() and (src / 'calibracion.json').exists())
                self.assertEqual(sr.legacy_printers(dst), [])
            finally:
                os.environ['LOCALAPPDATA'] = old


if __name__ == '__main__':
    unittest.main()
