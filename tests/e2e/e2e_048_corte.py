"""048: «Cortar» en el laminador (panel con altura, qué conservar y apoyar la parte de arriba; deshacer; el corte llega al
G-code) y confirmación visible al aplicar un color a una pieza. Sandbox: se lamina con el motor, no se envía nada a impresoras."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT, DEV
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

INFO = """() => { const E = window.ImaquinaEditor; return E.instanceList().map(i => { const b = E.boundsOf(i); return {key: i.key, name: i.base.name,
    lo: b[0].map(v => +v.toFixed(2)), hi: b[1].map(v => +v.toFixed(2))} }) }"""

def cortar(page, key, z, keep='both', voltear=True):
    page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]) }", key); page.wait_for_timeout(200)
    page.locator('.gizmo-bar [data-gizmo="cut"]').click(); page.wait_for_timeout(300)
    num = page.locator('.cut-panel input[type=number][data-cut-z]')
    num.fill(f'{z:.2f}'); num.dispatch_event('input'); page.wait_for_timeout(150)
    page.locator(f'.cut-panel input[name="cut-keep"][value="{keep}"]').check()
    fl = page.locator('.cut-panel [data-cut-flip]')
    if fl.is_enabled() and fl.is_checked() != voltear: fl.click()
    page.locator('.cut-panel [data-editor-action="cut"]').click(); page.wait_for_timeout(900)

def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || document.querySelector('#notice-dialog[open][data-level="error"]') || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    nuevos = [j['id'] for j in page.evaluate("() => (state.slicer.jobs||[]).map(j => ({id: j.id}))") if j['id'] not in antes]
    estado = None
    for _ in range(900):
        if not nuevos: break
        estado = page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.status }", nuevos[0])
        if estado != 'running': break
        time.sleep(1)
    page.evaluate("() => setStageFull(false)")
    return (nuevos[0] if nuevos else None), estado, page.evaluate("() => state.prepareError")

def max_z(job):
    g = DEV / 'sandbox' / 'datos' / 'slicer' / 'laminados' / job / 'resultado.gcode'
    zs = [float(m) for m in re.findall(r'^;\s*Z_HEIGHT:\s*([0-9.]+)', g.read_text(errors='ignore'), re.M)] if g.exists() else []
    if not zs and g.exists(): zs = [float(m) for m in re.findall(r'^G1 Z([0-9.]+)', g.read_text(errors='ignore'), re.M)]
    return (max(zs) if zs else None), g.exists()

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 950))
    cargar(page, 'Tres_cuerpos_028.stl')
    inst = page.evaluate(INFO)
    ok('archivo de prueba cargado', len(inst) >= 1, n=len(inst))
    obj = max(inst, key=lambda i: i['hi'][2] - i['lo'][2]); H = obj['hi'][2] - obj['lo'][2]
    # 1) Botón y panel.
    page.evaluate("k => window.ImaquinaEditor.select([k])", obj['key']); page.wait_for_timeout(200)
    btn = page.locator('.gizmo-bar [data-gizmo="cut"]')
    ok('barra de herramientas: botón «Cortar»', btn.count() == 1 and btn.is_visible() and 'Cortar' in btn.inner_text())
    btn.click(); page.wait_for_timeout(400)
    panel = page.locator('.cut-panel')
    z0 = page.evaluate("() => +document.querySelector('.cut-panel input[type=number][data-cut-z]')?.value")
    ok('panel «Cortar»: altura, conservar y apoyar la parte de arriba', panel.count() == 1 and panel.is_visible() and page.locator('.cut-panel input[type=range]').count() == 1
       and page.locator('.cut-panel input[name="cut-keep"]').count() == 3 and page.locator('.cut-panel [data-cut-flip]').is_checked(), z=z0, alto=H)
    ok('la altura empieza a media pieza', abs(z0 - (obj['lo'][2] + obj['hi'][2]) / 2) < .11, z=z0)
    page.locator('.cut-panel input[type=range]').fill(str(round(obj['lo'][2] + H * .3, 1))); page.wait_for_timeout(150)
    sinc = page.evaluate("() => [...document.querySelectorAll('.cut-panel [data-cut-z]')].map(x => +(+x.value).toFixed(1))")
    ok('deslizador y número van juntos', len(set(sinc)) == 1, v=sinc)
    page.screenshot(path=str(OUT / '048_corte_panel.png'))
    page.locator('.cut-panel [data-gizmo="select"]').click(); page.wait_for_timeout(300)
    ok('«Cancelar» cierra el panel sin cortar', page.locator('.cut-panel').count() == 0 and not page.evaluate("() => (state.form.objectCuts||[]).length"))

    # 2) Cortar en dos, apoyando la de arriba sobre el corte.
    zc = round(obj['lo'][2] + H * .4, 2)
    cortar(page, obj['key'], zc, 'both', True)
    desp = page.evaluate(INFO)
    nuevo = [i for i in desp if i['key'] == obj['key'] + '#x1']
    abajo = [i for i in desp if i['key'] == obj['key']]
    ok('quedan dos objetos: abajo (mismo) y arriba (nuevo)', len(desp) == len(inst) + 1 and nuevo and abajo, claves=[i['key'] for i in desp])
    if nuevo and abajo:
        ha, hb = abajo[0]['hi'][2] - abajo[0]['lo'][2], nuevo[0]['hi'][2] - nuevo[0]['lo'][2]
        ok('alturas de las partes = corte y resto', abs(ha - (zc - obj['lo'][2])) < .05 and abs(hb - (obj['hi'][2] - zc)) < .05, abajo=ha, arriba=hb, corte=zc)
        ok('las dos apoyadas en la cama', abs(abajo[0]['lo'][2]) < .02 and abs(nuevo[0]['lo'][2]) < .02, za=abajo[0]['lo'][2], zb=nuevo[0]['lo'][2])
        ok('la de arriba queda al lado, sin chocar', nuevo[0]['lo'][0] >= abajo[0]['hi'][0] - .01, ax=abajo[0]['hi'][0], bx=nuevo[0]['lo'][0])
        ok('las dos quedan seleccionadas', set(page.evaluate("() => window.ImaquinaEditor.selection()")) == {obj['key'], obj['key'] + '#x1'})
    cut = page.evaluate("() => state.form.objectCuts")
    ok('el corte se guarda en el proyecto', cut and cut[0]['key'] == obj['key'] and cut[0]['keep'] == 'both', corte=cut)
    aviso = page.evaluate("() => document.querySelector('.floating-notice')?.textContent || ''")
    ok('sin aviso de confirmación al cortar (059)', 'Cortado' not in aviso, aviso=aviso[:120])
    page.screenshot(path=str(OUT / '048_corte_hecho.png'))
    # Deshacer / rehacer.
    page.evaluate("() => window.ImaquinaEditor.undo()"); page.wait_for_timeout(600)
    ok('deshacer quita el corte', len(page.evaluate(INFO)) == len(inst) and not (page.evaluate("() => state.form.objectCuts") or []))
    page.evaluate("() => window.ImaquinaEditor.redo()"); page.wait_for_timeout(600)
    ok('rehacer lo vuelve a cortar', len(page.evaluate(INFO)) == len(inst) + 1)
    page.evaluate("() => window.ImaquinaEditor.undo()"); page.wait_for_timeout(600)

    # 3) Solo la parte de abajo, y laminar: la pieza del G-code mide lo que queda bajo el corte.
    otros = max([i['hi'][2] for i in inst if i['key'] != obj['key']] or [0])
    zc2 = round(max(obj['lo'][2] + H * .5, otros + 1.0), 1) if otros + 1.0 < obj['hi'][2] - .5 else round(obj['lo'][2] + H * .5, 1)
    cortar(page, obj['key'], zc2, 'lower')
    ok('«Solo la de abajo»: un único objeto con ese nombre', len(page.evaluate(INFO)) == len(inst))
    job, estado, err = laminar(page)
    mz, hay = max_z(job) if job else (None, False)
    esperado = max(zc2 - obj['lo'][2], otros)
    ok('laminado con el corte: termina bien', estado == 'completed' and not err, estado=estado, err=err)
    ok('el G-code llega a la altura del corte (no a la de la pieza entera)', mz is not None and abs(mz - esperado) <= .45 and mz < H - .3, max_z=mz, esperado=esperado, entero=H, gcode=hay)
    page.evaluate("() => window.ImaquinaEditor.undo()"); page.wait_for_timeout(600)
    # «Solo la de arriba», ya movida antes (tiene su propia edición): lamina sin «objeto que no pertenece al proyecto».
    page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); E.action('center') }", obj['key']); page.wait_for_timeout(400)
    zc3 = round(obj['lo'][2] + H * .6, 1)
    cortar(page, obj['key'], zc3, 'upper', True)
    claves = [i['key'] for i in page.evaluate(INFO)]
    ok('«Solo la de arriba»: queda solo la parte nueva, sin edición del objeto que ya no existe', obj['key'] + '#x1' in claves and obj['key'] not in claves
       and obj['key'] not in (page.evaluate("() => state.form.objectEdits") or {}), claves=claves)
    job, estado, err = laminar(page)
    mz, hay = max_z(job) if job else (None, False)
    esperado = max(obj['hi'][2] - zc3, otros)
    ok('laminado de la parte de arriba sola: termina bien y mide lo que quedaba encima', estado == 'completed' and not err and mz is not None and abs(mz - esperado) <= .45, estado=estado, err=err, max_z=mz, esperado=esperado)
    page.evaluate("() => window.ImaquinaEditor.undo()"); page.wait_for_timeout(600)

    # 4) Una copia no se corta (aviso), con su explicación.
    page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); E.action('duplicate') }", obj['key']); page.wait_for_timeout(900)
    n1 = len(page.evaluate(INFO))
    page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); E.setGizmo('cut'); E.action('cut') }", obj['key']); page.wait_for_timeout(500)
    aviso = page.evaluate("() => document.querySelector('.floating-notice')?.textContent || ''")
    ok('objeto con duplicados: no se corta y explica por qué', len(page.evaluate(INFO)) == n1 and 'copias' in aviso and not (page.evaluate("() => state.form.objectCuts") or []), aviso=aviso[:120])
    page.evaluate("() => { const E = window.ImaquinaEditor; E.setGizmo('select'); E.undo() }"); page.wait_for_timeout(600)
    ok('sin errores en la consola (corte)', not errores(page), e=errores(page)[:5])
    b.close()

    # 5) Aplicar un color: se ve que se aplicó.
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, 'Letter_and_Name.3mf', placa='1')
    comun.pestana(page, 'colores'); page.locator('.part-row').first.scroll_into_view_if_needed(); page.locator('.part-row').first.click(); page.wait_for_timeout(1200)
    sel = page.evaluate("() => state.selection")
    # 064 (render AA aprobado): sin «Aplicar»; un clic en el slot de la fila lo aplica y queda marcado.
    ok('ventana de colores abierta, sin botón «Aplicar»', sel and page.locator('[data-apply-slot-edit]').count() == 0 and page.locator('#piece-slot-picker .color-map-row').count() >= 1, sel=sel)
    fila = page.locator('#piece-slot-picker .active-row') if page.locator('#piece-slot-picker .active-row').count() else page.locator('#piece-slot-picker .color-map-row').first
    clave = fila.get_attribute('data-row-key'); zona = None if clave == 'base' else clave[1:]
    LEE = "([p, z]) => z === null ? state.form.mapping[p] : (state.form.paintMapping[p] || {})[z]"
    antes = page.evaluate(LEE, [sel['part'], zona]); destino = 2 if antes != 2 else 1
    fila.locator(f'[data-slot="{destino}"]').click(); page.wait_for_timeout(400)
    vis = page.evaluate("k => ({marcado: document.querySelector(`#piece-slot-picker [data-row-key=\"${k}\"] [aria-pressed=true]`)?.dataset.slot, aviso: document.querySelector('.floating-notice')?.textContent || ''})", clave)
    ok('un clic en el slot lo aplica y queda marcado en su fila', vis['marcado'] == str(destino) and page.evaluate(LEE, [sel['part'], zona]) == destino, **vis)
    ok('sin aviso flotante «T… aplicado» (059)', f'T{destino} aplicado' not in vis['aviso'], aviso=vis['aviso'][:120])
    page.screenshot(path=str(OUT / '048_color_aplicado.png'))
    ok('sin errores en la consola (color)', not errores(page), e=errores(page)[:5])
    b.close()

bien = sum(r['ok'] for r in R)
print(f'{bien}/{len(R)} correctas')
(OUT / '048_corte.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf8')
