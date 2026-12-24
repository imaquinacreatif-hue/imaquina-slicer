"""059 (render R aprobado): «Añadir › Texto» y «Añadir › SVG…» en el Laminador, para todas las impresoras.

El texto (con una fuente instalada en Windows) o el dibujo SVG se convierten en una malla cerrada: se dibujan en una
imagen fina (≤0,05 mm por píxel), se siguen sus contornos, se simplifican (sin escalones visibles), se triangulan con el
método de orejas (earcut, con agujeros) y se extruyen a la profundidad pedida. La malla se guarda como STL y entra en el
proyecto igual que «Cargar archivo…» (forma 'file' de anadidos.py): pieza = relieve con su slot, pieza negativa = grabado,
modificador = cambia ajustes en esa zona. El archivo original del proyecto no cambia."""
import math
import os
import re
import struct
import threading
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageChops

MAX_PX = 2400          # lado más largo de la imagen de trabajo
PX_PER_MM = 20.0       # 0,05 mm por píxel como máximo
_FONTS = None; _FONTS_LOCK = threading.Lock()


# ------------------------------------------------------------------------------------------------- fuentes de Windows
def font_dirs():
    out = [Path(os.environ.get('WINDIR', r'C:\Windows')) / 'Fonts']
    local = os.environ.get('LOCALAPPDATA')
    if local:
        out.append(Path(local) / 'Microsoft' / 'Windows' / 'Fonts')
    return [d for d in out if d.is_dir()]


def fonts():
    """[{family, style, file}] de las fuentes TrueType/OpenType instaladas, ordenadas por familia."""
    global _FONTS
    with _FONTS_LOCK:
        if _FONTS is None:
            seen = {}
            for d in font_dirs():
                for f in sorted(d.iterdir()):
                    if f.suffix.lower() not in ('.ttf', '.otf', '.ttc'):
                        continue
                    try:
                        fam, sty = ImageFont.truetype(str(f), 20).getname()
                    except Exception:
                        continue
                    if not fam:
                        continue
                    seen.setdefault((fam, sty or 'Regular'), str(f))
            _FONTS = [dict(family=k[0], style=k[1], file=v) for k, v in sorted(seen.items(), key=lambda kv: (kv[0][0].lower(), kv[0][1] != 'Regular', kv[0][1]))]
        return _FONTS


def font_file(family, style):
    rows = fonts()
    for r in rows:
        if r['family'] == family and r['style'] == style:
            return r['file']
    for r in rows:
        if r['family'] == family:
            return r['file']
    for name in ('Segoe UI', 'Arial'):
        for r in rows:
            if r['family'] == name:
                return r['file']
    if rows:
        return rows[0]['file']
    raise ValueError('No hay fuentes instaladas en Windows')


# ------------------------------------------------------------------------------------------------- imagen → contornos
def _no_diagonals(m):
    """Quita los contactos solo por una esquina (dos píxeles en diagonal): así cada contorno es simple y la malla cerrada."""
    m = m.copy()
    for _ in range(50):
        a, b, c, d = m[:-1, :-1], m[:-1, 1:], m[1:, :-1], m[1:, 1:]
        bad1 = a & d & ~b & ~c; bad2 = b & c & ~a & ~d
        if not bad1.any() and not bad2.any():
            break
        ys, xs = np.nonzero(bad1); m[ys, xs + 1] = True
        ys, xs = np.nonzero(bad2); m[ys, xs] = True
    return m


def _loops(mask):
    """Contornos sobre los bordes de los píxeles, con el material a la izquierda (y hacia arriba)."""
    m = np.pad(mask, 1)
    h, w = m.shape
    nxt = {}
    # Bordes dirigidos: vértices (x, y) en esquinas de píxel, y crece hacia abajo en la imagen; se invierte al final.
    ys, xs = np.nonzero(m[1:-1, 1:-1]); ys = ys + 1; xs = xs + 1
    for y, x in zip(ys.tolist(), xs.tolist()):
        if not m[y - 1, x]:   # arriba libre: borde de (x+1,y) a (x,y)
            nxt[(x + 1, y)] = (x, y)
        if not m[y + 1, x]:   # abajo libre
            nxt[(x, y + 1)] = (x + 1, y + 1)
        if not m[y, x - 1]:   # izquierda libre
            nxt[(x, y)] = (x, y + 1)
        if not m[y, x + 1]:   # derecha libre
            nxt[(x + 1, y + 1)] = (x + 1, y)
    loops = []
    while nxt:
        start, cur = next(iter(nxt.items()))
        ring = [start]; nxt.pop(start)
        while cur != start:
            ring.append(cur); cur = nxt.pop(cur)
        loops.append([(px - 1, (h - 2) - (py - 1)) for px, py in ring])   # y hacia arriba
    return loops


