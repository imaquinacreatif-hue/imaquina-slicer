"""030: la lectura rápida (y en paralelo) de la vista de capas da exactamente lo mismo que gcode_preview.parse."""
import hashlib, io, json, os, random, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import gcode_preview, gcode_preview_fast, preview_store


def sintetico(seed=7, layers=60, absolute_e=False):
    """G-code con todo lo que el lector distingue: capas, tipos, anchos/altos, cambios de herramienta, arcos IJ y R,
    G92, G91/G90, M82/M83, pausas de las cuatro familias y SET_PRINT_STATS_INFO."""
    r = random.Random(seed); out = ['; generado', 'G90', 'M82' if absolute_e else 'M83', 'G92 E0', 'T0']
    e = 0.
    for n in range(layers):
        z = .2 * (n + 1)
        out += [';LAYER_CHANGE', f';Z:{z:.2f}', f';HEIGHT:{.2:.2f}', ';AFTER_LAYER_CHANGE', f'SET_PRINT_STATS_INFO CURRENT_LAYER={n + 1}', f'G1 Z{z:.3f} F600']
        if n in (10, 33): out += ['; IMAQUINA_PAUSE_BEGIN', ['M600', 'M601', 'PAUSE', 'M25'][n % 4]]
        if n % 7 == 3: out.append(f'T{r.randrange(4)}')
        if n == 20: out += ['G91', 'G1 X1 Y1', 'G90']
        if n == 25 and not absolute_e: out += ['M82', 'G92 E0']
        if n == 26 and not absolute_e: out += ['M83']
        if n == 40: out += ['G92 X0 Y0', 'G1 X5 Y5 F9000', 'G92 X100 Y100']
        for kind in ('Outer wall', 'Inner wall', 'Sparse infill', 'Prime tower'):
            out += [f';TYPE:{kind}', f';WIDTH:{r.choice([.42, .45, .5])}', f'G0 X{r.uniform(20, 200):.3f} Y{r.uniform(20, 200):.3f}']
            for _ in range(r.randrange(5, 30)):
                d = r.uniform(.01, .2); e = e + d
                ev = e if (absolute_e or 25 <= n < 26) else d
                out.append(f'G1 X{r.uniform(20, 200):.3f} Y{r.uniform(20, 200):.3f} E{ev:.5f} ; comentario')
            ev = (e + .3) if absolute_e else .3; e += .3
            out.append(f'G2 X{r.uniform(20, 200):.3f} Y{r.uniform(20, 200):.3f} I{r.uniform(-5, 5):.3f} J{r.uniform(-5, 5):.3f} E{ev:.5f}')
            ev = (e + .2) if absolute_e else .2; e += .2
            out.append(f'G3 X{r.uniform(20, 200):.3f} Y{r.uniform(20, 200):.3f} R{r.uniform(60, 90):.3f} E{ev:.5f}')
    return '\n'.join(out) + '\n'


def huella(parse, path, packed, **kw):
    sink = None; buf = io.BytesIO()
    if packed: sink = preview_store.Sink(buf)
    meta = parse(path, ['#ffffff', '#000000'], dict(job='x'), sink=sink, **kw)
    return hashlib.sha256(buf.getvalue()).hexdigest(), json.dumps(meta, sort_keys=True, default=str)


class LecturaRapida(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def archivo(self, text, name='a.gcode'):
        p = self.dir / name; p.write_text(text, encoding='utf8', newline=''); return p

    def test_igual_en_orden(self):
        for absolute_e in (False, True):
            p = self.archivo(sintetico(absolute_e=absolute_e))
            for packed in (False, True):
                self.assertEqual(huella(gcode_preview.parse, p, packed), huella(gcode_preview_fast.parse, p, packed))
            self.assertEqual(gcode_preview.parse(p, [], None, sink=False), gcode_preview_fast.parse(p, [], None, sink=False))

    def test_igual_en_paralelo(self):
        old = gcode_preview_fast.PARALLEL_MIN_BYTES; gcode_preview_fast.PARALLEL_MIN_BYTES = 0
        try:
            for seed, absolute_e in ((1, False), (2, False), (3, True)):
                p = self.archivo(sintetico(seed=seed, layers=90, absolute_e=absolute_e), f'p{seed}.gcode')
                ref = huella(gcode_preview.parse, p, True)
                seq = gcode_preview_fast._sequential
                if not absolute_e:  # con E relativa debe leerse de verdad en paralelo, sin recurrir a la lectura en orden
                    gcode_preview_fast._sequential = lambda *a, **k: self.fail('recurrió a la lectura en orden')
                try:
                    for workers in (2, 3, 5):
                        self.assertEqual(ref, huella(gcode_preview_fast.parse, p, True, workers=workers), (seed, workers))
                finally:
                    gcode_preview_fast._sequential = seq
        finally:
            gcode_preview_fast.PARALLEL_MIN_BYTES = old

    def test_finales_crlf_en_orden(self):
        old = gcode_preview_fast.PARALLEL_MIN_BYTES; gcode_preview_fast.PARALLEL_MIN_BYTES = 0
        try:
            p = self.archivo(sintetico(seed=4).replace('\n', '\r\n'))
            self.assertEqual(huella(gcode_preview.parse, p, True), huella(gcode_preview_fast.parse, p, True, workers=3))
        finally:
            gcode_preview_fast.PARALLEL_MIN_BYTES = old

    def test_gcode_real_del_motor(self):
        root = Path(__file__).resolve().parents[2] / 'sandbox' / 'datos' / 'slicer' / 'laminados'
        files = sorted((p for p in root.glob('*/resultado.gcode') if 1 << 20 < p.stat().st_size < 8 << 20), key=lambda p: p.stat().st_size)[:2] if root.exists() else []
        if not files: self.skipTest('sin G-code real en el entorno de pruebas')
        old = gcode_preview_fast.PARALLEL_MIN_BYTES; gcode_preview_fast.PARALLEL_MIN_BYTES = 0
        try:
            for p in files:
                self.assertEqual(huella(gcode_preview.parse, p, True), huella(gcode_preview_fast.parse, p, True, workers=4), p)
        finally:
            gcode_preview_fast.PARALLEL_MIN_BYTES = old


if __name__ == '__main__':
    unittest.main()
