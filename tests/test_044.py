"""044: «Guardar como» e «Importar». Ningún original cambia; el archivo nuevo conserva piezas, claves y cambios."""
import hashlib, json, shutil, sys, tempfile, time, unittest, zipfile
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core'), str(R / 'tests')]
import project_model as pm

CUBE = 'solid c\n' + ''.join(f'facet normal 0 0 0\nouter loop\nvertex {a}\nvertex {b}\nvertex {c}\nendloop\nendfacet\n' for a, b, c in [
    ('0 0 0', '20 0 0', '20 20 0'), ('0 0 0', '20 20 0', '0 20 0'), ('0 0 10', '20 20 10', '20 0 10'), ('0 0 10', '0 20 10', '20 20 10'),
    ('0 0 0', '20 0 10', '20 0 0'), ('0 0 0', '0 0 10', '20 0 10'), ('0 20 0', '20 20 0', '20 20 10'), ('0 20 0', '20 20 10', '0 20 10'),
    ('0 0 0', '0 20 0', '0 20 10'), ('0 0 0', '0 20 10', '0 0 10'), ('20 0 0', '20 20 10', '20 20 0'), ('20 0 0', '20 0 10', '20 20 10')]) + 'endsolid c\n'


def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def key(p): return str(p.get('instanceKey') or p.get('group', 'root') or p['id'])


class Base(unittest.TestCase):
    def setUp(self):
        from workflow import Workflow as Engines
        self.tmp = Path(tempfile.mkdtemp()); self.e = Engines(self.tmp / 'slicer', auto_detect=False)
        self.printer = dict(id='printer-x', model='Snapmaker U1')

    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, source, name=None, text=None):
        folder = self.e.directory / 'proyectos' / hashlib.md5((name or str(source)).encode()).hexdigest(); folder.mkdir(parents=True, exist_ok=True)
        p = folder / (name or Path(source).name)
        if text is not None: p.write_text(text, encoding='utf8')
        else: shutil.copyfile(source, p)
        return str(p)

    def wait(self, result):
        for _ in range(400):
            op = self.e.operations.get(result['operation'], {})
            if op.get('state') == 'completed': return op['project']
            if op.get('state') == 'failed': self.fail(op.get('message'))
            time.sleep(.05)
        self.fail('sin terminar')

    def two_plates(self):
        """3MF de dos placas generado con el escritor de la aplicación (model_settings con <plate>)."""
        d = pm.load(R / 'tests' / 'fixtures' / 'referencia_u1.3mf')
        d = pm.assign_plates(d, [dict(id='n1', name='Placa 2')], {key(d['parts'][-1]): 'n1'})
        p = self.tmp / 'dos_placas.3mf'
        pm.write_project(d, p, dict(printable_area=['0x0', '270x0', '270x270', '0x270'], filament_colour=['#ff0000', '#00ff00']),
                         {q['id']: 1 for q in d['parts']}, [270, 270, 270], workspace=True)
        return self.put(p)