def _area(r):
    return sum(r[i][0] * r[(i + 1) % len(r)][1] - r[(i + 1) % len(r)][0] * r[i][1] for i in range(len(r))) / 2


def _dp(pts, tol):
    """Douglas-Peucker de una polilínea abierta (conserva los extremos)."""
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts); keep[0] = keep[-1] = True; stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop(); ax, ay = pts[a]; bx, by = pts[b]; dx, dy = bx - ax, by - ay; L = math.hypot(dx, dy) or 1e-12
        best, at = -1., -1
        for i in range(a + 1, b):
            d = abs(dy * (pts[i][0] - ax) - dx * (pts[i][1] - ay)) / L
            if d > best:
                best, at = d, i
        if best > tol:
            keep[at] = True; stack += [(a, at), (at, b)]
    return [p for p, k in zip(pts, keep) if k]


def _simplify(ring, tol):
    if len(ring) <= 8:
        return ring
    # Se corta en el punto más alejado del primero para no dejar un extremo fijo en mitad de una recta.
    far = max(range(len(ring)), key=lambda i: (ring[i][0] - ring[0][0]) ** 2 + (ring[i][1] - ring[0][1]) ** 2)
    a = _dp(ring[:far + 1], tol); b = _dp(ring[far:] + [ring[0]], tol)
    out = a[:-1] + b[:-1]
    # sin puntos repetidos ni alineados exactos
    clean = []
    for p in out:
        if not clean or p != clean[-1]:
            clean.append(p)
    if len(clean) > 1 and clean[0] == clean[-1]:
        clean.pop()
    changed = True
    while changed and len(clean) > 3:
        changed = False
        for i in range(len(clean)):
            a, b, c = clean[i - 1], clean[i], clean[(i + 1) % len(clean)]
            if (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0]) == 0:
                clean.pop(i); changed = True; break
    return clean if len(clean) >= 3 and abs(_area(clean)) > 1e-9 else ring


def _inside(pt, ring):
    x, y = pt; c = False; n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]; x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def shapes(mask, tol=.75):
    """[(contorno exterior, [agujeros])] en píxeles; exterior antihorario, agujeros horarios (y hacia arriba)."""
    mask = _no_diagonals(np.asarray(mask, dtype=bool))
    rings = [_simplify(r, tol) for r in _loops(mask)]
    outers = [r for r in rings if _area(r) > 0]; holes = [r for r in rings if _area(r) < 0]
    groups = [(o, []) for o in sorted(outers, key=lambda r: abs(_area(r)))]
    for hole in holes:
        probe = ((hole[0][0] + hole[1][0]) / 2, (hole[0][1] + hole[1][1]) / 2)
        # punto de prueba un poco hacia fuera del agujero (lado derecho del borde = material)
        dx, dy = hole[1][0] - hole[0][0], hole[1][1] - hole[0][1]; L = math.hypot(dx, dy) or 1
        probe = (probe[0] + dy / L * .25, probe[1] - dx / L * .25)
        for o, hs in groups:
            if _inside(probe, o):
                hs.append(hole); break
    return groups


# ------------------------------------------------------------------------------------------------- earcut (mapbox)
class _N:
    __slots__ = ('i', 'x', 'y', 'prev', 'next', 'steiner')

    def __init__(self, i, x, y):
        self.i = i; self.x = x; self.y = y; self.prev = self.next = None; self.steiner = False


def _ins(i, x, y, last):
    p = _N(i, x, y)
    if last is None:
        p.prev = p.next = p
    else:
        p.next = last.next; p.prev = last; last.next.prev = p; last.next = p
    return p


def _rm(p):
    p.next.prev = p.prev; p.prev.next = p.next


def _ar(p, q, r):
    return (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y)


def _eq(a, b):
    return a.x == b.x and a.y == b.y


def _signed(pts, s, e):
    t = 0.; j = e - 1
    for i in range(s, e):
        t += (pts[j][0] - pts[i][0]) * (pts[i][1] + pts[j][1]); j = i
    return t


