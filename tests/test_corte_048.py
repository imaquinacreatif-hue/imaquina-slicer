"""048: «Cortar» (corte.py): cada mitad queda cerrada (sin agujeros), el volumen se conserva, la pintura sigue en su sitio y el corte
llega al laminado. Mallas generadas aquí; sin Orca ni impresoras."""
import math
import sys
import unittest
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import corte  # noqa: E402


def box(x0, y0, z0, x1, y1, z1):
    V = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    F = [(0, 2, 3), (0, 3, 1), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 6, 7), (2, 7, 3), (0, 4, 6), (0, 6, 2), (1, 3, 7), (1, 7, 5)]
    return V, F


def ring(r0=20, r1=30, h=10, n=48):
    """Aro (como los adaptadores del usuario): cilindro con agujero."""
    V, F = [], []
    for z in (0, h):
        for r in (r0, r1):
            for k in range(n):
                a = 2 * math.pi * k / n; V.append((r * math.cos(a), r * math.sin(a), z))
    idx = lambda z, r, k: z * 2 * n + r * n + k % n
    for k in range(n):
        a, b = k, k + 1
        F += [(idx(0, 0, a), idx(0, 0, b), idx(0, 1, b)), (idx(0, 0, a), idx(0, 1, b), idx(0, 1, a))]        # abajo
        F += [(idx(1, 0, a), idx(1, 1, b), idx(1, 0, b)), (idx(1, 0, a), idx(1, 1, a), idx(1, 1, b))]        # arriba
        F += [(idx(0, 1, a), idx(0, 1, b), idx(1, 1, b)), (idx(0, 1, a), idx(1, 1, b), idx(1, 1, a))]        # fuera
        F += [(idx(0, 0, a), idx(1, 0, b), idx(0, 0, b)), (idx(0, 0, a), idx(1, 0, a), idx(1, 0, b))]        # dentro
    return V, F


def volume(V, T):
    V = np.asarray(V); T = np.asarray(T)
    return float(np.einsum('ij,ij->i', V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]])).sum() / 6)


def closed(V, T):
    """Cada arista dirigida tiene su contraria exactamente una vez (sólido cerrado y bien orientado)."""
    V = np.round(np.asarray(V), 6); key = lambda i: tuple(V[i])
    e = Counter((key(a), key(b)) for t in np.asarray(T).tolist() for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])))
    return all(e[(b, a)] == n for (a, b), n in e.items())


