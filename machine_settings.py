# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""035: ajustes de la impresora, con las mismas páginas que el laminador oficial, para todas las marcas y modelos.

Las páginas se arman con el perfil oficial de la máquina elegida; un modelo nuevo no necesita nada aquí. Los cambios se guardan
por impresora registrada y perfil de máquina (o solo para una impresión) y nunca modifican el perfil oficial."""
import json
import math
import os
import re
import threading
from pathlib import Path

import nozzle_variants
from official_names import name as official

P = 'Basic information'; G = 'Machine G-code|Machine G-Code'; M = 'Motion ability'; T = 'Multimaterial|Multi-material|Multi-filament'; E = 'Extruder'
S_, A_, C_, R_ = 'Printable space', 'Advanced', 'Cooling Fan|Cooling fan', 'Extruder Clearance|Extruder clearance'
MESH, ACC = 'Adaptive bed mesh', 'Accessory'
SEMM, WT, SEP = 'Single extruder multi-material setup|Single extruder multimaterial setup', 'Wipe tower|Prime tower', 'Single extruder multi-material parameters|Single extruder multimaterial parameters'
SP, AC, JK = 'Speed limitation', 'Acceleration limitation', 'Jerk limitation'
LH, POS, RET, ZH, RSW = 'Layer height limits', 'Position', 'Retraction', 'Z-Hop|Z-hop|Z hop', 'Retraction when switching material|Retraction when switching filament'
BASIC = 'Basic information'
# (página, grupo, clave, nombre oficial, tipo, unidad)  tipos: num, int, bool, text, area, gcode o {valor: nombre}
ON_SURFACES = {'All Surfaces': 'All Surfaces', 'Top Only': 'Top Only', 'Bottom Only': 'Bottom Only', 'Top and Bottom': 'Top and Bottom'}
HOPS = {'Auto Lift': 'Auto', 'Normal Lift': 'Normal', 'Slope Lift': 'Slope', 'Spiral Lift': 'Spiral'}
FIELDS = [
    (P, S_, 'printable_area', 'Printable area', 'area', 'mm'), (P, S_, 'bed_exclude_area', 'Bed exclude area|Excluded bed area', 'area', 'mm'),
    (P, S_, 'printable_height', 'Printable height', 'num', 'mm'), (P, S_, 'support_multi_bed_types', 'Support multi bed types', 'bool', ''),
    (P, S_, 'nozzle_volume', 'Nozzle volume', 'num', 'mm³'), (P, S_, 'best_object_pos', 'Best object position', 'text', ''),
    (P, S_, 'z_offset', 'Z offset', 'signed', 'mm'), (P, S_, 'preferred_orientation', 'Preferred orientation', 'signed', '°'),
    (P, A_, 'printer_structure', 'Printer structure', {'undefine': 'Undefine', 'corexy': 'CoreXY', 'i3': 'I3', 'hbot': 'Hbot', 'delta': 'Delta'}, ''),
    (P, A_, 'gcode_flavor', 'G-code flavor|G-code Flavor', {'marlin': 'Marlin(legacy)', 'klipper': 'Klipper', 'reprapfirmware': 'RepRapFirmware', 'marlin2': 'Marlin 2'}, ''),
    (P, A_, 'pellet_modded_printer', 'Pellet Modded Printer', 'bool', ''), (P, A_, 'scan_first_layer', 'Scan first layer', 'bool', ''),
    (P, A_, 'disable_m73', 'Disable set remaining print time', 'bool', ''), (P, A_, 'thumbnails', 'G-code thumbnails', 'text', ''),
    (P, A_, 'use_relative_e_distances', 'Use relative E distances', 'bool', ''), (P, A_, 'use_firmware_retraction', 'Use firmware retraction', 'bool', ''),
    (P, A_, 'bed_temperature_formula', 'Bed temperature type', {'by_first_filament': 'By First filament', 'by_highest_temp': 'By Highest Temp'}, ''),
    (P, A_, 'time_cost', 'Time cost', 'num', ''),
    (P, C_, 'fan_speedup_time', 'Fan speed-up time', 'signed', 's'), (P, C_, 'fan_speedup_overhangs', 'Only overhangs', 'bool', ''), (P, C_, 'fan_kickstart', 'Fan kick-start time', 'num', 's'),
    (P, R_, 'extruder_clearance_radius', 'Radius', 'num', 'mm'), (P, R_, 'extruder_clearance_height_to_rod', 'Height to rod', 'num', 'mm'), (P, R_, 'extruder_clearance_height_to_lid', 'Height to lid', 'num', 'mm'),
    (P, MESH, 'bed_mesh_min', 'Bed mesh min', 'text', 'mm'), (P, MESH, 'bed_mesh_max', 'Bed mesh max', 'text', 'mm'), (P, MESH, 'bed_mesh_probe_distance', 'Probe point distance', 'text', 'mm'), (P, MESH, 'adaptive_bed_mesh_margin', 'Mesh margin', 'num', 'mm'),
    (P, ACC, 'nozzle_type', 'Nozzle type', {'undefine': 'Undefine', 'hardened_steel': 'Hardened steel', 'stainless_steel': 'Stainless steel', 'tungsten_carbide': 'Tungsten carbide', 'brass': 'Brass'}, ''), (P, ACC, 'nozzle_hrc', 'Nozzle HRC', 'int', 'HRC'),
    (P, ACC, 'auxiliary_fan', 'Auxiliary part cooling fan|Auxiliary Part Cooling Fan', 'bool', ''), (P, ACC, 'support_chamber_temp_control', 'Support control chamber temperature', 'bool', ''), (P, ACC, 'support_air_filtration', 'Support air filtration', 'bool', ''),
    *[(G, n, k, n, 'gcode', '') for k, n in [('file_start_gcode', 'File header G-code'), ('machine_start_gcode', 'Machine start G-code'), ('machine_end_gcode', 'Machine end G-code'), ('printing_by_object_gcode', 'Printing by object G-code'), ('before_layer_change_gcode', 'Before layer change G-code'), ('layer_change_gcode', 'Layer change G-code'), ('time_lapse_gcode', 'Time lapse G-code|Timelapse G-code'), ('wrapping_detection_gcode', 'Clumping Detection G-code|Clumping detection G-code'), ('change_filament_gcode', 'Change filament G-code'), ('change_extrusion_role_gcode', 'Change extrusion role G-code'), ('machine_pause_gcode', 'Pause G-code'), ('template_custom_gcode', 'Template Custom G-code')]],
    (M, A_, 'emit_machine_limits_to_gcode', 'Emit limits to G-code', 'bool', ''), (M, A_, 'resonance_avoidance', 'Resonance avoidance', 'bool', ''), (M, A_, 'min_resonance_avoidance_speed', 'Min', 'num', 'mm/s'), (M, A_, 'max_resonance_avoidance_speed', 'Max', 'num', 'mm/s'),
    *[(M, SP, 'machine_max_speed_' + a.lower(), 'Maximum speed ' + a, 'num', 'mm/s') for a in 'XYZE'],
    *[(M, AC, 'machine_max_acceleration_' + a.lower(), 'Maximum acceleration ' + a, 'num', 'mm/s²') for a in 'XYZE'],
    (M, AC, 'machine_max_acceleration_extruding', 'Maximum acceleration for extruding', 'num', 'mm/s²'), (M, AC, 'machine_max_acceleration_retracting', 'Maximum acceleration for retracting', 'num', 'mm/s²'), (M, AC, 'machine_max_acceleration_travel', 'Maximum acceleration for travel', 'num', 'mm/s²'),
    (M, JK, 'machine_max_junction_deviation', 'Maximum Junction Deviation|Junction Deviation', 'num', 'mm'), *[(M, JK, 'machine_max_jerk_' + a.lower(), 'Maximum jerk ' + a, 'num', 'mm/s') for a in 'XYZE'],
    (T, SEMM, 'single_extruder_multi_material', 'Single Extruder Multi Material', 'bool', ''), (T, SEMM, 'manual_filament_change', 'Manual Filament Change', 'bool', ''),
    (T, WT, 'purge_in_prime_tower', 'Purge in prime tower', 'bool', ''), (T, WT, 'enable_filament_ramming', 'Enable filament ramming', 'bool', ''),
    (T, SEP, 'cooling_tube_retraction', 'Cooling tube position', 'num', 'mm'), (T, SEP, 'cooling_tube_length', 'Cooling tube length', 'num', 'mm'), (T, SEP, 'parking_pos_retraction', 'Filament parking position', 'num', 'mm'), (T, SEP, 'extra_loading_move', 'Extra loading distance', 'signed', 'mm'), (T, SEP, 'high_current_on_filament_swap', 'High extruder current on filament swap', 'bool', ''),
    (T, A_, 'machine_load_filament_time', 'Filament load time', 'num', 's'), (T, A_, 'machine_unload_filament_time', 'Filament unload time', 'num', 's'), (T, A_, 'machine_tool_change_time', 'Tool change time', 'num', 's'),
    (E, BASIC, 'nozzle_diameter', 'Nozzle diameter', 'fixed', 'mm'), (E, BASIC, 'extruder_type', 'Extruder type|Type', 'fixed', ''), (E, BASIC, 'nozzle_volume_type', 'Nozzle Volume Type|Nozzle volume type|Nozzle flow type', 'flow', ''),
    (E, LH, 'min_layer_height', 'Min', 'num', 'mm'), (E, LH, 'max_layer_height', 'Max', 'num', 'mm'),
    (E, POS, 'extruder_offset', 'Extruder offset', 'text', 'mm'),
    (E, RET, 'retraction_length', 'Length|Retraction Length', 'num', 'mm'), (E, RET, 'retract_restart_extra', 'Extra length on restart', 'signed', 'mm'), (E, RET, 'retraction_speed', 'Retraction Speed|Retraction speed', 'num', 'mm/s'), (E, RET, 'deretraction_speed', 'Deretraction Speed|Deretraction speed', 'num', 'mm/s'), (E, RET, 'retraction_minimum_travel', 'Travel distance threshold', 'num', 'mm'), (E, RET, 'retract_when_changing_layer', 'Retract when change layer|Retract on layer change', 'bool', ''), (E, RET, 'retract_on_top_layer', 'Retract on top layer', 'bool', ''), (E, RET, 'wipe', 'Wipe while retracting', 'bool', ''), (E, RET, 'wipe_distance', 'Wipe Distance|Wipe distance', 'num', 'mm'), (E, RET, 'retract_before_wipe', 'Retract amount before wipe', 'num', '%'),
    (E, ZH, 'retract_lift_enforce', 'On surfaces', ON_SURFACES, ''), (E, ZH, 'z_hop_types', 'Z-hop type|Z hop type|Z-hop Type', HOPS, ''), (E, ZH, 'z_hop', 'Z-hop height|Z-hop when retract|Z hop when retract', 'num', 'mm'), (E, ZH, 'travel_slope', 'Traveling angle', 'num', '°'), (E, ZH, 'retract_lift_above', 'Only lift Z above|Z hop lower boundary', 'num', 'mm'), (E, ZH, 'retract_lift_below', 'Only lift Z below|Z hop upper boundary', 'num', 'mm'),
    (E, RSW, 'retract_length_toolchange', 'Length', 'num', 'mm'), (E, RSW, 'retract_restart_extra_toolchange', 'Extra length on restart', 'signed', 'mm'), (E, RSW, 'long_retractions_when_cut', 'Long retraction when cut|Long retraction when cut (experimental)|Long retraction when cut(beta)', 'bool', ''), (E, RSW, 'retraction_distances_when_cut', 'Retraction distance when cut', 'num', 'mm'),
]
BY_KEY = {f[2]: f for f in FIELDS}
FLOWS = {'Standard': 'Standard', 'High Flow': 'High Flow|High flow', 'E3D High Flow': 'E3D High Flow', 'TPU High Flow': 'TPU High Flow'}

# Valor del motor cuando el perfil oficial no trae ese ajuste.
DEFAULTS = {'z_offset': '0', 'preferred_orientation': '0', 'pellet_modded_printer': '0', 'disable_m73': '0', 'use_relative_e_distances': '1', 'use_firmware_retraction': '0',
            'bed_temperature_formula': 'by_highest_temp', 'time_cost': '0', 'fan_speedup_time': '0', 'fan_speedup_overhangs': '1', 'fan_kickstart': '0', 'support_multi_bed_types': '0',
            'bed_mesh_min': '-99999,-99999', 'bed_mesh_max': '99999,99999', 'bed_mesh_probe_distance': '50,50', 'adaptive_bed_mesh_margin': '0', 'best_object_pos': '0.5,0.5', 'bed_exclude_area': '0x0',
            'resonance_avoidance': '0', 'min_resonance_avoidance_speed': '70', 'max_resonance_avoidance_speed': '120', 'manual_filament_change': '0', 'single_extruder_multi_material': '0',
            'retract_restart_extra': '0', 'retract_lift_enforce': 'All Surfaces', 'travel_slope': '3', 'retract_lift_above': '0', 'retract_lift_below': '0', 'retract_restart_extra_toolchange': '0',
            'z_hop': '0', 'z_hop_types': 'Auto Lift', 'wipe': '0', 'wipe_distance': '1', 'retract_before_wipe': '100%', 'machine_load_filament_time': '0', 'machine_unload_filament_time': '0', 'machine_tool_change_time': '0',
            'before_layer_change_gcode': '', 'layer_change_gcode': '', 'time_lapse_gcode': '', 'change_filament_gcode': '', 'machine_pause_gcode': '', 'template_custom_gcode': '', 'printing_by_object_gcode': '', 'change_extrusion_role_gcode': '', 'file_start_gcode': ''}
HIDDEN = re.compile(r'^(name|inherits|type|from|setting_id|instantiation|include|printer_model|printer_variant|printer_settings_id|printer_notes|default_.*|print_?host.*|host_type|api_key|bbl_use_printhost|printer_agent|is_custom_defined|renamed_from|url|version|description|upward_compatible_machine|bed_model|bed_texture|bed_custom_.*|printer_technology|extruder_variant_list|printer_extruder_.*|master_extruder_id|physical_extruder_map|printer_flow_support|thumbnails_format|compatible_.*|nozzle_variant_.*|printer_nozzle_variant|post_process.*)$')
TOTAL = 60000


def per_extruder(key):
    return BY_KEY[key][0] == E


def _list(value):
    if isinstance(value, list):
        return [str(v) for v in value]
    text = '' if value is None else str(value).strip()
    return [v.strip() for v in text.split(',')] if ',' in text else [text]


def _area(value):
    return ', '.join(str(v).strip() for v in (value if isinstance(value, list) else str(value or '').split(',')) if v)


def read(machine, key, extruder=0):
    """Valor, como texto, de un ajuste del perfil de máquina (None si el perfil no lo trae)."""
    if key == 'nozzle_volume_type':
        chosen = nozzle_variants.selected(machine)
        return chosen[extruder] if extruder < len(chosen) else None
    value = machine.get(key)
    if value is None or value == []:
        return DEFAULTS.get(key)
    kind = BY_KEY[key][4]
    if kind == 'area':
        return _area(value)
    if kind == 'gcode':
        text = '\n'.join(map(str, value)) if isinstance(value, list) else str(value)
        # Algunos perfiles oficiales lo traen en una sola línea, con los saltos escritos como «\\n».
        return text.replace('\\n', '\n') if '\n' not in text else text
    if kind == 'text' and not per_extruder(key):
        return ', '.join(map(str, value)) if isinstance(value, list) else str(value)
    values = _list(value)
    if per_extruder(key):
        i = nozzle_variants.column(dict(machine, **{key: values}), key, extruder)
        return values[min(i, len(values) - 1)].strip()
    return values[0].strip()


def check(key, value, machine, extruder=0):
    """Valida un valor escrito por el usuario y lo devuelve como texto para el motor."""
    label = official(BY_KEY[key][3], 'motor'); kind = BY_KEY[key][4]
    if type(value) is bool:
        value = '1' if value else '0'
    if not isinstance(value, (str, int, float)):
        raise ValueError('Valor no válido para ' + label)
    text = str(value)
    if kind == 'fixed':
        raise ValueError('Ajuste no permitido: ' + label)
    if text == read(machine, key, extruder):  # el valor oficial siempre vale
        return text
    if kind == 'gcode':
        if len(text) > TOTAL or '\0' in text:
            raise ValueError('El G-code es demasiado largo: ' + label)
        return text.replace('\r\n', '\n')
    text = text.strip()
    if kind == 'bool':
        if text not in ('0', '1'):
            raise ValueError('Valor no válido para ' + label)
        return text
    if kind == 'flow':
        options = nozzle_variants.choices(machine)
        if not options or text not in options[extruder]:
            raise ValueError('Valor no válido para ' + label)
        return text
    if isinstance(kind, dict):
        if text not in kind and text != read(machine, key, extruder):
            raise ValueError('Valor no válido para ' + label)
        return text
    if kind == 'area':
        points = [p.strip().lower() for p in text.split(',') if p.strip()]
        if any(not re.fullmatch(r'-?\d+(\.\d+)?x-?\d+(\.\d+)?', p) for p in points):
            raise ValueError('Escribe los puntos así: 0x0, 220x0, 220x220, 0x220 (' + label + ')')
        if key == 'printable_area':
            axes = [[float(p.split('x')[i]) for p in points] for i in (0, 1)]
            if len(points) < 3 or any(not 10 <= max(a) - min(a) <= 5000 for a in axes):
                raise ValueError('El área debe tener al menos tres puntos y medir de 10 a 5000 mm (' + label + ')')
        return ', '.join(points)
    if kind == 'text':
        if len(text) > 300 or re.search(r'[\0\n\r]', text):
            raise ValueError('Valor no válido para ' + label)
        return text
    percent = text.endswith('%')
    try:
        number = float(text.rstrip('%').strip().replace(',', '.'))
    except ValueError:
        number = math.nan
    low, high = (-1000, 1000) if kind == 'signed' else (0, 1000000)
    if key == 'printable_height':
        low, high = 10, 5000
    if key in ('min_layer_height', 'max_layer_height'):
        high = 5
    if not math.isfinite(number) or not low <= number <= high or kind == 'int' and number != int(number):
        raise ValueError('Revisa el rango de ' + label)
    base = read(machine, key, extruder) or ''
    return format(number, '.9g') + ('%' if percent or base.endswith('%') else '')


def split(name, machine):
    key, _, e = str(name).partition('@')
    if key not in BY_KEY or per_extruder(key) != bool(e) or e and (not e.isdigit() or int(e) >= nozzle_variants.heads(machine)):
        raise ValueError('Ajuste no permitido: ' + str(name)[:60])
    return key, int(e or 0)


def checked(machine, values):
    """Valores validados, sin descartar los que coinciden con el oficial (en «solo esta impresión» anulan un cambio guardado)."""
    result = {}
    for name, value in values.items():
        key, e = split(name, machine)
        result[name] = check(key, value, machine, e)
    return result


def same(a, b):
    try:
        return float(a) == float(b)
    except ValueError:
        return a == b


def clean(machine, values):
    """Solo lo que de verdad cambia respecto al perfil oficial, validado."""
    if not isinstance(values, dict) or len(values) > 400:
        raise ValueError('Los ajustes deben ser un objeto')
    result = {}
    for name, value in values.items():
        key, e = split(name, machine)
        text = check(key, value, machine, e)
        # Con otra boquilla, el valor oficial con el que se compara es el de su columna.
        base = machine
        if key != 'nozzle_volume_type':
            flows = {n: v for n, v in values.items() if n.startswith('nozzle_volume_type@')}
            base = apply(machine, flows) if flows else machine
        if not same(text, (read(base, key, e) or '').replace('\r\n', '\n')):
            result[name] = text
    return result


def apply(machine, values):
    """Copia del perfil de máquina con los cambios del usuario."""
    out = dict(machine)
    # La boquilla primero: decide en qué columna se escribe lo demás.
    for name, text in sorted(values.items(), key=lambda v: not v[0].startswith('nozzle_volume_type@')):
        key, e = split(name, machine); kind = BY_KEY[key][4]
        if key == 'nozzle_volume_type':
            out[key] = list(nozzle_variants.selected(out)); out[key][e] = text
        elif kind == 'area':
            out[key] = [p.strip() for p in text.split(',')]
        elif kind == 'gcode' or kind == 'text' and not per_extruder(key):
            out[key] = text
        elif per_extruder(key):
            current = out.get(key)
            row = _list(current) if current not in (None, []) else [DEFAULTS.get(key, '0')]
            if len(row) == 1:
                row = row * nozzle_variants.heads(machine)
            row = list(row); out[key] = row
            row[min(nozzle_variants.column(out, key, e), len(row) - 1)] = text
        elif isinstance(out.get(key), list):
            row = [str(v) for v in out[key]]
            # Límites de movimiento: (normal, silencioso) por extrusor; se cambia el normal.
            step = 2 if key.startswith('machine_m') and len(row) % 2 == 0 else 1
            out[key] = [text if i % step == 0 else v for i, v in enumerate(row)]
        elif key.startswith('machine_m') and ',' in str(out.get(key, '')):
            out[key] = ','.join([text, *_list(out[key])[1:]])
        else:
            out[key] = text
    return out


def pages(machine, values, vendor, lang='es'):
    """Páginas del diálogo, con los nombres del laminador oficial de la marca."""
    current = apply(machine, values); n = nozzle_variants.heads(machine); flows = nozzle_variants.choices(machine)
    flow_only = {k: v for k, v in values.items() if k.startswith('nozzle_volume_type@')}
    standard = apply(machine, flow_only)

    def say(text):
        return official(text, vendor, lang)

    def entry(f, e=None):
        _, _, key, label, kind, unit = f
        if kind == 'flow' and not flows:
            return None
        base = read(machine if kind == 'flow' else standard, key, e or 0)
        if base is None:
            return None
        row = dict(key=key if e is None else '%s@%d' % (key, e), label=say(label), value=read(current, key, e or 0), official=base, unit=unit, kind=kind if isinstance(kind, str) else 'select')
        if kind == 'flow':
            row.update(kind='select', choices=[[v, say(FLOWS.get(v, v))] for v in flows[e]])
        elif isinstance(kind, dict):
            row['choices'] = [[v, say(t)] for v, t in kind.items()] + ([[base, base]] if base not in kind else [])
        elif kind == 'bool' and base not in ('0', '1'):
            row['kind'] = 'fixed'
        return row
    result = []
    for page in (P, G, M, T, E):
        for e in (range(n) if page == E else (None,)):
            groups = []
            for f in FIELDS:
                row = entry(f, e) if f[0] == page else None
                if not row:
                    continue
                title = say(f[1])
                if not groups or groups[-1]['label'] != title:
                    groups.append(dict(label=title, fields=[]))
                groups[-1]['fields'].append(row)
            if groups:
                result.append(dict(id='%s%s' % (page.split('|')[0], '' if e is None else e), label=say(page) + (' %d' % (e + 1) if e is not None and n > 1 else ''), groups=groups))
    extra = [dict(key=k, label=k.replace('_', ' '), value=_area(v) if isinstance(v, list) else str(v), official='', unit='', kind='fixed')
             for k, v in sorted(machine.items()) if k not in BY_KEY and not HIDDEN.match(k)]
    if extra:
        result.append(dict(id='brand', label='', brand=True, groups=[dict(label='', fields=extra)]))
    return result


class Store:
    """Cambios guardados por impresora registrada y perfil de máquina."""

    def __init__(self, path):
        self.path = Path(path) if path else None; self.lock = threading.RLock(); self.data = {}
        try:
            data = json.loads(self.path.read_text(encoding='utf8')) if self.path else {}
            self.data = data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            pass

    def get(self, printer, machine_name, machine):
        rows = self.data.get(printer)
        saved = rows.get(machine_name) if isinstance(rows, dict) else None
        out = {}
        # Un perfil oficial nuevo puede haber cambiado: lo que ya no valga se ignora.
        for name, value in sorted((saved if isinstance(saved, dict) else {}).items(), key=lambda v: not v[0].startswith('nozzle_volume_type@')):
            try:
                out.update(clean(machine, {**out, name: value}))
            except ValueError:
                pass
        return out

    def save(self, printer, machine_name, machine, values):
        values = clean(machine, values)
        with self.lock:
            data = json.loads(json.dumps(self.data)); rows = data.setdefault(printer, {})
            if values:
                rows[machine_name] = values
            else:
                rows.pop(machine_name, None)
            if not rows:
                data.pop(printer)
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix('.pending'); temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf8'); os.replace(temp, self.path)
            self.data = data
        return values
