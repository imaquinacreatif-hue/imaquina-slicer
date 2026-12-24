"""035: boquillas de alto flujo e impresoras de dos extrusores distintos (todas las marcas).

El perfil oficial trae varias columnas de valores: una por tipo de boquilla de cada extrusor. Aquí se elige la que corresponde
al tipo de boquilla indicado en «Ajustes de la impresora» y se entrega al motor ya resuelta. Con la boquilla estándar (lo
normal) no se toca nada, salvo en las máquinas cuyos extrusores son distintos entre sí."""

# Valores del material que cambian con la boquilla (así los marcan los perfiles oficiales).
FILAMENT = set('''filament_adaptive_volumetric_speed filament_cooling_before_tower filament_preheat_temperature_delta
filament_deretraction_speed filament_flow_ratio filament_flush_temp filament_flush_temp_fast filament_flush_volumetric_speed
filament_long_retractions_when_cut filament_max_volumetric_speed filament_pre_cooling_temperature filament_pre_cooling_temperature_nc
filament_ramming_travel_time filament_ramming_travel_time_nc filament_ramming_volumetric_speed filament_ramming_volumetric_speed_nc
filament_retract_before_wipe filament_retract_restart_extra filament_retract_when_changing_layer filament_retraction_distances_when_cut
filament_retraction_length filament_retraction_minimum_travel filament_retraction_speed filament_wipe filament_wipe_distance
filament_z_hop filament_z_hop_types filament_retract_length_nc filament_enable_overhang_speed filament_overhang_1_4_speed
filament_overhang_2_4_speed filament_overhang_3_4_speed filament_overhang_4_4_speed filament_overhang_totally_speed
filament_bridge_speed long_retractions_when_ec nozzle_temperature nozzle_temperature_initial_layer override_process_overhang_speed
retraction_distances_when_ec slow_down_min_speed volumetric_speed_coefficients'''.split())
MACHINE = set('''deretraction_speed hotend_cooling_rate hotend_heating_rate long_retractions_when_cut nozzle_flush_dataset
retract_before_wipe retract_length_toolchange retract_restart_extra retract_restart_extra_toolchange retract_when_changing_layer
retraction_distances_when_cut retraction_length retraction_minimum_travel retraction_speed wipe z_hop nozzle_type nozzle_volume
retract_lift_above retract_lift_below retract_lift_enforce wipe_distance z_hop_types deretract_speed_extruder_change travel_slope'''.split())
SUPPORT = {'standard': 'Standard', 'high_flow': 'High Flow'}


def rows(value):
    return value if isinstance(value, list) else [value] if value not in (None, '') else []


def heads(machine):
    return max(1, len(rows(machine.get('nozzle_diameter'))))


def _type(machine, e):
    types = rows(machine.get('extruder_type'))
    return types[e] if e < len(types) else 'Direct Drive'


def choices(machine):
    """Por extrusor, los tipos de boquilla para los que el perfil oficial trae valores. Vacío si solo hay uno."""
    n = heads(machine)
    flow = [SUPPORT[v] for v in rows(machine.get('printer_flow_support')) if v in SUPPORT]
    if len(flow) > 1:
        return [flow] * n
    names, ids = rows(machine.get('printer_extruder_variant')), rows(machine.get('printer_extruder_id'))
    if len(names) != len(ids):
        return []
    result = []
    for e in range(n):
        prefix = _type(machine, e) + ' '
        result.append([v[len(prefix):] for v, i in zip(names, ids) if i == str(e + 1) and v.startswith(prefix)])
    return result if all(result) and any(len(r) > 1 for r in result) else []


def selected(machine):
    options = choices(machine)
    if not options:
        return []
    chosen = rows(machine.get('nozzle_volume_type')) or rows(machine.get('default_nozzle_volume_type'))
    return [chosen[e] if e < len(chosen) and chosen[e] in options[e] else options[e][0] for e in range(len(options))]


def column(machine, key, extruder):
    """Posición, dentro de la lista del perfil de máquina, del valor que usa ese extrusor."""
    values = rows(machine.get(key)); names = rows(machine.get('printer_extruder_variant')); ids = rows(machine.get('printer_extruder_id'))
    chosen = selected(machine)
    if chosen and names and key in MACHINE and len(values) == len(names) == len(ids):
        wanted = _type(machine, extruder) + ' ' + chosen[extruder]
        return next((i for i, (v, d) in enumerate(zip(names, ids)) if d == str(extruder + 1) and v == wanted), 0)
    return extruder if extruder < len(values) else 0


def _at(values, i):
    return values[i] if i < len(values) else values[0]


