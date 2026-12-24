"""035: perfil oficial por defecto, boquillas de alto flujo, ajustes de la impresora, nombres oficiales y vista de calibración."""
import sys, tempfile, unittest
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import machine_settings as ms, nozzle_variants as nv, settings_editor as se
import numpy as np
from profile_catalog import Catalog
C = Catalog()
MAQUINAS = [k for k, r in C.items.items() if r['kind'] == 'machine' and 'nozzle' in r['name'].lower() and r['value'].get('instantiation') not in ('false', False)]


def perfil(modelo):
    o = C.options(modelo)
    return o['machine']['id'], o['processes'][0]['id'], [f['id'] for f in o['filaments'][:1]]


class Oficial(unittest.TestCase):
    def test_el_archivo_no_cambia_el_perfil(self):
        m, p, f = perfil('Snapmaker U1'); archivo = dict(layer_height='0.16', enable_support='1', wall_loops='6')
        s, _, r = C.settings('Snapmaker U1', m, p, f, ['#ffffff'], archivo)
        oficial = C.item(p, 'process')
        self.assertEqual([s[k] for k in archivo], [oficial[k] for k in archivo]); self.assertEqual(r['transferred'], [])
        s, _, r = C.settings('Snapmaker U1', m, p, f, ['#ffffff'], archivo, True)
        self.assertEqual(s['layer_height'], '0.16')

    def test_se_avisa_de_lo_que_trae_el_archivo(self):
        _, p, _ = perfil('Snapmaker U1')
        filas = C.file_differences(p, dict(layer_height='0.16', wall_loops=C.item(p, 'process')['wall_loops']))
        self.assertEqual([f['key'] for f in filas], ['layer_height'])


class Boquillas(unittest.TestCase):
    def ajustes(self, modelo, tipo, n=1):
        m, p, f = perfil(modelo); maquina = C.item(m, 'machine')
        v = {'nozzle_volume_type@%d' % i: tipo for i in range(nv.heads(maquina))} if tipo else {}
        s = C.settings(modelo, m, p, f * n, ['#ffffff'] * n, machine_values=v)[0]
        return s, C.item(p, 'process'), C.item(f[0], 'filament')

    def test_estandar_no_toca_nada(self):
        for modelo in ('Snapmaker U1', 'Bambu Lab P2S', 'Bambu Lab H2D'):
            s, p, _ = self.ajustes(modelo, None); self.assertEqual(s['outer_wall_speed'], p['outer_wall_speed'], modelo)

    def test_alto_flujo(self):
        s, p, _ = self.ajustes('Snapmaker U1', 'High Flow'); self.assertEqual(s['outer_wall_speed'], [p['outer_wall_speed'][1]] * 4)
        s, p, f = self.ajustes('Bambu Lab P2S', 'High Flow', 2); self.assertEqual(s['outer_wall_speed'], [p['outer_wall_speed'][1]])
        self.assertEqual(s['filament_max_volumetric_speed'], [f['filament_max_volumetric_speed'][1]] * 2)

    def test_dos_extrusores_distintos(self):
        s, p, _ = self.ajustes('Bambu Lab X2D', None); v = p['outer_wall_speed']; self.assertEqual(s['outer_wall_speed'], [v[0], v[3]])
        self.assertEqual(s['printer_extruder_variant'], ['Direct Drive Standard', 'Bowden Standard']); self.assertEqual(s['filament_self_index'], ['1', '1'])


    def test_retraccion_distinta_en_un_cabezal(self):
        m, p, f = perfil('Snapmaker U1'); s = C.settings('Snapmaker U1', m, p, f, ['#ffffff'], machine_values={'retraction_length@1': '1.25'})[0]
        self.assertEqual(len(s['printer_extruder_variant']), 4); self.assertEqual(s['retraction_length'][1], '1.25')


