"""065: pintado por región — write_project pinta las caras exactas de una región al slot elegido, y sin regiones el
resultado es idéntico (aditivo; la regresión de colores no cambia). Paridad JS↔motor: las caras son índices de triángulo
originales, el mismo orden que recorre write_project (y que escribe mesh_io.write_scene para el visor)."""
import os, sys, tempfile, unittest
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import project_model as pm, face_properties
from paint_mapping import states

HERE = os.path.dirname(os.path.abspath(__file__))
# Fixtures pintados conocidos (dentro y fuera del repo); el test se salta si no hay ninguno.
CANDIDATOS = [
    os.path.join(HERE, 'fixtures', 'pintado.3mf'),
    os.path.join(HERE, '..', '..', 'fixtures', 'usuario', 'U1_Aros_Cerrados_V2.3mf'),
    os.path.join(HERE, '..', '..', 'fixtures', 'Letter_and_Name.3mf'),
    os.path.join(HERE, '..', '..', 'fixtures', 'Barrilitos_CREATOR5_PRO.3mf'),
]

def fixture_pintado():
    for p in CANDIDATOS:
        if os.path.exists(p):
            try:
                d = pm.load(p)
                if d.get('plates'):
                    d = pm.select_plate(d, d['plates'][0]['id'])
                if any(q.get('role', 'normal_part') == 'normal_part' and face_properties.has_color(q) for q in d['parts']):
                    return p, d
            except Exception:
                continue
    return None, None


class PintadoPorRegion(unittest.TestCase):
    def setUp(self):
        self.path, self.d = fixture_pintado()
        if not self.path:
            self.skipTest('sin fixture pintado disponible')
        self.part = next(q for q in self.d['parts']
                         if q.get('role', 'normal_part') == 'normal_part' and face_properties.has_color(q))
        self.pid = self.part['id']
        attrs = self.part['triangle_attributes']
        self.pc = lambda j: (attrs.get(j, {}) if isinstance(attrs, dict) else (attrs[j] if attrs else {})).get('paint_color', '')

    def _write(self, out, paint_mapping=None, paint_regions=None):
        pm.write_project(self.d, out, dict(layer_height='0.2', filament_colour=['#fff', '#f00', '#0f0', '#00f']),
                         {q['id']: 1 for q in self.d['parts']}, [2000, 2000, 2000],
                         paint_mapping=paint_mapping, paint_regions=paint_regions)

    def _read_states(self, path, part_index):
        dd = pm.load(path)
        p = dd['parts'][part_index]
        at = p['triangle_attributes']
        def g(j):
            a = at.get(j, {}) if isinstance(at, dict) else (at[j] if at else {})
            return states(a.get('paint_color', '')) if a.get('paint_color') else frozenset()
        return g

    def test_region_pinta_sus_caras_y_no_las_demas(self):
        painted = [(j, states(self.pc(j))) for j in range(len(self.part['triangles'])) if self.pc(j) and states(self.pc(j))]
        self.assertTrue(painted, 'la pieza elegida no tiene caras pintadas')
        Z = Counter(z for _, s in painted for z in s).most_common(1)[0][0]
        zona = [j for j, s in painted if Z in s]
        region, resto = zona[:15], zona[15:30]
        R, CTRL = 4, 2
        part_index = self.d['parts'].index(self.part)
        with tempfile.TemporaryDirectory() as td:
            con = os.path.join(td, 'con.3mf'); sin = os.path.join(td, 'sin.3mf')
            self._write(con, paint_mapping={self.pid: {Z: CTRL}},
                        paint_regions={self.pid: [{'faces': region, 'slot': R}]})
            self._write(sin, paint_mapping={self.pid: {Z: CTRL}})
            g1 = self._read_states(con, part_index)
            g0 = self._read_states(sin, part_index)
            # las caras de la región llevan su slot elegido
            for j in region:
                self.assertEqual(g1(j), frozenset({R}), 'cara de región no pintada a su slot')
            # el resto de la zona sigue su mapeo normal (no lo toca la región)
            for j in (resto or region[:1]):
                self.assertEqual(g1(j), frozenset({CTRL}))
            # sin regiones, esas mismas caras van al mapeo normal (aditividad)
            for j in region:
                self.assertEqual(g0(j), frozenset({CTRL}))

    def test_sin_regiones_identico_al_mapeo_normal(self):
        """Aditividad total: paint_regions vacío/None no cambia ni una cara (la regresión de colores sigue en 0)."""
        part_index = self.d['parts'].index(self.part)
        Z = Counter(z for _, s in ((j, states(self.pc(j))) for j in range(len(self.part['triangles'])) if self.pc(j))
                    for z in s).most_common(1)[0][0]
        with tempfile.TemporaryDirectory() as td:
            a = os.path.join(td, 'a.3mf'); b = os.path.join(td, 'b.3mf')
            self._write(a, paint_mapping={self.pid: {Z: 2}})
            self._write(b, paint_mapping={self.pid: {Z: 2}}, paint_regions={})
            self._write(os.path.join(td, 'c.3mf'), paint_mapping={self.pid: {Z: 2}}, paint_regions={self.pid: []})
            ga, gb = self._read_states(a, part_index), self._read_states(b, part_index)
            for j in range(len(self.part['triangles'])):
                self.assertEqual(ga(j), gb(j), 'paint_regions vacío cambió una cara')


if __name__ == '__main__':
    unittest.main()
