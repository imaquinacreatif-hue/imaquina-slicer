# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""063 (render Z): accesorios de la impresora. Se guardan por impresora registrada y nunca cambian el perfil oficial.

- Tapa original de Snapmaker (U1): el perfil oficial ya pone el purificador de la tapa según el material
  (`chamber_cooling_mode` → SET_PURIFIER_MODE). «auto» = lo de siempre; 0/1/2 lo fijan (conservar calor, suave, fuerte).
- MultiACE+ (U1 con mUlt1ACE+ instalado): unidades ACE Pro / ACE 2 Pro / CFS Nano por los 4 cabezales. Los slots 5…(4+4·n)
  son herramientas virtuales: el laminado sale con T4…T15 y «; Change Tool X -> Tool Y», como el perfil de herramientas
  virtuales de mUlt1ACE+; la impresora carga cada ranura al usarla. Herramienta n = ACE n//4, ranura n%4, cabezal n%4.
- Calefactor de cámara Panda Breath / DragonBreath (impresoras con Klipper, actuales y futuras): M141 al calentar la cama,
  M191 al esperarla (en lugar de WAIT_CHAMBER_TEMP de la U1), M141 S0 al final. Sin el control automático de Orca, que mete
  un M191 antes de todo el G-code de inicio y deja la cama fría (documentado por DragonBreath). Máximo 70 °C.
