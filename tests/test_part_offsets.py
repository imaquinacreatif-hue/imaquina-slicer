"""027: mover una parte (pieza, negativo o modificador) dentro de su objeto llega al motor igual que en el editor."""
import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import object_layout as L


def cube(pid, role, lo, hi, group='obj'):
    v = [[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return dict(id=pid, role=role, group=group, vertices=v, triangles=[], name=pid)


def data():
    parts = [cube('base', 'normal_part', [0, 0, 0], [40, 40, 6]), cube('neg', 'negative_part', [10, 10, 2], [20, 20, 8])]
    return dict(parts=parts, bounds=[[0, 0, 0], [40, 40, 6]], dimensions=[40, 40, 6])


def box(part):
    vs = list(part['vertices']); return [[min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]]


class PartOffsets(unittest.TestCase):
    def test_only_the_moved_part_moves(self):
        a = {p['id']: box(p) for p in L.place(data(), [200, 200, 200])['parts']}
        b = {p['id']: box(p) for p in L.place(data(), [200, 200, 200], offsets={'neg': [5, -3, 0]})['parts']}
        self.assertEqual(a['base'], b['base'])
        self.assertEqual([[round(v, 6) for v in r] for r in b['neg']], [[a['neg'][0][0] + 5, a['neg'][0][1] - 3, a['neg'][0][2]], [a['neg'][1][0] + 5, a['neg'][1][1] - 3, a['neg'][1][2]]])

    def test_offset_follows_object_rotation(self):
        edits = {'obj': {'position': [100, 100, 0], 'rotation': [0, 0, 90], 'scale': [1, 1, 1]}}
        a = {p['id']: box(p) for p in L.place(data(), [200, 200, 200], edits)['parts']}
        b = {p['id']: box(p) for p in L.place(data(), [200, 200, 200], edits, offsets={'neg': [5, 0, 0]})['parts']}
        # +5 mm en X del objeto girado 90° = +5 mm en Y de la cama
        self.assertAlmostEqual(b['neg'][0][1] - a['neg'][0][1], 5, places=6); self.assertAlmostEqual(b['neg'][0][0], a['neg'][0][0], places=6)

    def test_copies_share_the_offset(self):
        out = L.place(data(), [200, 200, 200], {'obj~c1': {'position': [150, 150, 0]}}, [{'id': 'c1', 'source': 'obj'}], offsets={'neg': [0, 0, -2]})
        negs = [box(p) for p in out['parts'] if p.get('copyOf', p['id']) == 'neg']
        self.assertEqual(len(negs), 2); self.assertTrue(all(abs(n[0][2] - 0) < 1e-6 for n in negs))

    def test_validation(self):
        ids = {'base', 'neg'}
        self.assertEqual(L.part_offsets({'neg': [1, 2, 3], 'base': [0, 0, 0]}, ids), {'neg': [1.0, 2.0, 3.0]})
        for bad in ({'otra': [1, 0, 0]}, {'neg': [1, 0]}, {'neg': [float('nan'), 0, 0]}, {'neg': ['1', 0, 0]}, ['neg']):
            with self.assertRaises(ValueError): L.part_offsets(bad, ids)


if __name__ == '__main__': unittest.main(verbosity=2)
