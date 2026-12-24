"""063 (render Z): tapa original de Snapmaker, MultiACE+ y calefactor de cámara Panda Breath / DragonBreath."""
import sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import accesorios, profile_catalog

U1 = dict(id='u1', model='U1', protocol='moonraker', slotCount=4)
AD5X = dict(id='ad', model='AD5X', protocol='flashforge', slotCount=4)
KE = dict(id='ke', model='Ender-3 V3 KE', protocol='creality', slotCount=1)

# Trozo real del G-code de la U1 (Snapmaker Orca/motor incluido), con el principio y el final.
U1_GCODE = """; HEADER_BLOCK_START
; HEADER_BLOCK_END
; EXECUTABLE_BLOCK_START
PRINT_START
M140 S65
M104 T0 S140
SET_PURIFIER_MODE MODE=1 DESIRE_TEMP=42 ALARM_TEMP=48 FAN_SPEED=0.6 DELAY_OFF=0
M190 S65
M107 P2
G90
G0 Z5 F10000
WAIT_CHAMBER_TEMP TIMEOUT=180
M107
;LAYER_CHANGE
T0
G1 X1 Y1 E1
T5
G1 X2 Y2 E1
PRINT_END
TIMELAPSE_STOP
; EXECUTABLE_BLOCK_END
; chamber_temperature = 0,0,0,0,0,48,0,0
; gcode_flavor = klipper
"""


class Accesorios(unittest.TestCase):
    def test_cada_impresora_ve_lo_que_admite(self):
        self.assertEqual(accesorios.available(U1), dict(cover=True, multiace=True, chamber=True))
        self.assertEqual(accesorios.available(AD5X), dict(cover=False, multiace=False, chamber=False))
        self.assertEqual(accesorios.available(KE), dict(cover=False, multiace=False, chamber=True))
        v = accesorios.clean(AD5X, dict(cover='0', multiace=dict(on=True, units=2), chamber=dict(on=True)))
        self.assertEqual((v['cover'], v['multiace']['on'], v['chamber']['on']), ('auto', False, False))

    def test_valores_no_validos(self):
        for bad in (dict(cover='9'), dict(multiace=dict(units=5)), dict(multiace=dict(mode='x')), dict(multiace=dict(mode='head', heads=[7])),
                    dict(chamber=dict(temp=90)), dict(chamber=dict(temp=True))):
            with self.assertRaises(ValueError):
                accesorios.clean(U1, bad)

    def test_guardar_y_leer_por_impresora(self):
        with tempfile.TemporaryDirectory() as d:
            accesorios.save(d, U1, dict(cover='2', multiace=dict(on=True, units=2)))
            self.assertEqual(accesorios.get(d, U1)['cover'], '2'); self.assertEqual(accesorios.get(d, KE)['cover'], 'auto')
            self.assertEqual(len(accesorios.view(d, U1)['slots']), 12)

    def test_multiace_slots_y_cabezales(self):
        acc = accesorios.clean(U1, dict(multiace=dict(on=True, units=2)))
        self.assertEqual(accesorios.slots(U1, acc, 4), 12); self.assertEqual(accesorios.slots(KE, acc, 1), 1)
        multi = accesorios.slot_heads(U1, acc, 4)
        self.assertEqual([(s['slot'], s['head'], s['ace'], s['lane']) for s in multi[4:6]], [(5, 1, 1, 1), (6, 2, 1, 2)])

    def test_un_ace_en_el_cabezal_1_da_5_colores(self):
        acc = accesorios.clean(U1, dict(multiace=dict(on=True, units=1, mode='head', heads=[1])))
        heads = accesorios.slot_heads(U1, acc, 4)
        # 064: el cabezal 1 se descarga y trabaja solo con las 4 ranuras del ACE: su slot propio queda «fed».
        self.assertEqual([s['slot'] for s in heads if s['head'] == 1 and not s.get('fed')], [5, 6, 7, 8])
        self.assertEqual(heads[0].get('fed'), 1)
        self.assertEqual(accesorios.fed(U1, acc, 4), {1: 1})
        self.assertEqual(accesorios.fed(U1, accesorios.clean(U1, dict(multiace=dict(on=True, units=1))), 4), {})

    def test_tapa_fija_el_modo_de_la_camara(self):
        merged = dict(machine_start_gcode='{if chamber_cooling_mode==0}\nSET_PURIFIER_MODE MODE=3\n{endif}')
        profile_catalog.engine_placeholders(merged, [dict(temperature_vitrification=['45'])])
        self.assertIn('2==0', merged['machine_start_gcode'])                                  # automático: PLA → fuerte
        merged = dict(machine_start_gcode='{if chamber_cooling_mode==0}\nSET_PURIFIER_MODE MODE=3\n{endif}')
        profile_catalog.engine_placeholders(merged, [dict(temperature_vitrification=['45'])], accesorios.cover_mode(dict(cover='0')))
        self.assertIn('0==0', merged['machine_start_gcode'])                                  # fijado: conservar calor

    def escribir(self, text):
        f = tempfile.NamedTemporaryFile('wb', suffix='.gcode', delete=False); f.write(text.encode()); f.close(); return Path(f.name)

    def test_calefactor_en_la_u1(self):
        p = self.escribir(U1_GCODE)
        try:
            done = accesorios.chamber(p, accesorios.clean(U1, dict(chamber=dict(on=True))))
            out = p.read_text().splitlines()
            self.assertEqual(done['target'], 48)                                  # el material de T5 (el usado) pide 48 °C
            i = out.index('M140 S65'); self.assertTrue(out[i + 1].startswith('M141 S48'))
            j = out.index('M190 S65'); k = next(n for n, l in enumerate(out) if l.startswith('M191 S48'))
            self.assertGreater(k, j); self.assertIn(';WAIT_CHAMBER_TEMP TIMEOUT=180 ; IMAQUINA_CHAMBER', out)
            self.assertEqual(sum(1 for l in out if l.startswith('M191')), 1)
            e = next(n for n, l in enumerate(out) if l.startswith('M141 S0')); self.assertEqual(out[e + 1], 'PRINT_END')
            self.assertEqual(accesorios.chamber(p, accesorios.clean(U1, dict(chamber=dict(on=True)))), dict(target=None, already=True))
        finally:
            p.unlink()

    def test_calefactor_apagado_o_sin_temperatura_no_cambia_nada(self):
        p = self.escribir(U1_GCODE.replace('0,0,0,0,0,48,0,0', '0,0,0,0,0,0,0,0'))
        try:
            before = p.read_bytes()
            self.assertIsNone(accesorios.chamber(p, accesorios.clean(U1, {})))
            self.assertEqual(accesorios.chamber(p, accesorios.clean(U1, dict(chamber=dict(on=True)))), dict(target=0))
            self.assertEqual(p.read_bytes(), before)
        finally:
            p.unlink()

    def test_calefactor_fijo_sin_m190_y_tope_de_70(self):
        p = self.escribir('; EXECUTABLE_BLOCK_START\nPRINT_START BED=60\n;LAYER_CHANGE\nG1 X1\n; EXECUTABLE_BLOCK_END\n')
        try:
            done = accesorios.chamber(p, accesorios.clean(KE, dict(chamber=dict(on=True, temp=70))))
            out = p.read_text().splitlines()
            self.assertEqual(done['target'], 70); self.assertTrue(out[1].startswith('M141 S70'))
            self.assertTrue(out[out.index(';LAYER_CHANGE') - 1].startswith('M191 S70'))
            self.assertTrue(out[-2].startswith('M141 S0'))
        finally:
            p.unlink()


if __name__ == '__main__':
    unittest.main()
