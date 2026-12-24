"""050: la reserva de la torre cubre la huella real medida en el G-code de Orca (cono, nervios y rectangular).
Las medidas vienen de laminar con el motor real la placa «Fins» de un usuario (altura 122,65 mm, 2 colores, U1),
con la torre en wipe_tower_x/y = 165.7/177.8; ver ../pruebas/salida/torre050/medir.py."""
import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import tower_layout as tl

BASE = {'enable_prime_tower': '1', 'prime_tower_width': '40', 'prime_tower_brim_width': '14', 'wipe_tower_wall_type': 'cone',
        'wipe_tower_cone_angle': '20', 'wipe_tower_extra_rib_length': '8', 'prime_volume': '18', 'layer_height': '0.2',
        'single_extruder_multi_material': '0', 'purge_in_prime_tower': '0'}
VARIANTES = {'cono20_usuario': {}, 'cono40_w30': {'wipe_tower_cone_angle': '40', 'prime_tower_width': '30', 'prime_tower_brim_width': '5'},
             'rib8_w30': {'wipe_tower_wall_type': 'rib', 'prime_tower_width': '30', 'prime_tower_brim_width': '5'},
             'rect_w30': {'wipe_tower_wall_type': 'rectangle', 'prime_tower_width': '30', 'prime_tower_brim_width': '5'},
             'rect_w60_b3': {'wipe_tower_wall_type': 'rectangle', 'prime_tower_width': '60', 'prime_tower_brim_width': '3'},
             'rib15_w40': {'wipe_tower_wall_type': 'rib', 'wipe_tower_extra_rib_length': '15', 'prime_tower_width': '40', 'prime_tower_brim_width': '10'}}
MEDIDAS = {l.split(' ', 1)[0]: json.loads(l.split(' ', 1)[1]) for l in (Path(__file__).parent / 'fixtures' / 'torre_gcode_050.txt').read_text(encoding='utf8').splitlines() if l.strip()}


class HuellaReal(unittest.TestCase):
    def test_cubre_la_huella_del_gcode_sin_sobrar_mucho(self):
        for nombre, cambios in VARIANTES.items():
            with self.subTest(nombre):
                r = tl.reserve(dict(BASE, **cambios), 122.65, 2); real = MEDIDAS[nombre]['caja']
                x0, y0 = 165.7 - r['pad'], 177.8 - r['padY']; pred = [x0, y0, x0 + r['extent'], y0 + r['depthExtent']]
                self.assertLessEqual(pred[0], real[0] + .3); self.assertLessEqual(pred[1], real[1] + .3)
                self.assertGreaterEqual(pred[2], real[2] - .3); self.assertGreaterEqual(pred[3], real[3] - .3)
                # sin pedir mucho más espacio que la torre real (049 pedía 161 × 144 mm para 68 × 71)
                self.assertLess(r['extent'] * r['depthExtent'], 1.9 * MEDIDAS[nombre]['total'][0] * MEDIDAS[nombre]['total'][1])

    def test_cono_del_usuario(self):
        r = tl.reserve(BASE, 122.65, 2)
        self.assertLess(r['extent'], 75); self.assertLess(r['depthExtent'], 80)

    def test_posicion_manual_respeta_la_base_del_cono(self):
        data = dict(dimensions=[270, 270, 122.65], parts=[])
        s = dict(BASE); r = tl.position(data, s, [270, 270, 270], [100, 0], 2)
        res = tl.reserve(BASE, 122.65, 2)
        self.assertGreaterEqual(r['y'] - (res['padY'] - res['pad']), res['brim'] - 1e-6)


if __name__ == '__main__':
    unittest.main()