class Impresora(unittest.TestCase):
    def test_todas_las_maquinas(self):
        self.assertGreater(len(MAQUINAS), 100)
        for k in MAQUINAS:
            m = C.resolve(k); paginas = ms.pages(m, {}, C.items[k]['vendor'])
            self.assertEqual(paginas[0]['id'], 'Basic information', m['name'])
            self.assertEqual(sum(g['id'].startswith('Extruder') for g in paginas), nv.heads(m), m['name'])
            oficial = {f['key']: f['official'] for g in paginas for x in g['groups'] for f in x['fields'] if f['kind'] != 'fixed'}
            self.assertEqual(ms.clean(m, oficial), {}, m['name'])  # guardar sin tocar nada no cambia nada
            self.assertEqual(ms.apply(m, {}), m)

    def test_cambio_por_extrusor(self):
        k = C.options('Snapmaker U1')['machine']['id']; m = C.item(k, 'machine')
        v = ms.clean(m, {'retraction_length@2': '1,25', 'machine_max_speed_x': '333', 'machine_start_gcode': 'A\nB', 'printable_height': '270.05'})
        self.assertEqual(v, {'retraction_length@2': '1.25', 'machine_max_speed_x': '333', 'machine_start_gcode': 'A\nB'})
        n = ms.apply(m, v); self.assertEqual(n['retraction_length'], [m['retraction_length'][0]] * 2 + ['1.25', m['retraction_length'][3]])
        self.assertEqual(n['machine_start_gcode'], 'A\nB'); self.assertEqual(n['machine_max_speed_x'][0], '333')
        self.assertNotEqual(m['machine_start_gcode'], 'A\nB')

    def test_rechaza(self):
        m = C.item(C.options('Snapmaker U1')['machine']['id'], 'machine')
        for clave, valor in (('post_process', 'x'), ('print_host', 'x'), ('retraction_length', '1'), ('retraction_length@9', '1'), ('printable_height', ''), ('printable_height', '2'), ('printable_area', '0x0,1x1'), ('gcode_flavor', 'x'), ('nozzle_diameter@0', '0.6')):
            with self.assertRaises(ValueError, msg=clave): ms.clean(m, {clave: valor})

    def test_se_guarda_por_impresora(self):
        m = C.item(C.options('Snapmaker U1')['machine']['id'], 'machine')
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / 'a.json'; ms.Store(ruta).save('uno', m['name'], m, {'z_offset': '0.1'})
            s = ms.Store(ruta); self.assertEqual(s.get('uno', m['name'], m), {'z_offset': '0.1'}); self.assertEqual(s.get('dos', m['name'], m), {})
            s.save('uno', m['name'], m, {}); self.assertEqual(ms.Store(ruta).data, {})
            ruta.write_text('[1]', encoding='utf8'); self.assertEqual(ms.Store(ruta).get('uno', m['name'], m), {})


class Nombres(unittest.TestCase):
    def test_de_cada_marca(self):
        for marca in ('Snapmaker', 'Flashforge', 'BBL', 'Creality'):
            for lang in ('es', 'fr', 'en'):
                for f in se.editor_values('process', {}, marca, lang):
                    self.assertTrue(f['label'], (marca, f['key'])); self.assertTrue(all((f.get('labels') or {'': 'x'}).values()))
        es = {f['key']: f for f in se.editor_values('process', {}, 'Snapmaker', 'es')}
        self.assertEqual(es['brim_type']['labels']['auto_brim'], 'Automático'); self.assertEqual(es['ironing_type']['group'], 'Calidad')
        for k in ('wall_generator', 'support_base_pattern', 'support_interface_pattern'): self.assertIn(k, es)

    def test_valor_oficial_fuera_de_lista(self):
        base = dict(filament_type=['PA6-CF']); self.assertEqual(se.validate('filament', dict(filament_type='PA6-CF'), base)['filament_type'], ['PA6-CF'])
        with self.assertRaises(ValueError): se.validate('filament', dict(filament_type='XYZ'), base)
        self.assertEqual(se.validate('process', dict(support_top_z_distance=.185), {})['support_top_z_distance'], '0.185')