class GuardarComo(Base):
    """059: el archivo guardado lleva la escena ya aplicada (cualquier programa la ve igual) y la posición exacta."""
    def box(self, parts):
        vs = [v for p in parts if p.get('role', 'normal_part') == 'normal_part' for v in p['vertices']]
        return [[min(v[i] for v in vs) for i in range(3)], [max(v[i] for v in vs) for i in range(3)]]

    def test_3mf_lleva_los_cambios_dentro(self):
        import guardar_como, project_workspace
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf'); before = sha(src); orig = pm.load(src)
        k = key(orig['parts'][0]); dims = orig['dimensions']
        w = dict(form=dict(colors=['#123456', '#abcdef'], objectEdits={k: dict(position=[60, 70, 0], scale=[1.5, 1.5, 1.5])}, process='x', mapping={'0': 2, '1': 1}), plate='1', plateDimensions={})
        r = guardar_como.save(self.e, self.printer, dict(project=src, name='mi copia?.3mf', workspace=w))
        self.assertEqual(sha(src), before)                                   # el original no cambia
        new = self.wait(r)['path']; self.assertTrue(new.endswith('mi copia.3mf'))
        d = pm.load(new)
        self.assertEqual([len(p['triangles']) for p in d['parts']], [len(p['triangles']) for p in orig['parts']])
        lo, hi = self.box(d['parts'])
        for i in range(3): self.assertAlmostEqual(hi[i] - lo[i], dims[i] * 1.5, places=3)   # tamaño aplicado en la malla
        self.assertAlmostEqual((lo[0] + hi[0]) / 2, 60, places=3); self.assertAlmostEqual((lo[1] + hi[1]) / 2, 70, places=3); self.assertAlmostEqual(lo[2], 0, places=3)
        self.assertEqual([p['slot'] for p in d['parts']], [2, 1])           # slots elegidos, escritos en el archivo
        with zipfile.ZipFile(new) as z: cfg = json.loads(z.read('Metadata/project_settings.config'))
        self.assertEqual(cfg['filament_colour'][:2], ['#123456', '#abcdef'])   # colores visibles también en otros programas
        form = project_workspace.read(self.e, self.printer, new)['form']
        nk = key(d['parts'][0])
        self.assertEqual(form['objectEdits'], {nk: dict(position=[60.0, 70.0, 0.0], rotation=[0, 0, 0], scale=[1, 1, 1])})  # sin repetir el cambio
        self.assertEqual(form['colors'][:2], ['#123456', '#abcdef']); self.assertNotIn('mapping', form)
        other = project_workspace.read(self.e, dict(self.printer, model='Flashforge AD5X'), new)
        self.assertIn('objectEdits', other['form']); self.assertNotIn('colors', other['form']); self.assertNotIn('process', other['form'])

    def test_duplicados_y_copias_son_objetos_del_archivo(self):
        import guardar_como, project_workspace
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf'); orig = pm.load(src); k = key(orig['parts'][0])
        w = dict(form=dict(objectClones=[dict(id='k1', source=k)], objectCopies=[dict(id='c1', source=k)],
                           objectEdits={k: dict(position=[50, 50, 0]), k + '#k1': dict(position=[120, 50, 0]), k + '~c1': dict(position=[190, 50, 0], rotation=[0, 0, 90])}), plate='1')
        new = self.wait(guardar_como.save(self.e, self.printer, dict(project=src, name='tres', workspace=w)))['path']
        d = pm.load(new); groups = {}
        for p in d['parts']: groups.setdefault(key(p), []).append(p)
        self.assertEqual(len(groups), 3)
        centers = sorted(round((self.box(g)[0][0] + self.box(g)[1][0]) / 2, 3) for g in groups.values())
        self.assertEqual(centers, [50.0, 120.0, 190.0])
        form = project_workspace.read(self.e, self.printer, new)['form']
        self.assertNotIn('objectClones', form); self.assertNotIn('objectCopies', form); self.assertEqual(len(form['objectEdits']), 3)

    def test_eliminado_no_se_guarda_y_partes_anadidas_si(self):
        import guardar_como
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf'); orig = pm.load(src); k = key(orig['parts'][0])
        w = dict(form=dict(objectClones=[dict(id='k1', source=k)], objectEdits={k + '#k1': dict(deleted=True)},
                           addedParts=[dict(id='a1', target=k, role='negative_part', shape='cube', size=[5, 5, 5], at=[0, 0, 0], settings={})]), plate='1')
        new = self.wait(guardar_como.save(self.e, self.printer, dict(project=src, name='uno', workspace=w)))['path']
        d = pm.load(new)
        self.assertEqual(len({key(p) for p in d['parts']}), 1)
        self.assertIn('negative_part', [p.get('role') for p in d['parts']])

    def test_stl_pasa_a_3mf_con_la_escena(self):
        import guardar_como, project_workspace
        src = self.put(None, 'cubo.stl', CUBE); orig = pm.load(src); self.assertEqual(key(orig['parts'][0]), 'root')
        w = dict(form=dict(objectEdits={'root': dict(position=[100, 100, 0], rotation=[0, 0, 45])}, objectCopies=[dict(source='root', id='c1')], colors=['#ff0000']), plate='1')
        new = self.wait(guardar_como.save(self.e, self.printer, dict(project=src, name='', workspace=w)))['path']
        self.assertTrue(new.endswith('cubo_modificado.3mf'))
        d = pm.load(new); self.assertEqual(len(d['parts']), 2)
        self.assertEqual(len({key(p) for p in d['parts']}), 2)
        lo, hi = self.box(d['parts'][:1]); self.assertAlmostEqual(hi[0] - lo[0], 20 * 2 ** .5, places=3)   # giro de 45° aplicado

    def test_un_estado_guardado_aqui_manda_sobre_el_del_archivo(self):
        import guardar_como, project_workspace
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf')
        new = self.wait(guardar_como.save(self.e, self.printer, dict(project=src, name='a', workspace=dict(form=dict(colors=['#111111'])))))['path']
        project_workspace.write(self.e, self.printer, dict(project=new, workspace=dict(form=dict(colors=['#222222']))))
        self.assertEqual(project_workspace.read(self.e, self.printer, new)['form']['colors'], ['#222222'])

    def test_nombres(self):
        import guardar_como
        self.assertEqual(guardar_como.clean_name('..\\x/../a:b*?.STL', 'f'), 'ab.3mf')
        self.assertEqual(guardar_como.clean_name('   ', 'base_modificado'), 'base_modificado.3mf')


