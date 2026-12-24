"""044: pestaña «Multimaterial» en Ajustes de impresión, con los ajustes y nombres del laminador oficial de cada marca.
Lo cambiado «solo para esta impresión» llega al G-code y a la torre de purga del editor. No envía nada a ninguna impresora."""
import json, sys
import comun
from comun import *
from e2e_motor import laminar


def destino(page, pid):
    comun.pestana(page, 'impresora'); page.select_option('#destination', pid)
    page.wait_for_function("id => state.selected === id && state.form && state.options?.machine && !state.loading", arg=pid, timeout=60000)
    page.wait_for_timeout(700)


def gcode(page, jid, *claves):
    return page.evaluate("""([id, ks]) => fetch('/slicer-api/artifact?job=' + id + '&kind=gcode').then(r => r.text()).then(t => Object.fromEntries(ks.map(k => [k, (t.match(new RegExp('^; ' + k + ' = (.*)$', 'm')) || [])[1]])))""", [jid, claves])

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


def campos(page):
    return page.evaluate("() => api('/slicer-api/profile-editor?id=' + encodeURIComponent(state.form.process) + '&kind=process').then(d => d.fields.filter(f => f.group === 'Multimaterial').map(f => [f.key, f.label, f.section]))")


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 900))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    destino(page, 'printer-test-u1')

    comun.pestana(page, 'impresora'); page.locator('[data-action="process-editor"]').click(); page.wait_for_selector('#modal[open] #once-editor', timeout=15000)
    tab = page.locator('[data-editor-tab]', has_text='Multimaterial')
    ok('hay pestaña «Multimaterial» en Ajustes de impresión', tab.count() == 1, pestañas=page.locator('[data-editor-tab]').all_inner_texts())
    tab.click(); page.wait_for_timeout(300)
    grupo = page.locator('[data-editor-group]:not([hidden])')
    secciones = grupo.locator('.editor-section').all_inner_texts()
    ok('secciones como el programa oficial (Snapmaker Orca)', secciones[:1] == ['Torre de Purga'] and 'Prevención de rezumado' in secciones and 'Avanzado' in secciones, secciones=secciones)
    u1 = campos(page)
    ok('U1: los ajustes que tiene Snapmaker Orca', len(u1) >= 30 and 'prime_tower_skip_points' not in [k for k, *_ in u1], n=len(u1))
    ok('nombres oficiales', any(l == 'Volumen de purga' for _, l, _ in u1), muestras=u1[:6])
    page.screenshot(path=str(OUT / '044_multimaterial.png'))
    for k, v in (('prime_tower_width', '40'), ('prime_volume', '30'), ('wipe_tower_extra_spacing', '130')):
        page.locator(f'[data-setting="{k}"]').fill(v)
    page.locator('#once-editor').click(); page.wait_for_function("() => !document.querySelector('#modal').open", timeout=15000)
    once = page.evaluate("() => state.form.onceSettings?.process || {}")
    ok('se guardan solo para esta impresión', str(once.get('prime_volume')) == '30' and str(once.get('wipe_tower_extra_spacing')).rstrip('%') == '130', once=once)
    try:
        page.wait_for_function("() => state.layoutSettings?.primeTower?.width === 40", timeout=20000); torre = True
    except Exception:
        torre = False
    ok('la torre del editor usa el ancho nuevo', torre, torre=page.evaluate("() => state.layoutSettings?.primeTower"))
    job, err = laminar(page)
    g = gcode(page, job['id'], 'prime_tower_width', 'prime_volume', 'wipe_tower_extra_spacing') if job else {}
    ok('llegan al G-code', g == {'prime_tower_width': '40', 'prime_volume': '30', 'wipe_tower_extra_spacing': '130%'}, g=g, err=err)

    # «Purgar en este objeto» con un archivo pintado: el motor deja de imprimir los otros colores; se avisa antes y después.
    comun.pestana(page, 'impresora'); page.locator('[data-action="process-editor"]').click(); page.wait_for_selector('#modal[open] #once-editor', timeout=15000)
    page.locator('[data-editor-tab]', has_text='Multimaterial').click()
    page.locator('[data-setting="flush_into_objects"]').check()
    nota = page.locator('[data-field="flush_into_objects"] .field-note')
    ok('aviso junto a «Purgar en este objeto»', nota.count() == 1 and 'otros colores' in nota.inner_text())
    page.locator('#once-editor').click(); page.wait_for_function("() => !document.querySelector('#modal').open", timeout=15000)
    job, err = laminar(page); page.wait_for_timeout(800)
    aviso = page.locator('[data-job-warning]').all_inner_texts()
    ok('tras laminar, el aviso en el resultado', any('Purgar en este objeto' in a for a in aviso), aviso=aviso, err=err)

    destino(page, 'printer-test-ke'); ke = [k for k, *_ in campos(page)]
    ok('Ender-3 V3 KE: sin los ajustes que Creality Print no tiene', 'wipe_tower_wall_type' not in ke and 'prime_volume' in ke, n=len(ke))
    destino(page, 'printer-test-ad5x'); ad = campos(page)
    ok('AD5X: todos los de Orca-Flashforge', 'wipe_tower_wall_type' in [k for k, *_ in ad] and len(ad) == 39, n=len(ad))
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'en'}).then(() => ImaquinaI18n.set('en'))"); page.wait_for_timeout(500)
    en = campos(page)
    ok('en inglés, los nombres originales', any(l == 'Prime volume' for _, l, _ in en))
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'es'}).then(() => ImaquinaI18n.set('es'))")
    ok('consola sin errores', not errores(page), errores=errores(page)[:5])
    b.close()

(OUT / 'e2e_044_multimaterial.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
