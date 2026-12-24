"""056 punto 11: revisión automática de contraste (WCAG AA: 4,5 texto normal, 3 texto grande) en todas las pantallas,
incluido el Monitor. Para las temperaturas se coloca en el Monitor un recuadro de ejemplo con las mismas clases que usa
(«Manteniendo temperatura» sobre amarillo), solo en el navegador de la prueba. No se lee ni se envía nada a impresoras.
Uso: contraste_056.py [salida.json]"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, OUT
from playwright.sync_api import sync_playwright

AUDIT = r"""() => {
 const lum = c => { const v = c.map(x => { x /= 255; return x <= .03928 ? x / 12.92 : Math.pow((x + .055) / 1.055, 2.4) }); return .2126 * v[0] + .7152 * v[1] + .0722 * v[2] };
 const parse = s => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1] };
 const mix = (top, bot) => [0, 1, 2].map(i => top[i] * top[3] + bot[i] * (1 - top[3])).concat(1);
 const bgOf = el => { let layers = []; for (let e = el; e; e = e.parentElement) { const cs = getComputedStyle(e); if (cs.backgroundImage && cs.backgroundImage !== 'none' && !/gradient/.test(cs.backgroundImage)) return null;
   let c = parse(cs.backgroundColor); if (/gradient/.test(cs.backgroundImage)) { const g = cs.backgroundImage.match(/rgba?\([^)]+\)/g); if (g) c = parse(g[0]) }
   if (c && c[3] > 0) { layers.push(c); if (c[3] >= 1) break } }
   let out = [255, 255, 255, 1]; const root = parse(getComputedStyle(document.documentElement).backgroundColor), body = parse(getComputedStyle(document.body).backgroundColor);
   if (body && body[3] > 0) out = body; else if (root && root[3] > 0) out = root;
   for (const l of layers.reverse()) out = mix(l, out); return out };
 const bad = [], seen = new Set();
 for (const el of document.querySelectorAll('body *')) {
  if (!el.checkVisibility || !el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})) continue;
  const own = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim().length > 1).map(n => n.textContent.trim()).join(' ');
  if (!own || /^[\s·•▸▾▴✕×⚙⛶↩—–\-:%|]+$/.test(own)) continue;
  const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
  const cs = getComputedStyle(el); if (el.closest('svg,canvas,[disabled],option')) continue;
  let fg = parse(cs.color); const bg = bgOf(el); if (!fg || !bg) continue;
  let op = 1; for (let e = el; e; e = e.parentElement) op *= Number(getComputedStyle(e).opacity);
  fg = mix([fg[0], fg[1], fg[2], fg[3] * op], bg);
  const L1 = lum(fg), L2 = lum(bg), ratio = (Math.max(L1, L2) + .05) / (Math.min(L1, L2) + .05);
  const size = parseFloat(cs.fontSize), boldish = Number(cs.fontWeight) >= 700, large = size >= 24 || (size >= 18.66 && boldish), need = large ? 3 : 4.5;
  if (ratio + 1e-6 < need) { const key = own.slice(0, 40) + '|' + cs.color + '|' + bg.join(); if (seen.has(key)) continue; seen.add(key);
   bad.push({text: own.slice(0, 60), ratio: Math.round(ratio * 100) / 100, need, size, color: cs.color, bg: 'rgb(' + bg.slice(0, 3).map(Math.round).join(',') + ')', where: (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ').slice(0, 2).join('.') : el.tagName.toLowerCase()) + ' < ' + (el.parentElement?.className || '').toString().split(' ')[0]}) } }
 return bad }"""

THERMAL = """() => { const host = document.querySelector('.station-telemetry, main, body'); const d = document.createElement('div'); d.className = 'thermal-console'; d.id = 'contraste-prueba';
 d.innerHTML = '<table class="thermal-table"><tr><td>Cama</td><td><span class="thermal-reading thermal-holding">65.0 °C<small>Manteniendo temperatura</small></span></td></tr><tr><td>T0</td><td><span class="thermal-reading thermal-idle">29.0 °C<small>Sin calentamiento solicitado</small></span></td></tr><tr><td>T1</td><td><span class="thermal-reading thermal-heating">180 °C<small>Calentando</small></span></td></tr><tr><td>T2</td><td><span class="thermal-reading thermal-adjusting">200 °C<small>Ajustando objetivo</small></span></td></tr></table>';
 host.prepend(d); return true }"""

salida = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / 'contraste_056.json'
todo = {}
with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1'); page.wait_for_timeout(1200)
    todo['laminador'] = page.evaluate(AUDIT)
    for nombre, sel in (('impresoras', ['monitor', 'dashboard']), ('monitoreo', ['monitor', 'floor']), ('camaras', ['monitor', 'cameras']), ('gcode', ['monitor', 'gcodes']), ('diagnostico', ['monitor', 'diagnostics']), ('bobinas', ['bobinas']), ('costos', ['costos']), ('avisos', ['avisos'])):
        try:
            page.evaluate("a => go(...a)", sel); page.wait_for_timeout(3000)
            todo[nombre] = page.evaluate(AUDIT)
            for f in page.frames:
                if f is page.main_frame: continue
                try:
                    if nombre == 'monitoreo': f.evaluate(THERMAL); page.wait_for_timeout(300)
                    r = f.evaluate(AUDIT)
                    if r: todo[nombre + ' (monitor)'] = r
                except Exception as e:
                    pass
            page.screenshot(path=str(OUT / f'contraste_056_{nombre}.png'))
        except Exception as e:
            todo[nombre] = [{'error': str(e)[:200]}]
    b.close()
salida.write_text(json.dumps(todo, ensure_ascii=False, indent=1), encoding='utf8')
for k, v in todo.items():
    print(f'== {k}: {len(v)} con poco contraste')
    for x in v[:25]: print('   ', json.dumps(x, ensure_ascii=False)[:230])
