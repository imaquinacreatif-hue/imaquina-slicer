"""063 (render Z aprobado): pestaña «Accesorios» (tapa original de Snapmaker, MultiACE+, Panda Breath / DragonBreath) y su
efecto en el G-code real del motor. Solo navegador de pruebas y servidor de sandbox; no se envía nada a ninguna impresora.
Al final se dejan los accesorios como estaban (apagados)."""
import json, re, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"


def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    page.wait_for_timeout(1200)
    page.evaluate("() => { window.__vigente = window.currentSliceJob; window.currentSliceJob = () => null; render() }"); page.wait_for_timeout(600)
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="integrated-slice"]').first.click()
    page.wait_for_function("ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))", arg=list(antes), timeout=600000, polling=500)
    for _ in range(900):
        if page.evaluate("async () => { await refreshSlicerJobs(); return !(state.slicer.jobs||[]).some(j => j.status === 'running') }"): break
        time.sleep(1)
    page.evaluate("() => { window.currentSliceJob = window.__vigente; render() }")
    return page.evaluate("ids => { const j = (state.slicer.jobs||[]).filter(j => !ids.includes(j.id)).sort((a, b) => b.created - a.created)[0]; return j ? {id: j.id, status: j.status, gcode: j.gcode, message: j.message, error: state.prepareError} : {error: state.prepareError} }", list(antes))


