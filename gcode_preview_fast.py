"""030: lectura rápida del G-code para la vista de capas.

Mismo resultado, byte a byte, que gcode_preview.parse (tests/test_gcode_preview_fast.py y el G-code real de
Starship): solo cambia cómo se recorre el archivo.
- Las líneas de comentario y las de movimiento se separan por su primer carácter y las expresiones están
  precompiladas.
- Cuando el destino es el archivo binario de la vista previa, el G-code se reparte por capas entre varios núcleos.
  Cada trozo empieza en un «;LAYER_CHANGE» con un estado (posición, herramienta, tipo, ancho, alto, modos) deducido
  de las líneas anteriores; al terminar se comprueba que coincide exactamente con el estado final del trozo
  anterior. Si no coincide, ese trozo se vuelve a leer en orden con el estado correcto. Si algún trozo dependiera
  del contador absoluto de extrusión (M82 sin G92 propio) se lee todo en orden, como antes.
"""
import bisect, io, math, os, pickle, re, shutil, struct, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from gcode_preview import FEATURES, feature

_Z = re.compile(r';\s*(?:Z|Z_HEIGHT):\s*([-+0-9.eE]+)')
_ROLE = re.compile(r';\s*(?:TYPE|FEATURE):\s*(.*)')
_SHAPE = re.compile(r';\s*(WIDTH|LINE_WIDTH|HEIGHT|LAYER_HEIGHT):\s*([-+0-9.eE]+)')
_STATS = re.compile(r'CURRENT_LAYER=(\d+)')
_VALS = re.compile(r'([XYZEFIJR])\s*([-+]?(?:\d*\.\d+|\d+\.?\d*)(?:[eE][-+]?\d+)?)')
_TOOL = re.compile(r'T\d+')
_PAUSES = ('M600', 'M601', 'M25', 'PAUSE', 'M400 U1')
RECORD = struct.Struct('<8fHH')
FEATURE_KEYS = list(FEATURES)
STATE_KEYS = ('world', 'offset', 'tool', 'absolute', 'relative_e', 'width', 'height', 'kind', 'pending')
PARALLEL_MIN_BYTES = 24 << 20


def _start():
    return dict(world=[0., 0., 0.], offset=[0., 0., 0.], tool=0, extruders={}, absolute=True, relative_e=False, width=.42, height=.2, kind='custom', pending=False)


