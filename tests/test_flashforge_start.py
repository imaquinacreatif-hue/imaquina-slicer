"""027: AD5X inicia la impresión como OrcaSlicer y Flash Studio («printNow» en la misma subida).

Antes: subida con printNow=false, búsqueda del archivo en /gcodeList y, como la AD5X no lo mostraba igual, el envío
quedaba «No se confirmó el envío … Posible E0029» y nunca se pedía el inicio. Sin red: la impresora está simulada."""
import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1])); sys.path.insert(1, str(Path(__file__).resolve().parents[1] / 'monitor_core'))
import print_transport as T

AD5X = dict(id='ad5x', name='AD5X', protocol='flashforge', model='Flashforge AD5X', ip='192.0.2.12', serial='SN1', code='abcd')
C5 = dict(AD5X, id='c5', name='Creator 5 Pro', model='Flashforge Creator 5 Pro')
REPORT = {'activeSlots': [1, 2], 'singleExtruderMultiMaterial': True, 'colors': ['#FFFFFF', '#000000'], 'mapping': {}}


class FakeFlashforge:
    """Graba lo que se pide. /gcodeList devuelve los archivos que indique la prueba (la AD5X real no listó el nuestro)."""
    def __init__(self, listed):
        self.listed = listed; self.uploads = []; self.calls = []

    def upload(self, base, path, name, headers, callback):
        self.uploads.append(dict(name=name, headers=dict(headers))); return {'code': 0, 'message': 'Success'}

    def request(self, url, headers=None, data=None, method=None):
        self.calls.append(url.rsplit('/', 1)[-1])
        if url.endswith('/gcodeList'):
            return {'code': 0, 'gcodeList': list(self.listed), 'gcodeListDetail': [{'gcodeFileName': n} for n in self.listed]}
        if url.endswith('/printGcode'): return {'code': 0}
        return {'code': 0}


class Start(unittest.TestCase):
    def setUp(self):
        self.orig = (T.ff_upload, T.request, T.flashforge_mappings, T.time.sleep)
        self.file = Path(tempfile.mkdtemp()) / 'pkg.3mf'; self.file.write_bytes(b'PK' + b'0' * 100)
        T.flashforge_mappings = lambda report: []
        T.time.sleep = lambda s: None

    def tearDown(self):
        T.ff_upload, T.request, T.flashforge_mappings, T.time.sleep = self.orig

    def use(self, fake):
        T.ff_upload = fake.upload; T.request = fake.request

    def test_ad5x_inicia_con_printnow_aunque_no_aparezca_en_la_lista(self):
        fake = FakeFlashforge(listed=['otra_pieza.3mf']); self.use(fake); checked = []
        r = T.transfer(AD5X, self.file, 'Imaquina_abc.3mf', start=True, report=REPORT, before_start=lambda: checked.append(1))
        self.assertEqual(fake.uploads[0]['headers']['printNow'], 'true')
        self.assertEqual(r['status'], 'start-requested'); self.assertEqual(r['startMode'], 'printNow')
        self.assertNotIn('printGcode', fake.calls)  # una sola orden: la de la subida
        self.assertEqual(checked, [1])  # se comprueba que la impresora esté libre antes de subir con inicio
        self.assertEqual(r['listed'], ['otra_pieza.3mf'])  # lo que lista la impresora queda para diagnóstico

    def test_ad5x_impresora_ocupada_no_sube_con_inicio(self):
        fake = FakeFlashforge(listed=[]); self.use(fake)
        def busy(): raise ValueError('AD5X está imprimiendo')
        with self.assertRaises(ValueError): T.transfer(AD5X, self.file, 'Imaquina_abc.3mf', start=True, report=REPORT, before_start=busy)
        self.assertEqual(fake.uploads, [])

    def test_ad5x_solo_guardar_no_inicia_y_no_queda_incierto(self):
        fake = FakeFlashforge(listed=[]); self.use(fake)
        r = T.transfer(AD5X, self.file, 'Imaquina_abc.3mf', start=False, report=REPORT)
        self.assertEqual(fake.uploads[0]['headers']['printNow'], 'false'); self.assertNotIn('printGcode', fake.calls)
        self.assertEqual(r['status'], 'uploaded'); self.assertFalse(r['verifiedOnPrinter'])

    def test_lista_con_ruta_mayusculas_o_sin_extension(self):
        for listed in (['/data/IMAQUINA_ABC.3MF'], ['Imaquina_abc.gcode'], ['Imaquina%5Fabc.3mf']):
            fake = FakeFlashforge(listed=listed); self.use(fake)
            r = T.transfer(AD5X, self.file, 'Imaquina_abc.3mf', start=False, report=REPORT)
            self.assertTrue(r['verifiedOnPrinter'], listed)

    def test_creator5_sigue_comprobando_antes_de_printgcode(self):
        fake = FakeFlashforge(listed=[]); self.use(fake)
        with self.assertRaises(ValueError): T.transfer(C5, self.file, 'Imaquina_abc.3mf', start=True, report=REPORT, before_start=lambda: None)
        self.assertEqual(fake.uploads[0]['headers']['printNow'], 'false'); self.assertNotIn('printGcode', fake.calls)
        fake = FakeFlashforge(listed=['Imaquina_abc.3mf']); self.use(fake)
        r = T.transfer(C5, self.file, 'Imaquina_abc.3mf', start=True, report=REPORT, before_start=lambda: None)
        self.assertEqual(r['status'], 'start-requested'); self.assertIn('printGcode', fake.calls)


class Reconcile(unittest.TestCase):
    def test_calentando_con_el_archivo_cuenta_como_iniciado(self):
        import threading, time as t
        job = dict(id='j', printer='ad5x', gcode=str(Path(tempfile.mkdtemp()) / 'plate.gcode'), transfer=dict(status='start-requested', requestedStart=True, requestedAt=int(t.time() * 1000) - 1000, remote='Imaquina_abc.3mf'))
        eng = type('E', (), {'lock': threading.RLock(), 'jobs': {'j': job}})()
        b = type('B', (), {'READINGS': {'ad5x': {'ok': True, 'timestamp': int(t.time() * 1000), 'status': 'heating', 'filename': 'Imaquina_abc.3mf'}}})()
        T.reconcile(eng, b)
        self.assertEqual(job['transfer']['status'], 'started')


if __name__ == '__main__': unittest.main(verbosity=2)
