"""Integrado 044: «Guardar como», «Importar» y vista libre del G-code bajo la máquina. Nada se envía a impresoras."""
import hashlib, json, sys
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


def sha(path): return hashlib.sha256(open(path, 'rb').read()).hexdigest()


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950))
    cargar(page, 'referencia_u1.3mf')
    original = page.evaluate("() => state.project.path"); antes = sha(original)
    partes = page.evaluate("() => state.allGeometry.parts.length")
    ok('con proyecto abierto aparecen «Importar…» y «Guardar como…»', page.locator('[data-action=save-as]').count() == 1 and page.locator('[data-action=import-into]').count() == 1)
    # 1) Cambio un color y guardo como archivo nuevo.
    page.evaluate("() => { state.form.colors = [...state.form.colors]; state.form.colors[0] = '#c81e64'; saveWorkspaceSoon() }"); page.wait_for_timeout(900)
    page.locator('[data-action=save-as]').click(); page.wait_for_selector('#save-as-form')
    ok('el diálogo propone «<nombre>_modificado»', page.locator('#save-as-form input[name=name]').input_value() == 'referencia_u1_modificado')
    page.locator('#save-as-form input[name=name]').fill('Mi versión roja')
    with page.expect_download(timeout=180000) as descarga:
        page.locator('#save-as-form button[type=submit]').click()
    page.wait_for_function("() => state.project && /Mi versión roja\\.3mf$/.test(state.project.path) && state.allGeometry && state.form && !state.loading", timeout=180000)
    page.wait_for_timeout(1500)
    nuevo = page.evaluate("() => state.project.path")
    ok('se abre el archivo nuevo con el color cambiado', page.evaluate("() => state.form.colors[0]").lower() == '#c81e64', colores=page.evaluate("() => state.form.colors"))
    ok('el original no cambió', sha(original) == antes)
    ok('mismas piezas que el original', page.evaluate("() => state.allGeometry.parts.length") == partes)
    # 059: sin ventana «Archivo guardado» (como Windows); en el navegador el archivo se descarga directamente.
    ok('sin ventana de confirmación al guardar', not page.evaluate("() => document.getElementById('modal').open"))
    ok('en el navegador se descarga el archivo guardado', descarga.value.suggested_filename == 'Mi versión roja.3mf', archivo=descarga.value.suggested_filename)
    page.screenshot(path=str(OUT / '044_guardar_como.png'))
    # 2) Reabrir el original: sigue con su color propio de antes (sus cambios no se pierden ni se mezclan).
    page.evaluate("p => { state.project = (state.slicer.projects || []).find(x => x.path === p) || {...state.project, path: p}; state.geometry = null; state.workspaceKey = ''; go('preparar') }", original)
    page.wait_for_function("p => state.project.path === p && state.allGeometry && state.form && !state.loading", arg=original, timeout=180000)
    page.wait_for_timeout(1200)
    ok('el original conserva su propio estado', page.evaluate("() => state.form.colors[0]").lower() == '#c81e64')
    # 3) Importar otro archivo a una placa nueva del proyecto abierto.
    page.evaluate("p => { state.project = (state.slicer.projects || []).find(x => x.path === p) || {...state.project, path: p}; state.geometry = null; state.workspaceKey = ''; go('preparar') }", nuevo)
    page.wait_for_function("p => state.project.path === p && state.allGeometry && state.form && !state.loading", arg=nuevo, timeout=180000)
    placas = page.evaluate("() => currentPlates().length"); nuevo_sha = sha(nuevo)
    page.locator('[data-action=import-into]').click(); page.wait_for_selector('#import-form')
    page.set_input_files('#import-form input[type=file]', str(FIX / 'Tres_cuerpos_028.stl'))
    page.locator('#import-form input[value=new]').check()
    page.locator('#import-form button[type=submit]').click()
    page.wait_for_function("() => state.project && /\\+ Tres_cuerpos_028\\.3mf$/.test(state.project.path) && state.allGeometry && state.form && !state.loading", timeout=180000)
    page.wait_for_timeout(2000)
    info = page.evaluate("() => ({plates: currentPlates().map(p => p.id), plate: state.plate, parts: state.allGeometry.parts.length, here: state.geometry.parts.length, color: state.form.colors[0]})")
    ok('se añade una placa nueva y queda elegida', len(info['plates']) == placas + 1 and info['plate'] == info['plates'][-1], info=info)
    ok('la placa nueva tiene la pieza importada', info['here'] == 1 and info['parts'] == partes + 1, info=info)
    ok('el proyecto conserva sus cambios (color)', info['color'].lower() == '#c81e64', info=info)
    ok('el archivo guardado no cambió al importar', sha(nuevo) == nuevo_sha)
    page.screenshot(path=str(OUT / '044_importar.png'))
    # 4) Importar en la placa actual.
    page.locator('.plate-tabs [data-plate]').first.click(); page.wait_for_timeout(800)
    page.locator('[data-action=import-into]').click(); page.wait_for_selector('#import-form')
    page.set_input_files('#import-form input[type=file]', str(FIX / 'imaquina_exact_style.stl'))
    page.locator('#import-form button[type=submit]').click()
    page.wait_for_function("() => /imaquina_exact_style\\.3mf$/.test(state.project.path) && state.allGeometry && !state.loading", timeout=180000)
    page.wait_for_timeout(1500)
    info2 = page.evaluate("() => ({plates: currentPlates().length, plate: state.plate, here: state.geometry.parts.length})")
    ok('importar en la placa actual: misma cantidad de placas y una pieza más ahí', info2['plates'] == placas + 1 and info2['here'] == partes + 1, info=info2)
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

    # 5) 047: la vista libre se quitó a petición del usuario (ver e2e_047.py); el módulo G-code carga el ritmo de la animación.
    b, page = abrir(p, viewport=(1900, 1000), limpio=False)
    page.evaluate("() => go('monitor', 'gcodes')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentWindow && f.contentWindow.ImaquinaGcodeRitmo && f.contentDocument.querySelector('[data-model-panel]') }", timeout=60000)
    fr = page.frame_locator('.monitor-frame iframe'); frame = next(f for f in page.frames if f.url.endswith('/panel.html') or 'panel' in f.url)
    pids = frame.evaluate("() => [...document.querySelectorAll('[data-model-panel]')].map(p => p.dataset.modelPanel)")
    ok('módulo G-code con su panel por impresora y sin vista libre', pids and not frame.evaluate("() => document.querySelectorAll('.imq-free').length"), pids=pids)
    ok('sin G-code se ve «Cargar G-code»', frame.evaluate("() => document.querySelectorAll('.model-empty [data-viewer]').length") >= len(pids))
    b.close()

ok_all = all(r['ok'] for r in R)
(OUT / 'e2e_044.json').write_text(json.dumps(dict(ok=ok_all, resultados=R), ensure_ascii=False, indent=2), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)}")
sys.exit(0 if ok_all else 1)
