"""058: «Añadir pieza / negativa / modificador / bloqueo de soportes / forzado de soportes» (el menú de Orca) y
«Modificador de rango de altura». Es el mismo cálculo que web/anadir.js: cada forma se genera con los mismos números
(centro y tamaño en las coordenadas del objeto, como guarda la vista), así lo que se ve es lo que se lamina.
El archivo original no cambia: las partes añadidas viven en el formulario del proyecto, como cortes y duplicados.
Vale para todas las impresoras: el 3MF que recibe el motor lleva las partes con su tipo y sus ajustes."""
import math, re
from xml.sax.saxutils import quoteattr

ROLES = ('normal_part', 'negative_part', 'modifier_part', 'support_blocker', 'support_enforcer')
SHAPES = ('cube', 'cylinder', 'sphere', 'cone', 'slab', 'file')
PATTERNS = ('gyroid', 'grid', 'honeycomb', 'cubic', 'zig-zag', 'triangles', 'line', 'lightning', 'concentric', 'adaptivecubic')
_ID = re.compile(r'a[0-9]{1,5}')
SEGMENTS, RINGS = 48, 16


def key(p):
    return str(p.get('instanceKey') or p.get('group', 'root') or p['id'])


# ---- formas (lado 1, centradas en el origen; z de -0.5 a 0.5). Mismo orden de vértices y caras que anadir.js.
def unit(kind):
    if kind in ('cube', 'slab'):
        v = [(x, y, z) for z in (-.5, .5) for y in (-.5, .5) for x in (-.5, .5)]
        t = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4), (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
        return v, t
    n = SEGMENTS; ring = [(.5 * math.cos(2 * math.pi * i / n), .5 * math.sin(2 * math.pi * i / n)) for i in range(n)]
    if kind in ('cylinder', 'cone'):
        v = [(0., 0., -.5), (0., 0., .5)] + [(x, y, -.5) for x, y in ring]
        t = [(0, 2 + (i + 1) % n, 2 + i) for i in range(n)]
        if kind == 'cone':
            t += [(2 + i, 2 + (i + 1) % n, 1) for i in range(n)]
            return v, t
        v += [(x, y, .5) for x, y in ring]
        t += [(1, 2 + n + i, 2 + n + (i + 1) % n) for i in range(n)]
        for i in range(n):
            b0, b1, t0, t1 = 2 + i, 2 + (i + 1) % n, 2 + n + i, 2 + n + (i + 1) % n
            t += [(b0, b1, t1), (b0, t1, t0)]
        return v, t
    if kind == 'sphere':
        m = RINGS; v = [(0., 0., .5), (0., 0., -.5)]
        for j in range(1, m):
            th = math.pi * j / m
            v += [(.5 * math.sin(th) * x * 2, .5 * math.sin(th) * y * 2, .5 * math.cos(th)) for x, y in ring]
        at = lambda j, k: 2 + (j - 1) * n + k % n
        t = [(0, at(1, k), at(1, k + 1)) for k in range(n)]
        for j in range(1, m - 1):
            for k in range(n):
                t += [(at(j, k), at(j + 1, k), at(j + 1, k + 1)), (at(j, k), at(j + 1, k + 1), at(j, k + 1))]
        t += [(1, at(m - 1, k + 1), at(m - 1, k)) for k in range(n)]
        return v, t
    raise ValueError('Forma no válida')


def _num(value, lo, hi, what):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not lo <= value <= hi:
        raise ValueError('Revisa ' + what + ' de la parte añadida')
    return float(value)


def settings_of(spec):
    """Ajustes del modificador (o de la pieza) con los nombres que lee el motor."""
    s = spec.get('settings') or {}
    if not isinstance(s, dict):
        raise ValueError('Ajustes de la parte añadida no válidos')
    out = {}
    if s.get('infill') is not None:
        out['sparse_infill_density'] = '%g%%' % _num(s['infill'], 0, 100, 'el relleno')
    if s.get('pattern'):
        if s['pattern'] not in PATTERNS:
            raise ValueError('Patrón de relleno no válido')
        out['sparse_infill_pattern'] = s['pattern']
    for name, k in (('walls', 'wall_loops'), ('top', 'top_shell_layers'), ('bottom', 'bottom_shell_layers')):
        if s.get(name) is not None:
            out[k] = str(int(_num(s[name], 0, 100, 'las capas')))
    if s.get('extruder') is not None:
        out['extruder'] = str(int(_num(s['extruder'], 1, 64, 'el filamento')))
    return out


def validate(added):
    if not added:
        return []
    if not isinstance(added, list) or len(added) > 200:
        raise ValueError('Partes añadidas no válidas')
    seen = set(); out = []
    for spec in added:
        if not isinstance(spec, dict) or not isinstance(spec.get('id'), str) or not _ID.fullmatch(spec['id']) or spec['id'] in seen:
            raise ValueError('Parte añadida no válida')
        seen.add(spec['id'])
        if spec.get('role') not in ROLES or spec.get('shape') not in SHAPES or not isinstance(spec.get('target'), str):
            raise ValueError('Parte añadida no válida')
        size = spec.get('size'); at = spec.get('at')
        if not isinstance(size, list) or len(size) != 3 or not isinstance(at, list) or len(at) != 3:
            raise ValueError('Parte añadida no válida')
        size = [_num(v, .05, 5000, 'el tamaño') for v in size]; at = [_num(v, -1e5, 1e5, 'la posición') for v in at]
        if spec['shape'] == 'file' and not isinstance(spec.get('file'), str):
            raise ValueError('Parte añadida no válida')
        out.append(dict(spec, size=size, at=at, name=str(spec.get('name') or '')[:120], settings_meta=settings_of(spec)))
    return out


def _file_mesh(path, load):
    """Todas las piezas del archivo en una sola malla (como «Cargar archivo» de Orca), con su caja."""
    data = load(path); verts = []; tris = []
    for p in data['parts']:
        if p.get('role', 'normal_part') != 'normal_part':
            continue
        base = len(verts); verts.extend(tuple(map(float, v)) for v in p['vertices']); tris.extend((a + base, b + base, c + base) for a, b, c in p['triangles'])
    if not tris:
        raise ValueError('El archivo no tiene piezas')
    lo = [min(v[i] for v in verts) for i in range(3)]; hi = [max(v[i] for v in verts) for i in range(3)]
    return verts, tris, lo, hi


def mesh(spec, load=None):
    """Vértices y caras ya colocados (coordenadas del objeto)."""
    sx, sy, sz = spec['size']; cx, cy, cz = spec['at']
    if spec['shape'] == 'file':
        if load is None:
            raise ValueError('No se pudo leer el archivo de la parte añadida')
        v, t, lo, hi = _file_mesh(spec['file'], load)
        dims = [max(1e-9, hi[i] - lo[i]) for i in range(3)]; mid = [(lo[i] + hi[i]) / 2 for i in range(3)]
        k = [spec['size'][i] / dims[i] for i in range(3)]
        return [((x - mid[0]) * k[0] + cx, (y - mid[1]) * k[1] + cy, (z - mid[2]) * k[2] + cz) for x, y, z in v], [tuple(x) for x in t]
    v, t = unit(spec['shape'])
    return [(x * sx + cx, y * sy + cy, z * sz + cz) for x, y, z in v], [tuple(x) for x in t]


NAMES = dict(normal_part='Pieza', negative_part='Volumen negativo', modifier_part='Modificador', support_blocker='Bloqueo de soportes', support_enforcer='Forzar soportes')
SHAPE_NAMES = dict(cube='Cubo', cylinder='Cilindro', sphere='Esfera', cone='Cono', slab='Losa', file='Archivo')


def add_parts(data, added, load=None):
    """Añade las partes al objeto que les toca (misma clave y placa que su pieza principal)."""
    specs = validate(added)
    if not specs:
        return data
    parts = list(data['parts']); plates = [dict(pl, partIds=list(pl.get('partIds', []))) for pl in data.get('plates') or []]
    for spec in specs:
        owners = [p for p in parts if key(p) == spec['target']]
        if not owners:
            continue      # el objeto ya no existe (p. ej. se cortó y solo quedó la otra mitad)
        owner = next((p for p in owners if p.get('role', 'normal_part') == 'normal_part'), owners[0])
        verts, tris = mesh(spec, load)
        pid = owner['id'] + '+' + spec['id']
        part = dict(id=pid, objectId=pid, role=spec['role'], name=spec['name'] or NAMES[spec['role']] + ' · ' + SHAPE_NAMES[spec['shape']], slot=owner.get('slot', 1),
                    group=owner.get('group', 'root'), plate=owner.get('plate'), vertices=verts, triangles=tris, triangle_attributes={}, settings=spec['settings_meta'], added=spec['id'])
        if owner.get('instanceKey'):
            part['instanceKey'] = owner['instanceKey']
        if spec['role'] == 'normal_part':
            part.pop('settings')
            part['settings'] = {}
            if spec['settings_meta'].get('extruder'):
                part['slot'] = int(spec['settings_meta']['extruder'])
        parts.append(part)
        for pl in plates:
            if owner['id'] in pl['partIds']:
                pl['partIds'].append(pid)
    return dict(data, parts=parts, plates=plates)


# ---- «Modificador de rango de altura»: Metadata/layer_config_ranges.xml (formato de Orca/BambuStudio).
def validate_ranges(ranges):
    if not ranges:
        return {}
    if not isinstance(ranges, dict) or len(ranges) > 200:
        raise ValueError('Rangos de altura no válidos')
    out = {}
    for k, rows in ranges.items():
        if not isinstance(k, str) or not isinstance(rows, list) or len(rows) > 50:
            raise ValueError('Rangos de altura no válidos')
        clean = []
        for r in rows:
            if not isinstance(r, dict):
                raise ValueError('Rangos de altura no válidos')
            lo, hi = _num(r.get('from'), 0, 5000, 'la altura'), _num(r.get('to'), 0, 5000, 'la altura')
            if hi - lo < .05:
                raise ValueError('Cada rango de altura necesita «hasta» mayor que «desde»')
            opts = {}
            if r.get('layer_height') is not None:
                opts['layer_height'] = '%g' % _num(r['layer_height'], .02, 2, 'la altura de capa')
            if r.get('infill') is not None:
                opts['sparse_infill_density'] = '%g%%' % _num(r['infill'], 0, 100, 'el relleno')
            if r.get('walls') is not None:
                opts['wall_loops'] = str(int(_num(r['walls'], 0, 100, 'las paredes')))
            if r.get('extruder') is not None:
                opts['extruder'] = str(int(_num(r['extruder'], 1, 64, 'el filamento')))
            clean.append((lo, hi, opts))
        clean.sort()
        for a, b in zip(clean, clean[1:]):
            if b[0] < a[1] - 1e-6:
                raise ValueError('Los rangos de altura no pueden encimarse')
        if clean:
            out[k] = clean
    return out


def ranges_xml(ranges, object_index, layer_height):
    """object_index: clave del objeto → id del objeto en el 3MF (1, 2, …, en el orden en que se escriben)."""
    rows = ['<?xml version="1.0" encoding="utf-8"?>', '<objects>']
    for k, items in ranges.items():
        if k not in object_index:
            continue
        rows.append(' <object id="%d">' % object_index[k])
        for lo, hi, opts in items:
            rows.append('  <range min_z=%s max_z=%s>' % (quoteattr('%g' % lo), quoteattr('%g' % hi)))
            full = dict(extruder='0', layer_height=str(layer_height or '0.2'))
            full.update(opts)
            for name, value in full.items():
                rows.append('   <option opt_key=%s>%s</option>' % (quoteattr(name), value))
            rows.append('  </range>')
        rows.append(' </object>')
    rows.append('</objects>')
    return '\n'.join(rows) + '\n'
