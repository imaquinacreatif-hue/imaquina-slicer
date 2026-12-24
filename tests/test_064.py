"""064: torre de purga medida, accesorios «solo esta impresión», ranuras del ACE y reparto por cabezal."""
import tempfile, unittest
from pathlib import Path
import accesorios, bobinas, gcode_stats

U1 = dict(id='u1', model='Snapmaker U1', protocol='moonraker', slotCount=4)


class Torre(unittest.TestCase):
    def test_mide_lo_extruido_en_la_torre(self):
        g = '\n'.join(['; filament used [mm] = 100.0, 200.0', '; filament used [g] = 0.3, 0.6', 'M83', 'T0', ';TYPE:Outer wall',
                       'G1 X1 E5', ';TYPE:Prime tower', 'G1 X2 E2.5', 'G1 X3 E-1', 'T1', 'G1 X4 E10', ';TYPE:Sparse infill', 'G1 X5 E50'])
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'a.gcode'; p.write_text(g)
            t = gcode_stats.tower(p, gcode_stats.read(p))
        self.assertEqual(t['towerMm'], [2.5, 10.0])
        self.assertAlmostEqual(t['towerG'], 2.5 * .003 + 10 * .003, places=2)

    def test_sin_torre(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / 'a.gcode'; p.write_text('M83\n;TYPE:Outer wall\nG1 X1 E5\n')
            self.assertEqual(gcode_stats.tower(p), {})


class Accesorios(unittest.TestCase):
    def test_solo_esta_impresion_no_cambia_lo_guardado(self):
        with tempfile.TemporaryDirectory() as d:
            accesorios.save(d, U1, dict(cover='auto', multiace=dict(on=False), chamber=dict(on=False)))
            once = dict(multiace=dict(on=True, units=1, mode='multi', heads=[1, 2, 3, 4]))
            self.assertTrue(accesorios.effective(d, U1, once)['multiace']['on'])
            self.assertFalse(accesorios.get(d, U1)['multiace']['on'])
            self.assertEqual(accesorios.effective(d, U1, None), accesorios.get(d, U1))

    def test_ranuras_del_ace_con_color_y_filamento(self):
        v = accesorios.clean(U1, dict(multiace=dict(on=True, units=1, lanes=[dict(color='#ff0000', filament='PLA'), dict(color='rojo')])))
        lanes = v['multiace']['lanes']
        self.assertEqual(len(lanes), 4)
        self.assertEqual(lanes[0], dict(color='#ff0000', filament='PLA', empty=False))
        self.assertIsNone(lanes[1]['color'])


class Reparto(unittest.TestCase):
    def test_lo_medido_por_cabezal_se_reparte_entre_sus_ranuras(self):
        job = dict(id='abcdef123456', stats=dict(filamentG=[10, 0, 0, 0, 30]), accessories=dict(multiace=dict(on=True, mode='multi', heads=[1, 2, 3, 4])))
        run = dict(name='Imaquina_abcdef123456', status='printing', progress=50, slots=[dict(slot=1, grams=20)])
        use = bobinas.usage(run, [job])
        self.assertAlmostEqual(use[1][0], 5); self.assertAlmostEqual(use[5][0], 15)
        self.assertTrue(use[5][1])

    def test_sin_multiace_igual_que_antes(self):
        job = dict(id='abcdef123456', stats=dict(filamentG=[10, 0, 0, 0, 30]))
        run = dict(name='Imaquina_abcdef123456', status='printing', progress=50, slots=[dict(slot=1, grams=20)])
        self.assertEqual(bobinas.usage(run, [job]), {1: (20.0, False)})


if __name__ == '__main__':
    unittest.main()