def _scan(lines, st, write=None, sink=None, progress=None, total_bytes=0, exact=True):
    """Recorre líneas con el estado st. write(bytes) recibe los registros empaquetados (destino binario);
    sin write, sink es el destino original (None: segmentos en la capa, False: ninguno, objeto: sink.write)."""
    world = list(st['world']); offset = list(st['offset']); tool = st['tool']; extruders = dict(st['extruders'])
    absolute = st['absolute']; relative_e = st['relative_e']; width = st['width']; height = st['height']; kind = st['kind']; pending_pause = st['pending']
    known = None if exact else set()  # herramientas cuyo contador E se fijó dentro del trozo
    ext_read = False
    layers = []; layer = None; used_set = set(); feature_set = set(); count = 0; processed = 0; number = 0
    pause_layers = []; pause_lines = []; pause_events = []
    packed = write is not None
    pack = RECORD.pack; out = []; nrec = 0; kind_index = FEATURE_KEYS.index(kind)
    rnd = round; dist = math.dist; vals_re = _VALS.findall; size = RECORD.size

    def emit(a, b):
        nonlocal count, nrec
        if layer is None: return
        if packed:
            out.append(pack(rnd(a[0], 4), rnd(a[1], 4), rnd(b[0], 4), rnd(b[1], 4), width, height, rnd(a[2], 4), rnd(b[2], 4), tool, kind_index))
            nrec += 1
            if len(out) >= 65536: write(b''.join(out)); out.clear()
        elif sink is not False:
            segment = [rnd(a[0], 4), rnd(a[1], 4), rnd(b[0], 4), rnd(b[1], 4), tool, width, kind, height, rnd(a[2], 4), rnd(b[2], 4)]
            if sink is None: layer['segments'].append(segment)
            else: sink.write(segment)
        layer['segmentCount'] = layer.get('segmentCount', 0) + 1; count += 1; feature_set.add(kind)
        if kind != 'purge': used_set.add(tool)

    for number, line in enumerate(lines, 1):
        if progress:
            processed += len(line)
            if number % 8192 == 0: progress(min(99, int(processed * 100 / max(1, total_bytes))))
        line = line.strip()
        if not line: continue
        if line[0] == ';':
            # comentarios: mismas comprobaciones y en el mismo orden que gcode_preview.parse
            if line.startswith((';LAYER_CHANGE', '; CHANGE_LAYER')):
                layer = dict(z=world[2], segments=[], byteOffset=(nrec * size if packed else (sink.offset if sink not in (None, False) else 0)), segmentCount=0, number=len(layers) + 1, startLine=number, insertAfterLine=None, firstExtrusionLine=None); layers.append(layer)
            z_comment = _Z.match(line)
            if z_comment and layer is not None:
                try: layer['z'] = float(z_comment.group(1))
                except ValueError: pass
            if layer is not None and layer['firstExtrusionLine'] is None and line.startswith(';AFTER_LAYER_CHANGE'): layer['insertAfterLine'] = number
            if layer is not None and layer['firstExtrusionLine'] is None and line.startswith(';_SET_FAN_SPEED_CHANGING_LAYER') and layer['insertAfterLine'] is not None: layer['insertAfterLine'] = number
            role = _ROLE.match(line)
            if role:
                kind = feature(role.group(1)); kind_index = FEATURE_KEYS.index(kind)
            shape = _SHAPE.match(line)
            if shape:
                try:
                    v = float(shape.group(2))
                    if v > 0 and math.isfinite(v):
                        if shape.group(1) in ('WIDTH', 'LINE_WIDTH'): width = v
                        else: height = v
                except ValueError: pass
            if 'IMAQUINA_PAUSE_BEGIN' in line: pending_pause = True
            else:
                low = line.lower()
                if 'pause' in low and 'pause print' in low.replace('_', ' '): pending_pause = True
            continue  # una línea que empieza por «;» no tiene comando
        if layer is not None and layer['firstExtrusionLine'] is None and line.startswith('SET_PRINT_STATS_INFO'):
            stats = _STATS.search(line)
            if stats: layer['firmwareLayer'] = int(stats.group(1)); layer['insertAfterLine'] = number
        if 'IMAQUINA_PAUSE_BEGIN' in line: pending_pause = True
        else:
            low = line.lower()
            if 'pause' in low and 'pause print' in low.replace('_', ' '): pending_pause = True
        cmd = line.split(';', 1)[0].strip() if ';' in line else line
        if not cmd: continue
        c0 = cmd[0]
        if c0 == 'T' and _TOOL.fullmatch(cmd): tool = int(cmd[1:]); continue
        if pending_pause and layer is not None and cmd in _PAUSES:
            pause_layers.append(layer['number']); pause_lines.append(number); pause_events.append(dict(layer=layer['number'], line=number, nozzleZ=world[2], command=cmd)); pending_pause = False
        if c0 != 'G':
            if cmd == 'M82': relative_e = False
            elif cmd == 'M83': relative_e = True
            continue
        if cmd == 'G90': absolute = True; continue
        if cmd == 'G91': absolute = False; continue
        n = len(cmd)
        if cmd.startswith('G92') and (n == 3 or cmd[3].isspace()):
            vals = {k: float(v) for k, v in vals_re(cmd)}
            for i, k in enumerate('XYZ'):
                if k in vals: offset[i] = world[i] - vals[k]
            if 'E' in vals:
                extruders[tool] = vals['E']
                if known is not None: known.add(tool)
            continue
        if n < 2 or cmd[1] not in '0123' or (n > 2 and not cmd[2].isspace()): continue
        move = ord(cmd[1]) - 48
        vals = {k: float(v) for k, v in vals_re(cmd)}
        if absolute:
            end = [vals['X'] + offset[0] if 'X' in vals else world[0], vals['Y'] + offset[1] if 'Y' in vals else world[1], vals['Z'] + offset[2] if 'Z' in vals else world[2]]
        else:
            end = [world[0] + vals['X'] if 'X' in vals else world[0], world[1] + vals['Y'] if 'Y' in vals else world[1], world[2] + vals['Z'] if 'Z' in vals else world[2]]
        old_e = extruders.get(tool, 0.)
        if 'E' in vals:
            ev = vals['E']
            if relative_e: delta_e = ev
            else:
                delta_e = ev - old_e
                if known is not None and tool not in known: ext_read = True
        else:
            delta_e = 0.
        if layer is not None and delta_e > 1e-8:
            if layer['firstExtrusionLine'] is None and (dist(world[:2], end[:2]) > 1e-7 or move in (2, 3)): layer['firstExtrusionLine'] = number
            if move <= 1:
                if dist(world[:2], end[:2]) > 1e-7: emit(world, end)
            else:
                cx = world[0] + vals.get('I', 0); cy = world[1] + vals.get('J', 0)
                if 'R' in vals and 'I' not in vals and 'J' not in vals:
                    dx = end[0] - world[0]; dy = end[1] - world[1]; chord = math.hypot(dx, dy); radius = abs(vals['R'])
                    if chord > 0 and radius >= chord / 2:
                        h = math.sqrt(max(0, radius * radius - chord * chord / 4)); sign = (1 if move == 3 else -1) * (1 if vals['R'] >= 0 else -1); cx = (world[0] + end[0]) / 2 - sign * dy / chord * h; cy = (world[1] + end[1]) / 2 + sign * dx / chord * h
                radius = math.hypot(world[0] - cx, world[1] - cy); a = math.atan2(world[1] - cy, world[0] - cx); b = math.atan2(end[1] - cy, end[0] - cx); sweep = (b - a) % (2 * math.pi) if move == 3 else -((a - b) % (2 * math.pi))
                if abs(sweep) < 1e-8 and radius > 0: sweep = 2 * math.pi * (1 if move == 3 else -1)
                steps = max(1, math.ceil(abs(sweep) / (.12)), math.ceil(abs(sweep) * radius / .6)); last = world
                for j in range(1, steps + 1):
                    angle = a + sweep * j / steps; point = [cx + radius * math.cos(angle), cy + radius * math.sin(angle), world[2] + (end[2] - world[2]) * j / steps] if j < steps else end; emit(last, point); last = point
        world = end
        if 'E' in vals:
            if relative_e: extruders[tool] = old_e + vals['E']
            else:
                extruders[tool] = vals['E']
                if known is not None: known.add(tool)
    if packed and out: write(b''.join(out))
    end_state = dict(world=world, offset=offset, tool=tool, extruders=extruders, absolute=absolute, relative_e=relative_e, width=width, height=height, kind=kind, pending=pending_pause)
    return dict(layers=layers, count=count, used=used_set, features=feature_set, pause_layers=pause_layers, pause_lines=pause_lines, pause_events=pause_events, end=end_state, ext_read=ext_read, records=nrec, lines=number)


