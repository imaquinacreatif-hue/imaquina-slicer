"""Integrado 027: pedidos del usuario tras probar la 026.
1) Barra de modelado con iconos más grandes; el panel de medidas (Valores) no se encima con la barra.
2) La torre de purga se mueve arrastrándola; el laminado la pone donde la dejó el usuario.
3) Al modificar un perfil se pregunta: solo para esta impresión o guardar en el perfil (permanente).
4) Inicio y Mis impresoras en una sola sección, sin funciones repetidas.
No se envía nada a ninguna impresora."""
import json, sys
import comun
from comun import *
from e2e_motor import laminar

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


def solapa(a, b):
    return a and b and a['x'] < b['x'] + b['width'] and b['x'] < a['x'] + a['width'] and a['y'] < b['y'] + b['height'] and b['y'] < a['y'] + a['height']


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    no_encontrados = []
    page.on('response', lambda r: no_encontrados.append(r.url) if r.status == 404 else None)

    # 4) Inicio = impresoras + centro de operación; sin «Mis impresoras» aparte
    menu = [m.replace('\n', ' ').strip().split(' ', 1)[1] for m in page.locator('#nav button').all_inner_texts()]
    ok('menú sin «Mis impresoras» aparte', menu == ['Laminador', 'Impresoras', 'Cámaras', 'G-code', 'Bobinas', 'Costos', 'Avisos', 'Diagnóstico'], menu=menu)
    page.locator('#nav button[data-monitor-view="dashboard"]').click()
    page.wait_for_function("() => { const d = document.querySelector('.monitor-frame iframe')?.contentDocument; return d && d.querySelector('[data-home-printer]') }", timeout=30000)
    page.wait_for_timeout(800)
    inicio = page.evaluate("""() => { const d = document.querySelector('.monitor-frame iframe').contentDocument, vis = el => el && getComputedStyle(el).display !== 'none';
        return {impresoras: d.querySelectorAll('[data-home-printer]').length, atajos: vis(d.querySelector('.home-shortcuts')), alta: !!d.querySelector('[data-home-add]'),
                barra: [...document.querySelectorAll('.home-bar [data-action]')].map(b => b.dataset.action)} }""")
    ok('Inicio lista las impresoras (lo que mostraba Mis impresoras) y conserva alta y catálogo (abrir proyecto es del Laminador desde 032)',
       inicio['impresoras'] >= 5 and inicio['alta'] and inicio['barra'] == ['printer-catalog'], inicio=inicio)
    ok('sin accesos repetidos del menú (Cámaras, Trabajos, Historial) dentro de Inicio', not inicio['atajos'], inicio=inicio)
    page.evaluate("() => document.querySelector('.monitor-frame iframe').contentDocument.querySelector('[data-home-printer]').click()")
    page.wait_for_timeout(1500)
    mon = page.evaluate("() => ({vista: state.monitorView, ruta: document.querySelector('#crumb').textContent, activo: document.querySelector('#nav button.active')?.innerText || ''})")
    ok('una impresora de Inicio abre su monitoreo (cámara, pieza, avance) dentro de Inicio', mon['vista'] == 'floor' and mon['activo'].endswith('Impresoras') and 'Monitoreo' in mon['ruta'], mon=mon)
    page.evaluate("() => { location.hash = '#impresoras' }"); page.wait_for_timeout(800)
    ok('enlace antiguo #impresoras abre Inicio', page.evaluate("() => state.page === 'monitor' && state.monitorView === 'dashboard'"))

    # Proyecto de 4 colores: hay torre de purga
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(800)

    # 1) Barra legible y panel de medidas sin encimarse
    tam = page.evaluate("""() => { const b = [...document.querySelectorAll('.tool-strip button')], cs = getComputedStyle(b[0]), sp = getComputedStyle(b[0].querySelector('span'));
        return {botones: b.length, alto: Math.min(...b.map(x => x.getBoundingClientRect().height)), ancho: Math.min(...b.map(x => x.getBoundingClientRect().width)), icono: parseFloat(cs.fontSize), texto: parseFloat(sp.fontSize)} }""")
    ok('iconos de la barra de modelado más grandes (≥ 20 px, textos ≥ 11 px, botones ≥ 48 px de alto)', tam['icono'] >= 20 and tam['texto'] >= 11 and tam['alto'] >= 48 and tam['ancho'] >= 56, tam=tam)
    page.evaluate("() => window.ImaquinaEditor.select([window.ImaquinaEditor.instanceList()[0].key])"); page.wait_for_timeout(300)
    page.locator('.tool-strip [data-editor-action="properties"]').click(); page.wait_for_timeout(500)
    for ancho in (1600, 1180):
        page.set_viewport_size({'width': ancho, 'height': 950}); page.wait_for_timeout(700)
        barra = page.locator('.stage .tool-strip').bounding_box(); panel = page.locator('#object-editor').bounding_box()
        ok(f'panel de medidas junto a la barra (052: barra a la izquierda) o debajo, sin encimarse (ventana de {ancho} px)', panel and barra and not solapa(barra, panel) and (panel['y'] >= barra['y'] + barra['height'] or panel['x'] >= barra['x'] + barra['width']), barra=barra, panel=panel)
    page.set_viewport_size({'width': 1600, 'height': 950}); page.wait_for_timeout(500)
    rv = page.locator('.stage [data-action="reset-view"]').filter(visible=True)
    cajas = [rv.nth(i).bounding_box() for i in range(rv.count())]
    ok('«Restablecer vista» visible y sin quedar debajo de la barra', len(cajas) == 1 and not solapa(cajas[0], page.locator('.stage .tool-strip').bounding_box()), cajas=cajas)
    page.locator('.stage .tool-strip').screenshot(path=str(OUT / 'e2e027_barra.png'))
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e027_panel_medidas.png'))
    page.locator('.tool-strip [data-editor-action="clear"]').click(); page.wait_for_timeout(300)

    # 2) Torre de purga arrastrable
    t0 = page.evaluate("() => window.ImaquinaEditor.towerInfo()")
    ok('la torre de purga se dibuja en el visor', bool(t0 and t0.get('screen')), torre=t0)
    if t0 and t0.get('screen'):
        sx, sy = t0['screen']
        destinos = [(sx + dx, sy + dy) for dx, dy in ((220, -260), (260, -200), (180, -300), (300, -120), (-200, -250), (150, -150))]
        hecho = None
        for tx, ty in destinos:
            page.mouse.move(sx, sy); page.mouse.down()
            for i in range(1, 16):
                page.mouse.move(sx + (tx - sx) * i / 15, sy + (ty - sy) * i / 15); page.wait_for_timeout(15)
            page.mouse.up(); page.wait_for_timeout(400)
            t1 = page.evaluate("() => window.ImaquinaEditor.towerInfo()")
            if t1 and t1.get('manual') and not t1.get('overlap'):
                hecho = t1; break
            t0 = t1 or t0; sx, sy = (t0.get('screen') or [sx, sy])
        pos = page.evaluate("() => state.form.towerPos")
        ok('arrastrar la torre la mueve a donde la deja el usuario (sin encimarse a las piezas)', hecho and pos and abs(pos[0] - (hecho['x'] + hecho['pad'])) < .2, torre=hecho, pos=pos)
        page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e027_torre_movida.png'))
        page.keyboard.press('Control+z'); page.wait_for_timeout(300)
        ok('Deshacer devuelve la torre a la colocación automática', page.evaluate("() => state.form.towerPos") is None)
        page.keyboard.press('Control+y'); page.wait_for_timeout(300)
        ok('Rehacer vuelve a ponerla donde el usuario la dejó', page.evaluate("() => state.form.towerPos") == pos, pos=page.evaluate("() => state.form.towerPos"))
        # una torre encima de una pieza se avisa antes de laminar
        page.evaluate("() => { const i = window.ImaquinaEditor.instanceList()[0], b = window.ImaquinaEditor.worldBounds([i.key]); window.__pos = state.form.towerPos; state.form.towerPos = [(b[0][0]+b[1][0])/2 - 10, (b[0][1]+b[1][1])/2 - 10] }")
        aviso = page.evaluate("() => window.ImaquinaEditor.plateIssues().filter(i => i.kind === 'tower').map(i => i.text)")
        ok('torre encima de una pieza: aviso para moverla', any('encima' in t for t in aviso), aviso=aviso)
        page.evaluate("() => { state.form.towerPos = window.__pos }")

    # 3) Perfil: ¿solo esta impresión o permanente?
    perfiles_antes = page.evaluate("() => fetch('/slicer-api/profiles?model=' + encodeURIComponent(printers().find(p => p.id === state.selected).model) + '&machine=' + encodeURIComponent(state.form.machine)).then(r => r.json()).then(o => o.processes.map(v => v.id).sort())")
    proceso = page.evaluate("() => state.form.process")
    page.locator('[data-action="process-editor"]').click()
    page.wait_for_selector('#modal[open] #once-editor', timeout=15000)
    botones = page.evaluate("() => [...document.querySelectorAll('#modal .apply-buttons button')].map(b => b.textContent)")
    ok('al modificar un perfil pregunta: solo para esta impresión o guardar en el perfil', botones == ['Solo para esta impresión', 'Guardar en el perfil (permanente)'], botones=botones)
    campo = page.evaluate("""() => { const el = [...document.querySelectorAll('#modal input[data-step][data-setting]')].find(e => e.value !== '' && !e.closest('label').hidden && Number(e.dataset.max) > Number(e.value) + 1);
        const v = Math.min(Number(el.dataset.max), Number(el.value) + 1); el.value = v; el.dispatchEvent(new Event('change', {bubbles: true})); return {clave: el.dataset.setting, valor: v} }""")
    page.locator('#once-editor').click(); page.wait_for_timeout(600)
    once = page.evaluate("() => state.form.onceSettings")
    ok('«Solo para esta impresión» aplica el cambio sin tocar el perfil', once and once.get('process', {}).get(campo['clave']) == campo['valor'] and page.evaluate("() => state.form.process") == proceso, once=once, campo=campo)
    ok('se indica que hay ajustes solo para esta impresión', page.locator('.once-chip').count() == 1)
    page.locator('[data-action="process-editor"]').click(); page.wait_for_selector('#modal[open] #once-editor', timeout=15000)
    marcado = page.evaluate("k => { const el = document.querySelector('#modal [data-setting=\"' + k + '\"]'); return {valor: el.value, marca: el.dataset.once === '1', quitar: !!document.querySelector('#clear-once')} }", campo['clave'])
    ok('al reabrir el editor el ajuste aparece marcado «solo esta impresión», con opción de quitarlo', float(marcado['valor']) == campo['valor'] and marcado['marca'] and marcado['quitar'], marcado=marcado)
    page.locator('#modal[open] button', has_text='Cerrar').first.click() if page.locator('#modal[open] button', has_text='Cerrar').count() else page.evaluate("() => document.querySelector('#modal').close()")
    page.wait_for_timeout(300)

    # Laminado: torre donde la dejó el usuario y ajuste solo de esta impresión
    job, err = laminar(page); jid = job['id'] if job else None
    rep = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)?.report || null", jid) if jid else None
    torre = rep and rep.get('towerPlacement')
    pos = page.evaluate("() => state.form.towerPos")
    ok('el laminado coloca la torre donde la dejó el usuario', torre and torre.get('chosenByUser') and pos and abs(torre['x'] - pos[0]) < .2 and abs(torre['y'] - pos[1]) < .2, torre=torre, pos=pos, err=err)
    ok('el laminado usa el ajuste de solo esta impresión', rep and campo['clave'] in ((rep.get('onceOnly') or {}).get('process') or []), solo=rep and rep.get('onceOnly'), err=err)
    if jid:
        cfg = page.evaluate("""id => fetch('/slicer-api/artifact?job=' + id + '&kind=gcode').then(r => r.text()).then(t => { const m = k => (t.match(new RegExp('^; ' + k + ' = (.*)$', 'm')) || [])[1];
            return {x: m('wipe_tower_x'), y: m('wipe_tower_y')} })""", jid)
        # 045: junto al borde Orca vuelve a meter la torre con su propia huella; entonces el informe lo dice y se avisa.
        gx = cfg and cfg['x'] is not None and float(str(cfg['x']).split(',')[0])
        movida = torre and torre.get('movedByOrca') and abs(torre.get('orcaX', -1) - gx) < .2 and any(w.get('kind') == 'tower-moved' for w in rep.get('warnings') or [])
        ok('el G-code de Orca lleva la posición de la torre elegida (o se avisa de dónde la dejó Orca)', gx is not False and (abs(gx - pos[0]) < .2 or movida), gcode=cfg, pos=pos, torre=torre)
    perfiles_despues = page.evaluate("() => fetch('/slicer-api/profiles?model=' + encodeURIComponent(printers().find(p => p.id === state.selected).model) + '&machine=' + encodeURIComponent(state.form.machine)).then(r => r.json()).then(o => o.processes.map(v => v.id).sort())")
    ok('«Solo para esta impresión» no crea ni cambia perfiles', perfiles_antes == perfiles_despues)
    comun.pestana(page, 'impresora'); page.locator('[data-action="clear-once"]').click(); page.wait_for_timeout(400)
    ok('«Quitar» elimina los ajustes de solo esta impresión', page.evaluate("() => state.form.onceSettings") is None and page.locator('.once-chip').count() == 0)

    err = errores(page)
    ok('consola sin errores (salvo el 404 previo de motion_live.js del Monitor)', not err, errores=err[:5], no_encontrados=no_encontrados)
    b.close()

(OUT / 'e2e_027.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
