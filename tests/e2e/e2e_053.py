"""053: los 8 cambios pedidos tras probar la 052 en el equipo real, solo en modo oscuro.
1) Miniaturas en el lugar del visor, camas completas. 2) Todo el ancho de la ventana. 3) Panel de medidas completo.
4 y 6) Contraste legible (texto/fondo ≥ 4.5). 5) La pieza o zona elegida en la ventana de colores se nota: fila rosa,
aviso sobre el visor y contorno rosa en el modelo. 7) Sin «Historial de envíos». 8) Sin deformación: el lienzo del
visor dibuja con su propio tamaño (antes el de su contenedor: un círculo se veía ovalado y la selección quedaba fuera).
Ventana de 1908 × 1020 como la del usuario. Sandbox: no se envía nada a ninguna impresora."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

DEV = Path(__file__).resolve().parents[3]
USUARIO = DEV / 'pruebas/salida/e050/U1_Starship.3mf'
# Contraste WCAG del texto de un elemento contra el primer fondo opaco de sus antecesores.
CONTRASTE = """sel => { const e = typeof sel === 'string' ? document.querySelector(sel) : sel; if (!e) return null;
  const rgb = s => (s.match(/[\\d.]+/g) || []).map(Number); const lum = c => { const f = v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4 }; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]) };
  let n = e, bg = null; while (n && n.nodeType === 1) { const c = rgb(getComputedStyle(n).backgroundColor); if (c.length >= 3 && (c.length < 4 || c[3] > .85)) { bg = c; break } n = n.parentElement }
  bg = bg || [10, 16, 23]; const fg = rgb(getComputedStyle(e).color); const a = lum(fg), b = lum(bg); return Math.round(((Math.max(a, b) + .05) / (Math.min(a, b) + .05)) * 10) / 10 }"""
ASPECTO = """sel => { const c = document.querySelector(sel); if (!c || !c.clientWidth) return null; return {buffer: c.width / c.height, css: c.clientWidth / c.clientHeight, w: c.width, h: c.height, cw: c.clientWidth, ch: c.clientHeight} }"""

with sync_playwright() as p:
    comun.FIX = USUARIO.parent
    b, page = abrir(p, viewport=(1908, 1020))
    # 6) Solo oscuro
    page.evaluate("() => { localStorage.setItem('imaquina-theme','light') }"); page.reload(); page.wait_for_load_state('networkidle')
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(600)
    ok('solo modo oscuro: sin botón de contraste y sin tema claro aunque estuviera guardado', page.locator('#top-theme').count() == 0 and not page.evaluate("() => document.body.classList.contains('light')"))
    cargar(page, USUARIO.name, placa='1'); page.wait_for_timeout(1500)
    # 2) Todo el ancho
    w = page.evaluate("() => { const r = document.querySelector('.lam').getBoundingClientRect(); return {izq: r.left, der: innerWidth - r.right, ancho: r.width, ventana: innerWidth} }")
    ok('todo el ancho: sin franjas vacías a los lados (≤ 16 px)', w['izq'] <= 16 and w['der'] <= 16, **w)
    # 7) Sin historial de envíos
    ok('sin el botón «Historial de envíos» en el Laminador', not page.locator('.lam-actions .delivery-history').is_visible())
    # 8) Lienzo sin deformar
    a = page.evaluate(ASPECTO, '#model-preview')
    ok('el visor dibuja con el tamaño real del lienzo (sin estirar la imagen)', a and abs(a['buffer'] - a['css']) < .01, **(a or {}))
    # 8b) La selección (esquinas naranjas) sobre la pieza: la capa del editor coincide con el visor y rodea el contorno blanco.
    import struct
    src = (Path(__file__).parent / 'e2e_029.py').read_text(encoding='utf-8'); ns = {}
    exec(src[src.index('def png_rgb'):src.index('with sync_playwright')], {'struct': struct, 'zlib': __import__('zlib')}, ns)
    capa = page.evaluate("() => { const o = document.querySelector('#editor-overlay')?.getBoundingClientRect(), c = document.querySelector('#model-preview').getBoundingClientRect(); return o ? [o.x - c.x, o.y - c.y, o.width - c.width, o.height - c.height].map(v => Math.round(v)) : null }")
    page.evaluate("() => { const s = document.createElement('style'); s.id = 'e2e-sel'; s.textContent = '.stage>:not(canvas){visibility:hidden!important}'; document.head.append(s) }")
    piezas = []
    for k in range(min(3, page.evaluate("() => ImaquinaEditor.instanceList().length"))):
        page.evaluate("k => { ImaquinaEditor.select([ImaquinaEditor.instanceList()[k].key]); drawPreview() }", k); page.wait_for_timeout(900)
        naranja = page.evaluate("""() => { const o = document.querySelector('#editor-overlay'), d = o.getContext('2d').getImageData(0, 0, o.width, o.height).data, f = o.width / o.clientWidth;
          let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 100 && d[i] > 200 && d[i + 2] < 120) { const x = (i / 4) % o.width, y = Math.floor(i / 4 / o.width); x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y) }
          return x1 < 0 ? null : [x0 / f, y0 / f, x1 / f, y1 / f].map(Math.round) }""")
        png = page.locator('#model-preview').screenshot(); w = struct.unpack('>I', png[16:20])[0]; px = ns['png_rgb'](png)
        pts = [(i % w, i // w) for i, c in enumerate(px) if i // w > 60 and min(c) > 225]
        blanco = [min(x for x, _ in pts), min(y for _, y in pts), max(x for x, _ in pts), max(y for _, y in pts)] if pts else None
        piezas.append(dict(blanco=blanco, naranja=naranja, rodea=bool(blanco and naranja and naranja[0] <= blanco[0] + 4 and naranja[1] <= blanco[1] + 4 and naranja[2] >= blanco[2] - 4 and naranja[3] >= blanco[3] - 4)))
    page.evaluate("() => { document.getElementById('e2e-sel')?.remove(); ImaquinaEditor.clearSelection(); drawPreview() }")
    ok('la selección queda sobre la pieza: capa del editor alineada con el visor y esquinas alrededor de la pieza', capa == [0, 0, 0, 0] and piezas and all(x['rodea'] for x in piezas), capa=capa, piezas=piezas)
    # 1) Miniaturas
    page.locator('[data-plate-overview]').first.click(); page.wait_for_timeout(4500)
    m = page.evaluate("""() => { const o = document.querySelector('.plate-overview'); if (!o) return null; const r = o.getBoundingClientRect();
      const th = [...o.querySelectorAll('.plate-thumbnail')].map(t => Math.round(t.getBoundingClientRect().height)); const cs = [...o.querySelectorAll('canvas')];
      return {dentro: !!o.closest('#model-workspace'), alto: Math.round(r.height), ancho: Math.round(r.width), miniaturas: th, dibujadas: cs.filter(c => c.dataset.renderer).length, total: cs.length,
        fit: cs.every(c => getComputedStyle(c).objectFit === 'contain'), scroll: document.scrollingElement.scrollHeight - innerHeight} }""")
    ok('Miniaturas en el lugar del visor, grandes y sin recortar', m and m['dentro'] and m['alto'] > 600 and min(m['miniaturas']) >= 170 and m['scroll'] <= 2, **(m or {}))
    ok('Miniaturas: todas dibujadas y sin deformar (object-fit: contain)', m and m['dibujadas'] == m['total'] and m['fit'], **(m or {}))
    page.screenshot(path=str(OUT / 'e2e_053_miniaturas.png'))
    page.locator('.plate-overview [data-plate="5"]').first.click(); page.wait_for_timeout(2500)
    v = page.evaluate("() => ({overview: state.overview, placa: state.plate, visor: !document.querySelector('.stage')?.hidden})")
    ok('clic en una miniatura abre esa placa en el visor', not v['overview'] and v['placa'] == '5' and v['visor'], **v)
    # 3) Panel de medidas
    page.evaluate("() => { const l = ImaquinaEditor.instanceList(); ImaquinaEditor.select([l[0].key]); drawPreview() }"); page.wait_for_timeout(600)
    page.locator('.gizmo-bar button', has_text='Valores').first.click(); page.wait_for_timeout(1000)
    e = page.evaluate("""() => { const p = document.getElementById('object-editor'); if (!p) return null; const r = p.getBoundingClientRect(), s = document.querySelector('.stage').getBoundingClientRect();
      const ins = [...p.querySelectorAll('input[type=number]')]; return {alto: Math.round(r.height), sh: p.scrollHeight, campos: ins.length,
        visibles: ins.filter(i => { const q = i.getBoundingClientRect(); return q.height > 10 && q.top >= r.top && q.bottom <= r.bottom + 1 }).length, dentro: r.bottom <= s.bottom && r.top >= s.top} }""")
    ok('panel de medidas completo: se ven todos los campos', e and e['alto'] >= 200 and e['campos'] >= 9 and e['visibles'] == e['campos'] and e['dentro'], **(e or {}))
    page.screenshot(path=str(OUT / 'e2e_053_medidas.png'))
    # 4 y 6) Contraste
    pares = {'menú': '#nav button:not(.active)', 'menú activo': '#nav button.active', 'franja': '.fleet-strip [data-strip-printer]', 'pestaña': '.panel-tabs button:not([aria-selected="true"])',
             'pestaña activa': '.panel-tabs button[aria-selected="true"]', 'etiqueta del panel': '.lam-panel label', 'herramienta': '.gizmo-bar button span',
             'medidas': '#object-editor .xyz-fields span', 'placa': '.lam-plates small', 'objetos': '.object-tree button'}
    c = {k: page.evaluate(CONTRASTE, s) for k, s in pares.items()}
    ok('contraste legible en menús, pestañas, panel y herramientas (≥ 4.5)', all(x is not None and x >= 4.5 for x in c.values()), **c)
    # 5) Ventana de colores por pieza
    page.locator('.lam-plates [data-plate="1"]').first.click(); page.wait_for_timeout(2500)
    page.evaluate("() => document.querySelector('[data-panel-tab=\"colores\"]').click()"); page.wait_for_timeout(400)
    page.locator('.part-row').first.click(); page.wait_for_timeout(2500)
    page.locator('#inspection-parts .inspect-zone[data-inspect-zone]').nth(1).click(); page.wait_for_timeout(2500)
    i = page.evaluate("""() => { const a = document.querySelector('#inspection-parts .inspect-zone.active, #inspection-parts .inspect-part.active>button'); const bn = document.querySelector('.inspection-stage .insp-banner');
      return {fila: a ? getComputedStyle(a).backgroundColor : null, aviso: bn?.innerText || '', parte: state.geometry.parts.find(p => p.id === state.selection?.part)?.name, zona: state.selection?.zone} }""")
    ok('la zona elegida se nota: fila rosa y aviso «Cambiando el color de…» sobre el visor', i['fila'] in ('rgb(196, 16, 108)', 'rgb(229, 25, 130)') and 'Cambiando el color de' in i['aviso'] and i['parte'] in i['aviso'] and f"T{i['zona']}" in i['aviso'], **i)
    rosa = page.evaluate("""() => { const c = document.getElementById('inspection-canvas'), g = document.createElement('canvas'); g.width = c.width; g.height = c.height; const x = g.getContext('2d'); x.drawImage(c, 0, 0);
      const d = x.getImageData(0, 0, g.width, g.height).data; let n = 0; for (let k = 0; k < d.length; k += 4) if (d[k + 3] > 0 && d[k] > 200 && d[k + 1] < 140 && d[k + 2] > 120) n++; return n }""")
    ok('contorno rosa alrededor de la zona elegida en el modelo', rosa > 200, pixeles_rosa=rosa)
    cc = {'título': '#inspection-title', 'fila de pieza': '#inspection-parts .inspect-part>button span', 'zona elegida': '#inspection-parts .inspect-zone.active span'}
    cv = {k: page.evaluate(CONTRASTE, s) for k, s in cc.items()}
    ok('ventana de colores legible (≥ 4.5)', all(x is not None and x >= 4.5 for x in cv.values()), **cv)
    ai = page.evaluate(ASPECTO, '#inspection-canvas')
    ok('ventana de colores sin deformar', ai and abs(ai['buffer'] - ai['css']) < .01, **(ai or {}))
    page.screenshot(path=str(OUT / 'e2e_053_colores.png'))
    page.keyboard.press('Escape'); page.wait_for_timeout(600)
    # 6) Monitor oscuro con áreas separadas
    page.locator('#nav [data-monitor-view="dashboard"]').first.click(); page.wait_for_timeout(5500)
    page.evaluate("() => monitorDoc().querySelector('article.home-machine button').click()"); page.wait_for_timeout(4000)
    d = page.evaluate("""() => { const d = monitorDoc(); const c = d.querySelector('article.printer-card'); if (!c) return null; const s = e => e ? getComputedStyle(e) : null;
      return {claro: d.body.classList.contains('light'), borde: s(c).borderTopColor, banda: s(c.querySelector('.card-head'))?.backgroundColor, cuerpo: s(c).backgroundColor, fondo: s(d.body).backgroundColor} }""")
    ok('Impresoras: detalle oscuro con tarjeta, borde y banda de título distintos del fondo', d and not d['claro'] and d['banda'] != d['cuerpo'] and d['cuerpo'] != d['fondo'], **(d or {}))
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

n = sum(r['ok'] for r in R); print(f'{n}/{len(R)}')
(OUT / 'e2e_053.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
