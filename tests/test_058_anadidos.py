"""058: partes añadidas desde el clic derecho y modificador de rango de altura. Sin Orca ni impresoras."""
import io, sys, tempfile, unittest, zipfile
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(R), str(R / 'monitor_core')]
import anadidos, project_model


def volume(v, t):
    return sum((v[a][0] * (v[b][1] * v[c][2] - v[b][2] * v[c][1]) - v[a][1] * (v[b][0] * v[c][2] - v[b][2] * v[c][0]) + v[a][2] * (v[b][0] * v[c][1] - v[b][1] * v[c][0])) / 6 for a, b, c in t)


def cubo(group='1', pid='0', z0=0.):
    v = [(x * 10., y * 10., z0 + z * 10.) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    t = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    return dict(id=pid, objectId=pid, role='normal_part', name='Cubo', slot=1, group=group, plate='1', vertices=v, triangles=t, triangle_attributes={}, settings={})


class Formas(unittest.TestCase):
    def test_cerradas_y_hacia_afuera(self):
        for kind in ('cube', 'slab', 'cylinder', 'cone', 'sphere'):
            v, t = anadidos.unit(kind)
            edges = Counter((a, b) for x in t for a, b in ((x[0], x[1]), (x[1], x[2]), (x[2], x[0])))
            self.assertTrue(all(edges[(b, a)] == 1 and n == 1 for (a, b), n in edges.items()), kind)     # cada arista con su par opuesto: cerrada
            self.assertGreater(volume(v, t), 0, kind)                                                     # caras hacia afuera
            lo = [min(p[i] for p in v) for i in range(3)]; hi = [max(p[i] for p in v) for i in range(3)]
            self.assertEqual([round(x, 6) for x in lo + hi], [-.5, -.5, -.5, .5, .5, .5], kind)

    def test_volumenes_aproximados(self):
        cases = dict(cube=1, cylinder=3.14159 / 4, cone=3.14159 / 12, sphere=3.14159 / 6)
        for kind, expect in cases.items():
            v, t = anadidos.unit(kind); self.assertAlmostEqual(volume(v, t), expect, delta=expect * .03)


class Partes(unittest.TestCase):
    def base(self):
        return dict(parts=[cubo('1', '0'), cubo('2', '1')], colors=['#ffffff'], painted=False, plates=[dict(id='1', partIds=['0', '1'])], bounds=[[0, 0, 0], [10, 10, 10]], dimensions=[10, 10, 10])

    def test_anade_al_objeto_y_su_placa(self):
        spec = [dict(id='a1', target='2', role='modifier_part', shape='cylinder', size=[4, 4, 6], at=[5, 5, 5], settings=dict(infill=40, pattern='gyroid', walls=3, extruder=2)),
                dict(id='a2', target='1', role='negative_part', shape='cube', size=[2, 2, 2], at=[5, 5, 9])]
        d = anadidos.add_parts(self.base(), spec)
        mod = d['parts'][2]; neg = d['parts'][3]
        self.assertEqual((mod['role'], mod['group'], mod['id']), ('modifier_part', '2', '1+a1'))
        self.assertEqual(mod['settings'], {'sparse_infill_density': '40%', 'sparse_infill_pattern': 'gyroid', 'wall_loops': '3', 'extruder': '2'})
        self.assertIn('1+a1', d['plates'][0]['partIds']); self.assertEqual(neg['group'], '1')
        xs = [p[0] for p in mod['vertices']]; self.assertAlmostEqual(min(xs), 3); self.assertAlmostEqual(max(xs), 7)

    def test_objeto_que_ya_no_existe_se_salta(self):
        d = anadidos.add_parts(self.base(), [dict(id='a1', target='9', role='modifier_part', shape='cube', size=[1, 1, 1], at=[0, 0, 0])])
        self.assertEqual(len(d['parts']), 2)

    def test_rechazos(self):
        for bad in ([dict(id='x', target='1', role='modifier_part', shape='cube', size=[1, 1, 1], at=[0, 0, 0])],
                    [dict(id='a1', target='1', role='otra', shape='cube', size=[1, 1, 1], at=[0, 0, 0])],
                    [dict(id='a1', target='1', role='modifier_part', shape='cube', size=[0, 1, 1], at=[0, 0, 0])],
                    [dict(id='a1', target='1', role='modifier_part', shape='cube', size=[1, 1, 1], at=[0, 0, 0], settings=dict(infill=140))],
                    [dict(id='a1', target='1', role='modifier_part', shape='cube', size=[1, 1, 1], at=[0, 0, 0], settings=dict(pattern='x'))]):
            with self.assertRaises(ValueError):
                anadidos.add_parts(self.base(), bad)

    def test_archivo_ajustado_al_tamano(self):
        carga = lambda path: dict(parts=[cubo()])
        d = anadidos.add_parts(self.base(), [dict(id='a1', target='1', role='normal_part', shape='file', file='x.stl', size=[20, 20, 5], at=[30, 0, 2.5])], load=carga)
        p = d['parts'][2]; xs = [v[0] for v in p['vertices']]; zs = [v[2] for v in p['vertices']]
        self.assertEqual((min(xs), max(xs), min(zs), max(zs)), (20, 40, 0, 5))

    def test_rangos(self):
        r = anadidos.validate_ranges({'1': [dict(**{'from': 5, 'to': 10}, layer_height=.12, infill=50), dict(**{'from': 0, 'to': 5}, walls=4)]})
        self.assertEqual([x[:2] for x in r['1']], [(0, 5), (5, 10)])
        xml = anadidos.ranges_xml(r, {'1': 1}, '0.2'); root = ET.fromstring(xml)
        rng = root.find('object').findall('range'); self.assertEqual(root.find('object').get('id'), '1')
        self.assertEqual({o.get('opt_key'): o.text for o in rng[1].findall('option')}, {'extruder': '0', 'layer_height': '0.12', 'sparse_infill_density': '50%'})
        with self.assertRaises(ValueError):
            anadidos.validate_ranges({'1': [dict(**{'from': 0, 'to': 5}), dict(**{'from': 4, 'to': 8})]})
        with self.assertRaises(ValueError):
            anadidos.validate_ranges({'1': [dict(**{'from': 3, 'to': 3})]})

    def test_3mf_lleva_partes_y_rangos(self):
        spec = [dict(id='a1', target='1', role='modifier_part', shape='cube', size=[4, 4, 4], at=[5, 5, 5], settings=dict(infill=80, extruder=2))]
        d = anadidos.add_parts(self.base(), spec); d = dict(d, heightRanges=anadidos.validate_ranges({'2': [dict(**{'from': 2, 'to': 6}, layer_height=.1)]}))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'p.3mf'
            project_model.write_project(dict(d, preservePlacement=False), out, dict(layer_height='0.2', filament_colour=['#fff', '#000']), {'0': 1, '1': 1}, [200, 200, 200])
            with zipfile.ZipFile(out) as z:
                meta = ET.fromstring(z.read('Metadata/model_settings.config')); ranges = ET.fromstring(z.read('Metadata/layer_config_ranges.xml'))
        part = [p for o in meta.findall('object') for p in o.findall('part') if p.get('subtype') == 'modifier_part'][0]
        md = {m.get('key'): m.get('value') for m in part.findall('metadata')}
        self.assertEqual((md['extruder'], md['sparse_infill_density']), ('2', '80%'))
        self.assertEqual(sum(1 for m in part.findall('metadata') if m.get('key') == 'extruder'), 1)
        self.assertEqual(ranges.find('object').get('id'), '2')      # el segundo objeto escrito


if __name__ == '__main__':
    unittest.main()
