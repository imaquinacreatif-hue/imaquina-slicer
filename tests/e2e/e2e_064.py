"""064: cambio de color simplificado (render AA), vista quieta, pieza negativa (posición, clic, arrastre, Suprimir),
modificador con su tipo, botones quitados del Laminador, torre de purga en Resultado, accesorios con guardado propio
(solo esta impresión / en esta impresora), ranuras del ACE (render BB), modo Cabezal y Bobinas con MultiACE+ (render CC).
Solo navegador de pruebas y servidor de sandbox; no se envía nada a ninguna impresora. Al final los accesorios quedan apagados."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"
PALETA = """() => { syncPrinterPalette = async () => {}; state.palettePrinter = state.selected; state.palette = {available: true, timestamp: Date.now(), source: 'prueba', slots: [
    {slot: 1, color: '#6C5BB1', material: 'PLA'}, {slot: 2, color: '#F5547C', material: 'PETG'}, {slot: 3, color: '#000000', material: 'PLA'},
    {slot: 4, color: '#FFFFFF', material: 'PLA'}]}; applyPhysicalPalette(state.palette); refreshColorRows(); drawPreview() }"""
CAM = "() => JSON.stringify([inspectionCamera.yaw, inspectionCamera.tilt, inspectionCamera.zoom])"


def accesorios(page, pid, value):
    return page.evaluate("async ([pid, value]) => { const r = await api('/slicer-api/accessories', {printer: pid, action: 'save', value}); (state.accessories = state.accessories || {})[pid] = r; if (state.form) delete state.form.accessoriesOnce; padSlots(); render(); return r.value }", [pid, value])


def centro(page, pid):
    b = page.evaluate("id => ImaquinaEditor.partBounds(id)", pid)
    return [(b[0][k] + b[1][k]) / 2 for k in range(3)]


def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }"); page.wait_for_timeout(1200)
    page.evaluate("() => { window.__vigente = window.currentSliceJob; window.currentSliceJob = () => null; render() }"); page.wait_for_timeout(600)
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="integrated-slice"]').first.click()
    page.wait_for_function("ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))", arg=list(antes), timeout=600000, polling=500)
    for _ in range(900):
        if page.evaluate("async () => { await refreshSlicerJobs(); return !(state.slicer.jobs||[]).some(j => j.status === 'running') }"): break
        time.sleep(1)
    page.evaluate("() => { window.currentSliceJob = window.__vigente; render() }")
    return page.evaluate("ids => (state.slicer.jobs||[]).filter(j => !ids.includes(j.id)).sort((a, b) => b.created - a.created)[0] || {}", list(antes))


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950), vigente=True)
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id")
    try:
        page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)
        accesorios(page, u1, {})

        # 1) Cambio de color (render AA) y vista quieta.
        cargar(page, 'Starship.3mf', placa='2'); page.wait_for_function("() => !state.loading && state.geometry && state.form", timeout=180000)
        page.evaluate(PALETA); page.wait_for_timeout(1500)
        comun.pestana(page, 'colores'); page.locator('.part-row').first.scroll_into_view_if_needed(); page.locator('.part-row').first.click(); page.wait_for_timeout(1000)
        quitado = page.evaluate("() => ({lista: !!document.querySelector('#piece-slot-picker [data-choose-slot]'), aplicar: !!document.querySelector('[data-apply-slot-edit]'), uno: !!document.querySelector('#one-color')})")
        ok('render AA: sin lista T1–T4, sin «Aplicar» ni selector de color aparte', not any(quitado.values()), **quitado)
        ok('render AA: nombre de la pieza y su color original arriba', page.locator('#piece-slot-picker .piece-head .piece-orig').count() == 1)
        cam0 = page.evaluate(CAM); page.locator('#inspection-parts .inspect-zone').nth(1).click(); page.wait_for_timeout(1200)
        ok('la vista no se mueve al elegir una zona', cam0 == page.evaluate(CAM))
        cam0 = page.evaluate(CAM); page.locator('#piece-slot-picker .active-row [data-slot="2"]').click(); page.wait_for_timeout(900)
        ok('un clic en el slot lo aplica y la vista sigue quieta', page.evaluate("() => document.querySelector('#piece-slot-picker .active-row [aria-pressed=true]')?.dataset.slot") == '2' and cam0 == page.evaluate(CAM))
        ok('el filamento se elige para el slot de la fila', page.evaluate("() => document.querySelector('#row-filament')?.dataset.rowSlot") == '2')
        page.locator('#piece-slot-picker .active-row .origin-swatch').click(); page.wait_for_timeout(900)
        ok('un clic en el cuadro de la izquierda la vuelve a su color original', 'is-original' in (page.evaluate("() => document.querySelector('#piece-slot-picker .active-row .origin-swatch')?.className") or ''))
        page.screenshot(path=str(OUT / 'e2e_064_colores.png'))

        # 2) Botones quitados del Laminador.
        bar = page.evaluate("() => document.querySelector('.workspace-toolbar')?.innerText || ''")
        ok('sin «Preparar», «Escalar», «Ajustar vista» ni «Motor Orca interno»', not any(t in bar for t in ('Preparar', 'Escalar', 'Ajustar vista', 'Motor Orca interno')), barra=bar[:200])

        # 3) Pieza negativa.
        cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_function(LISTO, timeout=180000); page.wait_for_timeout(1500)
        page.evaluate("() => ImaquinaAnadir.add(ImaquinaEditor.instanceList()[0], 'negative_part:cube')"); page.wait_for_timeout(1500)
        info = page.evaluate("() => { const i = ImaquinaEditor.instanceList()[0], P = i.base.parts.find(p => p.added); const o = i.base.parts.filter(p => !p.added && p.bounds).map(p => p.bounds); return {id: P.id, pb: P.bounds, ox: Math.max(...o.map(b => b[1][0]))} }")
        ok('el negativo nuevo queda en la cama, al lado del objeto', info['pb'][0][2] == 0 and info['pb'][0][0] > info['ox'], **info)
        page.evaluate("id => { ImaquinaEditor.select([ImaquinaEditor.instanceList()[0].key]); ImaquinaEditor.choosePart(id) }", info['id']); page.wait_for_timeout(400)
        c0 = centro(page, info['id']); page.evaluate("() => { ImaquinaEditor.releasePart(); ImaquinaEditor.select([]) }"); page.wait_for_timeout(500)
        xy = page.evaluate("c => ImaquinaEditor.screenOf(c)", c0)
        page.mouse.click(xy[0], xy[1]); page.wait_for_timeout(600)
        ok('un clic sobre el negativo lo elige', page.evaluate("() => state.highlightPart") == info['id'])
        page.mouse.move(xy[0], xy[1]); page.mouse.down()
        for k in range(1, 11): page.mouse.move(xy[0] - 6 * k, xy[1] + 2 * k); page.wait_for_timeout(30)
        page.mouse.up(); page.wait_for_timeout(500)
        xy2 = page.evaluate("c => ImaquinaEditor.screenOf(c)", centro(page, info['id']))
        d = [xy2[0] - xy[0], xy2[1] - xy[1]]
        ok('al arrastrarlo sigue al ratón (no se dispara)', abs(d[0] + 60) < 8 and abs(d[1] - 20) < 8, pantalla=[round(v) for v in d])
        page.keyboard.press('Delete'); page.wait_for_timeout(800)
        tras = page.evaluate("() => ({added: (state.form.addedParts||[]).length, objetos: ImaquinaEditor.instanceList().length, borrado: Object.values(state.form.objectEdits||{}).some(e => e.deleted)})")
        ok('Suprimir borra solo el negativo; el objeto y la cama siguen', tras == dict(added=0, objetos=1, borrado=False), **tras)

        # 4) Torre de purga en Resultado (laminado real de un llavero de varios colores, con torre).
        cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1'); page.wait_for_function(LISTO, timeout=180000); page.wait_for_timeout(1500)
        j = laminar(page)
        if not j: print('error al preparar:', page.evaluate("() => String(state.prepareError || '')"))
        st = j.get('stats') or {}
        ok('el laminado mide la torre de purga en el G-code', j.get('status') == 'completed' and (st.get('towerG') or 0) > 0 and (st.get('towerM') or 0) > 0, torre=[st.get('towerG'), st.get('towerM')], estado=j.get('status'))
        ok('Resultado muestra «Torre de purga · g · m»', 'Torre de purga' in page.evaluate("j => jobStatsHTML(j)", j))

        # 5) Modificador del archivo: su tipo en la lista de objetos, se elige con un clic.
        cargar(page, 'ARA_063.3mf', placa='3'); page.wait_for_function("() => !state.loading && state.geometry && state.form", timeout=600000); page.wait_for_timeout(2000)
        mod = page.evaluate("() => { for (const i of ImaquinaEditor.instanceList()) { const P = i.base.parts.find(p => p.role === 'modifier_part'); if (P) return {inst: i.key, id: P.id, tweaks: P.tweaks || null} } return null }")
        if mod:
            page.evaluate("k => ImaquinaEditor.select([k])", mod['inst']); page.wait_for_timeout(500)
            arbol = page.evaluate("() => { setObjectTree(true); const h = objectTreeHTML(); setObjectTree(false); return h }")
            ok('la lista de objetos dice qué cambia el modificador', 'relleno 15 %' in arbol and '3 paredes' in arbol, tweaks=mod['tweaks'])
            page.evaluate("id => ImaquinaEditor.choosePart(id)", mod['id']); page.wait_for_timeout(400)
            c0 = centro(page, mod['id']); page.evaluate("() => { ImaquinaEditor.releasePart(); ImaquinaEditor.select([]) }"); page.wait_for_timeout(500)
            xy = page.evaluate("c => ImaquinaEditor.screenOf(c)", c0); page.mouse.click(xy[0], xy[1]); page.wait_for_timeout(600)
            ok('un clic sobre el modificador lo elige', page.evaluate("() => state.highlightPart") == mod['id'])
            page.keyboard.press('Delete'); page.wait_for_timeout(600)
            ok('Suprimir no borra un modificador del archivo ni su objeto', not page.evaluate("() => Object.values(state.form.objectEdits||{}).some(e => e.deleted)"))
        else:
            ok('el ARA tiene su modificador', False)

        # 6) Accesorios: guardado propio por accesorio; ranuras del ACE con color y filamento; modo Cabezal.
        cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_function(LISTO, timeout=180000)
        page.locator('[data-action="machine-editor"]').click(); page.wait_for_selector('#modal[open] .machine-tabs', timeout=15000)
        page.locator('#modal [data-editor-tab]', has_text='Accesorios').click(); page.wait_for_timeout(300)
        ok('cada accesorio tiene su «Guardar»', page.locator('#modal .acc-save-menu').count() == 3)
        ok('aviso «no afiliado ni avalado»', 'no está afiliado ni avalado' in page.locator('#modal .acc-legal').inner_text())
        page.locator('#acc-ma').check(); page.select_option('#acc-units', '1'); page.select_option('#acc-mode', 'multi')
        page.evaluate("() => { const c = document.querySelector('[data-lane-color=\"0\"]'); c.value = '#ff0000'; c.dispatchEvent(new Event('input')) }")
        ok('las 4 ranuras del ACE 1 con su color, filamento y a qué cabezal van', page.locator('[data-acc-ace="1"] .acc-lane').count() == 4 and page.locator('[data-lane-to="0"]').inner_text() == '= T5 → cabezal 1')
        page.screenshot(path=str(OUT / 'e2e_064_accesorios.png'))
        page.locator('[data-acc-card="multiace"] .acc-save-menu summary').click(); page.locator('[data-acc-save="multiace"][data-acc-scope="once"]').click(); page.wait_for_timeout(800)
        ok('«Solo para esta impresión» no cambia lo guardado en la impresora', page.evaluate("pid => !state.accessories[pid].value.multiace.on && !!state.form.accessoriesOnce[pid].multiace.on", u1))
        ok('la ventana sigue abierta y la tarjeta dice «solo esta impresión»', page.locator('#modal[open] [data-acc-card="multiace"] .acc-chip.once').count() == 1)
        page.evaluate("() => document.querySelector('#modal').close()"); page.wait_for_timeout(600)
        ok('para esta impresión: 8 slots y T5 toma el color de la ranura 1 del ACE', page.evaluate("() => slotCount() === 8 && state.form.colors[4] === '#ff0000'"))
        page.evaluate("pid => { state.form.accessoriesOnce[pid].multiace = {on: true, units: 1, mode: 'head', heads: [1, 2, 3, 4]}; padSlots(); render() }", u1); page.wait_for_timeout(500)
        ok('modo Cabezal: el cabezal 1 queda descargado (no se puede elegir)', page.evaluate("() => slotState(1).state === 'fed' && slotOrigin(1).startsWith('Descargado')"))

        # 7) Bobinas con MultiACE+ (guardado en la impresora): grupos Cabezales · ACE 1.
        accesorios(page, u1, dict(multiace=dict(on=True, units=1, mode='multi', heads=[1, 2, 3, 4])))
        page.locator('#nav button[data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=15000); page.wait_for_timeout(800)
        comun.bobinas_pestana(page, 'imp'); page.wait_for_timeout(1200)
        grupos = page.evaluate("() => [...document.querySelectorAll('.spool-group h4')].map(h => h.textContent)")
        ok('Bobinas: Cabezales y ACE 1, con bobina por ranura', any(g.startswith('Cabezales') for g in grupos) and any(g.startswith('ACE 1') for g in grupos) and page.locator('[data-place$="|5"]').count() >= 1, grupos=grupos)
        page.screenshot(path=str(OUT / 'e2e_064_bobinas.png'))
        ok('sin errores de la página', not errores(page), errores=errores(page)[:5])
    finally:
        try:
            accesorios(page, u1, {})
        except Exception as e:
            print('no se pudieron dejar los accesorios apagados:', e)
        b.close()

(OUT / 'e2e_064.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'{len(R) - len(fallas)}/{len(R)} correctas')
sys.exit(1 if fallas else 0)