def accesorios(page, pid, value):
    return page.evaluate("async ([pid, value]) => { const r = await api('/slicer-api/accessories', {printer: pid, action: 'save', value}); (state.accessories = state.accessories || {})[pid] = r; padSlots(); render(); return r }", [pid, value])


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000), vigente=True)
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id")
    ad = page.evaluate("() => printers().find(p => /ad5x/i.test(p.model||''))?.id")
    try:
        page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)
        cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_function(LISTO, timeout=180000)
        accesorios(page, u1, {})

        # 1) La pestaña y sus controles (U1: los tres accesorios).
        page.locator('[data-action="machine-editor"]').click(); page.wait_for_selector('#modal[open] .machine-tabs', timeout=15000)
        tab = page.locator('#modal [data-editor-tab]', has_text='Accesorios')
        ok('la U1 tiene la pestaña «Accesorios»', tab.count() == 1)
        tab.click(); page.wait_for_timeout(300)
        ok('se ven la tapa, MultiACE+ y el calefactor; los botones de perfil se ocultan', page.evaluate("() => !!document.querySelector('#acc-cover') && !!document.querySelector('#acc-ma') && !!document.querySelector('#acc-ch') && document.querySelector('.apply-choice').hidden"))
        page.locator('#acc-ma').check(); page.select_option('#acc-units', '1'); page.select_option('#acc-mode', 'head'); page.select_option('[data-acc-head="1"]', '1')
        resumen = page.locator('#acc-ma-sum').inner_text()
        ok('un ACE en el cabezal 1 (064): el cabezal se descarga y maneja solo los 4 del ACE', 'cabezal 1: 4' in resumen and 'cabezal 2: 1' in resumen, resumen=resumen)
        page.select_option('#acc-mode', 'multi'); page.select_option('#acc-units', '2')
        resumen = page.locator('#acc-ma-sum').inner_text()
        ok('dos ACE en modo Multi: 3 colores por cabezal', all(f'cabezal {h}: 3' in resumen for h in (1, 2, 3, 4)), resumen=resumen)
        ok('en modo Multi no se piden cabezales y el aviso dice T5…T12', page.evaluate("() => !document.querySelector('#acc-heads').checkVisibility() && document.querySelector('#acc-last').textContent === '12'"))
        page.select_option('#acc-cover', '0'); page.locator('#acc-ch').check(); page.select_option('#acc-temp', '50')
        page.screenshot(path=str(OUT / 'e2e_063_accesorios.png'))
        for k in ('cover', 'multiace', 'chamber'):   # 064: cada accesorio con su propio «Guardar» → «en esta impresora»
            page.locator(f'[data-acc-card="{k}"] .acc-save-menu summary').click()
            page.locator(f'[data-acc-save="{k}"][data-acc-scope="save"]').click(); page.wait_for_timeout(700)
        page.evaluate("() => document.querySelector('#modal').close()"); page.wait_for_timeout(800)
        guardado = page.evaluate("pid => state.accessories[pid].value", u1)
        ok('se guarda por impresora', guardado['cover'] == '0' and guardado['multiace']['on'] and guardado['multiace']['units'] == 2 and guardado['chamber'] == dict(on=True, temp=50, wait=True), guardado=guardado)

        # 2) Slots del proyecto: 4 cabezales + 8 ranuras de ACE, rotuladas.
        page.wait_for_timeout(800)
        filas = page.evaluate("() => ({n: slotCount(), f: state.form.filaments.length, c: state.form.colors.length, ace: [...document.querySelectorAll('.material-row[data-ace-slot]')].map(r => r.title)})")
        ok('12 slots: T5…T12 son las ranuras de los ACE', filas['n'] == 12 and filas['f'] >= 12 and filas['c'] >= 12, filas=filas)
        ok('cada ranura dice de qué ACE sale y a qué cabezal va', page.evaluate("() => slotOrigin(6)") == 'ACE 1 · ranura 2 → cabezal 2', origen=page.evaluate("() => slotOrigin(6)"))

        # 3) Laminado real: piezas en T6 (ACE 1 ranura 2) y T1; tapa en «conservar calor»; cámara a 50 °C.
        parts = page.evaluate("() => placedGeometry().parts.filter(isPrintable).map(p => p.id)")
        page.evaluate("ps => { ps.forEach((id, i) => { state.form.mapping[id] = 6; (state.form.colorChoice = state.form.colorChoice || {})[id] = 1 }); state.form.colors[5] = '#E53935'; state.form.colors[0] = '#6C5BB1'; state.prepared = null; render() }", parts)
        j = laminar(page)
        ok('el laminado termina', j.get('status') == 'completed', job=j)
        code = Path(j['gcode']).read_text(encoding='utf8', errors='replace') if j.get('gcode') else ''
        tools = sorted(set(re.findall(r'^T(\d+)\s*$', code, re.M)), key=int)
        ok('MultiACE+: el G-code usa T5 (= slot 6, ACE 1 ranura 2) con su marca de cambio', '5' in tools and re.search(r'^; Change Tool\d+ -> Tool5', code, re.M), tools=tools)
        ok('tapa: «conservar calor» (SET_PURIFIER_MODE MODE=3)', re.search(r'^SET_PURIFIER_MODE MODE=3\b', code, re.M) and not re.search(r'^SET_PURIFIER_MODE MODE=1\b', code, re.M))
        body = code.split('; EXECUTABLE_BLOCK_END')[0].splitlines()
        i141 = next((n for n, l in enumerate(body) if l.startswith('M141 S50')), -1); i190 = next((n for n, l in enumerate(body) if l.startswith('M190')), -1)
        i191 = [n for n, l in enumerate(body) if l.startswith('M191')]; i0 = next((n for n, l in enumerate(body) if l.startswith('M141 S0')), -1)
        ok('cámara: M141 al calentar, un solo M191 tras esperar la cama, M141 S0 al final',
           0 <= i141 < i190 and len(i191) == 1 and i191[0] > i190 and i0 > i191[0] and body[i0 + 1].startswith('PRINT_END') and '\n;WAIT_CHAMBER_TEMP' in code,
           i141=i141, i190=i190, i191=i191, i0=i0)

        # 4) Las demás impresoras solo ven lo que admiten (AD5X: Flashforge, sin Klipper).
        if ad:
            ok('la AD5X no ofrece accesorios', page.evaluate("async pid => { const r = await api('/slicer-api/accessories', {printer: pid}); return !Object.values(r.available).some(Boolean) }", ad))
        ok('sin errores de la página', not errores(page), errores=errores(page)[:5])
    finally:
        try:
            accesorios(page, u1, {})
        except Exception as e:
            print('no se pudieron dejar los accesorios apagados:', e)
        b.close()

(OUT / 'e2e_063_accesorios.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'{len(R) - len(fallas)}/{len(R)} correctas'); sys.exit(1 if fallas else 0)
