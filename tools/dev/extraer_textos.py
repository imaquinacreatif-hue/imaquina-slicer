"""Extrae los textos visibles del Laminador (JS, HTML y mensajes de Python) para el catálogo de idiomas.
Salida: JSON con la lista de claves; {a},{b}… marcan valores variables. Uso: python tools/dev/extraer_textos.py [--faltan]"""
import ast, html, json, re, sys
from pathlib import Path

R = Path(__file__).resolve().parents[2]
JS = ['app.js', 'ajustes.js', 'barra.js', 'editor3d.js', 'model_viewer.js']
PY = ['app.py', 'engines.py', 'workflow.py', 'print_transport.py', 'project_model.py', 'mesh_io.py', 'profile_catalog.py', 'settings_editor.py',
      'preview_store.py', 'gcode_preview.py', 'gcode_preview_fast.py', 'job_pauses.py', 'object_layout.py', 'tower_layout.py', 'paint_mapping.py',
      'printer_palette.py', 'project_workspace.py', 'flashforge_http.py', 'flashforge_package.py', 'windows_desktop.py', 'startup_recovery.py',
      'startup_status.py', 'motor_check.py', 'gcode_stats.py', 'face_properties.py', 'gcode_thumbnails.py', 'setup_wizard.py', 'printer_recognition.py']


def nombres():
    for c in 'abcdefghijklmnopqrstuvwxyz':
        yield '{' + c + '}'
    i = 0
    while True:
        i += 1
        yield '{v%d}' % i


def literales(s):
    """(texto, es_plantilla) de cada literal JS; las expresiones ${} se sustituyen por \\0 y se exploran aparte."""
    out = []
    n = len(s)

    def cadena(i, q):
        b = []
        while i < n and s[i] != q:
            if s[i] == '\\':
                e = s[i + 1]
                if e == 'u':
                    b.append(chr(int(s[i + 2:i + 6], 16))); i += 6; continue
                b.append({'n': '\n', 't': '\t'}.get(e, e)); i += 2; continue
            b.append(s[i]); i += 1
        return ''.join(b), i + 1

    def plantilla(i):
        b = []
        while i < n and s[i] != '`':
            if s[i] == '\\':
                b.append(s[i + 1]); i += 2; continue
            if s.startswith('${', i):
                i = codigo(i + 2, True); b.append('\0'); continue
            b.append(s[i]); i += 1
        out.append(''.join(b)); return i + 1

    def codigo(i, anidado=False):
        d = 0; previo = ''
        while i < n:
            c = s[i]
            if c in '\'"':
                t, i = cadena(i + 1, c); out.append(t); previo = 'x'; continue
            if c == '`':
                i = plantilla(i + 1); previo = 'x'; continue
            if s.startswith('//', i):
                j = s.find('\n', i); i = n if j < 0 else j; continue
            if s.startswith('/*', i):
                i = s.index('*/', i) + 2; continue
            if c == '/' and (not previo or previo in '(,=:[!&|?{};+-*%<>~^' or re.search(r'\b(return|typeof|case)$', s[max(0, i - 8):i].rstrip())):
                i += 1; clase = False
                while i < n and (s[i] != '/' or clase):
                    if s[i] == '\\': i += 1
                    elif s[i] == '[': clase = True
                    elif s[i] == ']': clase = False
                    i += 1
                i += 1; previo = 'x'; continue
            if c == '{': d += 1
            if c == '}':
                if d == 0 and anidado: return i + 1
                d -= 1
            if not c.isspace(): previo = c
            i += 1
        return i
    codigo(0)
    return out


def trozos(t):
    if '<' in t and re.search(r'</?[a-z][^<]*>|<[a-z]+[ >]', t):
        for m in re.finditer(r'(?:placeholder|title|aria-label|data-tip|alt)="([^"]*)"', t):
            yield m.group(1)
        t = re.sub(r'<[a-zA-Z/!][^>]*>', '\1', t)
        t = re.sub(r'^[^<>\1]*="[^"]*">|<[a-z][^>]*$', '\1', t)
        yield from t.split('\1')
    else:
        yield t


