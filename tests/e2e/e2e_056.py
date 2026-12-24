"""056 (renders aprobados A–E): Ctrl+C/Ctrl+V, «Clonar…» con cantidad, sin aviso repetido de envíos al abrir, «Laminar»
dentro del visor y un solo «Enviar a impresora», envío bloqueado mientras la impresora trabaja (también en pausa),
«Precios de las bobinas», Costos con el trabajo abierto resaltado, slot reportado y animación del G-code más grande.
Lecturas de impresora, bobinas e historial son de ejemplo y se inyectan solo en el navegador de la prueba (sandbox):
no se lee ni se envía nada a ninguna impresora (las órdenes de guardar precio se responden en el propio navegador)."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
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

def n_obj(page):
    return page.evaluate("() => ImaquinaEditor.instanceList().length")

def tecla(page, k):
    page.evaluate("() => document.activeElement && document.activeElement.blur && document.activeElement.blur()")
    page.keyboard.press(k); page.wait_for_timeout(500)

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    now_ms = int(time.time() * 1000)
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1'); page.wait_for_timeout(1000)

    # A) «Laminar» en el visor, sin «Cama: …» ni botones abajo
    v = page.evaluate("""() => { const b = document.querySelector('.object-toolbar .viewer-slice'), r = b && b.getBoundingClientRect(),
        ch = [...document.querySelectorAll('.object-toolbar > span')].map(s => s.textContent);
        return {txt: b && b.innerText, alto: r && r.height, ancho: r && r.width, visible: !!(b && b.offsetParent), spans: ch,
                abajo: [...document.querySelectorAll('#job-actions [data-action="integrated-slice"], [data-action="prepared-gui"]')].length} }""")
    ok('«Laminar» está dentro del visor, grande, con la medida de la cama', v['visible'] and 'Laminar' in (v['txt'] or '') and 'cama' in (v['txt'] or '') and v['alto'] >= 40 and v['ancho'] > 200, **v)
    ok('ya no está el recuadro «Cama: …» ni «Laminar» / «Ver último laminado de esta placa» abajo', not any('Cama:' in s for s in v['spans']) and v['abajo'] == 0, spans=v['spans'], abajo=v['abajo'])
    page.screenshot(path=str(OUT / 'e2e_056_visor.png'))

    # 1) Ctrl+C / Ctrl+V
    antes = n_obj(page)
    page.evaluate("() => ImaquinaEditor.select([ImaquinaEditor.instanceList()[0].key])")
    tecla(page, 'Control+c'); tecla(page, 'Control+v')
    ok('Ctrl+C y Ctrl+V pegan una copia de la pieza', n_obj(page) == antes + 1, antes=antes, despues=n_obj(page))
    tecla(page, 'Control+z'); ok('Ctrl+Z deshace el pegado', n_obj(page) == antes)

    # 2) Clic derecho: «Clonar…» con cantidad y acomodo
    page.evaluate("() => ImaquinaEditor.select([ImaquinaEditor.instanceList()[0].key])")
    page.evaluate("() => { const r = document.querySelector('#model-preview').getBoundingClientRect(); ImaquinaEditor.contextMenu(r.left + r.width/2, r.top + r.height/2) }")
    page.wait_for_selector('.ctx-menu', timeout=5000)
    m = page.evaluate("() => [...document.querySelectorAll('.ctx-menu [data-ctx]')].map(b => b.dataset.ctx)")
    ok('el menú tiene «Clonar…» en lugar de «Duplicar», y «Copiar» / «Pegar»', 'clone-ask' in m and 'duplicate' not in m and 'copy' in m and 'paste' in m, menu=m)
    page.screenshot(path=str(OUT / 'e2e_056_menu.png'))
    page.locator('.ctx-menu [data-ctx="clone-ask"]').click(); page.wait_for_selector('#clone-n', timeout=5000)
    page.locator('[data-clone-step="1"]').click(); page.locator('[data-clone-step="1"]').click()
    ok('el cuadro pide cuántas copias (− / +)', page.locator('#clone-n').input_value() == '3' and 'Clonar 3 copias' in page.locator('#clone-go').inner_text())
    page.screenshot(path=str(OUT / 'e2e_056_clonar.png'))
    page.locator('#clone-go').click(); page.wait_for_timeout(900)
    fuera = page.evaluate("""() => { const B = ImaquinaEditor.bed(); return ImaquinaEditor.instanceList().filter(i => { const b = ImaquinaEditor.boundsOf(i); return b[0][0] < -0.01 || b[0][1] < -0.01 || b[1][0] > B[0] + 0.01 || b[1][1] > B[1] + 0.01 }).length }""")
    ok('se crean 3 copias y quedan acomodadas dentro de la cama', n_obj(page) == antes + 3 and fuera == 0, objetos=n_obj(page), fuera=fuera)
    page.screenshot(path=str(OUT / 'e2e_056_clonadas.png'))
    tecla(page, 'Control+k'); ok('Ctrl+K abre el mismo cuadro «Clonar…»', page.locator('#clone-n').is_visible())
    page.keyboard.press('Escape'); page.wait_for_timeout(300)
    tecla(page, 'Control+z'); ok('Ctrl+Z deshace el clonado de una vez', n_obj(page) == antes, objetos=n_obj(page))

    # 8) Laminar y un solo «Enviar a impresora»
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    ids = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('.object-toolbar .viewer-slice').click()
    page.wait_for_function("ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))", arg=list(ids), timeout=600000, polling=500)
    for _ in range(600):
        if page.evaluate("async () => { await refreshSlicerJobs(); return state.layerJob && state.slicer.jobs.find(j => j.id === state.layerJob)?.status }") == 'completed': break
        time.sleep(1)
    page.evaluate("() => document.querySelector('[data-pane-tab=\"resultado\"], [data-tab=\"resultado\"]')?.click()"); page.wait_for_timeout(800)
    r = page.evaluate("""() => ({envios: [...document.querySelectorAll('button[data-send], button[data-send-stale]')].filter(b => b.checkVisibility({checkOpacity: true, checkVisibilityCSS: true})).length,
        tarjeta: !!document.querySelector('#result-live .result-card'), ultimo: (document.querySelector('#job-latest')?.innerHTML || '').trim().length,
        archivos: document.querySelector('#result-live .result-files')?.innerText || ''})""")
    ok('una sola tarjeta de resultado y un solo «Enviar a impresora»', r['tarjeta'] and r['envios'] == 1 and r['ultimo'] == 0 and 'Guardar G-code' in r['archivos'], **r)
    page.screenshot(path=str(OUT / 'e2e_056_resultado.png'))

    # 7) Envío bloqueado mientras la impresora trabaja (lecturas de ejemplo, solo en el navegador)
    def estado(st, ahead=0):
        return page.evaluate("""([st, ahead]) => { const j = state.slicer.jobs.find(j => j.id === state.layerJob); state.fleet = state.fleet || {}; state.fleet.readings = state.fleet.readings || {};
            if (st) state.fleet.readings[j.printer] = {ok: true, status: st, timestamp: Date.now() + ahead}; else delete state.fleet.readings[j.printer];
            refreshSendLocks(); const b = document.querySelector('#result-live button[data-send]'); return {off: b.disabled, txt: b.textContent, title: b.title} }""", [st, ahead])
    e1 = estado('printing'); ok('imprimiendo: «Enviar» deshabilitado y dice «Impresora trabajando»', e1['off'] and 'trabajando' in e1['txt'], **e1)
    page.screenshot(path=str(OUT / 'e2e_056_bloqueado.png'))
    e2 = estado('paused'); ok('en pausa también está bloqueado', e2['off'] and 'pausa' in e2['title'], **e2)
    # 059: una lectura «idle» suelta durante la impresión no lo habilita (antes parpadeaba); se libera con una lectura en reposo confirmada.
    e3a = estado('idle'); ok('una lectura «idle» suelta no lo vuelve a habilitar (sin parpadeo)', e3a['off'], **e3a)
    e3 = estado('idle', 9000); ok('disponible (reposo confirmado): se vuelve a habilitar', not e3['off'] and 'Enviar' in e3['txt'], **e3)
    estado('printing'); page.evaluate("() => sendDialog(state.layerJob)"); page.wait_for_timeout(400)
    ok('aunque se llame al envío, no abre el diálogo de transferir', not page.locator('#send-confirm').is_visible())
    estado(None); page.evaluate("() => { state.busySeen = {}; refreshSendLocks() }")  # 059: el bloqueo se recuerda; la prueba lo limpia

    # 3) Al abrir no se repite el aviso de un envío anterior
    t = page.evaluate("""() => { const j = state.slicer.jobs.find(j => j.id === state.layerJob); const keep = j.transfer;
        j.transfer = {status: 'started', message: 'La impresora confirmó el trabajo enviado en ejecución.', requestedAt: Date.now() - 3 * 86400000};
        state.deliverySeen = undefined;  /* 061: registro por envío */ document.querySelectorAll('.floating-notice, #notice-dialog').forEach(n => n.remove && n.id !== 'notice-dialog' && n.remove());
        const before = document.body.innerText.includes('confirmó el trabajo enviado'); updateDeliverySummary();
        const shown = [...document.querySelectorAll('#notice-dialog[open], .floating-notice')].some(n => n.innerText.includes('confirmó el trabajo'));
        const primed = state.deliverySeen?.map?.[j.id] || ''; j.transfer = keep; return {shown, primed} }""")
    ok('al abrir no sale el aviso del envío anterior (solo se anota)', not t['shown'] and t['primed'], **t)

    # 4) Precios de las bobinas
    def mk(i, mat, fin, color, rem, price=None):
        return dict(id=f's{i}', number=i, brand='Generic', material=mat, finish=fin, name='', color=color, remaining=rem, initial=1000, low=100, archived=False, tare=0, category=mat, **({'price': price} if price else {}))
    sp = [mk(1, 'PLA', '', '#ffffff', 846.8, 22.99), mk(2, 'PLA', '', '#111111', 600), mk(3, 'PLA', '', '#1e3a8a', 300, 27.5), mk(4, 'PLA', 'Silk', '#d4af37', 400), mk(5, 'PETG', '', '#2040e0', 900, 24)]
    posts = []
    def spools(route):
        if route.request.method == 'GET':
            return route.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, spools=sp, slots={}, ledger=[], asks=[])))
        posts.append(route.request.post_data_json); route.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True)))
    page.route(re.compile(r'/slicer-api/spools$'), spools)
    # 058 (render M aprobado): Precios es una pestaña con grupos por tipo y marca; el KPI «sin precio» lleva a ella.
    page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=15000); page.wait_for_timeout(500)
    aviso = page.locator('[data-goto-prices]').inner_text(); page.locator('[data-goto-prices]').click(); page.wait_for_selector('#spool-prices', timeout=5000); page.wait_for_timeout(300)
    s = page.evaluate("""() => ({filas: document.querySelectorAll('#spool-prices [data-price-row]').length, sin: document.querySelectorAll('#spool-prices tr.miss').length, tab: document.querySelector('.sp-tabs [data-sp-tab=precios]').innerText})""")
    ok('«sin precio» lleva a Precios; ahí las que no tienen precio van marcadas', '2' in aviso and s['filas'] >= 3 and s['sin'] >= 1 and '2' in s['tab'], aviso=aviso, **s)
    page.screenshot(path=str(OUT / 'e2e_056_precios.png'))
    inp = page.locator('[data-spool-price="s2"]'); inp.fill('19.5'); inp.press('Tab'); page.wait_for_timeout(700)
    fila = page.evaluate("() => { const r = document.querySelector('[data-price-row=\"s2\"]'); return {miss: r.classList.contains('miss'), kg: r.querySelector('[data-price-kg]').innerText, st: r.querySelector('[data-price-state]').innerText} }")
    ok('al salir de la casilla se guarda el precio (y se puede corregir)', posts and posts[-1] == {'action': 'save', 'id': 's2', 'price': 19.5} and not fila['miss'] and '19' in fila['kg'] and 'guardado' in fila['st'], post=posts[-1:], **fila)
    inp.fill('21'); inp.press('Enter'); page.wait_for_timeout(600)
    ok('corregir un precio vuelve a guardarlo', posts[-1] == {'action': 'save', 'id': 's2', 'price': 21})

    # 10) Costos: el trabajo abierto resalta
    A = page.evaluate("() => printers()[0].id")
    def hist(body, url):
        if 'kind=month' not in url:
            fil = [dict(slot=3, grams=19.2, estimated=False, color='#111111', material='PLA', perGram=None, cost=None, spool=dict(number=15, brand='Generic', material='PLA', finish='', name=''))]
            body['prints'] = [dict(id=f'r{i}', name=n, file=n, status='completed', at=now_ms - i * 3600000, hours=.7, grams=19.2, total=.11, recalculated=False,
                                   breakdown=dict(filament=0, wear=.09, power=.01, maintenance=0, parts=0), unpriced=1, filament=fil) for i, n in enumerate(['Porta celular NFC U1', 'Llavero volley coach', 'Aro 5mm'])]
        return body
    json_route(page, re.compile(r'/slicer-api/costs-history'), hist)
    page.locator('#nav [data-page="costos"]').click(); page.wait_for_selector('[data-hist-open]', timeout=20000); page.wait_for_timeout(600)
    page.locator('[data-hist-open="r0"]').click(); page.wait_for_selector('.hist-det', timeout=5000); page.wait_for_timeout(400)
    c = page.evaluate("""() => { const t = document.querySelector('.hist-table'), d = document.querySelector('.hist-det-in'), cs = getComputedStyle(d), other = document.querySelector('.hist-row:not(.open) td');
        return {tabla: t.classList.contains('has-open'), borde: cs.borderLeftWidth, sombra: cs.boxShadow !== 'none', otras: Number(getComputedStyle(other).opacity), cerrar: !!d.querySelector('[data-hist-close]')} }""")
    ok('el trabajo abierto forma un bloque resaltado (borde, sombra) y el resto se atenúa', c['tabla'] and c['borde'] == '2px' and c['sombra'] and c['otras'] < .7 and c['cerrar'], **c)
    page.locator('.hist-det').scroll_into_view_if_needed(); page.screenshot(path=str(OUT / 'e2e_056_costos.png'))
    page.locator('[data-hist-close]').click(); page.wait_for_timeout(400)
    ok('«▴ Cerrar» lo pliega', page.locator('.hist-det').count() == 0)
    page.locator('[data-hist-open="r0"]').click(); page.wait_for_selector('.hist-det [data-goto-prices]', timeout=5000)
    page.locator('.hist-det [data-goto-prices]').first.click(); page.wait_for_selector('#spool-prices', timeout=15000); page.wait_for_timeout(900)
    ok('«sin precio» en Costos lleva a los precios de Bobinas', page.evaluate("() => state.page") == 'bobinas')

    # 6) Slot reportado y 5) animación más grande, en el Monitor (funciones inyectadas; datos de ejemplo)
    page.evaluate("() => go('monitor')"); page.wait_for_timeout(2500)
    fr = None
    if True:
        for f in page.frames:
            try:
                if f.evaluate("() => !!window.ImaquinaSeguimiento"): fr = f; break
            except Exception: pass
    if fr:
        sl = fr.evaluate("""() => { const f = ImaquinaSeguimiento.reportedSlot; return [
            f({status: 'printing', u1Native: {activePhysical: 2, headStates: []}, toolHeadMap: {'0':0,'1':1,'2':2,'3':3}}),
            f({status: 'printing', u1Native: {activePhysical: null, headStates: [{index:0,active:false,parked:true},{index:1,active:true,parked:false}]}}),
            f({status: 'printing', activeTool: 0}), f({status: 'printing', activeSlot: 4}), f({status: 'idle', activeTool: 1})] }""")
        ok('slot reportado: se deduce del cabezal activo que informa la impresora', sl == [3, 2, 1, 4, None], slots=sl)
        css = fr.evaluate("() => document.getElementById('imaquina-seguimiento')?.textContent || ''")
        ok('bajo la animación ya no va «Actividad en tiempo real» y la animación crece', 'machine-activity-panel{display:none' in css and 'model-status{display:none' in css)
    else:
        ok('Monitor cargado con su inyección', False)

    # Idiomas
    page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_selector('#spool-prices', timeout=15000)
    for lang in ('en', 'fr'):
        page.evaluate("l => ImaquinaSetup.setLanguage(l)", lang); page.wait_for_timeout(1500)
        txt = page.evaluate("() => document.querySelector('#spool-prices').innerText")
        quedan = [w for w in ('Precios de las bobinas', 'sin precio', 'Bobina', 'Peso', 'Por kg', 'Bobinas con precio', 'Valor del filamento', 'Precio medio') if w in txt]
        ok(f'Precios en {lang}: sin textos en español', not quedan, quedan=quedan)
    page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
    e = errores(page); ok('consola sin errores', not e, errores=e[:3])
    b.close()
print(f'{sum(R)}/{len(R)} correctas')