def _linked(pts, s, e, clockwise):
    last = None
    if clockwise == (_signed(pts, s, e) > 0):
        for i in range(s, e):
            last = _ins(i, pts[i][0], pts[i][1], last)
    else:
        for i in range(e - 1, s - 1, -1):
            last = _ins(i, pts[i][0], pts[i][1], last)
    if last is not None and _eq(last, last.next):
        _rm(last); last = last.next
    return last


def _filter(start, end=None):
    if start is None:
        return start
    end = end or start; p = start
    while True:
        again = False
        if not p.steiner and (_eq(p, p.next) or _ar(p.prev, p, p.next) == 0):
            _rm(p); p = end = p.prev
            if p is p.next:
                break
            again = True
        else:
            p = p.next
        if not again and p is end:
            break
    return end


def _pit(ax, ay, bx, by, cx, cy, px, py):
    return (cx - px) * (ay - py) >= (ax - px) * (cy - py) and (ax - px) * (by - py) >= (bx - px) * (ay - py) and (bx - px) * (cy - py) >= (cx - px) * (by - py)


def _is_ear(ear):
    a, b, c = ear.prev, ear, ear.next
    if _ar(a, b, c) >= 0:
        return False
    x0, x1 = min(a.x, b.x, c.x), max(a.x, b.x, c.x); y0, y1 = min(a.y, b.y, c.y), max(a.y, b.y, c.y)
    p = c.next
    while p is not a:
        if x0 <= p.x <= x1 and y0 <= p.y <= y1 and _pit(a.x, a.y, b.x, b.y, c.x, c.y, p.x, p.y) and _ar(p.prev, p, p.next) >= 0:
            return False
        p = p.next
    return True


def _sgn(v):
    return (v > 0) - (v < 0)


def _onseg(p, q, r):
    return min(p.x, r.x) <= q.x <= max(p.x, r.x) and min(p.y, r.y) <= q.y <= max(p.y, r.y)


def _inter(p1, q1, p2, q2):
    o1, o2, o3, o4 = _sgn(_ar(p1, q1, p2)), _sgn(_ar(p1, q1, q2)), _sgn(_ar(p2, q2, p1)), _sgn(_ar(p2, q2, q1))
    if o1 != o2 and o3 != o4:
        return True
    return (o1 == 0 and _onseg(p1, p2, q1)) or (o2 == 0 and _onseg(p1, q2, q1)) or (o3 == 0 and _onseg(p2, p1, q2)) or (o4 == 0 and _onseg(p2, q1, q2))


def _loc_in(a, b):
    if _ar(a.prev, a, a.next) < 0:
        return _ar(a, b, a.next) >= 0 and _ar(a, a.prev, b) >= 0
    return _ar(a, b, a.prev) < 0 or _ar(a, a.next, b) < 0


def _mid_in(a, b):
    p = a; inside = False; px, py = (a.x + b.x) / 2, (a.y + b.y) / 2
    while True:
        if (p.y > py) != (p.next.y > py) and p.next.y != p.y and px < (p.next.x - p.x) * (py - p.y) / (p.next.y - p.y) + p.x:
            inside = not inside
        p = p.next
        if p is a:
            return inside


def _inter_poly(a, b):
    p = a
    while True:
        if p.i != a.i and p.next.i != a.i and p.i != b.i and p.next.i != b.i and _inter(p, p.next, a, b):
            return True
        p = p.next
        if p is a:
            return False


def _valid_diag(a, b):
    return a.next.i != b.i and a.prev.i != b.i and not _inter_poly(a, b) and (
        (_loc_in(a, b) and _loc_in(b, a) and _mid_in(a, b) and (_ar(a.prev, a, b.prev) != 0 or _ar(a, b.prev, b) != 0))
        or (_eq(a, b) and _ar(a.prev, a, a.next) > 0 and _ar(b.prev, b, b.next) > 0))


def _split(a, b):
    a2 = _N(a.i, a.x, a.y); b2 = _N(b.i, b.x, b.y); an = a.next; bp = b.prev
    a.next = b; b.prev = a; a2.next = an; an.prev = a2; b2.next = a2; a2.prev = b2; bp.next = b2; b2.prev = bp
    return b2


def _cure(start, tris):
    p = start
    while True:
        a, b = p.prev, p.next.next
        if not _eq(a, b) and _inter(a, p, p.next, b) and _loc_in(a, b) and _loc_in(b, a):
            tris.append((a.i, p.i, b.i)); _rm(p); _rm(p.next); p = start = b
        p = p.next
        if p is start:
            break
    return _filter(p)


