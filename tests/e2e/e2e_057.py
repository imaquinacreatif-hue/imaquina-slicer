"""057: mezcla de colores (renders F, G, H), menú de slot con la muestra del color y cambio de filamento en grupo.
Solo el navegador de pruebas y el servidor de sandbox; no se envía nada a impresoras."""
import json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, pestana, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

DEV = Path(__file__).resolve().parents[3]
PALETA = DEV / 'pruebas/salida/e057/U1_paleta_mezclas.3mf'
FIX0 = comun.FIX

with sync_playwright() as p:
    comun.FIX = PALETA.parent
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, PALETA.name); page.wait_for_timeout(800)
    if page.evaluate("() => state.overview"): page.locator('[data-plate-all]').first.click(); page.wait_for_timeout(1200)
    pestana(page, 'colores'); page.wait_for_timeout(800)
    f = page.evaluate("() => ({mixes: state.form.mixes.length, mode: state.form.mixGradientMode, mapped: Object.values(state.form.mapping).filter(v => v > 4).length, slots: slotCount()})")
    ok('el proyecto trae sus 28 mezclas y las piezas conservan su mezcla (slots 5–32)', f['mixes'] == 28 and f['mapped'] >= 28 and f['slots'] == 4, **f)
    box = page.evaluate("() => { const b = document.querySelector('#mix-box'); return b && {rows: b.querySelectorAll('.mix-row').length, head: b.querySelector('h3').innerText, engine: b.querySelector('.mix-engine')?.innerText || '', visible: b.checkVisibility()} }")
    ok('sección «Mezcla de colores» con 7 filas y «Ver las 28 mezclas»', box and box['rows'] == 7 and '28' in box['head'] and box['visible'], **(box or {}))
    page.locator('[data-mix-all]').click(); page.wait_for_timeout(300)
    ok('«Ver las 28 mezclas» muestra todas', page.locator('#mix-box .mix-row').count() == 28)
    page.locator('[data-mix-all]').click(); page.wait_for_timeout(200)
    ok('Snapmaker Orca detectado: «Se lamina con el motor de Snapmaker Orca»', 'Snapmaker Orca' in page.locator('#mix-box').inner_text(), engine=page.evaluate("() => state.mixEngine"))
    # Menú de slot con la muestra del color, sin códigos #.
    picks = page.evaluate("() => [...document.querySelectorAll('.panel-pane[data-pane=\"colores\"] .slot-pick')].filter(b => b.checkVisibility()).map(b => ({t: b.innerText, c: getComputedStyle(b.querySelector('.swatch')).backgroundColor}))")
    ok('cada pieza muestra su color (muestra) y no el código #', len(picks) >= 10 and not any(re.search(r'#[0-9A-Fa-f]{6}', x['t']) for x in picks) and all(x['c'] not in ('rgba(0, 0, 0, 0)', 'transparent') for x in picks), n=len(picks), ejemplo=picks[:3])
    native = page.evaluate("() => [...document.querySelectorAll('.panel-pane[data-pane=\"colores\"] select[data-part]')].every(s => !s.checkVisibility() || s.getBoundingClientRect().width <= 2)")
    ok('la lista con códigos ya no se ve (queda debajo para el programa)', native)
    page.locator('.panel-pane[data-pane="colores"] .slot-pick').first.click(); page.wait_for_timeout(300)
    menu = page.evaluate("() => { const m = document.querySelector('.slot-menu'); return m && {groups: [...m.querySelectorAll('.slot-g')].map(g => g.innerText), n: m.querySelectorAll('.slot-opt').length, hex: /#[0-9A-Fa-f]{6}/.test(m.innerText), sw: m.querySelectorAll('.slot-opt .swatch').length} }")
    ok('el menú agrupa Filamentos (slots) y Mezclas, con muestra en cada opción', menu and len(menu['groups']) == 2 and menu['n'] == 32 and menu['sw'] == 32 and not menu['hex'], **(menu or {}))
    page.screenshot(path=str(OUT / 'e2e_057_menu.png'))
    first = page.evaluate("() => document.querySelector('.panel-pane[data-pane=\"colores\"] select[data-part]').dataset.part")
    page.locator('.slot-menu .slot-opt[data-v="9"]').click(); page.wait_for_timeout(400)
    ok('elegir una mezcla en el menú la asigna a la pieza', page.evaluate("id => state.form.mapping[id]", first) == 9)
    page.screenshot(path=str(OUT / 'e2e_057_colores.png'))
    # Editor de una mezcla (render G).
    before = page.evaluate("() => state.form.mixes[0]")
    page.locator('[data-mix-edit="0"]').click(); page.wait_for_selector('#modal[open] .mixdlg')
    page.screenshot(path=str(OUT / 'e2e_057_editar.png'))
    page.locator('#modal [data-mixw="0"]').fill('70'); page.locator('#modal [data-mixw="0"]').dispatch_event('input'); page.wait_for_timeout(200)
    page.locator('#modal [data-mixsave]').click(); page.wait_for_timeout(300)
    after = page.evaluate("() => state.form.mixes[0]")
    ok('editar M5: cambia el porcentaje y conserva el resto de la receta (u5, offsets…)', after != before and ',w70/30,' in after and after.endswith(',u5') and ',m0,z0,xa0,xb0,' in after, antes=before, despues=after)
    page.locator('[data-mix-new]').click(); page.wait_for_selector('#modal[open] .mixdlg'); page.locator('#modal [data-mixsave]').click(); page.wait_for_timeout(300)
    n = page.evaluate("() => state.form.mixes.length")
    ok('«+ Nueva mezcla» agrega M33', n == 29 and page.evaluate("() => parseMix(state.form.mixes[28]).ids.length") == 2, n=n)
    page.locator('[data-mix-all]').click(); page.wait_for_timeout(200)
    page.locator('[data-mix-edit="28"]').click(); page.wait_for_selector('#modal[open] [data-mixremove]'); page.locator('#modal [data-mixremove]').click(); page.wait_for_timeout(300)
    ok('eliminar una mezcla sin usar', page.evaluate("() => state.form.mixes.length") == 28)
    used = page.evaluate("() => { const n = slotCount(); const i = state.form.mixes.findIndex((_, k) => Object.values(state.form.mapping).includes(n + 1 + k)); return i }")
    page.locator(f'[data-mix-edit="{used}"]').click(); page.wait_for_selector('#modal[open] [data-mixremove]')
    ok('una mezcla usada por piezas no se puede eliminar', page.locator('#modal [data-mixremove]').is_disabled())
    page.locator('#modal [data-mixcancel]').click()
    # El servicio recibe las mezclas al preparar (el laminado real con Snapmaker Orca se prueba aparte).
    pay = page.evaluate("() => ({mixes: state.form.mixes.length, phys: usedSlots()})")
    ok('al preparar solo se piden filamentos físicos (T1–T4)', pay['phys'] <= 4, **pay)
    # Impresora que purga: las mezclas quedan apagadas hasta marcar la casilla (render H).
    page.evaluate("() => { state.options.machine.singleExtruderMultiMaterial = true; document.querySelector('#mix-box').outerHTML = mixSectionHTML() }"); page.wait_for_timeout(200)
    purge = page.evaluate("() => ({allow: !!document.querySelector('[data-mix-allow]'), off: mixSlotOptions().every(m => !m.ok)})")
    page.evaluate("() => { document.querySelector('[data-mix-allow]').click() }"); page.wait_for_timeout(200)
    purge['on'] = page.evaluate("() => state.form.allowPurgeMixes && mixSlotOptions().some(m => m.ok)")
    ok('impresora que purga: mezclas apagadas hasta «Usar mezclas aunque gaste más»', purge['allow'] and purge['off'] and purge['on'], **purge)
    page.screenshot(path=str(OUT / 'e2e_057_purga.png'))
    page.evaluate("() => { state.options.machine.singleExtruderMultiMaterial = false; state.form.allowPurgeMixes = false; state.mixEngine = false; document.querySelector('#mix-box').outerHTML = mixSectionHTML() }")
    ok('sin Snapmaker Orca: aviso para instalarlo y «Comprobar de nuevo»', 'Falta Snapmaker Orca' in page.locator('#mix-box').inner_text() and page.locator('[data-mix-recheck]').count() == 1)
    page.screenshot(path=str(OUT / 'e2e_057_sin_motor.png'))
    for lang in ('en', 'fr'):
        page.evaluate("l => ImaquinaSetup.setLanguage(l)", lang); page.wait_for_timeout(1500)
        # El idioma se sincroniza con la preferencia del Monitor en su siguiente consulta: esperar a que se asiente.
        try: page.wait_for_function("l => document.documentElement.lang === l && state.fleet?.preferences?.language === l && !/Mezcla de colores/.test(document.querySelector('#mix-box')?.innerText || '')", arg=lang, timeout=12000)
        except Exception: pass
        t = page.locator('#mix-box').inner_text()
        ok(f'mezclas traducidas ({lang})', not any(w in t for w in ('Mezcla de colores', 'Falta Snapmaker', 'sin usar', 'usada en')), texto=t[:160])
    page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(1000)
    ok('consola sin errores (paleta)', not errores(page), errores=errores(page)[:3])
    b.close()

    # Cambio de filamento con varias piezas seleccionadas.
    comun.FIX = FIX0
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1'); page.wait_for_timeout(800)
    # Tres piezas: el llavero y dos copias pegadas (Ctrl+C, Ctrl+V), todas seleccionadas.
    page.evaluate("() => ImaquinaEditor.select([ImaquinaEditor.instanceList()[0].key])")
    for k in ('Control+c', 'Control+v', 'Control+v'):
        page.evaluate("() => document.activeElement && document.activeElement.blur && document.activeElement.blur()"); page.keyboard.press(k); page.wait_for_timeout(700)
    page.evaluate("() => { ImaquinaEditor.select(ImaquinaEditor.instanceList().map(i => i.key)); const r = document.querySelector('#model-preview').getBoundingClientRect(); ImaquinaEditor.contextMenu(r.left + r.width/2, r.top + r.height/2) }")
    page.wait_for_selector('.ctx-menu', timeout=5000); page.wait_for_timeout(300)
    btn = page.locator('[data-ctx="change-filament"]')
    n_sel = page.evaluate("() => (state.editSelection || []).length")
    ok('con varias piezas, «Cambiar filamento / color…» está disponible', n_sel >= 3 and btn.count() == 1 and not btn.is_disabled(), seleccion=n_sel)
    btn.click(); page.wait_for_selector('#modal[open] .many-dlg')
    page.screenshot(path=str(OUT / 'e2e_057_grupo.png'))
    hexes = page.locator('#modal .many-dlg').inner_text()
    page.locator('#modal [data-many-slot="3"]').click(); page.wait_for_timeout(400)
    m = page.evaluate("() => printableParts().map(p => state.form.mapping[p.id])")
    ok('un solo cuadro cambia el filamento de todas las piezas seleccionadas', len(m) >= 2 and all(v == 3 for v in m), mapeo=m)
    ok('consola sin errores (grupo)', not errores(page), errores=errores(page)[:3])
    b.close()

print(f"{sum(r['ok'] for r in R)}/{len(R)} correctas")
(OUT / 'e2e_057.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf8')