def _finish(layers, count, used_set, feature_set, pause_layers, pause_lines, pause_events, colors, metadata):
    used = sorted(used_set); features = sorted(feature_set)
    for l in layers: l['pauseBeforeLine'] = (l['insertAfterLine'] + 1) if l['insertAfterLine'] is not None else l['firstExtrusionLine'] or l['startLine'] + 1
    for event in pause_events: event.update(z=layers[event['layer'] - 1]['z'], beforeLayer=event['layer'], afterLayer=event['layer'] - 1)
    return dict(ok=True, pauseEvents=pause_events, layers=layers, segments=count, truncated=False, colors=colors, usedTools=used, features={k: dict(name=FEATURES[k][0], color=FEATURES[k][1]) for k in features}, pauses=sorted(set(pause_layers)), pauseLines=pause_lines, **(metadata or {}))


def _sequential(path, colors, metadata, sink, progress):
    packed = sink is not None and sink is not False and hasattr(sink, 'file')
    base = sink.offset if packed else 0
    with path.open('r', encoding='utf8', errors='replace') as source:
        r = _scan(source, _start(), write=sink.file.write if packed else None, sink=sink, progress=progress, total_bytes=path.stat().st_size)
    if packed:
        for l in r['layers']: l['byteOffset'] += base
        sink.offset = base + r['records'] * RECORD.size
    return _finish(r['layers'], r['count'], r['used'], r['features'], r['pause_layers'], r['pause_lines'], r['pause_events'], colors, metadata)


def _positions(data, token):
    """Inicios de línea donde aparece token como comando completo (una sola pasada por el texto)."""
    found = []; k = data.find(b'\n' + token)
    while k >= 0:
        nxt = data[k + 1 + len(token):k + 2 + len(token)]
        if nxt in (b'', b'\n', b' ', b'\t', b';'): found.append(k)
        k = data.find(b'\n' + token, k + 1)
    return found