def _split_earcut(start, tris):
    a = start
    while True:
        b = a.next.next
        while b is not a.prev:
            if a.i != b.i and _valid_diag(a, b):
                c = _split(a, b); a = _filter(a, a.next); c = _filter(c, c.next)
                _earcut(a, tris, 0); _earcut(c, tris, 0)
                return
            b = b.next
        a = a.next
        if a is start:
            return


def _earcut(ear, tris, ps):
    if ear is None:
        return
    stop = ear
    while ear.prev is not ear.next:
        prev, nxt = ear.prev, ear.next
        if _is_ear(ear):
            tris.append((prev.i, ear.i, nxt.i)); _rm(ear); ear = nxt.next; stop = nxt.next
            continue
        ear = nxt
        if ear is stop:
            if ps == 0:
                _earcut(_filter(ear), tris, 1)
            elif ps == 1:
                _earcut(_cure(_filter(ear), tris), tris, 2)
            else:
                _split_earcut(ear, tris)
            break


def _leftmost(s):
    p = s; best = s
    while True:
        if p.x < best.x or (p.x == best.x and p.y < best.y):
            best = p
        p = p.next
        if p is s:
            return best


def _bridge(hole, outer):
    p = outer; hx, hy = hole.x, hole.y; qx = -math.inf; m = None
    while True:
        if hy <= p.y and hy >= p.next.y and p.next.y != p.y:
            x = p.x + (hy - p.y) * (p.next.x - p.x) / (p.next.y - p.y)
            if x <= hx and x > qx:
                qx = x; m = p if p.x < p.next.x else p.next
                if x == hx:
                    return m
        p = p.next
        if p is outer:
            break
    if m is None:
        return None
    stop = m; mx, my = m.x, m.y; tmin = math.inf; p = m
    while True:
        if hx >= p.x >= mx and hx != p.x and _pit(hx if hy < my else qx, hy, mx, my, qx if hy < my else hx, hy, p.x, p.y):
            t = abs(hy - p.y) / (hx - p.x)
            if _loc_in(p, hole) and (t < tmin or (t == tmin and (p.x > m.x or (p.x == m.x and _ar(m.prev, m, p.prev) < 0 and _ar(p.next, m, m.next) < 0)))):
                m = p; tmin = t
        p = p.next
        if p is stop:
            return m


def earcut(pts, holes):
    """pts: lista de (x, y); holes: índices donde empieza cada agujero. Devuelve triángulos (i, j, k)."""
    outer_len = holes[0] if holes else len(pts)
    outer = _linked(pts, 0, outer_len, True); tris = []
    if outer is None or outer.next is outer.prev:
        return tris
    if holes:
        queue = []
        for n, s in enumerate(holes):
            e = holes[n + 1] if n + 1 < len(holes) else len(pts)
            lst = _linked(pts, s, e, False)
            if lst is None:
                continue
            if lst is lst.next:
                lst.steiner = True
            queue.append(_leftmost(lst))
        queue.sort(key=lambda n: n.x)
        for h in queue:
            br = _bridge(h, outer)
            if br is None:
                continue
            rev = _split(br, h); _filter(rev, rev.next); outer = _filter(br, br.next)
    _earcut(outer, tris, 0)
    return tris


# ------------------------------------------------------------------------------------------------- extrusión
def _rejoin(pts, tris):
    """earcut quita los puntos que quedan alineados en un borde; las paredes sí los usan. Se vuelven a poner en el
    triángulo cuyo borde los contiene, para que la tapa y las paredes compartan los mismos vértices (malla cerrada)."""
    P = np.asarray(pts, dtype=np.int64); out = []; work = [tuple(t) for t in tris]; guard = 0
    while work:
        guard += 1
        if guard > 200000:
            raise ValueError('No se pudo cerrar la malla del contorno')
        t = work.pop(); split = False
        for k in range(3):
            u, w, x = t[k], t[(k + 1) % 3], t[(k + 2) % 3]
            d = P[w] - P[u]; r = P - P[u]
            on = (d[0] * r[:, 1] - d[1] * r[:, 0] == 0)
            dot = r[:, 0] * d[0] + r[:, 1] * d[1]; L2 = int(d[0] * d[0] + d[1] * d[1])
            hit = np.nonzero(on & (dot > 0) & (dot < L2))[0]
            if len(hit):
                i = int(hit[np.argmin(dot[hit])])
                work.append((u, i, x)); work.append((i, w, x)); split = True; break
        if not split:
            out.append(t)
    return out



