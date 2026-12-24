"""048: aviso «Revisión antes de laminar» visible en la vista ampliada; «Trabajos e historial» ya no está en el menú (sus direcciones
llevan a Impresoras); «Historial de impresiones» en Costos (máquina → semana actual → Mes / Año → detalle por color).
Sandbox, impresoras de prueba: no se envía ninguna orden ni se lamina."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

def ms(y, m, d, h=12):
    return int(time.mktime((y, m, d, h, 0, 0, 0, 0, -1)) * 1000)

def fake(kind, value, printer):
    bars = [dict(key='2026-12-%02d' % (8 + i), start=ms(2026, 12, 8 + i, 0), end=ms(2026, 12, 9 + i, 0), total=[6.4, 11.85, 0, 3.11, 16.02, 21.43, 6.12][i], prints=[1, 2, 0, 1, 1, 2, 1][i],
                 hours=1., grams=10.) for i in range(7)]
    for b in bars: b['breakdown'] = dict(filament=b['total'] * .62, wear=b['total'] * .2, power=b['total'] * .07, maintenance=b['total'] * .06, parts=b['total'] * .05)
    if kind == 'month':
        bars = [dict(key='w%d' % i, start=ms(2026, 11, 1 + 7 * i, 0), end=ms(2026, 11, min(30, 8 + 7 * i), 0), total=50. + i, prints=3, hours=4., grams=40., breakdown=dict(filament=30., wear=10., power=4., maintenance=6.)) for i in range(5)]
    if kind == 'year':
        bars = [dict(key='2026-%02d' % (m + 1), start=ms(2026, m + 1, 1, 0), end=ms(2026, m + 1, 28, 0), total=(100. + m if m >= 9 else 0), prints=(5 if m >= 9 else 0), hours=1., grams=1., breakdown=dict(filament=60., wear=20., power=8., maintenance=12.)) for m in range(12)]
    prints = [dict(id='r%d' % i, name='Pieza %d' % i, status='cancelled' if i == 3 else 'completed', at=ms(2026, 12, 13 - i % 5, 15), hours=1.5, grams=74.2, total=13.48, recalculated=False, unpriced=0,
                   breakdown=dict(filament=1.71, wear=7.4, power=1.94, maintenance=1.2, parts=1.23),
                   filament=[dict(slot=1, grams=31.6, color='#e51982', perGram=.025, cost=.79, estimated=False, spool=dict(number=12, brand='Imaquina', material='PLA', finish='Matte', name='Magenta')),
                             dict(slot=2, grams=24.9, color='#ffffff', perGram=None, cost=None, estimated=True, spool=None)]) for i in range(9)]
    return dict(ok=True, currency='$', printer=printer, name='Impresora', kind=kind, value=value, start=bars[0]['start'], end=bars[-1]['end'], now=ms(2026, 12, 14, 15),
                summary=dict(total=64.93, prints=9, hours=16.4, grams=420., breakdown=dict(filament=40.26, wear=12.99, power=4.55, maintenance=3.5, parts=3.64)),
                previous=55.02, bars=bars, prints=prints, years=[2026, 2025], recalculated=0)

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 950))
    # 1) Revisión antes de laminar, encima de la vista ampliada.
    cargar(page, 'Letter_and_Name.3mf', placa='1')
    page.evaluate("() => { state.form.reviewed = false; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = false }")
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(700)
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_selector('#notice-dialog[open]', timeout=10000)
    vis = page.evaluate("""() => { const d = document.querySelector('#notice-dialog'), r = d.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + Math.min(40, r.height / 2);
        const top = document.elementFromPoint(x, y); return {title: d.querySelector('h2')?.textContent, encima: d.contains(top), full: state.stageFull, z: getComputedStyle(d).zIndex,
        boton: !!d.querySelector('[data-notice-action="0"]') && d.contains(document.elementFromPoint(...(b => [b.left + b.width / 2, b.top + b.height / 2])(d.querySelector('[data-notice-action="0"]').getBoundingClientRect())))} }""")
    ok('vista ampliada: «Revisión antes de laminar» se ve encima y se puede pulsar', vis['title'] == 'Revisión antes de laminar' and vis['encima'] and vis['boton'] and vis['full'], **vis)
    page.screenshot(path=str(OUT / '048_revision_ampliada.png'))
    page.locator('#dismiss-notice').click(); page.wait_for_timeout(300)
    ok('al cerrar el aviso sigue en la vista ampliada y no lamina', page.evaluate("() => state.stageFull && !state.preparing"))
    page.evaluate("() => setStageFull(false)")

    # 2) «Trabajos e historial» ya no está.
    nav = page.evaluate("() => [...document.querySelectorAll('#nav button')].map(b => b.textContent.trim())")
    ok('el menú ya no tiene «Trabajos e historial»', not any('Trabajos' in t for t in nav) and any('Costos' in t for t in nav), nav=nav)
    page.evaluate("() => { location.hash = '#monitor/jobs' }"); page.wait_for_timeout(1500)
    ok('la dirección antigua lleva a Impresoras', page.evaluate("() => state.page === 'monitor' && state.monitorView === 'dashboard'"), vista=page.evaluate("() => state.monitorView"))

    # 3) Historial en Costos (datos de ejemplo servidos por la prueba: la vista, no el cálculo, que va en test_costos_048).
    pedidos = []
    def ruta(route):
        from urllib.parse import urlparse, parse_qs
        q = parse_qs(urlparse(route.request.url).query); pedidos.append(q)
        route.fulfill(status=200, content_type='application/json', body=json.dumps(fake(q.get('kind', ['week'])[0], q.get('value', [None])[0], q.get('printer', [''])[0])))
    page.route('**/slicer-api/costs-history*', ruta)
    page.evaluate("() => go('costos')"); page.wait_for_selector('[data-cost-hist] .hist-card', timeout=15000)
    info = page.evaluate("""() => ({maquinas: document.querySelectorAll('[data-hist-printer]').length, sel: document.querySelectorAll('.hist-mq.on').length, barras: document.querySelectorAll('.hist-bar').length,
        filas: document.querySelectorAll('.hist-row').length, abiertas: document.querySelectorAll('.hist-det').length, semana: document.querySelector('[data-hist-week]').classList.contains('on'),
        orden: [...document.querySelectorAll('.cost-section > .cost-section-head h2')].map(h => h.textContent)})""")
    ok('Costos: historial debajo de «El mes», con la semana actual al abrir', info['orden'][-2:] == ['Historial de impresiones', 'Ajustes de costos'] and info['semana'] and info['barras'] == 7 and info['sel'] == 1, **info)
    ok('la lista muestra 5 y nada desplegado', info['filas'] == 5 and info['abiertas'] == 0, **info)
    ok('pide el historial de una sola máquina y de la semana', pedidos and pedidos[0].get('kind') == ['week'] and pedidos[0].get('printer'), pedido=pedidos[:1])
    page.locator('.hist-row').nth(1).click(); page.wait_for_timeout(200)
    det = page.evaluate("""() => { const d = document.querySelector('.hist-det'); return d && {colores: d.querySelectorAll('.hist-colors tbody tr').length, texto: d.innerText} }""")
    ok('al tocar un archivo: gramos y costo de cada color', det and det['colores'] == 2 and ('31,6' in det['texto'] or '31.6' in det['texto']) and 'sin precio' in det['texto'] and 'estimado' in det['texto'] and 'Imaquina' in det['texto'], **(det or {}))
    page.screenshot(path=str(OUT / '048_historial_detalle.png'), full_page=True)
    page.locator('.hist-row').nth(3).click(); page.wait_for_timeout(200)
    ok('solo se abre uno a la vez', page.locator('.hist-det').count() == 1 and page.locator('.hist-row.open').count() == 1)
    page.locator('[data-hist-all]').click(); page.wait_for_timeout(200)
    ok('«Ver las restantes» muestra todas', page.locator('.hist-row').count() == 9)
    page.select_option('[data-hist-month]', '11'); page.wait_for_selector('[data-cost-hist] .hist-card', timeout=10000); page.wait_for_timeout(300)
    ok('desplegable Mes: el mes por semanas', pedidos[-1].get('kind') == ['month'] and pedidos[-1].get('value', [''])[0].endswith('-11') and page.locator('.hist-bar').count() == 5, pedido=pedidos[-1])
    page.select_option('[data-hist-month]', ''); page.wait_for_selector('[data-cost-hist] .hist-card', timeout=10000); page.wait_for_timeout(300)
    ok('«Todo el año»: 12 meses', pedidos[-1].get('kind') == ['year'] and page.locator('.hist-bar').count() == 12, pedido=pedidos[-1])
    page.select_option('[data-hist-year]', '2025'); page.wait_for_timeout(600)
    ok('desplegable Año', pedidos[-1].get('value') == ['2025'], pedido=pedidos[-1])
    maq = page.locator('[data-hist-printer]')
    if maq.count() > 1:
        maq.nth(1).click(); page.wait_for_timeout(600)
        ok('elegir otra máquina pide su historial', pedidos[-1].get('printer') == [maq.nth(1).get_attribute('data-hist-printer')], pedido=pedidos[-1])
    page.locator('[data-hist-week]').click(); page.wait_for_timeout(600)
    ok('«Esta semana» vuelve a la semana actual', pedidos[-1].get('kind') == ['week'] and page.locator('.hist-bar').count() == 7)
    page.screenshot(path=str(OUT / '048_historial.png'), full_page=True)
    e = errores(page)
    ok('sin errores en la consola', not e, errores=e[:5])
    b.close()
fallas = [r for r in R if not r['ok']]
print(f"{len(R) - len(fallas)}/{len(R)} correctas")
