# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""057: mezcla de colores (filamentos virtuales) de Snapmaker Orca.

Formato oficial de `mixed_filament_definitions` (Snapmaker Orca / FullSpectrum): filas separadas por ';', campos por ','.
  a,b,enabled,custom,mix_b,0,g<ids>,w<pesos>,m<modo>,z..,xa..,xb..,[xv..],[xp1],d<borrada>,o<auto>,u<id estable>,...
Una mezcla visible (d0) recibe el número de filamento físicos+1, +2... según su posición; las borradas (d1) no cuentan.
Imaquina solo cambia a, b, mix_b, g y w de una fila; el resto de campos se conserva tal cual lo escribió Snapmaker Orca.
"""
import re

KEYS_DEFAULT = {
    'mixed_filament_gradient_mode': '0', 'mixed_filament_height_lower_bound': '0.04', 'mixed_filament_height_upper_bound': '0.2',
    'mixed_filament_advanced_dithering': '0', 'mixed_filament_component_bias_enabled': '0', 'mixed_filament_region_collapse': '1',
    'mixed_filament_surface_indentation': '0', 'mixed_filament_pointillism_pixel_size': '0', 'mixed_filament_pointillism_line_gap': '0',
    'mixed_color_layer_height_a': '0', 'mixed_color_layer_height_b': '0',
    # Reparto de la mezcla en altura («local Z»). Sin estas claves Snapmaker Orca 2.4.2 se cae al laminar mezclas
    # (medido en pruebas/mezcla); valores de un proyecto guardado por Snapmaker Orca.
    'dithering_local_z_mode': '1', 'dithering_local_z_whole_objects': '1', 'dithering_local_z_infill': '1',
    'dithering_local_z_direct_multicolor': '1', 'dithering_step_painted_zones_only': '0', 'dithering_z_step_size': '0'}
MAX_ROWS = 64


def _ids(text):
    if not text:
        return []
    return [int(v) for v in text.split('/') if v] if '/' in text else [int(c) for c in text]


def parse_row(row):
    """Una fila → dict(ids, weights, stable, deleted, tokens). ValueError si no es una fila válida."""
    tokens = [t.strip() for t in str(row).split(',')]
    if len(tokens) < 4 or not all(re.fullmatch(r'\d+', t) for t in tokens[:4]):
        raise ValueError('Receta de mezcla no válida')
    a, b = int(tokens[0]), int(tokens[1])
    mix_b = int(tokens[4]) if len(tokens) > 4 and re.fullmatch(r'\d+', tokens[4]) else 50
    g = next((t[1:] for t in tokens[5:] if re.fullmatch(r'g[\d/]+', t)), '')
    w = next((t[1:] for t in tokens[5:] if re.fullmatch(r'w[\d/]+', t)), '')
    deleted = next((t[1:] == '1' for t in tokens[5:] if re.fullmatch(r'd[01]', t)), False)
    stable = next((int(t[1:]) for t in tokens[5:] if re.fullmatch(r'u\d+', t)), 0)
    ids = _ids(g)
    weights = [int(v) for v in w.split('/') if v] if w else []
    if len(ids) < 2 or len(weights) != len(ids):
        ids, weights = [a, b], [100 - min(100, mix_b), min(100, mix_b)]
    return dict(ids=ids, weights=weights, stable=stable, deleted=deleted, tokens=tokens)


def parse(definitions):
    """Texto de `mixed_filament_definitions` → lista de filas visibles (sin las borradas), en orden."""
    rows = []
    for raw in str(definitions or '').split(';'):
        if not raw.strip():
            continue
        try:
            r = parse_row(raw)
        except ValueError:
            continue
        if not r['deleted']:
            rows.append(dict(row=raw.strip(), ids=r['ids'], weights=r['weights'], stable=r['stable']))
    return rows[:MAX_ROWS]


def build_row(ids, weights, stable, base=None):
    """Fila nueva o editada. Con `base` se conservan sus demás campos (offsets, modo, patrones…)."""
    ids, weights = [int(v) for v in ids], [int(v) for v in weights]
    g = ''.join(map(str, ids)) if all(v < 9 for v in ids) else '/' + '/'.join(map(str, ids))
    head = [str(ids[0]), str(ids[1]), '1', '1', str(weights[1]), '0']
    if base:
        tokens = [t.strip() for t in base.split(',')]
        rest = [t for t in tokens[6:] if not re.fullmatch(r'[gw][\d/]*', t)]
        return ','.join(head + ['g' + g, 'w' + '/'.join(map(str, weights))] + rest)
    return ','.join(head + ['g' + g, 'w' + '/'.join(map(str, weights)), 'm0', 'z0', 'xa0', 'xb0', 'd0', 'o0', 'u' + str(int(stable))])


def validate(rows, physical):
    """Filas enviadas por la interfaz → filas normalizadas. Cada mezcla: 2 a 4 filamentos físicos distintos, pesos que suman 100."""
    if not isinstance(rows, list) or len(rows) > MAX_ROWS:
        raise ValueError('Lista de mezclas no válida')
    out, stables = [], set()
    for raw in rows:
        if not isinstance(raw, str) or len(raw) > 400:
            raise ValueError('Receta de mezcla no válida')
        r = parse_row(raw)
        if r['deleted']:
            raise ValueError('Receta de mezcla no válida')
        ids, weights = r['ids'], r['weights']
        if not 2 <= len(ids) <= 4 or len(set(ids)) != len(ids) or any(not 1 <= i <= physical for i in ids):
            raise ValueError('Cada mezcla usa de 2 a 4 filamentos distintos de la impresora (T1–T%d)' % physical)
        if any(v < 1 for v in weights) or sum(weights) != 100:
            raise ValueError('Los porcentajes de cada mezcla deben sumar 100 %')
        if r['stable'] in stables:
            raise ValueError('Mezcla repetida')
        stables.add(r['stable'])
        out.append(dict(row=raw.strip(), ids=ids, weights=weights, stable=r['stable']))
    return out


def components(slot, physical, rows):
    """Slots físicos que usa un filamento (él mismo, o los de su mezcla)."""
    if slot <= physical:
        return [slot]
    return list(rows[slot - physical - 1]['ids'])


def settings_for(rows, source, gradient_mode=None):
    """Claves de mezcla para project_settings.config: las del archivo original o las de Snapmaker Orca por defecto."""
    out = {k: str(source.get(k, v)) if not isinstance(source.get(k), list) else str(source[k][0]) for k, v in KEYS_DEFAULT.items()}
    if gradient_mode is not None:
        out['mixed_filament_gradient_mode'] = '1' if int(gradient_mode) else '0'
    out['mixed_filament_definitions'] = ';'.join(r['row'] for r in rows)
    return out