def extrude(groups, scale, depth, rotate_deg=0.):
    """Malla cerrada: tapas arriba/abajo (triangulación del contorno) y paredes. Unidades de salida: mm, centrada."""
    verts = []; tris = []
    ang = math.radians(rotate_deg or 0.); ca, sa = math.cos(ang), math.sin(ang)
    for outer, holes in groups:
        rings = [outer] + holes
        pts = [p for r in rings for p in r]
        starts = []; k = len(outer)
        for h in holes:
            starts.append(k); k += len(h)
        top = earcut(pts, starts)
        if not top:
            continue
        top = _rejoin(pts, top)
        base = len(verts); n = len(pts)
        for z in (0., depth):
            for x, y in pts:
                X, Y = x * scale, y * scale
                verts.append((X * ca - Y * sa, X * sa + Y * ca, z))
        for a, b, c in top:
            (ax, ay), (bx, by), (cx, cy) = pts[a], pts[b], pts[c]
            up = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax) > 0
            if not up:
                b, c = c, b
            tris.append((base + n + a, base + n + b, base + n + c))      # arriba, normal +z
            tris.append((base + a, base + c, base + b))                  # abajo, normal -z
        off = 0
        for r in rings:
            m = len(r)
            for i in range(m):
                i0 = base + off + i; i1 = base + off + (i + 1) % m
                tris.append((i0, i1, i1 + n)); tris.append((i0, i1 + n, i0 + n))
            off += m
    if not tris:
        raise ValueError('No queda ninguna forma que extruir')
    v = np.asarray(verts); lo = v.min(0); hi = v.max(0); mid = (lo + hi) / 2
    v = v - mid
    return [tuple(map(float, p)) for p in v], tris, [float(x) for x in (hi - lo)]


def write_stl(path, verts, tris):
    with open(path, 'wb') as f:
        f.write(b'Imaquina texto/SVG'.ljust(80, b' ')); f.write(struct.pack('<I', len(tris)))
        for a, b, c in tris:
            A, B, C = np.asarray(verts[a]), np.asarray(verts[b]), np.asarray(verts[c]); n = np.cross(B - A, C - A); L = np.linalg.norm(n)
            n = n / L if L else n
            f.write(struct.pack('<12fH', *n, *A, *B, *C, 0))


# ------------------------------------------------------------------------------------------------- texto
def _num(v, lo, hi, what):
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise ValueError('Revisa ' + what)
    if not math.isfinite(v) or not lo <= v <= hi:
        raise ValueError('Revisa ' + what)
    return v


def text_mask(text, file, size_mm, spacing_mm=0.):
    """Imagen del texto: la altura de las mayúsculas mide size_mm."""
    probe = ImageFont.truetype(file, 200)
    l, t, r, b = probe.getbbox('H')
    cap = max(1, b - t)
    lines = text.split('\n')
    longest = max(1., max(probe.getlength(ln) for ln in lines) / cap * size_mm + spacing_mm * max(len(ln) for ln in lines))
    total_h = size_mm * 1.6 * len(lines)
    ppm = min(PX_PER_MM, MAX_PX / max(longest, total_h))
    px = max(8, int(round(200 * size_mm * ppm / cap)))
    font = ImageFont.truetype(file, px)
    gap = spacing_mm * ppm; line_h = font.getbbox('Hg')[3] - font.getbbox('Hg')[1]
    widths = [font.getlength(ln) + gap * max(0, len(ln) - 1) for ln in lines]
    W = int(max(widths) + px); H = int(line_h * 1.25 * len(lines) + px)
    img = Image.new('L', (W, H), 0); d = ImageDraw.Draw(img)
    y = px // 2
    for ln, w in zip(lines, widths):
        x = (W - w) / 2
        if not gap:
            d.text((x, y), ln, font=font, fill=255)
        else:
            for ch in ln:
                d.text((x, y), ch, font=font, fill=255); x += font.getlength(ch) + gap
        y += line_h * 1.25
    box = img.getbbox()
    if not box:
        raise ValueError('El texto no tiene ninguna letra visible')
    img = img.crop((max(0, box[0] - 2), max(0, box[1] - 2), min(W, box[2] + 2), min(H, box[3] + 2)))
    return np.asarray(img) >= 128, 1. / ppm


