"""027: torre de purga en la posición elegida por el usuario y ajustes «solo para esta impresión»."""
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tower_layout as tl


class TowerPosition(unittest.TestCase):
    settings = lambda self: {'enable_prime_tower': '1', 'prime_tower_width': '30', 'prime_tower_brim_width': '5'}
    data = dict(dimensions=[20, 20, 10], parts=[dict(vertices=[[100, 100, 0], [120, 120, 10]])])

    def test_user_position_is_kept(self):
        s = self.settings(); r = tl.position(self.data, s, [270, 270, 270], [40.5, 200])
        self.assertTrue(r['chosenByUser']); self.assertEqual((r['x'], r['y']), (40.5, 200.0))
        self.assertEqual(s['wipe_tower_x'], ['40.5']); self.assertEqual(s['wipe_tower_y'], ['200.0'])

    def test_user_position_stays_on_bed(self):
        s = self.settings(); r = tl.position(self.data, s, [270, 270, 270], [900, -50])
        # 044: basta con que la torre (ancho 30 + borde 5) quepa en la cama.
        self.assertEqual((r['x'], r['y']), (270 - 30 - 5, 5))

    def test_tall_cone_keeps_user_corner(self):
        # 044: con cono alto la zona reservada casi llena la cama; antes la torre acababa en el centro, junto a las piezas.
        s = dict(self.settings(), wipe_tower_wall_type='cone', wipe_tower_cone_angle='20', prime_tower_width='40',
                 prime_tower_brim_width='14', wipe_tower_extra_rib_length='8')
        r = tl.position(dict(self.data, dimensions=[20, 20, 240]), s, [270, 270, 270], [200, 30])
        # 050: la base real del cono (2·tan(10°)·240 ≈ 85 mm de fondo, centrada en la torre) debe quedar en la cama:
        # la torre se queda en la esquina elegida, desplazada solo lo justo para que la base y su borde no se salgan.
        res = tl.reserve(s, 240, 2); oy = res['padY'] - res['pad']
        self.assertEqual(r['x'], 200.0); self.assertAlmostEqual(r['y'], round(14 + oy, 1), places=1)
        self.assertLess(r['y'], 60)

    def test_invalid_falls_back_to_automatic(self):
        for bad in (None, [1], ['a', 2], [float('nan'), 3]):
            s = self.settings(); r = tl.position(self.data, s, [270, 270, 270], bad)
            self.assertNotIn('chosenByUser', r)


class OnceSettings(unittest.TestCase):
    def test_once_overrides_validated_and_not_saved(self):
        from profile_catalog import Catalog
        cat = Catalog(custom_directory=Path(tempfile.mkdtemp()))
        o = cat.options('U1')
        m = next(v for v in o['machines'] if '0.4' in v['name'])['id']; o = cat.options('U1', m); p = o['processes'][0]['id']; f = o['filaments'][0]['id']
        base, _, rep0 = cat.settings('U1', m, p, [f, f], ['#FFFFFF', '#000000'])
        once = {'process': {'wall_loops': 5}, 'filaments': {'1': {'nozzle_temperature': 231}}}
        merged, _, rep = cat.settings('U1', m, p, [f, f], ['#FFFFFF', '#000000'], once=once)
        self.assertEqual(merged['wall_loops'], '5'); self.assertEqual(merged['nozzle_temperature'][1], '231')
        self.assertEqual(merged['nozzle_temperature'][0], base['nozzle_temperature'][0])
        self.assertEqual(rep['onceOnly'], {'process': ['wall_loops'], 'filaments': {'2': ['nozzle_temperature']}})
        self.assertNotIn('onceOnly', rep0)
        self.assertEqual(cat.personal, {})
        with self.assertRaises(ValueError): cat.settings('U1', m, p, [f], ['#FFFFFF'], once={'process': {'no_existe': 1}})


if __name__ == '__main__': unittest.main(verbosity=2)
