"""062: la pausa se protege en Klipper (pieza excluida justo antes) y no se toca nada más."""
import tempfile, unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pausa_klipper

GCODE = """;LAYER_CHANGE
;Z:0.4
EXCLUDE_OBJECT_START NAME=a
G1 X1 Y1 E1
EXCLUDE_OBJECT_END NAME=a
;AFTER_LAYER_CHANGE
SET_PRINT_STATS_INFO TOTAL_LAYER=2 CURRENT_LAYER=2
;PAUSE_PRINT
M600
EXCLUDE_OBJECT_START NAME=b
G1 X2 Y2 E1
EXCLUDE_OBJECT_END NAME=b
; gcode_flavor = {flavor}
"""


def klipper(path, excluded):
    """Reglas de Klipper: sigue «en zona excluida» hasta el siguiente movimiento fuera de una pieza excluida."""
    cur = None; region = False; out = []
    for ln in Path(path).read_text(encoding='utf8').splitlines():
        c = ln.split(';', 1)[0].strip()
        if c.startswith('EXCLUDE_OBJECT_START'): cur = c.split('NAME=')[1]
        elif c.startswith('EXCLUDE_OBJECT_END'): cur = None
        elif c.startswith(('G0 ', 'G1 ')): region = cur in excluded
        elif c == 'M600': out.append(not (region or cur in excluded))
    return out


class Pausa(unittest.TestCase):
    def file(self, flavor='klipper'):
        d = Path(tempfile.mkdtemp()); f = d / 'p.gcode'; f.write_text(GCODE.format(flavor=flavor), encoding='utf8'); return f

    def test_klipper_rechazaba_y_ahora_acepta(self):
        f = self.file()
        self.assertEqual(klipper(f, {'a'}), [False])
        self.assertTrue(pausa_klipper.is_klipper(f))
        self.assertEqual(pausa_klipper.guard(f), 1)
        self.assertEqual(klipper(f, {'a'}), [True]); self.assertEqual(klipper(f, set()), [True])

    def test_una_sola_vez_y_sin_cambiar_lo_demas(self):
        f = self.file(); pausa_klipper.guard(f); first = f.read_text(encoding='utf8')
        self.assertEqual(pausa_klipper.guard(f), 0); self.assertEqual(first, f.read_text(encoding='utf8'))
        clean = [l for l in first.splitlines() if pausa_klipper.MARK not in l]
        self.assertEqual(clean, GCODE.format(flavor='klipper').splitlines())
        # Sube y vuelve: la posición final no cambia y no se extruye.
        moves = [l for l in first.splitlines() if pausa_klipper.MARK in l]
        self.assertEqual(moves, list(pausa_klipper.LINES)); self.assertNotIn('E', ''.join(moves).split(';')[0])

    def test_otros_firmwares_no_se_tocan(self):
        for flavor in ('marlin2', 'marlin'):
            self.assertFalse(pausa_klipper.is_klipper(self.file(flavor)))

    def test_la_vista_de_capas_ve_la_misma_pausa(self):
        from gcode_preview import parse
        a = self.file(); b = self.file(); pausa_klipper.guard(b)
        pa = parse(a, [], sink=False); pb = parse(b, [], sink=False)
        self.assertEqual(len(pa['layers']), len(pb['layers']))
        self.assertEqual([e['layer'] for e in pa['pauseEvents']], [e['layer'] for e in pb['pauseEvents']])


if __name__ == '__main__':
    unittest.main()