def text_part(opts, folder):
    text = str(opts.get('text') or '').replace('\r', '').strip('\n')
    if not text.strip():
        raise ValueError('Escribe el texto')
    if len(text) > 200:
        raise ValueError('El texto es demasiado largo (200 letras como máximo)')
    size = _num(opts.get('size', 10), .5, 300, 'el tamaño'); depth = _num(opts.get('depth', 1), .05, 100, 'la profundidad')
    spacing = _num(opts.get('spacing', 0), -5, 50, 'el espaciado'); rot = _num(opts.get('rotation', 0), -360, 360, 'el giro')
    file = font_file(str(opts.get('family') or ''), str(opts.get('style') or 'Regular'))
    mask, mm = text_mask(text, file, size, spacing)
    v, t, dims = extrude(shapes(mask), mm, depth, rot)
    return _save(folder, 'texto.stl', v, t, dims)


# ------------------------------------------------------------------------------------------------- SVG
_NUM = re.compile(r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?')
_CMD = re.compile(r'([MmLlHhVvCcSsQqTtAaZz])|([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)')


def _mat_mul(a, b):
    return (a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1], a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5])


def _transform(s):
    m = (1., 0., 0., 1., 0., 0.)
    for name, args in re.findall(r'(matrix|translate|scale|rotate|skewX|skewY)\s*\(([^)]*)\)', s or ''):
        v = [float(x) for x in _NUM.findall(args)]
        if name == 'matrix' and len(v) == 6:
            t = tuple(v)
        elif name == 'translate':
            t = (1., 0., 0., 1., v[0] if v else 0., v[1] if len(v) > 1 else 0.)
        elif name == 'scale':
            sx = v[0] if v else 1.; t = (sx, 0., 0., v[1] if len(v) > 1 else sx, 0., 0.)
        elif name == 'rotate':
            a = math.radians(v[0] if v else 0.); c, s_ = math.cos(a), math.sin(a); t = (c, s_, -s_, c, 0., 0.)
            if len(v) == 3:
                t = _mat_mul(_mat_mul((1., 0., 0., 1., v[1], v[2]), t), (1., 0., 0., 1., -v[1], -v[2]))
        elif name == 'skewX':
            t = (1., 0., math.tan(math.radians(v[0] if v else 0.)), 1., 0., 0.)
        else:
            t = (1., math.tan(math.radians(v[0] if v else 0.)), 0., 1., 0., 0.)
        m = _mat_mul(m, t)
    return m


def _bez(p0, p1, p2, p3, n=16):
    return [((1 - t) ** 3 * p0[0] + 3 * (1 - t) ** 2 * t * p1[0] + 3 * (1 - t) * t * t * p2[0] + t ** 3 * p3[0],
             (1 - t) ** 3 * p0[1] + 3 * (1 - t) ** 2 * t * p1[1] + 3 * (1 - t) * t * t * p2[1] + t ** 3 * p3[1]) for t in (i / n for i in range(1, n + 1))]


def _arc(p0, rx, ry, phi, large, sweep, p1, n=24):
    if rx == 0 or ry == 0:
        return [p1]
    phi = math.radians(phi); c, s = math.cos(phi), math.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2, (p0[1] - p1[1]) / 2; x1 = c * dx + s * dy; y1 = -s * dx + c * dy
    rx, ry = abs(rx), abs(ry); lam = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if lam > 1:
        rx *= math.sqrt(lam); ry *= math.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1; den = rx * rx * y1 * y1 + ry * ry * x1 * x1
    k = math.sqrt(max(0., num / den)) if den else 0.
    if large == sweep:
        k = -k
    cx1, cy1 = k * rx * y1 / ry, -k * ry * x1 / rx
    cx, cy = c * cx1 - s * cy1 + (p0[0] + p1[0]) / 2, s * cx1 + c * cy1 + (p0[1] + p1[1]) / 2
    ang = lambda ux, uy, vx, vy: math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)
    t1 = ang(1, 0, (x1 - cx1) / rx, (y1 - cy1) / ry); dt = ang((x1 - cx1) / rx, (y1 - cy1) / ry, (-x1 - cx1) / rx, (-y1 - cy1) / ry)
    if not sweep and dt > 0:
        dt -= 2 * math.pi
    elif sweep and dt < 0:
        dt += 2 * math.pi
    out = []
    for i in range(1, n + 1):
        t = t1 + dt * i / n
        out.append((c * rx * math.cos(t) - s * ry * math.sin(t) + cx, s * rx * math.cos(t) + c * ry * math.sin(t) + cy))
    return out