def _last_mode(on, off, cut):
    """Último modo declarado antes de cut (p. ej. M83 frente a M82) en cualquier parte del texto anterior."""
    a = bisect.bisect_left(on, cut) - 1; b = bisect.bisect_left(off, cut) - 1
    if a < 0 and b < 0: return None
    return (on[a] if a >= 0 else -1) > (off[b] if b >= 0 else -1)


def _guess_state(data, modes=None):
    """Estado al final de un bloque de texto, leyendo hacia atrás solo lo necesario (se comprueba después)."""
    st = _start(); need = {'X', 'Y', 'Z', 'tool', 'kind', 'width', 'height', 'abs', 'rel'}
    for key, value in (modes or {}).items():
        if value is not None: st[key] = value; need.discard({'absolute': 'abs', 'relative_e': 'rel'}.get(key, key))
    for raw in reversed(data.split('\n')):
        line = raw.strip()
        if not line: continue
        if line[0] == ';':
            if 'kind' in need:
                role = _ROLE.match(line)
                if role: st['kind'] = feature(role.group(1)); need.discard('kind')
            shape = _SHAPE.match(line)
            if shape:
                try: v = float(shape.group(2))
                except ValueError: v = 0
                if v > 0 and math.isfinite(v):
                    key = 'width' if shape.group(1) in ('WIDTH', 'LINE_WIDTH') else 'height'
                    if key in need: st[key] = v; need.discard(key)
        else:
            cmd = line.split(';', 1)[0].strip()
            if not cmd: continue
            if cmd[0] == 'T' and _TOOL.fullmatch(cmd):
                if 'tool' in need: st['tool'] = int(cmd[1:]); need.discard('tool')
            elif cmd in ('G90', 'G91'):
                if 'abs' in need: st['absolute'] = cmd == 'G90'; need.discard('abs')
            elif cmd in ('M82', 'M83'):
                if 'rel' in need: st['relative_e'] = cmd == 'M83'; need.discard('rel')
            elif cmd[0] == 'G' and len(cmd) > 1 and cmd[1] in '0123' and (len(cmd) == 2 or cmd[2].isspace()):
                for k, v in _VALS.findall(cmd):
                    if k in need and k in 'XYZ': st['world']['XYZ'.index(k)] = float(v); need.discard(k)
        if not need: break
    return st, need


def _read_range(path, start, stop):
    with open(path, 'rb') as f:
        f.seek(start); return f.read(stop - start)


def _chunk(path, start, stop, state, out_path, hints=None):
    if state is None:  # estado deducido de las líneas anteriores, ampliando la ventana solo si hace falta
        window = 1 << 18
        while True:
            state, need = _guess_state(_read_range(path, max(0, start - window), start).decode('utf8', 'replace'), hints)
            if not need or window >= start: break
            window *= 8
    guess = state
    data = _read_range(path, start, stop)
    with open(out_path, 'wb') as out:
        r = _scan(io.TextIOWrapper(io.BytesIO(data), encoding='utf8', errors='replace'), state, write=out.write, exact=False)
    r['used'] = sorted(r['used']); r['features'] = sorted(r['features']); r['guess'] = guess
    return r


# Cada trozo se lee en un proceso Python aparte que solo importa este módulo (no el programa principal: así no se
# repite el arranque de la aplicación ni del servidor). Petición y respuesta viajan por stdin/stdout con pickle.
_WORKER = "import pickle,sys;sys.path.insert(0,sys.argv[1]);import gcode_preview_fast as g;a=pickle.load(sys.stdin.buffer);sys.stdout.buffer.write(pickle.dumps(g._chunk(*a)))"


def _remote(args):
    flags = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
    done = subprocess.run([sys.executable, '-I', '-c', _WORKER, os.path.dirname(os.path.abspath(__file__))], input=pickle.dumps(args), capture_output=True, creationflags=flags, timeout=1800)
    if done.returncode: raise RuntimeError(done.stderr.decode('utf8', 'replace')[-2000:])
    return pickle.loads(done.stdout)


def _same(a, b):
    return all(a[k] == b[k] for k in STATE_KEYS)


