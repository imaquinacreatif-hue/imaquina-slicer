"""061: hasta 3 camas por impresora. Cada cama guarda su espacio de trabajo aparte; la cama 1 conserva la clave de antes
(lo guardado con versiones anteriores sigue en su sitio)."""
import hashlib, tempfile, threading, unittest
from pathlib import Path
import project_workspace as pw


class Engines:
    def __init__(self, d): self.directory = Path(d); self.lock = threading.Lock()
    def model(self, project): return {'sourceSha256': 'abc123'}


class Camas(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.e = Engines(self.tmp.name); self.p = {'id': 'printer-x', 'model': 'U1'}

    def tearDown(self): self.tmp.cleanup()

    def test_cama_1_con_la_clave_de_siempre(self):
        old = hashlib.sha256(b'abc123|printer-x').hexdigest()
        self.assertEqual(pw.path_for(self.e, self.p, 'x.3mf').name, old + '.json')
        self.assertEqual(pw.path_for(self.e, self.p, 'x.3mf', '1').name, old + '.json')

    def test_cada_cama_aparte(self):
        names = {pw.path_for(self.e, self.p, 'x.3mf', b).name for b in ('1', '2', '3')}
        self.assertEqual(len(names), 3)

    def test_camas_no_validas(self):
        for b in ('0', '4', 'x', '../1'):
            with self.assertRaises(ValueError): pw.bed_of(b)
        self.assertEqual(pw.bed_of(None), '1'); self.assertEqual(pw.bed_of(2), '2')

    def test_guardar_y_leer_por_cama(self):
        for b, plate in (('1', '1'), ('2', '3')):
            path = pw.write(self.e, self.p, {'project': 'x.3mf', 'bed': b, 'workspace': {'plate': plate}})
        p1 = pw.path_for(self.e, self.p, 'x.3mf', '1'); p2 = pw.path_for(self.e, self.p, 'x.3mf', '2')
        self.assertTrue(p1.exists() and p2.exists())
        self.assertNotEqual(p1.read_text(encoding='utf-8'), p2.read_text(encoding='utf-8'))
        self.assertFalse(pw.path_for(self.e, self.p, 'x.3mf', '3').exists())


if __name__ == '__main__':
    unittest.main()