def _path(d):
    subs = []; cur = []; pos = (0., 0.); start = (0., 0.); last_ctrl = None; last_cmd = ''
    toks = [(m.group(1), m.group(2)) for m in _CMD.finditer(d or '')]
    i = 0; cmd = None

    def nums(k):
        nonlocal i
        out = []
        while len(out) < k:
            if i >= len(toks) or toks[i][0]:
                raise ValueError('Trazo del SVG incompleto')
            out.append(float(toks[i][1])); i += 1
        return out
    while i < len(toks):
        if toks[i][0]:
            cmd = toks[i][0]; i += 1
            if cmd in 'Zz':
                if cur:
                    subs.append(cur)
                cur = []; pos = start; last_ctrl = None; last_cmd = cmd; continue
        elif cmd is None:
            raise ValueError('Trazo del SVG no válido')
        rel = cmd.islower(); C = cmd.upper(); ox, oy = pos if rel else (0., 0.)
        if C == 'M':
            x, y = nums(2); pos = (ox + x, oy + y); start = pos
            if cur:
                subs.append(cur)
            cur = [pos]; cmd = 'l' if rel else 'L'; last_ctrl = None
        elif C == 'L':
            x, y = nums(2); pos = (ox + x, oy + y); cur.append(pos); last_ctrl = None
        elif C == 'H':
            x, = nums(1); pos = ((pos[0] if rel else 0.) + x, pos[1]); cur.append(pos); last_ctrl = None
        elif C == 'V':
            y, = nums(1); pos = (pos[0], (pos[1] if rel else 0.) + y); cur.append(pos); last_ctrl = None
        elif C in 'CS':
            if C == 'C':
                x1, y1, x2, y2, x, y = nums(6); c1 = (ox + x1, oy + y1)
            else:
                x2, y2, x, y = nums(4); c1 = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) if last_ctrl and last_cmd in 'CcSs' else pos
            c2 = (ox + x2, oy + y2); end = (ox + x, oy + y); cur += _bez(pos, c1, c2, end); pos = end; last_ctrl = c2
        elif C in 'QT':
            if C == 'Q':
                x1, y1, x, y = nums(4); q = (ox + x1, oy + y1)
            else:
                x, y = nums(2); q = (2 * pos[0] - last_ctrl[0], 2 * pos[1] - last_ctrl[1]) if last_ctrl and last_cmd in 'QqTt' else pos
            end = (ox + x, oy + y)
            c1 = (pos[0] + 2 / 3 * (q[0] - pos[0]), pos[1] + 2 / 3 * (q[1] - pos[1])); c2 = (end[0] + 2 / 3 * (q[0] - end[0]), end[1] + 2 / 3 * (q[1] - end[1]))
            cur += _bez(pos, c1, c2, end); pos = end; last_ctrl = q
        elif C == 'A':
            rx, ry, phi, large, sweep, x, y = nums(7); end = (ox + x, oy + y); cur += _arc(pos, rx, ry, phi, int(large), int(sweep), end); pos = end; last_ctrl = None
        else:
            raise ValueError('Trazo del SVG no válido')
        last_cmd = cmd
    if cur:
        subs.append(cur)
    return [s for s in subs if len(s) >= 3]


def _ellipse(cx, cy, rx, ry, n=64):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def _attr_num(el, k, default=0.):
    v = el.get(k)
    if v is None:
        return default
    m = _NUM.match(v.strip())
    return float(m.group(0)) if m else default


def _style(el, k):
    st = el.get('style') or ''
    m = re.search(r'(?:^|;)\s*' + k + r'\s*:\s*([^;]+)', st)
    return (m.group(1) if m else el.get(k) or '').strip()