def parse(path, colors, metadata=None, sink=None, progress=None, workers=None):
    packed = sink is not None and sink is not False and hasattr(sink, 'file')
    size = path.stat().st_size
    workers = workers or min(8, max(1, (os.cpu_count() or 2) - 1))
    if not packed or size < PARALLEL_MIN_BYTES or workers < 2:
        return _sequential(path, colors, metadata, sink, progress)
    with path.open('rb') as f: data = f.read()
    if b'\r' in data:  # finales de línea distintos de «\n»: la numeración de líneas exige la lectura en orden
        return _sequential(path, colors, metadata, sink, progress)
    # trozos (unos 4 por núcleo) cortados justo antes de un «;LAYER_CHANGE»
    pieces = workers * 4; cuts = [0]
    for i in range(1, pieces):
        k = data.find(b'\n;LAYER_CHANGE', max(cuts[-1], size * i // pieces))
        if k < 0: break
        if k + 1 > cuts[-1]: cuts.append(k + 1)
    cuts.append(size)
    if len(cuts) < 3: return _sequential(path, colors, metadata, sink, progress)
    first_lines = [1]
    for a, b in zip(cuts, cuts[1:-1]): first_lines.append(first_lines[-1] + data.count(b'\n', a, b))
    g90, g91, m83, m82 = (_positions(data, t) for t in (b'G90', b'G91', b'M83', b'M82'))
    tools = []
    k = data.find(b'\n' + b'T')
    while k >= 0:
        end = data.find(b'\n', k + 1); cmd = data[k + 1:end if end >= 0 else None].split(b';', 1)[0].strip()
        if _TOOL.fullmatch(cmd.decode('ascii', 'replace')): tools.append((k, int(cmd[1:])))
        k = data.find(b'\n' + b'T', k + 1)
    tool_at = [k for k, _ in tools]

    def hints(c):
        h = dict(absolute=_last_mode(g90, g91, c), relative_e=_last_mode(m83, m82, c))
        j = bisect.bisect_left(tool_at, c) - 1
        h['tool'] = tools[j][1] if j >= 0 else 0
        return h
    plan = [(_start(), None)] + [(None, hints(c)) for c in cuts[1:-1]]
    del data
    folder = tempfile.mkdtemp(prefix='vista-', dir=str(path.parent))
    try:
        outs = [os.path.join(folder, f'{i}.bin') for i in range(len(cuts) - 1)]
        results = [None] * len(outs); done = 0
        try:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = {pool.submit(_remote, (str(path), cuts[i], cuts[i + 1], plan[i][0], outs[i], plan[i][1])): i for i in range(len(outs))}
                for fut in as_completed(futures):
                    i = futures[fut]; results[i] = fut.result(); done += cuts[i + 1] - cuts[i]
                    if progress: progress(min(95, int(done * 95 / size)))
        except Exception:  # sin procesos auxiliares (entorno limitado): lectura en orden, como antes
            return _sequential(path, colors, metadata, sink, progress)
        # costuras: el estado supuesto de cada trozo debe ser exactamente el final real del anterior
        for i in range(1, len(results)):
            prev = results[i - 1]['end']
            if not _same(results[i]['guess'], prev):
                results[i] = _chunk(str(path), cuts[i], cuts[i + 1], dict(prev, extruders=dict(prev['extruders'])), outs[i])
        if any(r['ext_read'] for r in results[1:]):
            return _sequential(path, colors, metadata, sink, progress)
        layers = []; count = 0; used = set(); feats = set(); pause_layers = []; pause_lines = []; pause_events = []
        base = sink.offset; records = 0
        for i, r in enumerate(results):
            line0 = first_lines[i] - 1; layer0 = len(layers); off0 = base + records * RECORD.size
            for l in r['layers']:
                l['number'] += layer0; l['startLine'] += line0; l['byteOffset'] += off0
                if l['insertAfterLine'] is not None: l['insertAfterLine'] += line0
                if l['firstExtrusionLine'] is not None: l['firstExtrusionLine'] += line0
                layers.append(l)
            count += r['count']; used.update(r['used']); feats.update(r['features']); records += r['records']
            pause_layers += [n + layer0 for n in r['pause_layers']]; pause_lines += [n + line0 for n in r['pause_lines']]
            for e in r['pause_events']: e['layer'] += layer0; e['line'] += line0; pause_events.append(e)
        for o in outs:
            with open(o, 'rb') as src: shutil.copyfileobj(src, sink.file, 16 << 20)
        sink.offset = base + records * RECORD.size
        if progress: progress(99)
        return _finish(layers, count, used, feats, pause_layers, pause_lines, pause_events, colors, metadata)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