class Importar(Base):
    def test_en_la_placa_actual(self):
        import importar
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf'); before = sha(src); orig = pm.load(src)
        cube = self.put(None, 'cubo.stl', CUBE); cube_sha = sha(cube)
        r = importar.merge(self.e, self.printer, dict(project=src, imported=cube, target='current', workspace=dict(form={}, plate='1')))
        new = self.wait(r)['path']; d = pm.load(new)
        self.assertEqual(sha(src), before); self.assertEqual(sha(cube), cube_sha)
        n = len(orig['parts'])
        self.assertEqual([(p['id'], key(p)) for p in d['parts'][:n]], [(p['id'], key(p)) for p in orig['parts']])   # lo de antes, igual
        self.assertEqual(len(d['parts']), n + 1); added = d['parts'][-1]
        self.assertEqual(added['plate'], '1'); self.assertEqual(len(d['plates']), len(orig['plates']))
        self.assertEqual(added['name'], 'cubo')
        self.assertAlmostEqual(added['bounds'][0][2], 0, places=6)                                                    # apoyada en la cama
        self.assertGreaterEqual(added['bounds'][0][0], orig['plates'][0]['bounds'][1][0] + 9.99)                       # al lado, sin encimarse
        self.assertEqual(r['merged']['objects'], 1)

    def test_en_una_placa_nueva(self):
        import importar, project_workspace
        src = self.two_plates(); orig = pm.load(src); self.assertEqual(len(orig['plates']), 2)
        other = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf', 'otra.3mf')
        r = importar.merge(self.e, self.printer, dict(project=src, imported=other, target='new', workspace=dict(form=dict(extraPlates=[dict(id='n3', name='Placa 3')]), plate='2')))
        new = self.wait(r)['path']; d = pm.load(new)
        self.assertNotIn('unassigned', [p['id'] for p in d['plates']])
        w = project_workspace.read(self.e, self.printer, new)
        self.assertEqual([x['id'] for x in w['form']['extraPlates']], ['n3', 'n4']); self.assertEqual(w['plate'], 'n4')
        moved = pm.assign_plates(d, w['form']['extraPlates'], w['form']['objectPlates'])
        imported = [p for p in moved['parts'][len(orig['parts']):]]
        self.assertTrue(imported and all(p['plate'] == 'n4' for p in imported))
        self.assertEqual([p['plate'] for p in moved['parts'][:len(orig['parts'])]], [p['plate'] for p in orig['parts']])
        sel = pm.select_plate(moved, 'n4'); self.assertEqual(len(sel['parts']), len(imported))

    def test_el_mismo_archivo_no(self):
        import importar
        src = self.put(R / 'tests' / 'fixtures' / 'referencia_u1.3mf')
        with self.assertRaises(ValueError): importar.merge(self.e, self.printer, dict(project=src, imported=src, workspace=dict(form={})))


