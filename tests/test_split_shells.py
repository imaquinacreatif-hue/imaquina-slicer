"""028: «Separar» (cuerpos de una malla) igual en el motor que en el visor, y clave de objeto de un STL suelto."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import project_model as M, object_layout as L

FIX = Path(__file__).resolve().parents[2] / 'fixtures' / 'Tres_cuerpos_028.stl'


class Split(unittest.TestCase):
    def setUp(self): self.d = M.load(FIX)

    def test_cuerpos_por_posicion(self):
        p = self.d['parts'][0]
        self.assertEqual(len(M.shell_components(p['triangles'])), 36)  # el STL repite vértices: sin soldar, cada triángulo
        self.assertEqual([len(c) for c in M.shell_components(p['triangles'], p['vertices'])], [12, 12, 12])

    def test_en_objetos_conserva_la_clave_y_la_geometria(self):
        s = M.split_shells(self.d, {'0': 'objects'})
        self.assertEqual([L.key(p) for p in s['parts']], ['root', 'root#s1', 'root#s2'])
        self.assertEqual(sum(len(p['triangles']) for p in s['parts']), 36)
        self.assertEqual(L.bounds(s['parts']), L.bounds(self.d['parts']))
        self.assertEqual(s['plates'][0]['partIds'] if s.get('plates') else None, ['0#s0', '0#s1', '0#s2'] if s.get('plates') else None)

    def test_en_partes_un_objeto(self):
        s = M.split_shells(self.d, {'0': 'parts'})
        self.assertEqual({L.key(p) for p in s['parts']}, {'root'})

    def test_placa_coloca_cada_objeto(self):
        s = M.split_shells(self.d, {'0': 'objects'})
        out = L.place(s, [200, 200, 200], {'root#s2': {'position': [150, 150, 0]}})
        self.assertEqual(len(out['parts']), 3)

    def test_validacion(self):
        for bad in ({'9': 'objects'}, {'0': 'otro'}, ['0']):
            with self.assertRaises(ValueError): M.split_shells(self.d, bad)
        self.assertIs(M.split_shells(self.d, None), self.d)

    def test_clave_stl_igual_que_el_visor(self):
        self.assertEqual(L.key(self.d['parts'][0]), 'root')


if __name__ == '__main__': unittest.main(verbosity=2)
