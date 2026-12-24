"""Conservative destination tower placement; exact paths remain validated by Orca."""
import math


def _number(settings, key, default):
    v = settings.get(key, default)
    if isinstance(v, list): v = v[0] if v else default
    return float(str(v).rstrip('%'))


def enabled(settings):
    return str(settings.get('enable_prime_tower', '0')) in ('1', 'true', 'True')


def _flag(settings, key): return str(settings.get(key, '0')) in ('1', 'true', 'True')


def depth(settings, height, colors=2):
    """Fondo estimado de la torre, igual que el editor (towerSize en web/editor3d.js).
    050: medido en el G-code de Orca 2.5.3. Con un cabezal por color la torre solo recibe el cebado:
    prime_volume x cambios / (capa x ancho) + unos 3,5 mm de paredes, sin el mínimo por altura. Con un solo extrusor
    (purga en la torre) se mantiene la estimación de la vista previa de Orca."""
    width = _number(settings, 'prime_tower_width', 30) or 35; n = max(2, int(colors or 2))
    rows = _flush_row_max(settings) if _flag(settings, 'purge_in_prime_tower') and _flag(settings, 'single_extruder_multi_material') else None
    if rows:
        low = 20 if height <= 100 else 40 if height >= 250 else 20 + (height - 100) / 150 * 20
        return max(low, .6 * sum(rows) * n / len(rows) / (.2 * width))
    return _number(settings, 'prime_volume', 45) * (n - 1) / ((_number(settings, 'layer_height', .2) or .2) * width) + 3.5


def reserve(settings, height, colors=2):
    """Huella reservada para la torre (mm), con su borde y 2 mm de holgura; None si está desactivada.
    050: medida en el G-code real. «cone» solo ensancha el fondo, hasta 2·tan(ángulo/2)·altura, centrado en la torre
    (049 sumaba tan(ángulo)·altura a cada lado y en los dos ejes: 161 x 144 mm para una torre real de 68 x 71 mm);
    «rib» forma un cuadrado de unos max(ancho, fondo) + 0,3·nervio. pad/padY: del rincón de la reserva al origen de Orca."""
    if not enabled(settings): return None
    width = _number(settings, 'prime_tower_width', 30); brim = max(0, _number(settings, 'prime_tower_brim_width', 5))
    d = depth(settings, height, colors); wall = settings.get('wipe_tower_wall_type'); bw, bd, oy = width, d, 0
    if wall == 'cone':
        bd = max(d, 2 * math.tan(math.radians(_number(settings, 'wipe_tower_cone_angle', 0)) / 2) * height); oy = (bd - d) / 2
    elif wall == 'rib':
        bw = bd = max(width, d) + .3 * _number(settings, 'wipe_tower_extra_rib_length', 0)
    ex = brim + 2
    return dict(width=width, brim=brim, depth=d, bodyW=bw, bodyD=bd, pad=ex, padY=ex + oy, extent=bw + 2 * ex, depthExtent=bd + 2 * ex)


def object_gap(settings):
    return max(2, _number(settings, 'brim_width', 5) + 2)


def manual(value):
    """Posición elegida por el usuario en el editor ([x, y] del origen de la torre, mm) o None."""
    if not isinstance(value, (list, tuple)) or len(value) != 2: return None
    try: x, y = float(value[0]), float(value[1])
    except (TypeError, ValueError): return None
    return (x, y) if math.isfinite(x) and math.isfinite(y) else None