class CostosDelMes(unittest.TestCase):
    """Costo guardado al terminar, recalculado del historial, acumulado por máquina y del taller, y mes anterior."""
    def setUp(self):
        import threading, time as t
        from types import SimpleNamespace as NS
        import costos, bobinas, consumo_vivo
        self.d = tempfile.mkdtemp(); now = int(t.time() * 1000); self.now = now
        prev = int(t.mktime((*(lambda y, m: (y - 1, 12) if m == 1 else (y, m - 1))(*t.localtime()[:2]), 15, 12, 0, 0, 0, 0, -1)) * 1000)
        self.prev = t.strftime('%Y-%m', t.localtime(prev / 1000))
        ps = [dict(id='u1', name='lava', model='U1'), dict(id='ad', name='AD5X', model='AD5X')]
        self.b = NS(DATA=Path(self.d), printers=lambda: ps, printer=lambda i: next((p for p in ps if p['id'] == i), None), READINGS={})
        self.runs = [dict(id='r1', printer='u1', name='a', status='completed', firstSeen=now - 7200e3, finished=now - 3600e3, duration=7200, planned=[dict(slot=1, grams=100)], slots=[dict(slot=1, color='#ff0000')]),
                     dict(id='r2', printer='ad', name='b', status='cancelled', firstSeen=now - 3600e3, finished=now - 1800e3, duration=1800, progress=50, planned=[dict(slot=2, grams=40)], slots=[]),
                     dict(id='r0', printer='u1', name='viejo', status='completed', firstSeen=prev, finished=prev + 3600e3, duration=3600, planned=[dict(slot=1, grams=10)], slots=[])]
        store = dict(spools=[dict(id='s1', price=20., initial=1000., color='#00ff00', number=3)])
        self.saved = (bobinas.open_store, bobinas.runs, consumo_vivo.current)
        bobinas.open_store = lambda _d: NS(lock=threading.RLock(), data=dict(ledger={'r1|1': dict(spool='s1', grams=100)}), view=lambda: store)
        bobinas.runs = lambda b: [dict(r) for r in self.runs]
        consumo_vivo.current = lambda *a: {}
        self.e = NS(lock=threading.RLock(), jobs={})
        costos.save(self.b, dict(printer='u1', price=3000, lifeHours=3000, watts=100, kwh=.1, maintenancePct=0, partsPct=0, currency='$'))

    def tearDown(self):
        import bobinas, consumo_vivo
        bobinas.open_store, bobinas.runs, consumo_vivo.current = self.saved; shutil.rmtree(self.d, ignore_errors=True)

    def test_mes_por_maquina_y_taller(self):
        import costos
        m = costos.month(self.b, self.e)
        u = m['machines']['u1']; a = m['machines']['ad']
        self.assertAlmostEqual(u['breakdown']['filament'], 2.0)                    # 100 g × 20/1000
        self.assertAlmostEqual(u['breakdown']['wear'], 2.0); self.assertAlmostEqual(u['breakdown']['power'], .02)
        self.assertAlmostEqual(u['total'], 4.02); self.assertEqual(u['prints'], 1); self.assertAlmostEqual(u['grams'], 100)
        self.assertEqual(a['unpriced'], 0); self.assertGreater(a['breakdown']['filament'], 0); self.assertTrue(a['missingValue'])   # 059: precio estimado; self.assertFalse(u['missingValue'])
        self.assertAlmostEqual(m['shop']['total'], u['total'] + a['total']); self.assertEqual(m['shop']['prints'], 2)
        self.assertAlmostEqual(u['share'] + a['share'], 1)
        self.assertAlmostEqual(m['previous'], 1.01 + .2)                             # mes anterior: 1 h de desgaste+luz + 10 g a 0,02 (precio estimado, 059)
        self.assertEqual(m['shop']['recalculated'], 2)                               # aún sin costo guardado
        old = costos.month(self.b, self.e, self.prev); self.assertEqual(old['shop']['prints'], 1); self.assertIsNone(old['previous'])
        self.assertEqual([x['month'] for x in m['months']][-1], self.prev)

    def test_al_terminar_se_guarda_con_las_tarifas_de_ese_momento(self):
        import costos
        costos.record(self.b, self.e)                                                # primera vez: marca desde cuándo
        self.assertEqual(costos.load(self.b).get('history'), {})                     # lo anterior no se «congela»: se recalcula
        self.runs.append(dict(id='r3', printer='u1', name='c', status='completed', firstSeen=self.now, finished=int(__import__('time').time() * 1000) + 1000, duration=3600, planned=[dict(slot=1, grams=50)], slots=[]))
        self.assertEqual(costos.record(self.b, self.e), 1)
        costos.save(self.b, dict(printer='u1', price=6000, lifeHours=3000, watts=100, kwh=.1, maintenancePct=0, partsPct=0))
        m = costos.month(self.b, self.e); r3 = next(x for x in m['prints'] if x['id'] == 'r3')
        self.assertAlmostEqual(r3['total'], 1.0 + .01 + 1.0); self.assertFalse(r3['recalculated'])   # tarifa de cuando terminó (1 $/h) + 50 g a precio estimado (059)
        self.assertEqual(costos.record(self.b, self.e), 0)                          # nunca se guarda dos veces


