# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""048: «Cortar» del laminador (todas las marcas e impresoras, actuales y futuras).

Corta las piezas imprimibles de un objeto con un plano y cierra el corte con una tapa, para que cada mitad siga siendo un sólido
cerrado que Orca puede laminar. La misma cuenta está en web/corte.js (la vista); aquí es la que va al laminado.

form.objectCuts = [{id:'x1', key:<clave del objeto>, origin:[x,y,z], normal:[a,b,c], keep:'both'|'lower'|'upper'}]
  origin/normal en coordenadas de la malla original (las del 3MF), antes de girar/escalar el objeto.
  La parte de abajo (lado contrario a la normal) conserva la clave del objeto (y sus negativos y modificadores); la de arriba es un
  objeto nuevo con clave '<clave>#<id>' y piezas '<pieza>#<id>b'. La pintura por caras se conserva; la tapa no lleva pintura.
"""
import math
import re

import numpy as np

CUT_ID = re.compile(r'^x[0-9]{1,4}$')
KEEP = ('both', 'lower', 'upper')
SNAP = 1e-6


def _basis(n):
    a = (1., 0., 0.) if abs(n[0]) < .9 else (0., 1., 0.)
    u = np.cross(n, a); u /= np.linalg.norm(u)
    return u, np.cross(n, u)


def _area(poly):
    s = 0.
    for i in range(len(poly)):
        x0, y0 = poly[i - 1]; x1, y1 = poly[i]; s += x0 * y1 - x1 * y0
    return s / 2


def _inside(p, poly):
    x, y = p; r = False; j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            r = not r
        j = i
    return r


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _clean(loop, pts):
    """Quita puntos repetidos. Los alineados se quedan: son vértices de las caras de al lado (sin ellos el sólido no cierra)."""
    out = []
    for i in loop:
        if not out or pts[out[-1]] != pts[i]:
            out.append(i)
    while len(out) > 1 and pts[out[0]] == pts[out[-1]]:
        out.pop()
    return out


def _segments_cross(p, q, a, b):
    d1, d2, d3, d4 = _cross(a, b, p), _cross(a, b, q), _cross(p, q, a), _cross(p, q, b)
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0


def _bridge(outer, holes, pts):
    """Une los huecos al contorno con un puente de ida y vuelta (como earcut)."""
    poly = list(outer)
    for hole in sorted(holes, key=lambda h: -max(pts[i][0] for i in h)):
        k = max(range(len(hole)), key=lambda j: pts[hole[j]][0]); h = hole[k]; hp = pts[h]
        edges = [(pts[poly[i - 1]], pts[poly[i]]) for i in range(len(poly))]
        for other in holes:
            if other is not hole:
                edges += [(pts[other[i - 1]], pts[other[i]]) for i in range(len(other))]
        best = None
        for j in sorted(range(len(poly)), key=lambda j: (pts[poly[j]][0] - hp[0]) ** 2 + (pts[poly[j]][1] - hp[1]) ** 2):
            vp = pts[poly[j]]
            if vp == hp:
                best = j; break
            if not any(_segments_cross(hp, vp, a, b) for a, b in edges if a != vp and b != vp and a != hp and b != hp):
                best = j; break
        if best is None:
            best = min(range(len(poly)), key=lambda j: (pts[poly[j]][0] - hp[0]) ** 2 + (pts[poly[j]][1] - hp[1]) ** 2)
        ring = hole[k:] + hole[:k]
        poly = poly[:best + 1] + ring + [h, poly[best]] + poly[best + 1:]
    return poly


def _earclip(poly, pts):
    """Triángulos (índices) de un polígono simple en sentido antihorario."""
    idx = list(poly); out = []; guard = 0
    while len(idx) > 3 and guard < 10 * len(poly) + 100:
        guard += 1; n = len(idx); found = None; best = None
        for k in range(n):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % n]; pa, pb, pc = pts[a], pts[b], pts[c]; cr = _cross(pa, pb, pc)
            if cr <= 0:
                continue
            if best is None or cr > best[0]:
                best = (cr, k)
            ok = True
            for m in idx:
                pm = pts[m]
                if m in (a, b, c) or pm == pa or pm == pb or pm == pc:
                    continue
                if _cross(pa, pb, pm) >= 0 and _cross(pb, pc, pm) >= 0 and _cross(pc, pa, pm) >= 0:
                    ok = False; break
            if ok:
                found = k; break
        k = found if found is not None else (best[1] if best else 0)
        out.append((idx[k - 1], idx[k], idx[(k + 1) % len(idx)])); idx.pop(k)
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def cap(points2d, edges):
    """Tapa del corte. edges: aristas dirigidas (i→j) de los contornos (antihorario visto desde la normal). Devuelve triángulos."""
    nxt = {}
    for a, b in edges:
        nxt.setdefault(a, []).append(b)
    loops, used = [], set()
    for a, b in edges:
        if (a, b) in used:
            continue
        loop = [a]; cur = a; nb = b; used.add((a, b)); ok = False
        for _ in range(len(edges) + 1):
            if nb == loop[0]:
                ok = True; break
            loop.append(nb); cur = nb
            cand = [x for x in nxt.get(cur, []) if (cur, x) not in used]
            if not cand:
                break
            nb = cand[0]; used.add((cur, nb))
        if ok and len(loop) >= 3:
            loops.append(loop)
    pts = [tuple(p) for p in points2d]
    loops = [l for l in (_clean(l, pts) for l in loops) if len(l) >= 3]
    outers = [l for l in loops if _area([pts[i] for i in l]) > 0]
    holes = [l for l in loops if _area([pts[i] for i in l]) < 0]
    owned = {id(o): [] for o in outers}
    for h in holes:
        hp = pts[h[0]]; best = None
        for o in outers:
            if _inside(hp, [pts[i] for i in o]):
                a = _area([pts[i] for i in o])
                if best is None or a < best[0]:
                    best = (a, o)
        if best:
            owned[id(best[1])].append(h)
    tris = []
    for o in outers:
        tris += _earclip(_bridge(o, owned[id(o)], pts), pts)
    return tris


def cut_mesh(vertices, triangles, origin, normal):
    """Corta una malla cerrada. Devuelve (abajo, arriba), cada uno (vértices Nx3, triángulos Mx3, origen de cada triángulo (−1 = tapa))."""
    V = np.asarray(vertices, np.float64).reshape(-1, 3); T = np.asarray(triangles, np.int64).reshape(-1, 3)
    n = np.asarray(normal, np.float64); n = n / np.linalg.norm(n); o = np.asarray(origin, np.float64)
    d = (V - o) @ n; d[np.abs(d) < SNAP] = SNAP
    up = d > 0; side = up[T]; count = side.sum(1)
    sides = {False: dict(verts=[], tris=[], src=[], map={}), True: dict(verts=[], tris=[], src=[], map={})}

    def vid(s, i):
        m = sides[s]['map']
        if i not in m:
            m[i] = len(sides[s]['verts']); sides[s]['verts'].append(V[i])
        return m[i]
    cutpts, cutidx = {}, {False: {}, True: {}}

    def pid(s, i, j):
        k = (i, j) if i < j else (j, i)
        if k not in cutpts:
            t = d[k[0]] / (d[k[0]] - d[k[1]]); cutpts[k] = V[k[0]] + (V[k[1]] - V[k[0]]) * t
        m = cutidx[s]
        if k not in m:
            m[k] = len(sides[s]['verts']); sides[s]['verts'].append(cutpts[k])
        return m[k]
    for s in (False, True):
        whole = np.nonzero(count == (3 if s else 0))[0]
        if len(whole):
            used = np.unique(T[whole]); base = len(sides[s]['verts'])
            for k, i in enumerate(used.tolist()):
                sides[s]['map'][i] = base + k
            sides[s]['verts'].extend(V[used])
            lut = np.full(len(V), -1, np.int64); lut[used] = np.arange(base, base + len(used))
            sides[s]['tris'].extend(lut[T[whole]].tolist()); sides[s]['src'].extend(whole.tolist())
    capedges = []
    for ti in np.nonzero((count == 1) | (count == 2))[0].tolist():
        a, b, c = T[ti].tolist(); sa, sb, sc = up[a], up[b], up[c]
        if sb != sa and sb != sc:
            a, b, c = b, c, a
        elif sc != sa and sc != sb:
            a, b, c = c, a, b
        lone = bool(up[a])
        ab = (min(a, b), max(a, b)); ac = (min(a, c), max(a, c))
        L = sides[lone]; L['tris'].append([vid(lone, a), pid(lone, a, b), pid(lone, a, c)]); L['src'].append(ti)
        O = sides[not lone]; pab, pac = pid(not lone, a, b), pid(not lone, a, c)
        O['tris'] += [[pab, vid(not lone, b), vid(not lone, c)], [pab, vid(not lone, c), pac]]; O['src'] += [ti, ti]
        capedges.append((ab, ac) if lone else (ac, ab))
    if capedges:
        keys = sorted(cutpts); at = {k: i for i, k in enumerate(keys)}; u, w = _basis(n)
        P = np.array([cutpts[k] for k in keys]); pts2 = np.column_stack(((P - o) @ u, (P - o) @ w))
        for tri in cap(pts2.tolist(), [(at[a], at[b]) for a, b in capedges]):
            k3 = [keys[i] for i in tri]
            sides[False]['tris'].append([cutidx[False][k] for k in k3]); sides[False]['src'].append(-1)
            sides[True]['tris'].append([cutidx[True][k] for k in reversed(k3)]); sides[True]['src'].append(-1)
    out = []
    for s in (False, True):
        S = sides[s]
        out.append((np.asarray(S['verts'], np.float64).reshape(-1, 3), np.asarray(S['tris'], np.int64).reshape(-1, 3), np.asarray(S['src'], np.int64)))
    return out


def validate(cuts, known):
    """Lista de cortes válida (en orden); known = claves de objeto al empezar."""
    if not cuts:
        return []
    if not isinstance(cuts, list) or len(cuts) > 200:
        raise ValueError('Cortes no válidos')
    keys = set(known); seen = set(); out = []
    for c in cuts:
        if not isinstance(c, dict) or not isinstance(c.get('id'), str) or not CUT_ID.match(c['id']) or c['id'] in seen:
            raise ValueError('Corte no válido')
        if c.get('key') not in keys:
            raise ValueError('El corte no pertenece a un objeto del proyecto')
        for name in ('origin', 'normal'):
            v = c.get(name)
            if not isinstance(v, list) or len(v) != 3 or any(type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 1e6 for x in v):
                raise ValueError('Plano de corte no válido')
        if sum(x * x for x in c['normal']) < 1e-12:
            raise ValueError('Plano de corte no válido')
        if c.get('keep', 'both') not in KEEP:
            raise ValueError('Corte no válido')
        seen.add(c['id']); out.append(c)
        if c.get('keep', 'both') != 'lower':
            keys.add(str(c['key']) + '#' + c['id'])
    return out


def cut_objects(data, cuts):
    """Aplica los cortes (en orden) a las piezas imprimibles de cada objeto."""
    if not cuts:
        return data
    def key(p):
        return str(p.get('instanceKey') or p.get('group', 'root') or p['id'])
    cuts = validate(cuts, {key(p) for p in data['parts']})
    from paint_mapping import zones
    colors = data.get('colors') or ['#34d9b5']; parts = list(data['parts']); replaced = {}
    for c in cuts:
        keep = c.get('keep', 'both'); nk = str(c['key']) + '#' + c['id']; out = []
        for p in parts:
            if key(p) != c['key'] or p.get('role', 'normal_part') != 'normal_part':
                out.append(p); continue
            attrs = p.get('triangle_attributes', {}); is_dict = isinstance(attrs, dict)
            made = []
            for half, (V, T, src) in zip(('a', 'b'), cut_mesh(list(p['vertices']), list(p['triangles']), c['origin'], c['normal'])):
                if not len(T) or (half == 'a' and keep == 'upper') or (half == 'b' and keep == 'lower'):
                    continue
                new_attrs = {}
                for j, ti in enumerate(src.tolist()):
                    if ti >= 0:
                        a = attrs.get(ti) if is_dict else (attrs[ti] if ti < len(attrs) else None)
                        if a:
                            new_attrs[j] = a
                sub = dict(p, id=p['id'] + '#' + c['id'] + half, name=p['name'] + (' · arriba' if half == 'b' else ' · abajo'),
                           vertices=[tuple(v) for v in V.tolist()], triangles=[tuple(t) for t in T.tolist()], triangle_attributes=new_attrs, cutOf=p['id'])
                if half == 'b':
                    if p.get('instanceKey'):
                        sub['instanceKey'] = nk
                    else:
                        sub['group'] = nk
                elif not p.get('instanceKey'):
                    sub['group'] = key(p)
                sub['paintZones'] = zones(sub, colors); made.append(sub)
            out += made; replaced[p['id']] = [m['id'] for m in made]
        parts = out
    if not replaced:
        return data

    def expand(pid):
        return [x for y in replaced.get(pid, [pid]) for x in (expand(y) if y != pid and y in replaced else [y])]
    plates = [dict(pl, partIds=[x for pid in pl.get('partIds', []) for x in expand(pid)]) for pl in data.get('plates') or []]
    return dict(data, parts=parts, plates=plates)
