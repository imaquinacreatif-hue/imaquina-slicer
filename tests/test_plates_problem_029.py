"""029: placas añadidas (assign_plates) y ubicación de errores del motor (locate_problem)."""
import json, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engines, project_model


def modelo():
    part = lambda pid, x, grp: dict(id=pid, name=pid, plate='1', group=grp, printable=True, slot=1,
                                    vertices=[[x, 0, 0], [x + 10, 10, 10]], triangles=[[0, 1, 0]])
    return dict(plates=[dict(id='1', name='Placa 1', partIds=['a', 'b'], bounds=[[0, 0, 0], [50, 10, 10]])],
                parts=[part('a', 0, 'g1'), part('b', 30, 'g2')])


class Placas(unittest.TestCase):
    def test_sin_cambios(self):
        m = modelo(); self.assertEqual(project_model.assign_plates(m, None, None), m)

    def test_mover_a_placa_nueva(self):
        out = project_model.assign_plates(modelo(), [dict(id='n1', name='Placa 2')], {'g2': 'n1'})
        self.assertEqual([p['id'] for p in out['plates']], ['1', 'n1'])
        self.assertEqual({pl['id']: pl['partIds'] for pl in out['plates']}, {'1': ['a'], 'n1': ['b']})
        self.assertEqual({p['id']: p['plate'] for p in out['parts']}, {'a': '1', 'b': 'n1'})
        self.assertEqual(out['plates'][1]['bounds'], [[30, 0, 0], [40, 10, 10]])

    def test_rechaza_ids_invalidos(self):
        with self.assertRaises(ValueError):
            project_model.assign_plates(modelo(), [dict(id='../x', name='x')], {})
        with self.assertRaises(ValueError):
            project_model.assign_plates(modelo(), [], {'g2': 'n9'})


class Problema(unittest.TestCase):
    def carpeta(self, texto):
        d = Path(tempfile.mkdtemp()); (d / '00000.log').write_text(texto, encoding='utf8'); return d

    def test_conflicto(self):
        d = self.carpeta('[error] Conflicts of gcode paths have been found at layer 37, z = 7.60 mm. Please separate the conflicted objects farther (A.stl <-> B.stl).\n')
        p = engines.locate_problem(d, '')
        self.assertEqual((p['kind'], p['objects'], p['z']), ('conflict', ['A.stl', 'B.stl'], [7.6]))

    def test_capas_vacias(self):
        d = self.carpeta('[error] Empty layers detected.\nObject: Pieza\nheight: 12.40\n')
        p = engines.locate_problem(d, '')
        self.assertEqual((p['kind'], p['objects'], p['z']), ('empty-layer', ['Pieza'], [12.4]))

    def test_sin_problema(self):
        self.assertIsNone(engines.locate_problem(self.carpeta('todo bien\n'), 'otro fallo'))


if __name__ == '__main__':
    unittest.main()