class Multimaterial(unittest.TestCase):
    """044: pestaña «Multimaterial» de Ajustes de impresión, con los nombres del laminador oficial de cada marca."""
    def test_campos_por_marca_con_nombres_oficiales(self):
        import settings_editor as s
        mm = lambda v, lang='es': {f['key']: f for f in s.editor_values('process', {}, v, lang) if f['group'] == 'Multimaterial'}
        ff, bbl, cr, sm = mm('Flashforge'), mm('BBL'), mm('Creality'), mm('Snapmaker')
        self.assertEqual(len(ff), len(s.MULTIMATERIAL))                              # Orca-Flashforge tiene todos
        self.assertNotIn('wipe_tower_wall_type', cr); self.assertNotIn('wipe_tower_bridging', bbl); self.assertNotIn('prime_tower_skip_points', sm)
        for v in (ff, bbl, cr, sm): self.assertTrue({'enable_prime_tower', 'prime_volume', 'flush_into_support', 'interlocking_beam'} <= set(v))
        self.assertEqual(ff['prime_volume']['label'], 'Volumen de purga'); self.assertEqual(ff['prime_volume']['section'], 'Torre de Purga')
        self.assertEqual(mm('Creality', 'en')['prime_volume']['label'], 'Prime volume')
        self.assertEqual(ff['prime_tower_infill_gap']['value'], '150%')               # lo que usa el motor si el perfil no lo trae

    def test_solo_esta_impresion_llega_al_motor(self):
        import settings_editor as s
        v = s.validate('process', {'prime_volume': 30, 'wipe_tower_extra_spacing': 120, 'support_filament': '2', 'enable_prime_tower': True, 'standby_temperature_delta': -150}, {})
        self.assertEqual(v, {'prime_volume': '30', 'wipe_tower_extra_spacing': '120%', 'support_filament': '2', 'enable_prime_tower': '1', 'standby_temperature_delta': '-150'})
        for bad in ({'prime_volume': -1}, {'support_filament': '17'}, {'wipe_tower_wall_type': 'triangulo'}, {'wipe_tower_rotation_angle': 45}):
            with self.assertRaises(ValueError): s.validate('process', bad, {})


if __name__ == '__main__':
    unittest.main()