class Corte(unittest.TestCase):
    def check(self, V, F, origin, normal):
        (Va, Ta, _), (Vb, Tb, _) = corte.cut_mesh(V, F, origin, normal)
        self.assertTrue(closed(Va, Ta), 'abajo abierto'); self.assertTrue(closed(Vb, Tb), 'arriba abierto')
        self.assertAlmostEqual(volume(Va, Ta) + volume(Vb, Tb), volume(V, F), places=4)
        self.assertGreater(volume(Va, Ta), 0); self.assertGreater(volume(Vb, Tb), 0)
        return (Va, Ta), (Vb, Tb)

    def test_cubo(self):
        V, F = box(0, 0, 0, 10, 10, 10)
        (Va, Ta), (Vb, Tb) = self.check(V, F, [0, 0, 4], [0, 0, 1])
        self.assertAlmostEqual(volume(Va, Ta), 400, places=4); self.assertAlmostEqual(np.asarray(Vb)[:, 2].min(), 4)

    def test_aro_con_agujero(self):
        V, F = ring()
        (Va, Ta), _ = self.check(V, F, [0, 0, 6], [0, 0, 1])
        self.assertAlmostEqual(volume(Va, Ta), volume(V, F) * .6, places=3)   # el agujero no se tapa

    def test_corte_inclinado_y_vertical(self):
        V, F = box(0, 0, 0, 10, 20, 30)
        self.check(V, F, [5, 10, 15], [.3, .2, 1])
        self.check(V, F, [5, 10, 15], [1, 0, 0])
        V, F = ring()
        self.check(V, F, [0, 0, 5], [1, 0, 0])            # corte vertical: dos medias lunas

    def test_corte_por_un_vertice(self):
        V, F = box(0, 0, 0, 10, 10, 10)
        self.check(V, F, [0, 0, 10 - 1e-9], [0, 0, 1])     # casi en la cara de arriba
        (Va, Ta), (Vb, Tb) = corte.cut_mesh(V, F, [0, 0, 20], [0, 0, 1])[0][:2], corte.cut_mesh(V, F, [0, 0, 20], [0, 0, 1])[1][:2]
        self.assertEqual(len(Tb), 0); self.assertAlmostEqual(volume(Va, Ta), 1000)   # por encima: todo abajo

    def test_dos_islas_y_hueco(self):
        V1, F1 = box(0, 0, 0, 10, 10, 10); V2, F2 = box(20, 0, 0, 30, 10, 10); Vr, Fr = ring(5, 8, 10, 24)
        V = V1 + V2 + [(x + 50, y, z) for x, y, z in Vr]; F = F1 + [tuple(i + 8 for i in f) for f in F2] + [tuple(i + 16 for i in f) for f in Fr]
        self.check(V, F, [0, 0, 5], [0, 0, 1])

    def test_objetos_y_pintura(self):
        V, F = box(0, 0, 0, 10, 10, 10)
        part = dict(id='p1', name='Cubo', group='g', vertices=V, triangles=F, triangle_attributes={4: dict(paint_color='8'), 5: dict(paint_color='8')}, role='normal_part')
        neg = dict(id='n1', name='Hueco', group='g', vertices=V, triangles=F, role='negative_volume')
        data = dict(parts=[part, neg], plates=[dict(id='1', partIds=['p1', 'n1'])], colors=['#ff0000', '#00ff00'])
        out = corte.cut_objects(data, [dict(id='x1', key='g', origin=[0, 0, 5], normal=[0, 0, 1], keep='both')])
        ids = [p['id'] for p in out['parts']]
        self.assertEqual(ids, ['p1#x1a', 'p1#x1b', 'n1'])
        lo, hi, n = out['parts']
        self.assertEqual(lo['group'], 'g'); self.assertEqual(hi['group'], 'g#x1'); self.assertEqual(n['group'], 'g')   # el negativo se queda abajo
        self.assertEqual(out['plates'][0]['partIds'], ['p1#x1a', 'p1#x1b', 'n1'])
        painted = [hi['triangles'][j] for j in hi['triangle_attributes']]      # la cara pintada (y = 0) sigue pintada en las dos mitades
        self.assertTrue(painted and all(abs(hi['vertices'][i][1]) < 1e-9 for t in painted for i in t))
        self.assertTrue(lo['triangle_attributes'])
        only = corte.cut_objects(data, [dict(id='x1', key='g', origin=[0, 0, 5], normal=[0, 0, 1], keep='lower')])
        self.assertEqual([p['id'] for p in only['parts']], ['p1#x1a', 'n1'])
        twice = corte.cut_objects(data, [dict(id='x1', key='g', origin=[0, 0, 5], normal=[0, 0, 1]), dict(id='x2', key='g#x1', origin=[0, 0, 8], normal=[0, 0, 1])])
        self.assertEqual([p['id'] for p in twice['parts']], ['p1#x1a', 'p1#x1b#x2a', 'p1#x1b#x2b', 'n1'])
        self.assertEqual(twice['plates'][0]['partIds'], ['p1#x1a', 'p1#x1b#x2a', 'p1#x1b#x2b', 'n1'])

    def test_rechaza_cortes_no_validos(self):
        V, F = box(0, 0, 0, 10, 10, 10); data = dict(parts=[dict(id='p1', name='C', group='g', vertices=V, triangles=F)])
        for bad in ([dict(id='y1', key='g', origin=[0, 0, 1], normal=[0, 0, 1])], [dict(id='x1', key='otro', origin=[0, 0, 1], normal=[0, 0, 1])],
                    [dict(id='x1', key='g', origin=[0, 0, 1], normal=[0, 0, 0])], [dict(id='x1', key='g', origin=[0, 0], normal=[0, 0, 1])],
                    [dict(id='x1', key='g', origin=[0, 0, 1], normal=[0, 0, 1], keep='nada')]):
            with self.assertRaises(ValueError):
                corte.cut_objects(data, bad)


if __name__ == '__main__':
    unittest.main(verbosity=2)
