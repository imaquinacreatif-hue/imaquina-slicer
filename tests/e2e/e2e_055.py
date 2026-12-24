"""055 (renders aprobados): lista de objetos plegable, Costos con la impresión en curso «en vivo» y la máquina ampliada al
hacer clic, Bobinas con el inventario por categorías (tarjetas y carretes) y el consumo plegable por máquina y día.
Los datos de impresión, bobinas y consumo son de ejemplo y se inyectan solo en el navegador de la prueba (sandbox): no se
lee ni se envía nada a ninguna impresora."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(bool(cond)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

DAY = 86400000

def json_route(page, pattern, make):
    def handler(route):
        real = route.fetch(); body = real.json(); route.fulfill(status=200, content_type='application/json', body=json.dumps(make(body, route.request.url)))
    page.route(pattern, handler)

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    # 1) Lista de objetos plegable
    page.evaluate("() => localStorage.removeItem('imaquina.objectTree')")
    cargar(page, 'Starship.3mf'); page.wait_for_timeout(800)
    if page.evaluate("() => state.overview"): page.locator('[data-plate-all]').first.click(); page.wait_for_timeout(1200)
    t = page.evaluate("() => { const t = document.querySelector('#object-tree'); return t && {lista: !!t.querySelector('.tree-list'), boton: t.querySelector('[data-tree-toggle]')?.innerText, alto: t.getBoundingClientRect().height} }")
    ok('la lista de objetos empieza plegada (solo el botón «Objetos»)', t and not t['lista'] and 'Objetos' in (t['boton'] or '') and t['alto'] < 60, **(t or {}))
    page.locator('#object-tree .tree-toggle').click(); page.wait_for_timeout(300)
    n = page.locator('#object-tree .tree-list [data-tree-object]:not([data-tree-part])').count()
    ok('clic en «Objetos» la despliega con todos los objetos', n == page.evaluate("() => ImaquinaEditor.instanceList().length") and n > 0, objetos=n)
    page.locator('#object-tree .tree-list [data-tree-object]').first.click(); page.wait_for_timeout(300)
    ok('clic en un objeto de la lista lo selecciona (igual que antes)', len(page.evaluate("() => ImaquinaEditor.selection()")) == 1)
    page.screenshot(path=str(OUT / 'e2e_055_objetos_abierta.png'))
    page.locator('#object-tree .tree-fold').click(); page.wait_for_timeout(300)
    ok('la flechita de abajo la repliega', page.locator('#object-tree .tree-list').count() == 0)
    ok('se recuerda si quedó abierta o plegada', page.evaluate("() => localStorage.getItem('imaquina.objectTree')") == '0')
    page.screenshot(path=str(OUT / 'e2e_055_objetos_plegada.png'))

    # 2) Costos: impresión en curso en vivo + máquina ampliada
    ids = page.evaluate("() => printers().map(p => p.id)")
    A, B = ids[0], ids[1]
    now_ms = int(time.time() * 1000)
    def costs(body, url):
        body['printing'] = {A: dict(name='A', file='Porta celular NFC U1', status='printing', elapsed=180, remaining=2340, priced=False,
            filament=[dict(slot=3, grams=0.9, total=19.2, color='#111111', spool=dict(number=15, brand='Generic', material='PLA', finish='', name=''), material='PLA', perGram=None, cost=None, costTotal=None)],
            time=dict(wear=0.01, power=0.001, maintenance=0.0005, parts=0.0005), timeEnd=None, now=0.012, end=0.10, progress=23, layer=41, layers=175, readAt=now_ms - 2000,
            thermals=[dict(name='Cabezal T0', actual=219.6, target=220), dict(name='Cama', actual=60.2, target=60)])}
        return body
    def month(body, url):
        bd = dict(filament=48.41, wear=14.46, power=1.38, maintenance=0.03, parts=0.03)
        body['machines'] = {A: dict(name='lava', model='U1', total=64.31, share=.94, prints=24, hours=78.6, grams=2100, breakdown=bd, perHour=.82, hourly=.2, registered=True, unpriced=22),
                            B: dict(name='AD5X', model='AD5X', total=4.15, share=.06, prints=7, hours=8.6, grams=300, breakdown=dict(filament=2.33, wear=1.29, power=.15, maintenance=.19, parts=.19), perHour=.48, hourly=.1, registered=True)}
        return body
    def hist(body, url):
        if 'kind=month' in url:
            start = now_ms - 28 * DAY
            body['bars'] = [dict(key=str(i), start=start + i * 7 * DAY, end=start + (i + 1) * 7 * DAY, total=v, prints=k) for i, (v, k) in enumerate([(9.5, 3), (22.0, 8), (14.1, 5), (30.2, 9), (4.0, 1)])]
        return body
    json_route(page, re.compile(r'/slicer-api/costs(\?.*)?$'), costs)
    json_route(page, re.compile(r'/slicer-api/costs-month'), month)
    json_route(page, re.compile(r'/slicer-api/costs-history'), hist)
    page.locator('#nav [data-page="costos"]').click(); page.wait_for_selector('.live-card', timeout=15000); page.wait_for_timeout(1200)
    v = page.evaluate("""() => { const c = document.querySelector('.live-card'); return {txt: c.innerText, ring: !!c.querySelector('.live-ring-fill'), bar: c.querySelector('.live-bar span')?.style.width,
        lado: [...c.querySelectorAll('.live-ln')].length} }""")
    ok('impresión en curso: anillo con % y capa', v['ring'] and '23 %' in v['txt'] and '41 / 175' in v['txt'], txt=v['txt'][:200])
    ok('marca EN VIVO y cuándo llegó la lectura', 'EN VIVO' in v['txt'] and 'actualizado hace' in v['txt'])
    ok('barra de avance con hora de fin y temperaturas', abs(float(v['bar'].rstrip('%')) - 23) < .1 and 'termina a las' in v['txt'] and '220 °C' in v['txt'] and '60 °C' in v['txt'])
    ok('reparto en vivo a la derecha (4 conceptos)', v['lado'] == 4, barra=v['bar'])
    page.screenshot(path=str(OUT / 'e2e_055_costos_vivo.png'))
    page.locator(f'[data-cost-expand="{A}"]').click(); page.wait_for_selector('.cost-expand .x-bar', timeout=10000); page.wait_for_timeout(500)
    x = page.evaluate("() => { const e = document.querySelector('.cost-expand'); return {txt: e.innerText, barras: e.querySelectorAll('.x-bar').length, filas: e.querySelectorAll('.x-table tbody tr').length, col: !!document.querySelector('.cost-mach-col .cost-mach.on')} }")
    ok('clic en una máquina la abre en grande (semanas, desglose con %)', x['barras'] == 5 and x['filas'] == 4 and '75 %' in x['txt'] and x['col'], **{k: x[k] for k in ('barras', 'filas', 'col')})
    page.locator('.cost-expand').scroll_into_view_if_needed(); page.screenshot(path=str(OUT / 'e2e_055_costos_ampliada.png'))
    page.wait_for_timeout(5600)
    ok('sigue abierta tras la actualización automática (cada 5 s)', page.locator('.cost-expand').count() == 1)
    page.locator('[data-cost-expand-close]').click(); page.wait_for_timeout(300)
    ok('«Cerrar» vuelve a la vista de todas', page.locator('.cost-expand').count() == 0 and page.locator('.cost-mach-grid.cost-with-shop').count() == 1)
    page.locator(f'[data-cost-expand="{B}"]').click(); page.wait_for_timeout(300); page.keyboard.press('Escape'); page.wait_for_timeout(300)
    ok('Esc también la cierra', page.locator('.cost-expand').count() == 0)

    # 3) Bobinas: inventario por categorías + consumo por máquina
    def mk(i, mat, fin, color, rem, ini=1000, low=False, unknown=False):
        return dict(id=f's{i}', number=i, brand='Generic', material=mat, finish=fin, name='', color=color, remaining=rem, initial=ini, low=100, low_now=low, unknown=unknown, archived=False, tare=0, category=mat)
    sp = [mk(1, 'PLA', '', '#ffffff', 846.8), mk(2, 'PLA', '', '#6d4c41', 850), mk(3, 'PLA', '', '#1e3a8a', 300), mk(4, 'PLA', '', '#111111', 60, low=True),
          mk(5, 'PLA', 'Matte', '#9e9e9e', 900), mk(6, 'PLA', 'Matte', '#2e7d32', 700), mk(7, 'PLA', 'Silk', '#d4af37', 40, low=True), mk(8, 'PETG', '', '#0277bd', 0, unknown=True),
          mk(9, 'ABS', '', '#ef6c00', 500), mk(10, 'PLA', 'CF', '#263238', 1000)]
    led = []
    # Las dos impresiones de cada día, a mediodía local: a la medianoche no se reparten en dos días.
    _t = time.localtime(); dia0 = int(time.mktime((_t.tm_year, _t.tm_mon, _t.tm_mday, 12, 0, 0, 0, 0, -1)) * 1000)
    for d in range(10):
        for k in range(2):
            led.append(dict(key=f'a{d}{k}', at=dia0 - d * DAY - k * 3600000, name=f'Imaquina_{d}{k}.gcode', printer=A, spool='s1', slot=1, grams=1.5 + d, estimated=False))
    led.append(dict(key='b1', at=now_ms - DAY, name='Llavero.gcode', printer=B, spool='s9', slot=1, grams=12.3, estimated=True))
    page.route(re.compile(r'/slicer-api/spools$'), lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, spools=sp, slots={}, ledger=led, asks=[]))) if r.request.method == 'GET' else r.continue_())
    page.evaluate("() => localStorage.setItem('imaquina.spoolCats', JSON.stringify(['PLA','PLA Mate','PLA Silk','PETG','ABS']))")
    # 058 (render M aprobado): grupos plegables por tipo en la pestaña Inventario; Consumo en su propia pestaña.
    page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=15000); page.wait_for_timeout(600)
    comun.bobinas_pestana(page, 'inv')
    grp = page.evaluate("""() => [...document.querySelectorAll('[data-sp-pane=inv] .sp-group')].map(g => { const h = g.querySelector('[data-sp-group]');
        return {cat: h.dataset.spGroup.replace(/^tipo:/, ''), n: h.querySelector('.sp-gsum [data-no-translate]')?.innerText, alerta: h.querySelector('.sp-badge')?.innerText || '', colores: h.querySelectorAll('.sp-sw i').length} }).filter(g => !g.cat.startsWith('~'))""")
    cats = {t['cat']: t for t in grp}
    ok('un grupo por categoría (material + tipo), el más numeroso primero', list(cats)[:1] == ['PLA'] and set(cats) == {'PLA', 'PLA Mate', 'PLA Silk', 'PETG', 'ABS', 'PLA CF'}, cats=list(cats))
    ok('contador de bobinas por categoría sin importar el color', cats['PLA']['n'] == '4' and cats['PLA Mate']['n'] == '2' and cats['ABS']['n'] == '1' and cats['PLA']['colores'] == 4, cats=cats)
    ok('aviso con cuántas quedan poco', '1' in cats['PLA']['alerta'] and '1' in cats['PLA Silk']['alerta'] and not cats['ABS']['alerta'])
    page.screenshot(path=str(OUT / 'e2e_055_inventario.png'))
    comun.bobinas_grupo(page, 'PLA')
    r = page.evaluate("() => [...[...document.querySelectorAll('[data-sp-pane=inv] .sp-group')].find(g => g.querySelector('[data-sp-group]').dataset.spGroup.replace(/^tipo:/, '') === 'PLA').querySelectorAll('.sp-card')].map(s => ({n: s.innerText, low: s.classList.contains('low')}))")
    ok('al abrir un grupo salen sus bobinas como carretes con sus gramos', len(r) == 4 and any('850' in x['n'] for x in r) and sum(x['low'] for x in r) == 1, carretes=[x['n'] for x in r])
    ok('cada bobina dice su marca', all('Generic' in x['n'] for x in r))
    page.screenshot(path=str(OUT / 'e2e_055_inventario_abierto.png'))
    page.locator('[data-sp-pane=inv] [data-spool-menu]').first.click(); page.wait_for_timeout(300)
    btn = page.evaluate("() => [...document.querySelectorAll('.sp-menu button')].map(b => b.innerText)")
    ok('el menú ⋯ de un carrete tiene sus botones de siempre (Ajustar, Pesar, Editar, Archivar)', all(any(w in x for x in btn) for w in ('Ajustar', 'Pesar', 'Editar', 'Archivar')), botones=btn)
    page.mouse.click(5, 5); page.wait_for_timeout(200)
    comun.bobinas_pestana(page, 'consumo')
    led_m = page.evaluate("() => [...document.querySelectorAll('.led-mach')].map(m => ({open: m.classList.contains('open'), head: m.querySelector('.led-head').innerText, dias: m.querySelectorAll('.led-day').length, filas: m.querySelectorAll('tbody tr:not(.led-day)').length, mas: !!m.querySelector('.led-more')}))")
    ok('consumo por máquina: la primera desplegada, la otra plegada', len(led_m) == 2 and led_m[0]['open'] and not led_m[1]['open'], cab=[m['head'] for m in led_m])
    ok('cabecera con registros y total de cada máquina', '20' in led_m[0]['head'] and 'registros' in led_m[0]['head'] and '1 registro' in led_m[1]['head'])
    ok('dentro, por día: el más reciente abierto, 7 días y «Ver días anteriores»', led_m[0]['dias'] == 7 and led_m[0]['filas'] == 2 and led_m[0]['mas'], **led_m[0])
    page.locator('.led-mach').first.locator('.led-day-btn').nth(1).click(); page.wait_for_timeout(200)
    ok('clic en un día lo despliega', page.locator('.led-mach').first.locator('tbody tr:not(.led-day)').count() == 4)
    page.locator('.led-mach').first.locator('.led-more').click(); page.wait_for_timeout(200)
    ok('«Ver días anteriores» muestra el resto', page.locator('.led-mach').first.locator('.led-day').count() == 10)
    page.locator('.led-mach').nth(1).locator('.led-head').click(); page.wait_for_timeout(200)
    ok('clic en otra máquina la despliega con «Corregir» como antes', page.locator('.led-mach').nth(1).locator('[data-spool-fix]').count() == 1)
    page.locator('.spool-ledger').scroll_into_view_if_needed(); page.screenshot(path=str(OUT / 'e2e_055_consumo.png'))

    # 4) Idiomas: lo nuevo también en inglés y francés
    for lang in ('en', 'fr'):
        page.evaluate("l => ImaquinaSetup.setLanguage(l)", lang); page.wait_for_timeout(1500)
        txt = page.evaluate("() => document.querySelector('.sp-pane').innerText")
        quedan = [w for w in ('bobinas', 'registros', 'quedan poco', 'colores', 'Consumo', 'Impresión', 'Gramos', 'Ver días anteriores') if w in txt]
        ok(f'Bobinas en {lang}: sin textos en español', not quedan, quedan=quedan)
        page.locator('#nav [data-page="costos"]').click(); page.wait_for_selector('.live-card', timeout=15000); page.wait_for_timeout(1500)
        page.locator(f'[data-cost-expand="{A}"]').click(); page.wait_for_selector('.cost-expand .x-bar', timeout=10000); page.wait_for_timeout(1200)
        txt = page.evaluate("() => document.querySelector('.live-card').innerText + ' ' + document.querySelector('.cost-expand').innerText")
        quedan = [w for w in ('EN VIVO', 'actualizado hace', 'Reparto en vivo', 'impreso', 'termina a las', 'estimado', 'Concepto', 'Cerrar', 'del taller', 'costo por hora', 'impresiones', 'Cabezal', 'Cama') if w in txt]
        ok(f'Costos en {lang}: sin textos en español', not quedan, quedan=quedan)
        page.screenshot(path=str(OUT / f'e2e_055_costos_{lang}.png'))
        page.locator('[data-cost-expand-close]').click(); page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=15000)
    page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
    e = errores(page); ok('consola sin errores', not e, errores=e[:3])
    b.close()
print(f'{sum(R)}/{len(R)} correctas')
