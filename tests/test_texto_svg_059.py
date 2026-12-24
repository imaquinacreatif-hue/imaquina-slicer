"""059: «Añadir › Texto / SVG…»: mallas cerradas, medidas pedidas y agujeros (letras O, A) para todas las impresoras."""
import collections
import struct
import tempfile
import unittest
from pathlib import Path

import texto_svg as ts


def leer(path):
    d = Path(path).read_bytes(); n = struct.unpack('<I', d[80:84])[0]; verts = {}; tris = []
    for i in range(n):
        f = struct.unpack('<12fH', d[84 + 50 * i:134 + 50 * i])
        tris.append([verts.setdefault(tuple(round(x, 5) for x in f[3 + 3 * k:6 + 3 * k]), len(verts)) for k in range(3)])
    return list(verts), tris


def abiertas(tris):
    e = collections.Counter()
    for a, b, c in tris:
        for x, y in ((a, b), (b, c), (c, a)):
            e[(x, y)] += 1
    return sum(1 for (x, y), n in e.items() if n != 1 or e.get((y, x), 0) != 1)


def volumen(v, t):
    import numpy as np
    V = np.asarray(v); return float(sum(np.dot(V[a], np.cross(V[b], V[c])) for a, b, c in t) / 6)


@unittest.skipUnless(ts.font_dirs(), 'sin carpeta de fuentes de Windows')
class Texto(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def test_malla_cerrada_con_agujeros_y_medida(self):
        for fam in ('Arial', 'Times New Roman', 'Segoe UI'):
            r = ts.text_part(dict(text='OA8 ñ', family=fam, size=10, depth=1.5), self.tmp.name)
            v, t = leer(r['path'])
            self.assertEqual(abiertas(t), 0, fam); self.assertGreater(volumen(v, t), 0, fam)
            self.assertAlmostEqual(r['size'][2], 1.5, places=3)
            self.assertTrue(9 <= r['size'][1] <= 16, r['size'])          # alto de letra ≈ 10 mm (más la ñ)

    def test_rechazos(self):
        for bad in (dict(text=''), dict(text='x', size=0), dict(text='x', depth=-1), dict(text='x' * 201)):
            with self.assertRaises(ValueError):
                ts.text_part(bad, self.tmp.name)

    def test_lista_de_fuentes(self):
        self.assertTrue(any(f['family'] == 'Arial' for f in ts.fonts()))


class Svg(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)

    def test_svg_con_curvas_agujero_y_transform(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 20"><g transform="translate(2 0)"><path d="M0 0h16v16h-16z M4 4h8v8h-8z" fill-rule="evenodd"/><circle cx="28" cy="8" r="7"/><path d="M20 18 q5 -6 10 0 t10 0" fill="none" stroke="#000"/></g></svg>'
        r = ts.svg_part(svg, dict(width=50, depth=.8), self.tmp.name)
        v, t = leer(r['path'])
        self.assertEqual(abiertas(t), 0); self.assertGreater(volumen(v, t), 0)
        self.assertAlmostEqual(r['size'][0], 50, delta=.3); self.assertEqual(r['strokeOnly'], 1)
        # el agujero del cuadrado resta área: 16² − 8² + π·7² (dibujo de x=2 a x=37: 35 de ancho) escalado a 50/35
        k = 50 / 35; esperado = (16 * 16 - 64 + 3.14159 * 49) * k * k * .8
        self.assertAlmostEqual(volumen(v, t), esperado, delta=esperado * .04)
        again = ts.svg_again(dict(source=r['source'], width=25, depth=1), self.tmp.name)
        self.assertAlmostEqual(again['size'][0], 25, delta=.3)

    def test_solo_trazos_y_fuera_de_carpeta(self):
        with self.assertRaises(ValueError):
            ts.svg_part(b'<svg xmlns="http://www.w3.org/2000/svg"><line x1="0" y1="0" x2="5" y2="5" stroke="#000"/></svg>', {}, self.tmp.name)
        with self.assertRaises(ValueError):
            ts.svg_part(b'no es svg', {}, self.tmp.name)
        with self.assertRaises(ValueError):
            ts.svg_again(dict(source=__file__), self.tmp.name)


if __name__ == '__main__':
    unittest.main()
