# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""039: lo que cada impresora lleva gastado de cada bobina en la impresión de ahora (todas las marcas, actuales y futuras).

Se lee el G-code que el Monitor ya guarda de ese trabajo y se suma el filamento de cada color hasta el punto por donde va la
impresora. Si todavía no está leído o no se tiene el archivo, se usa el cálculo de siempre (lo previsto × el avance)."""
import bisect
import re
import threading
import time

LOCK = threading.RLock(); TABLES = {}; BUSY = set(); STEP = 8_000_000
LINE = re.compile(rb'^(?:G0*[0-3](?=[ \t])[^;\n]*?[ \t]E(-?\d*\.?\d+)|G92[^;\n]*?[ \t]E(-?\d*\.?\d+)|(M8[23])\b|T(\d{1,2})\b|(;[ ]?LAYER_CHANGE|; ?CHANGE_LAYER|;LAYER:\d+))', re.M)
number = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None


def build(path, cancelled=lambda: False):
    """Suma por herramienta a lo largo del archivo: {'size', 'marks': [posición], 'sums': [{herramienta: mm}], 'layers': [índice de marca]}."""
    size = path.stat().st_size; stamp = path.stat().st_mtime_ns; at = 0; rest = b''
    tool = 0; relative = False; last = 0.; total = {}; marks = [0]; sums = [{}]; layers = []; n = 0
    while at < size:
        if cancelled() or path.stat().st_mtime_ns != stamp:
            return None
        with path.open('rb') as f:      # se abre y se cierra en cada tramo: así no estorba si el Monitor cambia el archivo
            f.seek(at); data = rest + f.read(STEP)
        start = at - len(rest); at = min(size, at + STEP)
        cut = len(data) if at >= size else data.rfind(b'\n') + 1
        rest = data[cut:]
        for m in LINE.finditer(data, 0, cut):
            n += 1
            if n % 20000 == 0:
                time.sleep(.002)
            k = m.lastindex
            if k == 1:
                e = float(m[1]); d = e if relative else e - last
                if not relative:
                    last = e
                total[tool] = total.get(tool, 0.) + d
            elif k == 2:
                last = float(m[2])
            elif k == 3:
                relative = m[3] == b'M83'
            elif k == 4:
                if int(m[4]) < 32:
                    tool = int(m[4])
            else:
                layers.append(len(marks)); marks.append(start + m.start()); sums.append(dict(total))
        if marks[-1] < start + cut:
            marks.append(start + cut); sums.append(dict(total))
    return dict(size=size, marks=marks, sums=sums, layers=layers)


def at(table, position=None, layer=None):
    """mm gastados por herramienta hasta una posición del archivo o hasta que empezó una capa (la primera es 1)."""
    marks, sums = table['marks'], table['sums']
    if position is not None:
        i = min(len(marks) - 1, max(1, bisect.bisect_right(marks, position))) if len(marks) > 1 else 0
        if not i:
            return dict(sums[0])
        a, b = marks[i - 1], marks[i]; f = min(1., max(0., (position - a) / max(1, b - a)))
        return {t: max(0., sums[i - 1].get(t, 0.) * (1 - f) + v * f) for t, v in sums[i].items()}
    rows = table['layers']
    if not rows or layer is None:
        return None
    return dict(sums[rows[min(len(rows) - 1, max(0, int(layer) - 1))]])


def start_layer(table, tool):
    """059: capa (la primera es 1) en la que la herramienta empieza a extruir; None si el archivo no marca capas."""
    rows = table.get('layers') or []; sums = table['sums']
    for i, k in enumerate(rows[1:], start=1):
        if sums[k].get(tool, 0.) > 1:
            return i
    return len(rows) if rows and sums[-1].get(tool, 0.) > 1 else None


def table(b, pid, meta):
    key = (meta.get('updated'), meta.get('jobId'))
    with LOCK:
        found = TABLES.get(pid)
        if found and found[0] == key:
            return found[1]
        if pid in BUSY:
            return None
        BUSY.add(pid)

    def run():
        result = None
        try:
            result = build(b.DATA / 'modelos' / (pid + '.gcode'))
        except (OSError, ValueError):
            pass
        with LOCK:
            TABLES[pid] = (key, result); BUSY.discard(pid)
    threading.Thread(target=run, daemon=True, name='consumo').start()
    return None


def current(b, jobs, runs=None):
    """{(impresora, ranura): {...}} de las impresoras que están imprimiendo."""
    import bobinas
    result = {}; runs = bobinas.runs(b) if runs is None else runs
    for p in b.printers():
        pid = p['id']; r = b.READINGS.get(pid, {})
        if not r.get('ok') or r.get('status') not in ('printing', 'paused', 'heating') or not 0 <= time.time() - r.get('timestamp', 0) / 1000 < 30:
            continue
        job = b.vision.current_job(b, pid); run = next((x for x in runs if x.get('id') == job), None)
        if not run:
            continue
        whole = {s: g for s, (g, _) in bobinas.usage(dict(run, status='completed'), jobs).items()}      # lo previsto entero
        meta = b.gcode_info(pid) or {}; mm = full = None
        if meta.get('jobId') == job and meta.get('jobFilename') == r.get('filename'):
            t = table(b, pid, meta)
            if t:
                full = t['sums'][-1]; progress = number(r.get('progress'))
                if p.get('protocol') == 'moonraker' and progress is not None:
                    mm = at(t, position=progress / 100 * t['size'])      # Klipper informa del punto exacto del archivo
                else:
                    mm = at(t, layer=number(r.get('layer')))
                    if mm is None and progress is not None:
                        mm = {k: v * progress / 100 for k, v in full.items()}
        active = next((r[k] for k in ('displaySlot', 'reportedSlot', 'activeSlot') if isinstance(r.get(k), int) and not isinstance(r.get(k), bool)), None)
        names = {s.get('slot'): s.get('material') for s in r.get('slots') or []}; rows = {}
        if mm is not None and any(v > 1 for v in full.values()):
            tools = {k: v for k, v in full.items() if v > 1}
            for tool, end in tools.items():
                slot = next(iter(whole)) if len(tools) == len(whole) == 1 else tool + 1
                used = min(end, mm.get(tool, 0.)); grams = whole.get(slot) or bobinas.to_grams(end / 1000, names.get(slot))
                rows[slot] = dict(percent=used / end * 100, grams=grams * used / end, meters=used / 1000, total=grams, estimated=False, startLayer=start_layer(t, tool))
        else:
            for slot, (grams, estimated) in bobinas.usage(run, jobs).items():
                end = whole.get(slot) or 0; one = bobinas.to_grams(1., names.get(slot))
                rows[slot] = dict(percent=min(100., grams / end * 100) if end else None, grams=grams, meters=grams / one if one else None, total=end or None, estimated=True)
        for slot, row in rows.items():
            result[(pid, slot)] = dict(row, run=job, active=active == slot or len(rows) == 1, paused=r.get('status') == 'paused')
    return result


def view(b, engines):
    """Para la página Bobinas."""
    with engines.lock:
        jobs = [dict(id=j.get('id'), stats=j.get('stats')) for j in engines.jobs.values()]
    clean = lambda v: round(v, 3) if isinstance(v, float) else v
    return {'%s|%d' % k: {a: clean(c) for a, c in v.items() if a != 'run'} for k, v in current(b, jobs).items()}