"""
import json, re
import re
import threading
from pathlib import Path

FILE = 'accesorios.json'
LOCK = threading.Lock()
MAX_CHAMBER = 70
COVER = ('auto', '0', '1', '2')
DEFAULT = dict(cover='auto', multiace=dict(on=False, units=1, mode='multi', heads=[1, 2, 3, 4]), chamber=dict(on=False, temp='material', wait=True))
MODES = ('multi', 'head')


def is_u1(printer):
    return bool(re.search(r'\bu1\b', str((printer or {}).get('model') or ''), re.I))


def klipper(printer):
    """Impresoras que reciben G-code de Klipper (Moonraker, Creality con Klipper…). Bambu y Flashforge tienen lo suyo."""
    return str((printer or {}).get('protocol') or '').lower() not in ('bambu', 'flashforge')


def available(printer):
    return dict(cover=is_u1(printer), multiace=is_u1(printer), chamber=klipper(printer))


def clean(printer, data):
    """Solo lo que esa impresora admite y con valores válidos; lo demás, apagado."""
    data = data if isinstance(data, dict) else {}; can = available(printer)
    cover = str(data.get('cover', 'auto'))
    if cover not in COVER:
        raise ValueError('Modo de la tapa no válido')
    ma = data.get('multiace') if isinstance(data.get('multiace'), dict) else {}
    units = ma.get('units', 1)
    if isinstance(units, bool) or not isinstance(units, int) or not 1 <= units <= 4:
        raise ValueError('Elige de 1 a 4 unidades ACE')
    mode = ma.get('mode', 'multi')
    if mode not in MODES:
        raise ValueError('Modo de MultiACE+ no válido')
    heads = ma.get('heads') if isinstance(ma.get('heads'), list) else [1, 2, 3, 4]
    heads = (heads + [1, 2, 3, 4][len(heads):])[:4]
    if any(isinstance(h, bool) or not isinstance(h, int) or not 1 <= h <= 4 for h in heads):
        raise ValueError('Cada unidad ACE va a un cabezal del 1 al 4')
    ch = data.get('chamber') if isinstance(data.get('chamber'), dict) else {}
    temp = ch.get('temp', 'material')
    if temp != 'material' and (isinstance(temp, bool) or not isinstance(temp, (int, float)) or not 0 <= temp <= MAX_CHAMBER):
        raise ValueError('La temperatura de la cámara debe estar entre 0 y %d °C' % MAX_CHAMBER)
    return dict(cover=cover if can['cover'] else 'auto',
                multiace=dict(on=bool(ma.get('on')) and can['multiace'], units=units, mode=mode, heads=heads, lanes=lanes_of(ma.get('lanes'), units)),
                chamber=dict(on=bool(ch.get('on')) and can['chamber'], temp=temp if temp == 'material' else int(round(temp)), wait=bool(ch.get('wait', True))))


def _path(directory):
    return Path(directory) / FILE


def _all(directory):
    try:
        data = json.loads(_path(directory).read_text(encoding='utf8'))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def lanes_of(data, units):
    """064 (render BB): color y filamento de cada ranura de los ACE (como están cargadas en la impresora)."""
    rows = data if isinstance(data, list) else []
    out = []
    for i in range(4 * units):
        r = rows[i] if i < len(rows) and isinstance(rows[i], dict) else {}
        color = r.get('color') if isinstance(r.get('color'), str) and re.fullmatch(r'#[0-9a-fA-F]{6}', r.get('color') or '') else None
        fil = r.get('filament') if isinstance(r.get('filament'), str) and len(r.get('filament')) <= 300 else None
        out.append(dict(color=color, filament=fil, empty=bool(r.get('empty'))))
    return out


def effective(directory, printer, once=None):
    """064: lo guardado en la impresora con lo elegido «solo para esta impresión» encima (por accesorio)."""
    saved = get(directory, printer)
    if not isinstance(once, dict) or not once:
        return saved
    mixed = dict(saved)
    for k in ('cover', 'multiace', 'chamber'):
        if k in once:
            mixed[k] = once[k]
    return clean(printer, mixed)


def get(directory, printer):
    raw = _all(directory).get((printer or {}).get('id') or '', {})
    try:
        return clean(printer, raw)
    except ValueError:
        return clean(printer, {})


def save(directory, printer, data):
    value = clean(printer, data)
    with LOCK:
        everything = _all(directory); everything[printer['id']] = value
        tmp = _path(directory).with_suffix('.tmp'); tmp.write_text(json.dumps(everything, ensure_ascii=False, indent=1), encoding='utf8')
        tmp.replace(_path(directory))
    return value


def view(directory, printer):
    value = get(directory, printer); base = 4 if is_u1(printer) else int(printer.get('slotCount') or 1)
    return dict(printer=printer['id'], available=available(printer), value=value, maxChamber=MAX_CHAMBER, slots=slot_heads(printer, value, base))


def slots(printer, acc, base):
    """Slots del proyecto: los cabezales y, con MultiACE+, 4 ranuras más por unidad (hasta 16 en la U1)."""
    ma = (acc or {}).get('multiace') or {}
    return min(32, base + 4 * int(ma.get('units', 1))) if ma.get('on') and is_u1(printer) else base


def fed(printer, acc, base):
    """064: en modo Cabezal, {cabezal: ACE} de los cabezales que alimenta un ACE (su bobina propia no se usa)."""
    ma = (acc or {}).get('multiace') or {}
    if not ma.get('on') or ma.get('mode') != 'head' or slots(printer, acc, base) == base:
        return {}
    out = {}
    for ace in range(int(ma.get('units') or 1)):
        h = (ma.get('heads') or [1, 2, 3, 4])[ace]
        if 1 <= h <= base:
            out.setdefault(h, ace + 1)
    return out


def slot_heads(printer, acc, base):
    """A qué cabezal (1…4) va cada slot del proyecto, y de qué ACE y ranura sale. Modo «multi»: la ranura N de cada ACE va al
    cabezal N. Modo «head» (cabezal): las 4 ranuras de un ACE van al cabezal elegido para esa unidad; ese cabezal se descarga
    y trabaja solo con las 4 del ACE (064: su propio slot queda «fed», sin uso). El G-code no cambia: T4…T15 son siempre ACE
    n//4 ranura n%4."""
    out = [dict(slot=i + 1, head=i + 1, ace=None, lane=None) for i in range(base)]
    ma = (acc or {}).get('multiace') or {}
    for h, ace in fed(printer, acc, base).items():
        out[h - 1]['fed'] = ace
    for k in range(slots(printer, acc, base) - base):
        ace, lane = k // 4, k % 4
        head = ma.get('heads', [1, 2, 3, 4])[ace] if ma.get('mode') == 'head' else lane + 1
        out.append(dict(slot=base + k + 1, head=head, ace=ace + 1, lane=lane + 1))
    return out


def cover_mode(acc):
    c = str((acc or {}).get('cover', 'auto'))
    return None if c == 'auto' else int(c)


