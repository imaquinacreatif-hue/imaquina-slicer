"""Tiempo de impresión y filamento estimados por el motor, leídos del G-code generado.

OrcaSlicer escribe al final del G-code (y en la cabecera en los perfiles tipo Bambu) líneas como:
  ; estimated printing time (normal mode) = 5h 20m 55s
  ; filament used [mm] = 76259.57, 1203.10
  ; filament used [g] = 227.45, 3.59
  ; total filament used [g] = 231.04
  ; total filament cost = 4.55
  ; total layers count = 172
El índice de cada valor es el filamento del proyecto, es decir, el slot T1, T2… del laminado.
Solo se leen los primeros y últimos bytes del archivo: el G-code puede ocupar cientos de MB.
"""
import re
from pathlib import Path

HEAD = 16384
TAIL = 524288


def seconds(text):
    """'1d 2h 3m 4s' -> segundos (None si no hay ninguna unidad)."""
    total = 0
    found = False
    for value, unit in re.findall(r'(\d+(?:\.\d+)?)\s*([dhms])', text or ''):
        total += float(value) * {'d': 86400, 'h': 3600, 'm': 60, 's': 1}[unit]
        found = True
    return int(round(total)) if found else None


def numbers(text):
    out = []
    for item in (text or '').split(','):
        try:
            out.append(round(float(item.strip()), 4))
        except ValueError:
            out.append(0.0)
    return out


def parse_text(text):
    stats = {}
    for line in text.splitlines():
        if not line.startswith(';'):
            continue
        body = line[1:].strip()
        low = body.lower()
        if low.startswith('estimated printing time (normal mode)') and '=' in body:
            value = body.split('=', 1)[1].strip()
            stats['timeText'] = value
            stats['seconds'] = seconds(value)
        elif low.startswith('model printing time:') and 'total estimated time:' in low:
            # Cabecera estilo Bambu: "model printing time: 1h 2m; total estimated time: 1h 9m 3s"
            value = body.lower().split('total estimated time:', 1)[1].strip()
            stats.setdefault('timeText', value)
            stats.setdefault('seconds', seconds(value))
        elif low.startswith('estimated first layer printing time (normal mode)') and '=' in body:
            stats['firstLayerSeconds'] = seconds(body.split('=', 1)[1])
        elif low.startswith('filament used [mm]') and '=' in body:
            stats['filamentMm'] = numbers(body.split('=', 1)[1])
        elif low.startswith('filament used [g]') and '=' in body:
            stats['filamentG'] = numbers(body.split('=', 1)[1])
        elif low.startswith('filament used [cm3]') and '=' in body:
            stats['filamentCm3'] = numbers(body.split('=', 1)[1])
        elif low.startswith('filament cost') and '=' in body:
            stats['filamentCost'] = numbers(body.split('=', 1)[1])
        elif low.startswith('total filament used [g]') and '=' in body:
            stats['totalG'] = numbers(body.split('=', 1)[1])[0]
        elif low.startswith('total filament cost') and '=' in body:
            stats['totalCost'] = numbers(body.split('=', 1)[1])[0]
        elif low.startswith('total layers count') and '=' in body:
            stats['layers'] = int(numbers(body.split('=', 1)[1])[0])
        elif low.startswith('total layer number:'):
            stats.setdefault('layers', int(numbers(body.split(':', 1)[1])[0]))
    if 'filamentG' in stats and 'totalG' not in stats:
        stats['totalG'] = round(sum(stats['filamentG']), 2)
    if 'filamentMm' in stats:
        stats['totalM'] = round(sum(stats['filamentMm']) / 1000, 2)
    if 'filamentCost' in stats and 'totalCost' not in stats:
        stats['totalCost'] = round(sum(stats['filamentCost']), 2)
    return stats


def read(path):
    """Estadísticas del G-code; {} si el archivo no las contiene."""
    p = Path(path)
    if not p.is_file():
        return {}
    size = p.stat().st_size
    with p.open('rb') as f:
        head = f.read(min(HEAD, size))
        tail = b''
        if size > HEAD:
            f.seek(max(HEAD, size - TAIL))
            tail = f.read()
    text = head.decode('utf-8', 'replace') + '\n' + tail.decode('utf-8', 'replace')
    return parse_text(text)


def tower(path, stats=None):
    """064: filamento que se va en la torre de purga, medido en el G-code (lo que se extruye en «;TYPE:Prime tower»,
    también la base de la torre). Devuelve {'towerMm': [...por herramienta], 'towerG': total, 'towerM': total} o {}.
    Los gramos salen de la relación g/mm de cada herramienta que da el propio G-code («filament used»).
    072: en la misma pasada cuenta 'toolChanges' = nº de cambios de cabezal/filamento (transiciones Tn) de toda la
    impresión; se añade a la respuesta aunque no haya torre de purga."""
    import re
    p = Path(path)
    if not p.is_file():
        return {}
    move = re.compile(rb'^G[0-3]\b')
    enum = re.compile(rb'\bE(-?[0-9.]+)')
    tool, in_tower, relative, last_e, mm = 0, False, False, 0.0, {}
    changes, prev_tool = 0, None          # 072: nº de cambios de cabezal/filamento (transiciones Tn) durante la impresión
    with p.open('rb') as f:
        for line in f:
            if line.startswith(b';TYPE:'):
                in_tower = line[6:].strip().lower() in (b'prime tower', b'wipe tower')
                continue
            if line[:1] == b'T' and line[1:2].isdigit():
                m = re.match(rb'T(\d+)\s*$', line.strip())
                if m:
                    tool = int(m.group(1))
                    if prev_tool is not None and tool != prev_tool:
                        changes += 1      # solo las transiciones cuentan; la primera carga no es un «cambio»
                    prev_tool = tool
                continue
            if line.startswith(b'M83'):
                relative = True
            elif line.startswith(b'M82'):
                relative = False
            elif line.startswith(b'G92'):
                m = enum.search(line)
                if m:
                    last_e = float(m.group(1))
            elif move.match(line):
                m = enum.search(line.split(b';', 1)[0])
                if not m:
                    continue
                e = float(m.group(1))
                d = e if relative else e - last_e
                if not relative:
                    last_e = e
                if in_tower and d > 0:
                    mm[tool] = mm.get(tool, 0.0) + d
    stats = stats or {}
    result = {}
    if mm:
        used_mm, used_g = stats.get('filamentMm') or [], stats.get('filamentG') or []
        grams = 0.0
        for t, v in mm.items():
            if t < len(used_mm) and t < len(used_g) and used_mm[t] > 0:
                grams += v * used_g[t] / used_mm[t]
            else:
                grams += v * 2.98e-3          # PLA 1,75 mm (1,24 g/cm³) si el G-code no trae la relación
        size = max(mm) + 1
        result = dict(towerMm=[round(mm.get(i, 0.0), 1) for i in range(size)], towerG=round(grams, 2), towerM=round(sum(mm.values()) / 1000, 2))
    if changes:
        result['toolChanges'] = changes      # 072: se muestra en la pestaña Resultado
    return result
