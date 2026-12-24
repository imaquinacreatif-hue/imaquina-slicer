"""029: «Duplicar» crea un objeto independiente (como «Clonar» de Orca) igual en motor y visor."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_model as M, object_layout as L

FIX = Path(__file__).resolve().parents[2] / 'fixtures' / 'Tres_cuerpos_028.stl'


class Clone(unittest.TestCase):
    def setUp(self): self.d = M.load(FIX)

    def test_objeto_nuevo_con_partes_propias(self):
        c = M.clone_objects(self.d, [{'id': 'k1', 'source': 'root'}])
        self.assertEqual([(p['id'], L.key(p)) for p in c['parts']], [('0', 'root'), ('0#k1', 'root#k1')])
        self.assertEqual(c['parts'][1]['triangles'], c['parts'][0]['triangles'])
        self.assertEqual(c['parts'][1]['cloneOf'], '0')

    def test_duplicado_de_duplicado_y_placa(self):
        c = M.clone_objects(self.d, [{'id': 'k1', 'source': 'root'}, {'id': 'k2', 'source': 'root#k1'}])
        self.assertEqual([L.key(p) for p in c['parts']], ['root', 'root#k1', 'root#k1#k2'])
        if c.get('plates'): self.assertEqual(c['plates'][0]['partIds'], ['0', '0#k1', '0#k1#k2'])

    def test_tras_separar(self):
        s = M.clone_objects(M.split_shells(self.d, {'0': 'objects'}), [{'id': 'k1', 'source': 'root#s2'}])
        self.assertEqual([L.key(p) for p in s['parts']][-1], 'root#s2#k1')

    def test_colocacion_independiente(self):
        c = M.clone_objects(self.d, [{'id': 'k1', 'source': 'root'}])
        out = L.place(c, [270, 270, 270], {'root#k1': {'position': [200, 135, 0]}})
        xs = sorted(round(min(v[0] for v in p['vertices'])) for p in out['parts'])
        self.assertNotEqual(xs[0], xs[1])

    def test_validacion(self):
        for bad in ([{'id': 'k1', 'source': 'nada'}], [{'id': 'x', 'source': 'root'}], [{'id': 'k1', 'source': 'root'}] * 2, {'k1': 'root'}):
            with self.assertRaises(ValueError): M.clone_objects(self.d, bad)
        self.assertIs(M.clone_objects(self.d, None), self.d)


if __name__ == '__main__': unittest.main(verbosity=2)