def signature(acc):
    """Lo que cambia el G-code: entra en la clave de los laminados reutilizables."""
    acc = acc or {}; ch = acc.get('chamber') or {}
    return [acc.get('cover', 'auto'), (acc.get('multiace') or {}).get('on') and (acc.get('multiace') or {}).get('units'),
            ch.get('on') and [ch.get('temp'), ch.get('wait')]]


def _header_numbers(text, key):
    m = re.search(r'^;\s*' + key + r'\s*=\s*([^\n]*)$', text, re.M)
    if not m:
        return []
    out = []
    for v in re.split(r'[,;]', m.group(1)):
        try:
            out.append(float(v))
        except ValueError:
            out.append(0.)
    return out


def chamber_target(acc, text):
    """Temperatura pedida: la fijada, o la mayor de los materiales que usa el trabajo (chamber_temperature del perfil)."""
    ch = (acc or {}).get('chamber') or {}
    if ch.get('temp') != 'material':
        return max(0, min(MAX_CHAMBER, int(ch.get('temp') or 0)))
    temps = _header_numbers(text, 'chamber_temperature'); used = set(int(t) for t in re.findall(r'^T(\d+)\s*$', text, re.M)) or {0}
    best = max([temps[i] for i in used if i < len(temps)] or [0.])
    return max(0, min(MAX_CHAMBER, int(round(best))))


def chamber(path, acc):
    """Escribe los comandos del calefactor de cámara en el G-code ya laminado. Devuelve lo hecho (o None si no toca)."""
    ch = (acc or {}).get('chamber') or {}
    if not ch.get('on'):
        return None
    path = Path(path); raw = path.read_bytes(); text = raw.decode('utf8', errors='surrogateescape')
    if 'IMAQUINA_CHAMBER' in text:
        return dict(target=None, already=True)
    t = chamber_target(acc, text); nl = '\r\n' if '\r\n' in text[:4000] else '\n'
    if t <= 0:
        return dict(target=0)
    lines = text.split(nl); start = next((i for i, l in enumerate(lines) if l.startswith('; EXECUTABLE_BLOCK_START')), 0)
    end = next((i for i in range(len(lines) - 1, -1, -1) if lines[i].startswith('; EXECUTABLE_BLOCK_END')), len(lines))
    tag = ' ; IMAQUINA_CHAMBER'
    bed = next((i for i in range(start, end) if re.match(r'M140\b', lines[i])), None)
    wait = next((i for i in range(start, end) if re.match(r'M190\b', lines[i])), None)
    first = next((i for i in range(start, end) if lines[i].startswith(';LAYER_CHANGE') or lines[i].startswith('; LAYER_CHANGE')), None)
    stock = next((i for i in range(wait or start, min(end, (wait or start) + 12)) if re.match(r'WAIT_CHAMBER_TEMP\b', lines[i])), None)
    edits = []                                  # (índice, líneas nuevas, reemplaza)
    edits.append(((bed + 1) if bed is not None else start + 1, ['M141 S%d%s cámara: empieza a calentar' % (t, tag)], False))
    if ch.get('wait', True):
        if stock is not None:                   # U1: la espera de la cámara de la tapa se cambia por la del calefactor
            edits.append((stock, [';' + lines[stock] + tag, 'M141 S%d%s' % (t, tag), 'M191 S%d%s espera la cámara' % (t, tag)], True))
        elif wait is not None:
            edits.append((wait + 1, ['M141 S%d%s' % (t, tag), 'M191 S%d%s espera la cámara' % (t, tag)], False))
        elif first is not None:
            edits.append((first, ['M191 S%d%s espera la cámara' % (t, tag)], False))
    stop = next((i for i in range(end - 1, start, -1) if re.match(r'PRINT_END\b', lines[i])), None)
    edits.append((stop if stop is not None else end, ['M141 S0%s apaga la cámara' % tag], False))
    for i, new, replace in sorted(edits, key=lambda e: -e[0]):
        lines[i:i + (1 if replace else 0)] = new
    path.write_bytes(nl.join(lines).encode('utf8', errors='surrogateescape'))
    return dict(target=t, wait=bool(ch.get('wait', True)), stock=stock is not None)
