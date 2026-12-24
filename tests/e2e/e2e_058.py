"""058: cama vacía al abrir, sin desplegable de piezas, nombres de color, consumo con el nombre original,
«Es otra bobina», inventario (unificar/eliminar/precios por grupo) y «Añadir…» del clic derecho.
Solo el navegador de pruebas y el servidor de sandbox; no se envía nada a impresoras."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, pestana, errores, OUT, FIX
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

SOLO = sys.argv[1:]
TEXTOS = '''() => { const out=new Set(); const root=document.querySelector('#main, main, body'); const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  for(let n=w.nextNode();n;n=w.nextNode()){const e=n.parentElement;if(!e||e.closest('script,style,[data-no-translate],[data-user-content],textarea,#nav,.printer-strip')||!e.checkVisibility())continue;const t=n.nodeValue.replace(/\\s+/g,' ').trim();if(t)out.add(t)}
  for(const e of document.querySelectorAll('[placeholder],[title],[aria-label]'))if(e.checkVisibility()&&!e.closest('[data-no-translate],[data-user-content]'))for(const a of ['placeholder','title','aria-label'])if(e.getAttribute(a))out.add(e.getAttribute(a));
  return [...out] }'''
CLAVES = set(json.load(open(comun.ROOT / 'web' / 'idiomas.json', encoding='utf-8-sig'))) if hasattr(comun, 'ROOT') else set(json.load(open(__import__('pathlib').Path(__file__).resolve().parents[2] / 'web' / 'idiomas.json', encoding='utf-8-sig')))
_ESW = re.compile(r"[ñ¿¡]|\b(los|las|del|una|para|con|sin|por|que|esta|pieza|bobina|bobinas|Añadir|Cargar|Cubo|Rango|Relleno|Patrón|Paredes|Desde|Hasta|Tamaño|Precios|Consumo|Inventario|Marca|Restante|Ranura|Restablecer|Eliminar|Todas|Agrupar)\b")
_DIC = json.load(open(__import__('pathlib').Path(__file__).resolve().parents[2] / 'web' / 'idiomas.json', encoding='utf-8-sig'))
class _Es:
    lang = 'en'
    @classmethod
    def search(cls, t): return (t in _DIC and _DIC[t].get(cls.lang) != t) or (cls.lang == 'en' and _ESW.search(t)) or any(c in t for c in 'ñ¿¡')
ES = _Es()
def parte(n): return not SOLO or n in SOLO

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950)); page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
    if parte('cama'):
        page.wait_for_function("() => document.querySelector('.stage.empty-bed')", timeout=15000)
        info = page.evaluate("() => ({chip: document.querySelector('#empty-bed-chip')?.innerText, sel: state.selected, bed: state.emptyBed?.machine?.bed, hint: document.querySelector('#stage-empty')?.innerText, renderer: document.querySelector('#model-preview')?.dataset.renderer})")
        ok('al abrir sin proyecto se ve la cama vacía de la impresora elegida con su tamaño', info['bed'] and 'mm' in (info['chip'] or ''), **info)
        page.screenshot(path=str(OUT / 'e2e_058_cama.png'))
        otras = page.evaluate("() => printers().filter(p => p.id !== state.selected).map(p => p.id)")
        if otras:
            antes = info['chip']
            page.evaluate("id => { state.selected = id; render(); }", otras[0])
            page.wait_for_function("c => document.querySelector('#empty-bed-chip')?.innerText && document.querySelector('#empty-bed-chip').innerText !== c", arg=antes, timeout=15000)
            ok('al cambiar de impresora cambia la cama', True, chip=page.evaluate("() => document.querySelector('#empty-bed-chip').innerText"))
            page.screenshot(path=str(OUT / 'e2e_058_cama2.png'))
    if parte('inventario'):
        # Bobinas de prueba creadas por la propia interfaz (y borradas al final); el sandbox no tiene impresoras reales.
        api = "p => api('/slicer-api/spools', p)"
        datos = [dict(material='PLA', brand='Generic', color='#ffffff', remaining=820), dict(material='PLA', brand='Generic', color='#fefefe', remaining=350),
                 dict(material='PLA', brand='Generic', color='#ffffff', remaining=1000), dict(material='PLA', brand='Generic', color='#151515', remaining=470, price=18),
                 dict(material='PLA', brand='Generic', color='#e4435c', remaining=96), dict(material='PLA', brand='Generic', color='#6f60b8', remaining=700),
                 dict(material='PLA', brand='eSun', color='#000080', remaining=1000), dict(material='PLA', finish='Silk', brand='Sunlu', color='#c9a227', remaining=900, price=24),
                 dict(material='PLA', finish='Silk', brand='Sunlu', color='#b87333', remaining=510, price=24), dict(material='PETG', brand='Generic', color='#2dd4bf', remaining=900),
                 dict(material='TPU', brand='Sunlu', color='#ff6a13', remaining=60), dict(material='PLA', brand='Generic', color='#808000', remaining=640)]
        ids = [page.evaluate(api, dict(d, action='save', separate=True, initial=1000))['id'] for d in datos]
        try:
            page.route('**/slicer-api/spools', lambda route: route.fulfill(json=_con_consumo(route)) if route.request.method == 'GET' else route.continue_())
            def _con_consumo(route):
                r = route.fetch(); d = r.json(); now = int(page.evaluate('Date.now()'))
                d['ledger'] = [dict(key='L1', printer='printer-test-u1', slot=1, spool=ids[5], name='Imaquina_6a2b73d70541.gcode', title='Llavero uñas seguras · Placa 1', at=now, grams=2.8, status='completed'),
                               dict(key='L2', printer='printer-test-u1', slot=2, spool=ids[3], name='Starship.gcode', at=now - 5000, grams=282.2, status='completed'),
                               dict(key='L3', printer='printer-test-u1', slot=3, spool='borrada', name='viejo.gcode', at=now - 9000, grams=12, status='completed', gone=dict(number=99, label='PLA Generic', color='#ff0000'))] + d.get('ledger', [])
                return d
            page.locator('#nav button[data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=15000); page.wait_for_timeout(600)
            info = page.evaluate("""() => ({tabs: [...document.querySelectorAll('.sp-tabs [data-sp-tab]')].map(b => b.dataset.spTab), kpis: document.querySelectorAll('.sp-kpi').length,
                groups: [...document.querySelectorAll('.sp-pane .sp-group')].map(g => ({t: g.querySelector('.sp-ghead b')?.innerText, open: g.classList.contains('open'), n: g.querySelectorAll('.sp-card').length})),
                twins: document.querySelector('.sp-twins')?.innerText || '', names: [...document.querySelectorAll('.sp-card .sp-title')].map(x => x.innerText)})""")
            ok('Bobinas: resumen arriba y cuatro pestañas (Inventario, En las impresoras, Precios, Consumo)', info['tabs'] == ['inv', 'imp', 'precios', 'consumo'] and info['kpis'] == 5, tabs=info['tabs'])
            ok('inventario en grupos plegables por tipo (los dos primeros abiertos)', len(info['groups']) >= 4 and info['groups'][0]['open'] and not info['groups'][-1]['open'], grupos=info['groups'])
            ok('nombre del color automático con gamas de fabricante (marino, oliva, lavanda, rosa coral)', all(n in info['names'] for n in ('Azul marino', 'Verde oliva', 'Lavanda', 'Rosa coral')), nombres=info['names'])
            ok('aviso de bobinas que parecen la misma (las 3 blancas Generic)', '3' in info['twins'] and 'misma' in info['twins'], aviso=info['twins'][:120])
            page.screenshot(path=str(OUT / 'e2e_058_inventario.png'), full_page=True)
            # Plegar y desplegar un grupo
            page.locator('.sp-pane .sp-group .sp-ghead').first.click(); page.wait_for_timeout(200)
            ok('un grupo se pliega con un clic', not page.evaluate("() => document.querySelector('.sp-pane .sp-group').classList.contains('open')"))
            page.locator('.sp-pane .sp-group .sp-ghead').first.click(); page.wait_for_timeout(200)
            # Filtros y búsqueda
            page.locator('[data-sp-mat="PETG"]').click(); page.wait_for_timeout(200)
            ok('filtro por material', page.locator('.sp-card').count() == 1)
            page.locator('[data-sp-mat=""]').click(); page.fill('#spool-filter', 'marino'); page.wait_for_timeout(300)
            ok('búsqueda por el nombre del color', page.locator('.sp-card').count() == 1 and page.locator('#spool-filter').evaluate('e => document.activeElement === e'))
            page.fill('#spool-filter', ''); page.wait_for_timeout(300)
            # Menú ⋯
            page.locator(f'.sp-card[data-spool="{ids[5]}"] .sp-more').click(); page.wait_for_timeout(200)
            menu = page.evaluate("() => [...document.querySelectorAll('.sp-menu button')].map(b => b.innerText)")
            ok('menú ⋯ con Editar, Pesar, Poner en impresora, Unificar, Archivar y Eliminar', len(menu) >= 7 and any('Unificar' in m for m in menu) and any('Eliminar' in m for m in menu), menu=menu)
            page.screenshot(path=str(OUT / 'e2e_058_menu_bobina.png'))
            page.keyboard.press('Escape')
            # Unificar las blancas desde el aviso
            page.locator('[data-merge-twins]').click(); page.wait_for_selector('#merge-form')
            dlg = page.evaluate("() => ({rows: document.querySelectorAll('#merge-form .mg-row').length, joined: document.querySelectorAll('#merge-form [data-join]:checked').length, btn: document.querySelector('#merge-go').innerText})")
            ok('Unificar: elegir con cuál quedarse y cuáles unir', dlg['rows'] == 3 and dlg['joined'] == 2 and '3' in dlg['btn'], **dlg)
            page.screenshot(path=str(OUT / 'e2e_058_unificar.png'))
            page.locator('#merge-form [name=remaining]').fill('820'); page.locator('#merge-go').click(); page.wait_for_timeout(800)
            quedan = page.evaluate("ids => ids.filter(id => document.querySelector(`.sp-card[data-spool=\"${id}\"]`)).length", ids[:3])
            ok('tras unificar queda una sola bobina blanca y desaparece el aviso', quedan == 1 and not page.locator('.sp-twins').count(), quedan=quedan)
            # Eliminar con confirmación
            page.locator(f'.sp-card[data-spool="{ids[11]}"] .sp-more').click(); page.locator('.sp-menu [data-spool-delete]').click(); page.wait_for_selector('[data-del-go]')
            ok('Eliminar pide confirmación y ofrece Archivar', page.locator('[data-del-archive]').count() == 1 and 'Costos' in page.locator('#modal-body').inner_text())
            page.screenshot(path=str(OUT / 'e2e_058_eliminar.png'))
            page.locator('[data-del-go]').click(); page.wait_for_timeout(800)
            ok('la bobina eliminada ya no está', not page.locator(f'.sp-card[data-spool="{ids[11]}"]').count())
            # Precios por grupo
            page.locator('[data-sp-tab="precios"]').click(); page.wait_for_timeout(400)
            pg = page.evaluate("() => ({groups: document.querySelectorAll('.sp-pgroup').length, open: document.querySelectorAll('.sp-pgroup.open').length, rows: document.querySelectorAll('.sp-pgroup.open tbody tr').length, more: document.querySelector('[data-price-all]')?.innerText || ''})")
            ok('Precios: grupos por tipo y marca, uno abierto, 3 filas y «ver todas»', pg['groups'] >= 4 and pg['open'] == 1 and pg['rows'] == 3 and 'más' in pg['more'], **pg)
            page.screenshot(path=str(OUT / 'e2e_058_precios.png'), full_page=True)
            k = page.locator('.sp-pgroup.open [data-group-price]').get_attribute('data-group-price')
            page.locator('.sp-pgroup.open [data-group-price]').fill('19.5'); page.locator('.sp-pgroup.open [data-group-apply]').click(); page.wait_for_timeout(1500)
            sin = page.evaluate("k => api('/slicer-api/spools').then(d => d.spools.filter(s => !s.archived && (s.category || '') !== null && ((s.material || '') + '|' + (s.brand || '')) && !(s.price > 0) && s.brand === 'Generic' && s.material === 'PLA' && !s.finish).length)", k)
            ok('«Mismo precio para todas» pone el precio a las que no tenían', sin == 0, grupo=k, sin_precio=sin)
            # Consumo con nombre original
            page.locator('[data-sp-tab="consumo"]').click(); page.wait_for_timeout(400)
            if not page.locator('.led-table').count():
                page.locator('.led-head').first.click(); page.wait_for_timeout(300)
            cons = page.locator('.spool-ledger').inner_text()
            ok('Consumo muestra el nombre original del archivo, no «Imaquina_…»', 'Llavero uñas seguras · Placa 1' in cons and 'Imaquina_6a2b' not in cons and '(eliminada)' in cons, extracto=cons[:300])
            page.screenshot(path=str(OUT / 'e2e_058_consumo.png'), full_page=True)
            for lang in ('en', 'fr'):
                page.evaluate("l => ImaquinaSetup.setLanguage(l)", lang); page.wait_for_timeout(1200); quedan = set(); _Es.lang = lang
                for tab in ('inv', 'imp', 'precios', 'consumo'):
                    pest = page.locator(f'.sp-tabs [data-sp-tab="{tab}"]').first
                    if pest.count(): pest.click(); page.wait_for_timeout(500)
                    quedan |= {t for t in page.evaluate(TEXTOS) if ES.search(t)}
                    if tab == 'inv' and lang == 'en': page.screenshot(path=str(OUT / 'e2e_058_inventario_en.png'))
                ok(f'Bobinas traducido ({lang})', not quedan, en_espanol=sorted(quedan)[:25])
            page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
        finally:
            page.unroute('**/slicer-api/spools')
            page.evaluate("async ids => { const d = await api('/slicer-api/spools'); for (const s of d.spools.filter(s => ids.includes(s.id))) await api('/slicer-api/spools', {action: 'delete', id: s.id}) }", ids)
    if parte('pregunta'):
        api = "p => api('/slicer-api/spools', p)"
        sid = page.evaluate(api, dict(action='save', material='PLA', brand='Generic', color='#2040e0', separate=True, initial=1000, remaining=1000))['id']
        enviado = []
        def avisos(route):
            r = route.fetch(); d = r.json(); d.update(asks=[dict(key='printer-test-u1|1', spool=sid, previous=None, at=1, made=True)]); route.fulfill(response=r, json=d)
        def respuesta(route):
            d = route.request.post_data_json or {}
            if route.request.method == 'POST' and d.get('action') == 'answer':
                enviado.append(d); route.fulfill(json=dict(ok=True, spool='x')); return
            route.fallback()
        page.route('**/slicer-api/notices*', avisos); page.route('**/slicer-api/spools', respuesta)
        try:
            page.wait_for_selector('#spool-question', timeout=15000)
            ok('la pregunta ofrece «Es otra bobina…»', page.locator('#spool-question [data-q-other]').count() == 1)
            page.locator('#spool-question [data-q-other]').click(); page.wait_for_timeout(200)
            f = page.locator('#spool-question .q-other')
            f.locator('[name=material]').select_option('PETG'); f.locator('[name=brand]').fill('eSun')
            f.locator('[name=color]').evaluate("e => { e.value = '#000080'; e.dispatchEvent(new Event('input', {bubbles: true})) }")
            ok('el nombre del color sale solo (azul marino) y se puede cambiar', f.locator('[name=name]').get_attribute('placeholder') == 'Azul marino')
            f.locator('[name=remaining]').fill('750')
            page.screenshot(path=str(OUT / 'e2e_058_es_otra.png'))
            f.locator('button.primary').click(); page.wait_for_timeout(800)
            d = enviado[0] if enviado else {}
            ok('«Guardar y usar en la Ranura 1» envía la bobina nueva con sus datos', d.get('spool') == 'other' and d.get('key') == 'printer-test-u1|1' and (d.get('data') or {}).get('material') == 'PETG' and d['data'].get('color') == '#000080' and d['data'].get('remaining') == 750, enviado=d)
        finally:
            page.unroute('**/slicer-api/notices*'); page.unroute('**/slicer-api/spools')
            page.evaluate(api, dict(action='delete', id=sid))
    if parte('anadir'):
        import e2e_motor
        cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_timeout(800)
        ok('ya no está el desplegable «Selecciona un objeto»', page.locator('#object-choice').count() == 0)
        k = page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")
        page.evaluate("k => window.ImaquinaEditor.select([k])", k); page.wait_for_timeout(300)
        c = page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]", k)
        page.mouse.click(c[0], c[1], button='right'); page.wait_for_selector('.ctx-menu')
        menu = page.evaluate("() => ({fly: [...document.querySelectorAll('.ctx-menu .ctx-fly-btn')].map(b => b.innerText.replace('›', '').trim()), rango: !!document.querySelector('.ctx-menu [data-ctx=height-range]')})")
        ok('clic derecho: Añadir pieza, negativa, modificador, bloqueo, forzado y rango de altura', len(menu['fly']) == 5 and menu['rango'], **menu)
        page.locator('.ctx-menu .ctx-fly').nth(2).hover(); page.wait_for_timeout(200)
        formas = page.evaluate("() => [...document.querySelectorAll('.ctx-menu .ctx-fly')[2].querySelectorAll('.ctx-flyout button')].filter(b => b.checkVisibility()).map(b => b.innerText)")
        ok('cada «Añadir…» abre: Cargar archivo, Cubo, Cilindro, Esfera, Cono, Losa (y en 059 Texto y SVG…)', formas == ['Cargar archivo…', 'Cubo', 'Cilindro', 'Esfera', 'Cono', 'Losa', 'Texto', 'SVG…'], formas=formas)
        page.screenshot(path=str(OUT / 'e2e_058_menu_anadir.png'))
        page.locator('.ctx-menu [data-ctx-arg="modifier_part:cube"]').click(); page.wait_for_timeout(800)
        st = page.evaluate("() => ({added: state.form.addedParts, parts: window.ImaquinaEditor.instanceList()[0].base.parts.map(p => [p.id, p.role]), panel: document.querySelector('#added-panel')?.dataset.kind})")
        ok('la vista 3D sigue dibujando después de añadir', not page.evaluate("() => state.prepareError"), error=page.evaluate("() => state.prepareError"))
        ok('se añade el modificador al objeto, se ve en sus partes y abre sus ajustes', len(st['added']) == 1 and any(r == 'modifier_part' for _, r in st['parts']) and st['panel'] == 'modifier_part', **st)
        page.locator('#added-panel [name=infill]').fill('80'); page.keyboard.press('Tab'); page.wait_for_timeout(300)
        page.locator('#added-panel [name=pattern]').select_option('gyroid'); page.wait_for_timeout(300)
        aj = page.evaluate("() => state.form.addedParts[0].settings")
        ok('ajustes del modificador guardados (relleno 80 %, giroide)', aj == {'infill': 80, 'pattern': 'gyroid'}, ajustes=aj)
        page.evaluate("() => { document.querySelector('#object-tree [data-tree-toggle]')?.getAttribute('aria-expanded') === 'false' && document.querySelector('#object-tree [data-tree-toggle]').click() }"); page.wait_for_timeout(400)
        page.screenshot(path=str(OUT / 'e2e_058_modificador.png'))
        inst = "() => window.ImaquinaEditor.instanceList()[0]"
        page.evaluate(f"() => window.ImaquinaAnadir.add(({inst})(), 'negative_part:cylinder')"); page.wait_for_timeout(500)
        page.evaluate(f"() => window.ImaquinaAnadir.add(({inst})(), 'support_blocker:sphere')"); page.wait_for_timeout(500)
        ok('bloqueo de soportes avisa que necesita los soportes activados', 'soportes' in page.locator('#added-panel').inner_text())
        with page.expect_file_chooser() as fc:
            page.evaluate(f"() => window.ImaquinaAnadir.add(({inst})(), 'normal_part:file')")
        fc.value.set_files(str(FIX / 'Tres_cuerpos_028.stl'))
        page.wait_for_function("() => (state.form.addedParts || []).some(s => s.shape === 'file') && window.ImaquinaEditor.instanceList()[0].base.parts.some(p => p.added && p.name === 'Tres_cuerpos_028')", timeout=60000)
        fp = page.evaluate("() => { const s = state.form.addedParts.find(s => s.shape === 'file'); return {size: s.size, file: s.file.replace(/\\\\/g, '/').split('/').slice(-3).join('/'), err: state.prepareError} }")
        ok('«Añadir pieza › Cargar archivo…» sube el archivo y lo agrega como parte del objeto', 'piezas/' in fp['file'] and not fp['err'], **fp)
        ok('el archivo de la pieza no aparece en Proyectos recientes', not page.evaluate("() => (state.slicer.projects || []).some(p => /piezas/.test(String(p.path)))"))
        page.evaluate(f"() => window.ImaquinaAnadir.addRange(({inst})())"); page.wait_for_timeout(500)
        rng = page.evaluate("k => state.form.heightRanges[k]", k)
        page.locator('#added-panel [data-range="0"] [name=layer_height]').fill('0.12'); page.keyboard.press('Tab'); page.wait_for_timeout(300)
        rng = page.evaluate("k => state.form.heightRanges[k]", k)
        ok('rango de altura con su altura de capa', len(rng) == 1 and rng[0]['layer_height'] == 0.12 and rng[0]['to'] > rng[0]['from'], rango=rng)
        page.screenshot(path=str(OUT / 'e2e_058_rango.png'))
        n0 = page.evaluate("() => state.form.addedParts.length"); hist = page.evaluate("() => window.ImaquinaEditor.historyState()")
        page.evaluate("() => window.ImaquinaEditor.undo()"); page.wait_for_timeout(300)
        und = page.evaluate("k => [state.form.addedParts?.length || 0, (state.form.heightRanges || {})[k]?.[0]?.layer_height ?? null]", k)
        page.evaluate("() => window.ImaquinaEditor.redo()"); page.wait_for_timeout(300)
        red = page.evaluate("k => (state.form.heightRanges || {})[k]?.[0]?.layer_height ?? null", k)
        page.evaluate("() => ImaquinaSetup.setLanguage('en')"); _Es.lang = 'en'
        page.wait_for_function("() => /Slice/.test(document.querySelector('[data-action=integrated-slice]')?.innerText || '')", timeout=15000); page.wait_for_timeout(500)
        page.evaluate("k => window.ImaquinaEditor.select([k])", k); c = page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]", k)
        page.mouse.click(c[0], c[1], button='right'); page.wait_for_selector('.ctx-menu'); page.locator('.ctx-menu .ctx-fly').nth(0).hover(); page.wait_for_timeout(200)
        quedan = {t for t in page.evaluate(TEXTOS) if ES.search(t)}; page.screenshot(path=str(OUT / 'e2e_058_menu_en.png')); page.keyboard.press('Escape')
        ok('clic derecho «Añadir…» y panel traducidos al inglés', not quedan, en_espanol=sorted(quedan)[:25])
        page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
        ok('Deshacer y Rehacer funcionan con lo añadido', und[1] is None and red == 0.12 and n0 == 4, deshacer=und, rehacer=red, historial=hist)
        job, err = e2e_motor.laminar(page)
        ok('se lamina con el motor real con las partes añadidas y el rango', job and job['status'] == 'completed', job=job, error=err)
        if job and job['status'] == 'completed':
            txt = e2e_motor.gcode(page, job['id'])
            alturas = re.findall(r'^;\s*(?:HEIGHT|LAYER_HEIGHT)[:=]\s*([0-9.]+)', txt, re.M)
            finas = sum(1 for h in alturas if abs(float(h) - 0.12) < .005)
            ok('en el G-code hay capas de 0,12 mm en el rango y el resto con la altura del perfil', finas > 3 and len(set(round(float(h), 2) for h in alturas)) >= 2, capas_012=finas, total=len(alturas), distintas=sorted(set(round(float(h), 2) for h in alturas))[:8])
    ok('sin errores en la consola', not errores(page), errores=errores(page)[:5])
    b.close()

(OUT / 'e2e_058.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(sum(r['ok'] for r in R), '/', len(R))