def apply(merged, machine, process, materials):
    chosen = selected(machine); n = heads(machine)
    # Varios cabezales con valores distintos (retracción, salto Z…): sin esta lista el motor usa en todos los del primero.
    if n > 1 and not machine.get('printer_extruder_variant') and any(isinstance(machine.get(k), list) and len(machine[k]) == n and len(set(map(str, machine[k]))) > 1 for k in MACHINE):
        merged.update(printer_extruder_id=[str(e + 1) for e in range(n)], printer_extruder_variant=[_type(machine, e) + ' Standard' for e in range(n)])
    if not chosen:
        return
    if machine.get('printer_flow_support'):  # boquillas iguales en todos los cabezales, un filamento por cabezal
        if all(v == 'Standard' for v in chosen):
            return
        order = [SUPPORT.get(v) for v in rows(machine['printer_flow_support'])]
        for key, base in process.items():
            if isinstance(base, list) and isinstance(merged.get(key), list) and len(base) == len(merged[key]) == len(order) and key != 'process_flow_support' and not key.startswith('compatible'):
                merged[key] = [merged[key][order.index(v)] for v in chosen]
        merged.update(print_extruder_id=[str(e + 1) for e in range(n)], print_extruder_variant=[_type(machine, e) + ' Standard' for e in range(n)], nozzle_volume_type=['Standard'] * n)
        for i, m in enumerate(materials):
            flow = [SUPPORT.get(v) for v in rows(m.get('filament_flow_support'))]
            want = chosen[min(i, n - 1)]
            if want in flow and flow.index(want):
                for key in FILAMENT:
                    if isinstance(m.get(key), list) and len(m[key]) == len(flow) and isinstance(merged.get(key), list) and i < len(merged[key]):
                        merged[key][i] = m[key][flow.index(want)]
        return
    names = [_type(machine, e) + ' ' + chosen[e] for e in range(n)]
    if all(v == 'Standard' for v in chosen) and len(set(names)) == 1:
        return
    # Etiquetas que entiende el motor: solo distinguen extrusores que usan columnas distintas del mismo tipo.
    labels = []; volumes = []
    for e, text in enumerate(names):
        if text in names[:e]:
            labels.append(labels[names.index(text)]); volumes.append(volumes[names.index(text)]); continue
        kind = 'Standard' if _type(machine, e) + ' Standard' not in labels else 'High Flow'
        volumes.append(kind); labels.append(_type(machine, e) + ' ' + kind)

    def pick(source_names, source_ids):
        return [next((i for i, (v, d) in enumerate(zip(source_names, source_ids)) if d == str(e + 1) and v == names[e]),
                     next((i for i, d in enumerate(source_ids) if d == str(e + 1)), 0)) for e in range(n)]
    total = rows(machine['printer_extruder_variant']); cols = pick(total, rows(machine['printer_extruder_id']))
    for key in list(machine):
        values = merged.get(key)
        if not isinstance(values, list):
            continue
        if key in MACHINE and len(values) == len(total):
            merged[key] = [values[c] for c in cols]
        elif key.startswith('machine_max_') and len(values) == 2 * len(total):
            merged[key] = [v for c in cols for v in values[2 * c:2 * c + 2]]
    pn, pi = rows(process.get('print_extruder_variant')), rows(process.get('print_extruder_id'))
    if len(pn) == len(pi) > 1:
        pc = pick(pn, pi)
        for key, base in process.items():
            values = merged.get(key)
            if isinstance(base, list) and isinstance(values, list) and len(base) == len(values) == len(pn) and not key.startswith(('compatible', 'include', 'print_extruder')):
                merged[key] = [values[c] for c in pc]
    merged.update(printer_extruder_id=[str(e + 1) for e in range(n)], printer_extruder_variant=list(labels), print_extruder_id=[str(e + 1) for e in range(n)],
                  print_extruder_variant=list(labels), extruder_variant_list=list(labels), nozzle_volume_type=volumes, default_nozzle_volume_type=list(volumes))
    wanted = [(names[i], labels[i]) for i in range(n) if names[i] not in names[:i]]

    def material_column(m, text):
        variants = rows(m.get('filament_extruder_variant'))
        return variants.index(text) if text in variants else 0
    for key in FILAMENT:
        if not isinstance(merged.get(key), list) or len(merged[key]) != len(materials):
            continue
        out = []
        for i, m in enumerate(materials):
            values = m.get(key)
            for text, _ in wanted:
                out.append(_at(values, material_column(m, text)) if isinstance(values, list) and values else merged[key][i])
        merged[key] = out
    merged['filament_extruder_variant'] = [label for _ in materials for _, label in wanted]
    merged['filament_self_index'] = [str(i + 1) for i in range(len(materials)) for _ in wanted]