class Calibracion(unittest.TestCase):
    def test_la_pieza_se_ve_con_forma_y_transparente(self):
        import calibration_preview as cp
        P = np.array([[.004, .0005, 0, .1], [0, -.002, -.003, .9], [0, .0004, 0, 1.]]); esquina = lambda x, y: [float(v) for v in (lambda q: q[:2] / q[2])(P @ (x, y, 0, 1))]
        cfg = dict(corners=[esquina(0, 0), esquina(200, 0), esquina(200, 200), esquina(0, 200)], bedSize=[200, 200], projective=P[:, 2].tolist())
        cuadro = lambda z: np.array([(60, y, 120, y, z) for y in np.arange(60, 120, .4)], np.float32)
        capas = [dict(z=.2 * i, segments=cuadro(.2 * i)) for i in range(1, 201)]
        foto = np.zeros((720, 960, 3), np.uint8); foto[:] = (10, 200, 10)
        r = cp.render(foto, capas, cfg); otra = cp.render(foto // 2, capas, cfg)
        np.testing.assert_allclose(cp.matrix(**{k: cfg[v] for k, v in (('corners', 'corners'), ('bed', 'bedSize'), ('projective', 'projective'))}), P, atol=1e-9)
        seen, _ = cp.paint(capas, P, (720, 960)); self.assertTrue(seen.any())
        arriba, lado = seen == 200, (seen > 60) & (seen < 140)
        self.assertTrue(arriba.any() and lado.any())
        self.assertGreater(abs(float(np.median(r[arriba].sum(1))) - float(np.median(r[lado].sum(1)))), 60)  # cara superior y lateral se distinguen
        d = r[arriba].astype(int) - otra[arriba].astype(int); self.assertTrue(15 <= np.median(d[:, 1]) <= 35)  # 25 % de la foto

    def test_por_el_camino_del_programa(self):
        import base64, io, types, projection_check, bed_calibration, calibration_preview as cp
        from PIL import Image
        bed_calibration.install(); cp.install()
        P = np.array([[.004, .0005, 0, .1], [0, -.002, -.003, .9], [0, .0004, 0, 1.]]); ver = lambda x, y, z: [float(v) for v in (lambda q: q[:2] / q[2])(P @ (x, y, z, 1))]
        with tempfile.TemporaryDirectory() as t:
            b = types.SimpleNamespace(DATA=Path(t)); (b.DATA / 'modelos').mkdir(); lineas = ['G90', 'M83']
            for i in range(1, 60):
                lineas += [';LAYER_CHANGE', ';Z:%.1f' % (i * .2), ';HEIGHT:0.2', 'G1 X60 Y60 Z%.1f' % (i * .2)] + ['G1 X%d Y%d E1' % q for q in ((120, 60), (120, 120), (60, 120), (60, 60))]
            (b.DATA / 'modelos' / 'p.gcode').write_text('\n'.join(lineas))
            o = io.BytesIO(); Image.new('RGB', (960, 720), (90, 95, 100)).save(o, 'JPEG')
            pedido = dict(id='p', bedSize=[200, 200], corners=[ver(0, 0, 0), ver(200, 0, 0), ver(200, 200, 0), ver(0, 200, 0)], image='data:image/jpeg;base64,' + base64.b64encode(o.getvalue()).decode(),
                          vertical=dict(bottom=ver(100, 100, 0), middle=ver(100, 100, 40), top=ver(100, 100, 80), middleMillimeters=40, millimeters=80))
            r = projection_check.preview(b, dict(id='p'), pedido)
            self.assertEqual(r['layers'], 59); self.assertIn('75 %', r['message'])
            im = np.asarray(Image.open(io.BytesIO(base64.b64decode(r['image'].split(',')[1])))); naranja = (im[..., 0] > 110) & (im[..., 2] < 80)
            self.assertGreater(naranja.sum(), 1000)
            self.assertEqual(projection_check.consume(b, dict(id='p'), dict(pedido, previewToken=r['token'], alignmentConfirmed=True))['projectionValidation'], 'manual-overlay-xyz-v1')


if __name__ == '__main__':
    unittest.main()
