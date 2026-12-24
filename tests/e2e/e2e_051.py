"""051: «Guardar como» con la ventana de Windows (simulada en el navegador), pausas al instante con clic derecho en la
barra de capas (guardadas en segundo plano, sin releer el G-code), número de capa y altura en la barra, y el tema
«Estudio» (módulos arriba, franja de impresoras, gris suave). Sandbox: no se envía nada a ninguna impresora."""
import json, sys, time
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

def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    nuevos = [j for j in page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)") if j not in antes]
    estado = None
    for _ in range(900):
        if not nuevos: break
        estado = page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.status }", nuevos[0])
        if estado != 'running': break
        time.sleep(1)
    return (nuevos[0] if nuevos else None), estado

def menu_en(page, y_frac=None, marker=None):
    if marker: box = page.locator(f'[data-pause-marker="{marker}"]').bounding_box()
    else: box = page.locator('.lam-layers .layer-range').bounding_box()
    x = box['x'] + box['width'] / 2; y = box['y'] + box['height'] * (y_frac if y_frac is not None else .5)
    page.mouse.click(x, y, button='right'); page.wait_for_timeout(250)
    return page.evaluate("() => [...document.querySelectorAll('#layer-menu [data-layer-menu]')].map(b => [b.dataset.layerMenu, b.innerText])")

