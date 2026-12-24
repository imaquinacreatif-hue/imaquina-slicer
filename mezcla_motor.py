"""057: laminar mezclas de colores con el motor oficial de Snapmaker (Snapmaker Orca, línea de comandos).

Medido con Snapmaker Orca 2.4.2 en este equipo (pruebas/mezcla):
- Si el 3MF no se declara de Snapmaker Orca, el motor reacomoda las piezas en la cama («need_arrange=1»): se perdería la
  disposición del usuario. Por eso la copia que recibe el motor lleva `Application = Snapmaker_Orca-…`.
- Si el 3MF no trae las imágenes de la placa, el motor las dibuja él mismo y en modo línea de comandos se cae al hacerlo
  (código -1073741819) después de escribir el G-code. Se le dan imágenes propias de la placa (se dibujan aquí).
- Con mezclas la torre de purga crece mucho más que con colores normales (36×112 mm o 82×85 mm según el perfil, frente a
  unos 46 mm previstos). Se lamina, se mide la torre real en el G-code y, si choca o se sale de la cama, se recoloca con su
  tamaño real y se lamina otra vez.
Nada de esto cambia la receta de las mezclas ni el G-code que genera el motor.
"""
import io
import json
import math
import re
import zipfile

APPLICATION = 'Snapmaker_Orca-2.4.2'
THUMBS = {'thumbnail_file': 'Metadata/plate_1.png', 'thumbnail_no_light_file': 'Metadata/plate_no_light_1.png',
          'top_file': 'Metadata/top_1.png', 'pick_file': 'Metadata/pick_1.png'}


def _hex(c):
    c = str(c or '#808080').lstrip('#')
    try:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return (128, 128, 128)


def part_colors(settings, mapping):
    """Color de cada filamento (físico o mezcla) para dibujar: la mezcla se ve con la media de sus filamentos."""
    import mezclas
    phys = [_hex(c) for c in (settings.get('filament_colour') or [])]
    rows = mezclas.parse(settings.get('mixed_filament_definitions'))
    def color(slot):
        if 1 <= slot <= len(phys):
            return phys[slot - 1]
        k = slot - len(phys) - 1
        if 0 <= k < len(rows):
            r = rows[k]
            return tuple(int(round(sum(phys[i - 1][c] * w for i, w in zip(r['ids'], r['weights']) if i <= len(phys)) / 100)) for c in range(3))
        return (150, 150, 150)
    return color


def render(parts, bed, color_of, size=512, top=False, max_triangles=400000):
    """Imagen simple de la placa (vista 3/4 o desde arriba): triángulos con sombreado plano, del fondo hacia delante."""
    import numpy as np
    from PIL import Image, ImageDraw
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    tris, cols = [], []
    for p in parts:
        v = np.asarray(p['vertices'], dtype=float).reshape(-1, 3)
        t = np.asarray(p['triangles'], dtype=np.int64).reshape(-1, 3)
        if not len(t):
            continue
        tris.append(v[t]); cols.append(np.repeat(np.asarray([color_of(p)], dtype=float), len(t), axis=0))
    if not tris:
        return img
    T = np.concatenate(tris); C = np.concatenate(cols)
    if len(T) > max_triangles:
        keep = np.argsort(-np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1))[:max_triangles]
        T, C = T[keep], C[keep]
    yaw, pitch = (0.0, math.radians(89.9)) if top else (math.radians(-35), math.radians(42))
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    cx, cyb = bed[0] / 2, bed[1] / 2
    P = T - np.array([cx, cyb, 0])
    x = P[..., 0] * cy - P[..., 1] * sy; y = P[..., 0] * sy + P[..., 1] * cy; z = P[..., 2]
    sx = x; sv = y * sp + z * cp; depth = y * cp - z * sp
    corners = np.array([[0, 0], [bed[0], 0], [bed[0], bed[1]], [0, bed[1]]], dtype=float) - [cx, cyb]
    bxp = corners[:, 0] * cy - corners[:, 1] * sy; byp = corners[:, 0] * sy + corners[:, 1] * cy
    allx = sx.ravel(); ally = sv.ravel()  # encuadre en las piezas (en la pantalla de la impresora se ven más grandes)
    span = max(np.ptp(allx), np.ptp(ally), 1e-6); scale = size * 0.86 / span
    ox = size / 2 - (allx.min() + allx.max()) / 2 * scale; oy = size / 2 + (ally.min() + ally.max()) / 2 * scale
    draw.polygon([(ox + a * scale, oy - b * sp * scale) for a, b in zip(bxp, byp)], fill=(58, 70, 84, 255), outline=(110, 124, 140, 255))
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= (np.linalg.norm(n, axis=1)[:, None] + 1e-9)
    light = np.clip(0.35 + 0.65 * np.abs(n @ np.array([0.35, -0.45, 0.82])), 0, 1)
    order = np.argsort(-depth.mean(axis=1))
    X = ox + sx * scale; Y = oy - sv * scale
    for i in order:
        c = tuple(int(v) for v in np.clip(C[i] * light[i], 0, 255))
        draw.polygon([(X[i, 0], Y[i, 0]), (X[i, 1], Y[i, 1]), (X[i, 2], Y[i, 2])], fill=c + (255,))
    return img


