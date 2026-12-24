"""057: mezclas de colores (formato de Snapmaker Orca) y su laminado con el motor de Snapmaker. Sin impresoras ni motor."""
import io, json, tempfile, unittest, zipfile
from pathlib import Path
import mezclas
import mezcla_motor as mm

FILA = '2,4,1,1,40,0,g24,w60/40,m0,z0,xa0,xb0,d0,o0,u5'
TRIPLE = '1,2,1,1,20,0,g123,w40/20/40,m0,z0,xa0,xb0,d0,o0,u6'
BORRADA = '1,3,1,1,50,0,g13,w50/50,m0,z0,xa0,xb0,d1,o0,u7'


class Formato(unittest.TestCase):
    def test_leer_fila(self):
        r = mezclas.parse_row(FILA)
        self.assertEqual((r['ids'], r['weights'], r['stable'], r['deleted']), ([2, 4], [60, 40], 5, False))

    def test_las_borradas_no_cuentan(self):
        filas = mezclas.parse(';'.join([FILA, BORRADA, TRIPLE]))
        self.assertEqual([r['stable'] for r in filas], [5, 6])

    def test_editar_conserva_el_resto_de_la_receta(self):
        nueva = mezclas.build_row([2, 4], [70, 30], 5, base=FILA)
        self.assertEqual(nueva, '2,4,1,1,30,0,g24,w70/30,m0,z0,xa0,xb0,d0,o0,u5')

    def test_mezcla_nueva(self):
        fila = mezclas.build_row([1, 3, 4], [50, 25, 25], 29)
        r = mezclas.parse_row(fila)
        self.assertEqual((r['ids'], r['weights'], r['stable'], r['deleted']), ([1, 3, 4], [50, 25, 25], 29, False))


class Validar(unittest.TestCase):
    def test_validas(self):
        self.assertEqual(len(mezclas.validate([FILA, TRIPLE], 4)), 2)

    def test_rechazos(self):
        malas = [[FILA.replace('g24', 'g25')],           # T5 no existe en una impresora de 4
                 [FILA.replace('w60/40', 'w60/30')],     # no suma 100
                 [FILA.replace('g24', 'g22')],           # filamento repetido
                 [BORRADA], [FILA, FILA], 'texto', [1]]
        for m in malas:
            with self.assertRaises(ValueError, msg=str(m)):
                mezclas.validate(m, 4)

    def test_componentes_fisicos(self):
        filas = mezclas.validate([FILA, TRIPLE], 4)
        self.assertEqual(mezclas.components(3, 4, filas), [3])
        self.assertEqual(mezclas.components(5, 4, filas), [2, 4])
        self.assertEqual(mezclas.components(6, 4, filas), [1, 2, 3])

    def test_ajustes_incluyen_reparto_en_altura(self):
        # Sin las claves dithering_* Snapmaker Orca 2.4.2 se cae al laminar mezclas (medido en 057).
        s = mezclas.settings_for(mezclas.validate([FILA], 4), {}, '1')
        self.assertEqual(s['mixed_filament_definitions'], FILA)
        self.assertEqual(s['mixed_filament_gradient_mode'], '1')
        for k in ('dithering_local_z_mode', 'dithering_local_z_whole_objects', 'dithering_local_z_infill', 'dithering_local_z_direct_multicolor'):
            self.assertEqual(s[k], '1', k)
        s = mezclas.settings_for([], {'dithering_local_z_mode': ['0']})
        self.assertEqual(s['dithering_local_z_mode'], '0')


class Motor(unittest.TestCase):
    def gcode(self, texto):
        f = tempfile.NamedTemporaryFile('w', suffix='.gcode', delete=False, encoding='utf8'); f.write(texto); f.close()
        return f.name

    def test_medir_torre_y_piezas(self):
        g = self.gcode(';TYPE:Outer wall\nG1 X10 Y10\nG1 X50 Y40 E1\n;TYPE:Prime tower\nG1 X200 Y5\nG1 X260 Y90 E2\n;TYPE:Custom\nG1 X0 Y0 E1\n')
        b = mm.measure(g)
        self.assertEqual(b['parts'], [10, 10, 50, 40]); self.assertEqual(b['tower'], [200, 5, 260, 90])
        self.assertTrue(mm.tower_ok(b, (270, 270)))
        self.assertFalse(mm.tower_ok(dict(b, tower=[40, 5, 100, 90]), (270, 270)))   # choca
        self.assertFalse(mm.tower_ok(dict(b, tower=[220, 5, 280, 90]), (270, 270)))  # se sale de la cama

    def test_recolocar_torre_con_su_tamano_real(self):
        b = {'parts': [60, 100, 205, 215], 'tower': [10, 10, 92, 95]}
        x, y = mm.place_tower(b, (270, 270), origin=(9, 9))
        t = [x + 1, y + 1, x + 1 + 82, y + 1 + 85]  # la huella empieza 1 mm después del origen (como en b)
        self.assertTrue(mm.tower_ok({'parts': b['parts'], 'tower': t}, (270, 270)), (x, y))
        self.assertIsNone(mm.place_tower({'parts': [5, 5, 265, 265], 'tower': [0, 0, 82, 85]}, (270, 270), (0, 0)))

    def test_copia_para_snapmaker(self):
        src = Path(tempfile.mkdtemp()) / 'p.3mf'
        with zipfile.ZipFile(src, 'w') as z:
            z.writestr('3D/3dmodel.model', '<model><metadata name="Application">OrcaSlicer-2.5.3</metadata><metadata name="BambuStudio:3mfVersion">1</metadata></model>')
            z.writestr('Metadata/model_settings.config', '<config><plate><metadata key="plater_id" value="1"/><model_instance></model_instance></plate></config>')
            z.writestr('Metadata/project_settings.config', json.dumps({'wipe_tower_x': ['9'], 'wipe_tower_y': ['9']}))
            z.writestr('[Content_Types].xml', '<Types></Types>')
        dst = src.with_name('s.3mf')
        mm.adapt(src, dst, {n: b'png' for n in list(mm.THUMBS.values()) + ['Metadata/plate_1_small.png']})
        with zipfile.ZipFile(dst) as z:
            modelo = z.read('3D/3dmodel.model').decode(); cfg = z.read('Metadata/model_settings.config').decode()
            self.assertIn(mm.APPLICATION, modelo); self.assertIn('Snapmaker_Orca:3mfVersion', modelo)  # no reacomoda las piezas
            for k, v in mm.THUMBS.items():
                self.assertIn('key="%s" value="%s"' % (k, v), cfg); self.assertEqual(z.read(v), b'png')  # no dibuja (no se cae)
            self.assertIn(b'png', z.read('[Content_Types].xml'))
        moved = src.with_name('t.3mf'); mm.set_tower(dst, moved, 180.5, 6)
        with zipfile.ZipFile(moved) as z:
            c = json.loads(z.read('Metadata/project_settings.config'))
        self.assertEqual((c['wipe_tower_x'], c['wipe_tower_y']), (['180.5'], ['6']))

    def test_imagen_de_la_placa(self):
        parts = [dict(vertices=[[10, 10, 0], [60, 10, 0], [10, 60, 0], [10, 10, 20]], triangles=[[0, 1, 2], [0, 1, 3], [0, 2, 3], [1, 2, 3]], slot=1)]
        img = mm.render(parts, (270, 270), lambda p: (200, 30, 30))
        self.assertEqual(img.size, (512, 512)); self.assertTrue(img.getbbox())
        out = io.BytesIO(); img.save(out, 'PNG'); self.assertGreater(len(out.getvalue()), 200)


if __name__ == '__main__':
    unittest.main()