with sync_playwright() as p:
    comun.FIX = USUARIO.parent
    b, page = abrir(p, viewport=(1480, 950))
    # 1) Tema «Estudio»
    page.wait_for_function("() => printers().length > 0 && document.querySelectorAll('.fleet-strip [data-strip-printer]').length === printers().length", timeout=15000)
    t = page.evaluate("""() => { const nav=[...document.querySelectorAll('#nav button')], act=document.querySelector('.sidebar .header-actions');
      const right=Math.max(...nav.map(n=>n.getBoundingClientRect().right)), left=act?.getBoundingClientRect().left;
      return {light: document.body.classList.contains('light'), acciones: !!act, nav: nav.length, solapa: act ? right > left + 1 : true,
        visibles: nav.filter(n=>{const r=n.getBoundingClientRect(); return r.width>20 && r.right<=innerWidth}).length,
        franja: document.querySelectorAll('.fleet-strip [data-strip-printer]').length, impresoras: printers().length,
        fondo: getComputedStyle(document.body).backgroundColor} }""")
    ok('053: solo modo oscuro (el claro se retiró a petición del usuario), fondo oscuro', not t['light'] and t['fondo'] not in ('rgb(255, 255, 255)',), **t)
    ok('módulos arriba: los 8 visibles y sin taparse con los controles (ventana de 1480 px)', t['acciones'] and t['nav'] == 8 and t['visibles'] == 8 and not t['solapa'], **t)
    ok('franja de impresoras con todas las registradas', t['franja'] == t['impresoras'] and t['impresoras'] > 0, **t)
    ok('053: sin botón de contraste; aunque se pida el claro, queda oscuro', page.locator('#top-theme').count() == 0 and page.evaluate("() => { ImaquinaBarra.theme(true); return !document.body.classList.contains('light') }"))
    page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_timeout(1200); comun.bobinas_pestana(page, 'imp')  # 058: ranuras en «En las impresoras»
    bands = page.evaluate("() => [...document.querySelectorAll('.spool-machine')].map(s => ({nombre: s.querySelector('.spool-printer')?.innerText, ranuras: s.querySelectorAll('.spool-slots > *').length, fondo: getComputedStyle(s.querySelector('.spool-printer')).backgroundColor}))")
    ok('Bobinas: cada impresora enmarcada con su nombre en una banda', len(bands) == t['impresoras'] and all(x['ranuras'] and x['fondo'] != 'rgba(0, 0, 0, 0)' for x in bands), bandas=bands[:3])
    page.locator('#nav [data-monitor-view="dashboard"]').click(); page.wait_for_timeout(4500)
    m = page.evaluate("() => { const d = monitorDoc(); const t = d?.querySelector('.home-machine-title'); return {estilo: !!d?.getElementById('imaquina-tema-051'), claro: d?.body.classList.contains('light'), banda: t ? getComputedStyle(t).backgroundColor : null} }")
    ok('Monitor (Impresoras): mismo tema (oscuro) y nombre de cada impresora en banda', m['estilo'] and not m['claro'] and m['banda'] not in (None, 'rgba(0, 0, 0, 0)'), **m)
    page.locator('#nav [data-page="preparar"]').click(); page.wait_for_timeout(800)
    if USUARIO.exists():
        cargar(page, USUARIO.name, placa='4')
        # 3) Laminar y probar la barra de capas
        job, estado = laminar(page)
        ok('lamina la placa 4', job and estado == 'completed', estado=estado)
        if job and estado == 'completed':
            page.evaluate("async id => { await loadJobLayers(id) }", job); page.wait_for_timeout(1500)
            if not page.evaluate("() => state.stageFull"): page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
            if page.evaluate("() => state.view") != 'layers': page.locator('[data-action="view-layers"]').click(); page.wait_for_timeout(800)
            page.evaluate("async () => { if ((state.layers.pauses || []).length) await savePauseLayers([]) }")  # mismo laminado que una prueba anterior
            th = page.evaluate("() => ({texto: document.getElementById('layer-thumb')?.innerText.replace(/\\s+/g,' '), capa: state.layer+1, z: Number(state.layers.layers[state.layer].z).toFixed(2), total: state.layers.layers.length})")
            ok('la barra de capas muestra el número de capa y la altura junto al deslizador', th['texto'] and th['texto'].startswith(str(th['capa'])) and th['z'] in th['texto'], **th)
            items = menu_en(page, .5)
            capa = page.evaluate("() => state.layer + 1")
            ok('clic derecho en la barra: menú con «Añadir pausa» en esa capa', any(a == 'add' and f'capa {capa}' in txt for a, txt in items), items=items, capa=capa)
            t0 = time.time(); page.locator('#layer-menu [data-layer-menu="add"]').click()
            page.wait_for_selector(f'[data-pause-marker="{capa}"]', timeout=3000); vis = time.time() - t0
            page.wait_for_function("() => !state.pauseSaving", timeout=120000, polling=100); guardado = time.time() - t0
            srv = page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.pauses }", job)
            gtxt = page.evaluate("async id => (await fetch('/slicer-api/artifact?job=' + id + '&kind=gcode', {cache: 'no-store'})).text()", job)
            ok('la pausa aparece al instante (menos de 1 s) y se guarda en segundo plano', vis < 1.0 and f'IMAQUINA_PAUSE_BEGIN LAYER={capa} ' in gtxt, visible_s=round(vis, 2), guardado_s=round(guardado, 1), servidor=srv)
            ok('la pausa se guarda en menos de 8 s (antes 15-55 s)', guardado < 8, guardado_s=round(guardado, 1))
            ok('el G-code tiene la pausa antes de esa capa', f'IMAQUINA_PAUSE_BEGIN LAYER={capa} ' in gtxt)
            items = menu_en(page, marker=capa)
            t0 = time.time(); page.locator('#layer-menu [data-layer-menu="remove"]').click()
            page.wait_for_function(f"() => !document.querySelector('[data-pause-marker=\"{capa}\"]')", timeout=3000); vis = time.time() - t0
            page.wait_for_function("() => !state.pauseSaving", timeout=120000, polling=100); guardado = time.time() - t0
            srv = page.evaluate("async id => (await fetch('/slicer-api/artifact?job=' + id + '&kind=gcode', {cache: 'no-store'})).text()", job).count('IMAQUINA_PAUSE_BEGIN')
            ok('clic derecho en la marca: quitar la pausa también es inmediato y se guarda', ['remove'] == [a for a, _ in items][:1] and vis < 1.0 and srv == 0 and guardado < 8, items=items, visible_s=round(vis, 2), guardado_s=round(guardado, 1), servidor=srv)
            # Varias pausas seguidas: se guardan en orden y queda la última lista.
            for f in (.3, .6):
                menu_en(page, f); page.locator('#layer-menu [data-layer-menu="add"]').click(); page.wait_for_timeout(150)
            page.wait_for_function("() => !state.pauseSaving", timeout=120000, polling=100)
            fin = page.evaluate("async id => { const local = [...state.layers.pauses]; const t = await (await fetch('/slicer-api/artifact?job=' + id + '&kind=gcode', {cache: 'no-store'})).text(); return {local, servidor: [...t.matchAll(/IMAQUINA_PAUSE_BEGIN LAYER=(\\d+) /g)].map(m => Number(m[1]))} }", job)
            ok('dos pausas seguidas: quedan las dos, igual en pantalla y en el archivo', len(fin['local']) == 2 and fin['local'] == fin['servidor'], **fin)
            # La vista de capas reutiliza los recorridos: volver a abrirla no relee el G-code.
            t0 = time.time(); page.evaluate("async id => { state.layerRequest++; await loadJobLayers(id) }", job); recarga = time.time() - t0
            ok('volver a abrir las capas tras la pausa es rápido (vista reutilizada)', recarga < 6 and page.evaluate("() => state.layers.pauses.length") == 2, recarga_s=round(recarga, 1))
            page.locator('.lam-layers').screenshot(path=str(OUT / 'e2e_051_barra.png'))
            menu_en(page, .5); ok('Escape cierra el menú', page.keyboard.press('Escape') or page.locator('#layer-menu').count() == 0)
            tr = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)?.transfer || null", job)
            ok('no se envió nada a la impresora', tr is None, transfer=tr)
        if page.evaluate("() => state.stageFull"): page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(800)
        # 4) «Guardar como» en la aplicación de escritorio: primero la ventana de Windows (aquí simulada), después se guarda.
        page.evaluate("""() => { window.__copias = []; window.pywebview = {api: {
            elegir_guardar: async n => { window.__pedido = n; return {ok: true, path: 'C:\\\\Usuarios\\\\Prueba\\\\Documentos\\\\Mi cohete.3mf', name: 'Mi cohete'} },
            guardar_copia: async (path, destino) => { window.__copias.push([path, destino]); return {ok: true, path: destino} } }} }""")
        page.locator('button', has_text='Guardar como').first.click()
        # 059: se guarda sin aviso «Archivo guardado» (como Windows); solo un error se mostraría.
        page.wait_for_function("() => window.__copias.length || /No se pudo guardar/.test(document.getElementById('modal-body')?.innerText || '')", timeout=300000)
        page.wait_for_timeout(500)
        g = page.evaluate("() => ({texto: document.getElementById('modal').open ? document.getElementById('modal-body').innerText.replace(/\\s+/g,' ') : '', pedido: window.__pedido, copias: window.__copias, proyecto: state.project?.name})")
        ok('«Guardar como»: abre la ventana para elegir nombre y carpeta y guarda ahí, sin aviso', 'Archivo guardado' not in g['texto'] and 'No se pudo' not in g['texto'] and g['copias'] and g['copias'][0][1].endswith('Mi cohete.3mf') and g['pedido'], **g)
        page.evaluate("() => { const m = document.getElementById('modal'); if (m.open) m.close(); delete window.pywebview }")
        page.locator('button', has_text='Guardar como').first.click(); page.wait_for_timeout(600)
        ok('en el navegador (sin aplicación de escritorio) sigue el cuadro de nombre de siempre', page.locator('#save-as-form').count() == 1)
        page.evaluate("() => document.getElementById('modal').close()")
    else:
        ok('copia del proyecto del usuario disponible', False, ruta=str(USUARIO))
    page.screenshot(path=str(OUT / 'e2e_051_laminar.png'))
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

ok_all = all(x['ok'] for x in R)
(OUT / 'e2e_051.json').write_text(json.dumps(dict(ok=ok_all, resultados=R), ensure_ascii=False, indent=2), encoding='utf8')
print(f"{sum(x['ok'] for x in R)}/{len(R)}")
sys.exit(0 if ok_all else 1)