def svg_polygons(data):
    """Polígonos rellenos del SVG (en unidades del dibujo, y hacia abajo) y cuántas formas solo tenían trazo."""
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise ValueError('El archivo no es un SVG válido')
    polys = []; stroked = 0

    def walk(el, m, fill_none):
        nonlocal stroked
        tag = el.tag.split('}')[-1]
        if tag in ('defs', 'clipPath', 'mask', 'symbol', 'title', 'desc', 'metadata', 'style', 'script'):
            return
        m = _mat_mul(m, _transform(el.get('transform')))
        f = _style(el, 'fill'); fn = fill_none if not f else f == 'none'
        if _style(el, 'display') == 'none' or _style(el, 'visibility') == 'hidden':
            return
        rings = []
        if tag == 'path':
            rings = _path(el.get('d'))
        elif tag == 'rect':
            x, y, w, h = (_attr_num(el, k) for k in ('x', 'y', 'width', 'height'))
            if w > 0 and h > 0:
                rings = [[(x, y), (x + w, y), (x + w, y + h), (x, y + h)]]
        elif tag == 'circle':
            r = _attr_num(el, 'r')
            if r > 0:
                rings = [_ellipse(_attr_num(el, 'cx'), _attr_num(el, 'cy'), r, r)]
        elif tag == 'ellipse':
            rx, ry = _attr_num(el, 'rx'), _attr_num(el, 'ry')
            if rx > 0 and ry > 0:
                rings = [_ellipse(_attr_num(el, 'cx'), _attr_num(el, 'cy'), rx, ry)]
        elif tag in ('polygon', 'polyline'):
            v = [float(x) for x in _NUM.findall(el.get('points') or '')]
            pts = list(zip(v[0::2], v[1::2]))
            if len(pts) >= 3:
                rings = [pts]
        elif tag == 'line':
            stroked += 1
        if rings:
            if fn:
                stroked += 1
            else:
                polys.append([[(m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5]) for x, y in r] for r in rings])
        for ch in el:
            walk(ch, m, fn)
    walk(root, (1., 0., 0., 1., 0., 0.), False)
    return polys, stroked


def svg_mask(data, width_mm):
    polys, stroked = svg_polygons(data)
    if not polys:
        raise ValueError('El SVG no tiene formas con relleno' + (' (solo trazos: conviértelos en relleno en tu programa de dibujo)' if stroked else ''))
    xs = [x for p in polys for r in p for x, _ in r]; ys = [y for p in polys for r in p for _, y in r]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys); w = max(1e-9, x1 - x0); h = max(1e-9, y1 - y0)
    height_mm = width_mm * h / w
    ppm = min(PX_PER_MM, MAX_PX / max(width_mm, height_mm)); k = width_mm * ppm / w; pad = 3
    W, H = int(w * k) + 2 * pad, int(h * k) + 2 * pad
    out = Image.new('1', (W, H), 0)
    for p in polys:
        shape = Image.new('1', (W, H), 0)
        for r in p:          # regla par-impar dentro de cada forma; las formas se suman
            one = Image.new('1', (W, H), 0); ImageDraw.Draw(one).polygon([((x - x0) * k + pad, (y - y0) * k + pad) for x, y in r], fill=1)
            shape = ImageChops.logical_xor(shape, one)
        out = ImageChops.logical_or(out, shape)
    return np.asarray(out, dtype=bool), 1. / ppm, stroked


def svg_part(data, opts, folder):
    width = _num(opts.get('width', 20), .5, 500, 'el tamaño'); depth = _num(opts.get('depth', 1), .05, 100, 'la profundidad')
    rot = _num(opts.get('rotation', 0), -360, 360, 'el giro')
    mask, mm, stroked = svg_mask(data, width)
    v, t, dims = extrude(shapes(mask), mm, depth, rot)
    r = _save(folder, 'dibujo.stl', v, t, dims)
    src = Path(r['path']).with_name('dibujo.svg'); src.write_bytes(data)      # para volver a generarla al cambiar sus medidas
    r['strokeOnly'] = stroked; r['source'] = str(src)
    return r


def svg_again(opts, folder):
    """Vuelve a generar un SVG ya añadido (solo desde la carpeta de piezas del programa)."""
    try:
        src = Path(str(opts.get('source') or '')).resolve(); src.relative_to(Path(folder).resolve())
    except (ValueError, OSError):
        raise ValueError('No se encontró el dibujo SVG de esta parte')
    if src.name != 'dibujo.svg' or not src.is_file():
        raise ValueError('No se encontró el dibujo SVG de esta parte')
    return svg_part(src.read_bytes(), opts, folder)


def _save(folder, name, v, t, dims):
    d = Path(folder) / uuid.uuid4().hex; d.mkdir(parents=True)
    path = d / name; write_stl(path, v, t)
    return dict(ok=True, path=str(path), size=[round(x, 3) for x in dims], triangles=len(t))