def clave(t):
    t = html.unescape(t)
    t = re.sub(r'\s+', ' ', t).strip()
    if not t: return None
    g = nombres()
    t = re.sub('\0', lambda m: next(g), t)
    libre = re.sub(r'\{[a-z]\d*\}', '', t)
    if not re.search(r'[A-Za-zÁ-ú]{2}', libre): return None
    if re.fullmatch(r'[\w.#:/\-\[\]=,>()*+~@$%;!?&|"\'\\^{}]+', t) and not re.fullmatch(r'[¿¡]?[A-ZÁÉÍÓÚÑ][a-záéíóúñü]+[.…:?!]?', t) and not re.search('[áéíóúñ¿¡]', t): return None
    return t


def es_codigo(t):
    return bool(re.search(r'(gl_|uniform |varying |precision |=>|;\s*$|\{\s*\}|^\.|^#|^\[data|px\b.*px|rgba?\(|var\(|^--|:hover|\bpointer|^M ?\d|font:|^use strict|^[a-z\-]+(\s[a-z\-]+)*$)', t)) and not re.search('[áéíóúñ¿¡]', t)


def js():
    r = {}
    for f in JS:
        p = R / 'web' / f
        if not p.is_file(): continue
        for t in literales(p.read_text(encoding='utf8')):
            for x in trozos(t):
                k = clave(x)
                if k and not es_codigo(k): r.setdefault(k, f)
    t = (R / 'web/index.html').read_text(encoding='utf8')
    for x in trozos(re.sub(r'<script.*?</script>', '', t, flags=re.S)):
        k = clave(x)
        if k: r.setdefault(k, 'index.html')
    return r


def py():
    r = {}
    for f in PY:
        p = R / f
        if not p.is_file(): continue
        arbol = ast.parse(p.read_text(encoding='utf8'))
        docs = {id(n.body[0].value) for n in ast.walk(arbol) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        enf = set()

        def pon(t, n):
            k = clave(t)
            if k and len(t) < 900 and '<' not in t and (' ' in k or re.search('[áéíóúñ]', k) or re.fullmatch('[A-Z][a-z]+', k)) and not es_codigo(k): r.setdefault(k, f)
        def texto(n):
            if isinstance(n, ast.Constant) and isinstance(n.value, str): return n.value
            if isinstance(n, ast.JoinedStr): return ''.join(texto(v) if isinstance(v, ast.Constant) else '\0' for v in n.values)
            if isinstance(n, ast.BinOp) and isinstance(n.op, ast.Add):
                a, b = texto(n.left), texto(n.right)
                if a is None and b is None: return None
                return ('\0' if a is None else a) + ('\0' if b is None else b)
            return None
        def visita(n, dentro=False):
            if id(n) in docs: return
            t = texto(n) if not dentro and isinstance(n, (ast.Constant, ast.JoinedStr, ast.BinOp)) else None
            if t is not None:
                pon(t, n)
                for h in ast.walk(n):
                    if isinstance(h, ast.IfExp): visita(h.body); visita(h.orelse)
                return
            for h in ast.iter_child_nodes(n): visita(h)
        visita(arbol)
    return r


if __name__ == '__main__':
    a, b = js(), py()
    todo = {**b, **a}
    cat = {}
    p = R / 'web/idiomas.json'
    if p.is_file(): cat = json.loads(p.read_text(encoding='utf8'))
    mon = json.loads((R / 'monitor_core/translations.json').read_text(encoding='utf8'))
    falta = {k: f for k, f in todo.items() if k not in cat}
    print(len(a), 'js', len(b), 'py', 'en monitor:', sum(k in mon for k in todo), 'faltan:', len(falta), 'chars', sum(map(len, falta)), file=sys.stderr)
    if '--faltan' in sys.argv:
        sys.stdout.reconfigure(encoding='utf8')
        for k, f in falta.items(): print(f, '|', k)