def _png(img, size=None):
    if size:
        img = img.resize((size, size))
    out = io.BytesIO(); img.save(out, 'PNG'); return out.getvalue()


def adapt(src, dst, images):
    """Copia del 3MF para Snapmaker Orca: se declara suyo (no reacomoda) y lleva las imágenes de la placa."""
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for info in zin.infolist():
            if info.filename in images.values() or info.filename == 'Metadata/plate_1_small.png':
                continue
            data = zin.read(info)
            if info.filename == '3D/3dmodel.model':
                head, rest = data[:4096], data[4096:]
                head = re.sub(rb'<metadata name="Application">[^<]*</metadata>', b'<metadata name="Application">' + APPLICATION.encode() + b'</metadata>', head, count=1)
                head = head.replace(b'BambuStudio:3mfVersion', b'Snapmaker_Orca:3mfVersion', 1)
                data = head + rest
            elif info.filename == 'Metadata/model_settings.config':
                text = data.decode('utf8')
                text = re.sub(r'\s*<metadata key="(?:thumbnail_file|thumbnail_no_light_file|top_file|pick_file)" value="[^"]*"\s*/>', '', text)
                meta = ''.join('<metadata key="%s" value="%s" />' % (k, v) for k, v in THUMBS.items())
                text = re.sub(r'(<plate>(?:(?!</plate>).)*?)(<model_instance>|</plate>)', lambda m: m.group(1) + meta + m.group(2), text, count=1, flags=re.S)
                data = text.encode('utf8')
            elif info.filename == '[Content_Types].xml' and b'Extension="png"' not in data:
                data = data.replace(b'</Types>', b' <Default Extension="png" ContentType="image/png"/>\n</Types>')
            z.writestr(info, data)
        for name, blob in images.items():
            z.writestr(name, blob)


def thumbnails(project, bed):
    """Imágenes de la placa a partir del propio 3MF preparado (piezas ya colocadas, colores de sus filamentos)."""
    import project_model
    data = project_model.load(project)
    color = part_colors(data.get('settings') or {}, None)
    parts = [p for p in data['parts'] if p.get('role', 'normal_part') == 'normal_part']
    of = lambda p: color(int(p.get('slot') or 1))
    main = render(parts, bed, of)
    top = render(parts, bed, of, top=True)
    pick = render(parts, bed, lambda p: (0, 0, 0))
    pts = [v for p in parts for v in p['vertices']]
    box = [min(v[0] for v in pts), min(v[1] for v in pts), max(v[0] for v in pts), max(v[1] for v in pts)] if pts else None
    return box, {THUMBS['thumbnail_file']: _png(main), THUMBS['thumbnail_no_light_file']: _png(main), THUMBS['top_file']: _png(top),
            THUMBS['pick_file']: _png(pick), 'Metadata/plate_1_small.png': _png(main, 128)}