def position(data, settings, bed, chosen=None, colors=2):
    r = reserve(settings, data['dimensions'][2], colors)
    if r is None: return None
    pad = r['pad']; extent = r['extent']; deep = r['depthExtent']; objects = []; gap = object_gap(settings)
    chosen = manual(chosen)
    if chosen is not None:
        # 027: el usuario arrastró la torre; se respeta (dentro de la cama), como en el editor.
        # 044: solo se exige que la torre (ancho + borde) quepa en la cama. Antes se exigía toda la zona reservada (con la
        # base del cono a toda la altura): en piezas altas medía casi la cama y llevaba la torre al centro, junto a las piezas.
        brim, oy = r['brim'], r['padY'] - r['pad']
        x = min(max(chosen[0], brim), max(brim, bed[0] - r['bodyW'] - brim))
        y = min(max(chosen[1], brim + oy), max(brim + oy, bed[1] - r['bodyD'] - brim + oy))
        x, y = round(x, 1), round(y, 1)
        settings.update(wipe_tower_x=[str(x)], wipe_tower_y=[str(y)], wipe_tower_rotation_angle='0')
        return dict(x=x, y=y, reservedWidth=extent, reservedDepth=deep, chosenByUser=True, exactPathsValidatedByOrca=True)
    for p in data['parts']:
        if p.get('role', 'normal_part') != 'normal_part': continue
        lo = [math.inf, math.inf]; hi = [-math.inf, -math.inf]
        for v in p['vertices']:
            for i in (0, 1): lo[i] = min(lo[i], v[i]); hi[i] = max(hi[i], v[i])
        objects.append((lo[0] - gap, lo[1] - gap, hi[0] + gap, hi[1] + gap))
    best = None
    def distance(x, y, a, b, c, d): return math.hypot(max(a - x, 0, x - c), max(b - y, 0, y - d))
    for x in range(2, int(bed[0] - extent - 2) + 1, 5):
        for y in range(2, int(bed[1] - deep - 2) + 1, 5):
            if any(x < c and x + extent > a and y < d and y + deep > b for a, b, c, d in objects): continue
            clearance = min(distance(x + extent / 2, y + deep / 2, *o) for o in objects); score = (clearance, min(x, y, bed[0] - x - extent, bed[1] - y - deep))
            if best is None or score > best[0]: best = (score, x + pad, y + r['padY'])
    if best is None: return None
    settings.update(wipe_tower_x=[str(best[1])], wipe_tower_y=[str(best[2])], wipe_tower_rotation_angle='0')
    return dict(x=best[1], y=best[2], reservedWidth=extent, reservedDepth=deep, exactPathsValidatedByOrca=True)


def _flush_row_max(settings):
    raw = settings.get('flush_volumes_matrix') or []
    if isinstance(raw, str): raw = raw.split(',')
    try: values = [float(v) for v in raw]
    except (TypeError, ValueError): return None
    n = int(round(math.sqrt(len(values))))
    if n < 1 or n * n != len(values): return None
    try: mult = float(str(settings.get('flush_multiplier', '1')).split(',')[0])
    except ValueError: mult = 1.0
    return [max(values[i * n:(i + 1) * n]) * mult for i in range(n)]


def layout(settings):
    """Parámetros que el editor necesita para avisar antes de laminar (torre, soportes, borde)."""
    def flag(key): return str(settings.get(key, '0')) in ('1', 'true', 'True')
    tower = None
    if enabled(settings):
        width = _number(settings, 'prime_tower_width', 30); brim = _number(settings, 'prime_tower_brim_width', 5)
        wall = str(settings.get('wipe_tower_wall_type') or 'rectangle')
        tower = dict(width=width, brim=brim, wall=wall, ribLength=_number(settings, 'wipe_tower_extra_rib_length', 0) if wall == 'rib' else 0,
                     coneAngle=_number(settings, 'wipe_tower_cone_angle', 0) if wall == 'cone' else 0,
                     primeVolume=_number(settings, 'prime_volume', 45), layerHeight=_number(settings, 'layer_height', .2) or .2)
        # 028: datos para estimar el tamaño de la torre como la vista previa de Orca (Print::wipe_tower_data).
        if flag('purge_in_prime_tower') and flag('single_extruder_multi_material'):
            tower['flushRowMax'] = _flush_row_max(settings)
    brim_type = str(settings.get('brim_type', 'auto_brim'))
    return dict(primeTower=tower, objectGap=object_gap(settings),
                supports=dict(enabled=flag('enable_support'), type=str(settings.get('support_type', 'normal(auto)'))),
                brim=dict(type=brim_type, width=_number(settings, 'brim_width', 5) if brim_type != 'no_brim' else 0))
