"""Colocación de objetos: transformaciones, copias (instancias), herencia de slots y pintura.

Ejecutar desde la raíz del código:  python -m unittest discover -s tests -p "test_*.py"
"""
import json, math, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import object_layout  # noqa: E402

VECTORS = ROOT / 'tests' / 'fixtures' / 'transform_vectors.json'


def cube(pid, x0, y0, size=10, role='normal_part', group=None, paint=False, slot=1):
    v = [[x0 + dx * size, y0 + dy * size, dz * size] for dz in (0, 1) for dy in (0, 1) for dx in (0, 1)]
    t = [[0, 2, 1], [1, 2, 3], [4, 5, 6], [5, 7, 6], [0, 1, 4], [1, 5, 4], [2, 6, 3], [3, 6, 7], [0, 4, 2], [2, 4, 6], [1, 3, 5], [3, 7, 5]]
    p = dict(id=pid, name=pid, role=role, vertices=v, triangles=t, slot=slot)
    if group: p['group'] = group
    if paint: p['triangle_attributes'] = {0: {'paint_color': '8'}, 1: {'paint_color': '8'}}
    return p


def project(parts):
    lo = [min(v[i] for p in parts if p['role'] == 'normal_part' for v in p['vertices']) for i in range(3)]
    hi = [max(v[i] for p in parts if p['role'] == 'normal_part' for v in p['vertices']) for i in range(3)]
    return dict(parts=parts, bounds=[lo, hi], dimensions=[hi[i] - lo[i] for i in range(3)], sourcePauses=[])


def extent(parts, pid):
    vs = list(next(p for p in parts if p['id'] == pid)['vertices'])
    return [[min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]]


class PlaceTests(unittest.TestCase):
    def setUp(self):
        self.data = project([cube('a', 0, 0, group='A', paint=True), cube('a-neg', 2, 2, size=3, role='negative_part', group='A'),
                             cube('b', 30, 0, group='B', slot=2)])
        self.bed = [200, 200, 200]

    def test_sin_ediciones_centra_el_conjunto(self):
        r = object_layout.place(self.data, self.bed, {})
        lo, hi = r['bounds']
        self.assertAlmostEqual((lo[0] + hi[0]) / 2, 100)
        self.assertAlmostEqual(lo[2], 0)

    def test_posicion_rotacion_escala(self):
        r = object_layout.place(self.data, self.bed, {'A': {'position': [50, 60, 0], 'rotation': [0, 0, 90], 'scale': [2, 1, 1]}})
        lo, hi = extent(r['parts'], 'a')
        # Escala local X=2 -> 20 mm; rotada 90° en Z pasa a medir 20 en Y y 10 en X, centrada en el anclaje.
        self.assertAlmostEqual(hi[0] - lo[0], 10, places=6)
        self.assertAlmostEqual(hi[1] - lo[1], 20, places=6)
        self.assertAlmostEqual((lo[0] + hi[0]) / 2, 50, places=6)
        self.assertAlmostEqual((lo[1] + hi[1]) / 2, 60, places=6)

    def test_negativo_se_transforma_con_su_objeto_y_conserva_rol(self):
        r = object_layout.place(self.data, self.bed, {'A': {'position': [50, 60, 0]}})
        neg = next(p for p in r['parts'] if p['id'] == 'a-neg')
        self.assertEqual(neg['role'], 'negative_part')
        lo, hi = extent(r['parts'], 'a-neg')
        alo, ahi = extent(r['parts'], 'a')
        self.assertTrue(alo[0] <= lo[0] and hi[0] <= ahi[0])

    def test_copia_comparte_malla_pintura_y_rol(self):
        copies = [{'id': 'c1', 'source': 'A', 'plate': '1'}]
        r = object_layout.place(self.data, self.bed, {'A~c1': {'position': [150, 150, 0]}}, copies)
        ids = {p['id'] for p in r['parts']}
        self.assertIn('a~c1', ids)
        self.assertIn('a-neg~c1', ids)
        c = next(p for p in r['parts'] if p['id'] == 'a~c1')
        self.assertEqual(c['copyOf'], 'a')
        self.assertEqual(c['triangle_attributes'], self.data['parts'][0]['triangle_attributes'])
        self.assertEqual(next(p for p in r['parts'] if p['id'] == 'a-neg~c1')['role'], 'negative_part')
        lo, hi = extent(r['parts'], 'a~c1')
        self.assertAlmostEqual((lo[0] + hi[0]) / 2, 150, places=6)
        # El original no cambia de posición por crear la copia
        lo0, hi0 = extent(object_layout.place(self.data, self.bed, {})['parts'], 'a')
        lo1, hi1 = extent(r['parts'], 'a')
        self.assertEqual(lo0, lo1)

    def test_copia_eliminada(self):
        r = object_layout.place(self.data, self.bed, {'A~c1': {'deleted': True}}, [{'id': 'c1', 'source': 'A'}])
        self.assertNotIn('a~c1', {p['id'] for p in r['parts']})

    def test_herencia_de_slot_y_zonas(self):
        copies = [{'id': 'c3', 'source': 'B'}]
        r = object_layout.place(self.data, self.bed, {}, copies)
        mapping, paint = object_layout.inherit_assignments(r['parts'], {'b': 4, 'a': 1}, {'a': {'8': 3}})
        self.assertEqual(mapping['b~c3'], 4)
        self.assertEqual(paint['a'], {'8': 3})
        # Una asignación explícita de la copia no se sobrescribe
        mapping, _ = object_layout.inherit_assignments(r['parts'], {'b': 4, 'b~c3': 2}, None)
        self.assertEqual(mapping['b~c3'], 2)

    def test_rechazos(self):
        bad = [
            ({'Z': {'position': [0, 0, 0]}}, None),
            ({'A': {'scale': [0, 1, 1]}}, None),
            ({'A': {'rotation': [float('nan'), 0, 0]}}, None),
            ({}, [{'id': '../x', 'source': 'A'}]),
            ({}, [{'id': 'c1', 'source': 'NO'}]),
            ({}, [{'id': 'c1', 'source': 'A'}, {'id': 'c1', 'source': 'A'}]),
        ]
        for edits, copies in bad:
            with self.assertRaises(ValueError, msg=str((edits, copies))):
                object_layout.place(self.data, self.bed, edits, copies)


class ParityTests(unittest.TestCase):
    """Mismos vectores que tests/js/transform_core.test.mjs: vista y motor usan la misma matriz."""

    def test_vectores_compartidos(self):
        vectors = json.loads(VECTORS.read_text(encoding='utf8'))
        for case in vectors:
            m = object_layout.transform_matrix(case['anchor'], case['position'], case['scale'], case['rotation'])
            for p, expected in zip(case['points'], case['expected']):
                x, y, z = p
                got = [x * m[0] + y * m[3] + z * m[6] + m[9], x * m[1] + y * m[4] + z * m[7] + m[10], x * m[2] + y * m[5] + z * m[8] + m[11]]
                for a, b in zip(got, expected):
                    self.assertAlmostEqual(a, b, places=6, msg=case['name'])


if __name__ == '__main__':
    unittest.main()