def measure(gcode):
    """Huella real de la torre y de las piezas (mm) en el G-code: [xmin, ymin, xmax, ymax] con extrusión."""
    boxes = {}; kind = None; x = y = 0.0
    with open(gcode, encoding='utf8', errors='replace') as f:
        for line in f:
            if line.startswith(';TYPE:'):
                low = line.lower(); kind = 'tower' if 'tower' in low else None if 'custom' in low or 'skirt' in low else 'parts'
            elif line.startswith(('G1 ', 'G0 ')):
                mx = re.search(r'X([-\d.]+)', line); my = re.search(r'Y([-\d.]+)', line); me = re.search(r'E([\d.]+)', line)
                nx = float(mx.group(1)) if mx else x; ny = float(my.group(1)) if my else y
                if kind and me and float(me.group(1)) > 0 and (mx or my):
                    b = boxes.setdefault(kind, [math.inf, math.inf, -math.inf, -math.inf])
                    b[0] = min(b[0], x, nx); b[1] = min(b[1], y, ny); b[2] = max(b[2], x, nx); b[3] = max(b[3], y, ny)
                x, y = nx, ny
    return boxes


def tower_ok(boxes, bed, gap=3.0):
    t, p = boxes.get('tower'), boxes.get('parts')
    if not t:
        return True
    inside = t[0] >= -0.5 and t[1] >= -0.5 and t[2] <= bed[0] + 0.5 and t[3] <= bed[1] + 0.5
    apart = not p or t[2] + gap <= p[0] or p[2] + gap <= t[0] or t[3] + gap <= p[1] or p[3] + gap <= t[1]
    return inside and apart


def place_tower(boxes, bed, origin, gap=5.0):
    """Nuevo sitio para la torre con su tamaño real (medido), lo más lejos posible de las piezas; None si no cabe."""
    t, p = boxes.get('tower'), boxes.get('parts')
    if not t or not p:
        return None
    w, d = t[2] - t[0], t[3] - t[1]; dx, dy = origin[0] - t[0], origin[1] - t[1]
    best = None
    for x in range(2, int(bed[0] - w - 2) + 1, 4):
        for y in range(2, int(bed[1] - d - 2) + 1, 4):
            if x < p[2] + gap and x + w + gap > p[0] and y < p[3] + gap and y + d + gap > p[1]:
                continue
            clear = math.hypot(max(p[0] - (x + w), 0, x - p[2]), max(p[1] - (y + d), 0, y - p[3]))
            score = (clear, min(x, y, bed[0] - x - w, bed[1] - y - d))
            if best is None or score > best[0]:
                best = (score, round(x + dx, 1), round(y + dy, 1))
    return best and (best[1], best[2])


def edge_spot(parts, bed, width=40.0):
    """Sitio de reserva cuando el motor rechaza la torre por choque (sin G-code para medirla): junto al borde de la cama
    con más espacio libre al lado de las piezas."""
    if not parts:
        return None
    sides = [(parts[0], (6.0, 6.0)), (bed[0] - parts[2], (bed[0] - width - 6, 6.0)), (parts[1], (6.0, 6.0)), (bed[1] - parts[3], (6.0, bed[1] - width - 6))]
    room, spot = max(sides, key=lambda s: s[0])
    return spot if room > 20 else None


def set_tower(src, dst, x, y):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, 'w', zipfile.ZIP_DEFLATED) as z:
        for info in zin.infolist():
            data = zin.read(info)
            if info.filename == 'Metadata/project_settings.config':
                c = json.loads(data); c['wipe_tower_x'] = [str(x)]; c['wipe_tower_y'] = [str(y)]; data = json.dumps(c, ensure_ascii=False).encode('utf8')
            z.writestr(info, data)
