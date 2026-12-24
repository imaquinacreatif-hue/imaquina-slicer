"""053: «Abrir proyecto» carga el archivo tal como está guardado. Caso real del usuario: cambió las medidas de un aro
sin guardar y, al volver a abrir el mismo archivo, salió con las medidas cambiadas (91 × 94,55 × 4,93) en lugar de las
originales (92,30 × 95,90 × 5,00, como en Snapmaker Orca). Se prueba también con el mismo archivo ya abierto.
Sandbox: no se envía nada a ninguna impresora."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, errores, OUT, DEV, esperar_guardado
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

ARO = DEV / 'fixtures_usuario' / 'Aro_5mm_cerrado.3mf'
if not ARO.is_file(): ARO = comun.FIX / 'referencia_u1.3mf'
ORIGINAL = [92.3, 95.9, 5.0] if ARO.name.startswith('Aro') else None

def abrir_archivo(page, ruta):
    """Como el botón «+ Abrir proyecto»: elige el archivo y espera a que cargue (cada apertura es una carpeta nueva)."""
    antes = page.evaluate("() => state.project?.path || ''")
    page.set_input_files('#file', str(ruta))
    page.wait_for_function("""a => state.project && state.project.path !== a && state.allGeometry && state.geometry && !state.loading && !state.importStatus
        && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)""", arg=antes, timeout=300000)
    page.wait_for_timeout(1500)
    if page.locator('dialog[open] button', has_text='Cerrar').count(): page.locator('dialog[open] button', has_text='Cerrar').first.click()

MEDIR = """() => { const d = window.ImaquinaEditor?.debug?.(); const i = d?.instances?.[0]; const b = i?.bounds;
  const size = b ? [0, 1, 2].map(k => Math.round((b[1][k] - b[0][k]) * 100) / 100) : null;
  return {size, dims: state.dimensions, plateDims: state.plateDimensions, edits: Object.keys(state.form.objectEdits || {}).length,
          pos: b ? [Math.round((b[0][0] + b[1][0]) / 2), Math.round((b[0][1] + b[1][1]) / 2)] : null} }"""

def cerca(a, b, tol=.06): return a is not None and b is not None and all(abs(x - y) <= tol for x, y in zip(a, b))

def cambiar_sin_guardar(page):
    """Lo que hizo el usuario: medidas nuevas (diálogo Medidas) y la pieza movida, sin «Guardar como»."""
    page.evaluate("""() => { const v = [91, 94.55, 4.93]; state.dimensions = v; state.plateDimensions[state.plate] = v;
      const k = window.ImaquinaEditor.instanceList()[0].key; const e = state.form.objectEdits = {...(state.form.objectEdits || {})};
      e[k] = {position: [172.423081, 133.719883, 0], rotation: [0, 0, 0], scale: [1, 1, 1]}; invalidateObjectPreview?.(); saveWorkspaceSoon(); drawPreview() }""")
    page.wait_for_timeout(2500)

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1908, 1020))
    abrir_archivo(page, ARO)
    m0 = page.evaluate(MEDIR)
    ok('al abrir: las medidas del archivo (como en el programa oficial)', (ORIGINAL is None or cerca(m0['size'], ORIGINAL)) and not m0['dims'] and m0['edits'] == 0, **m0)
    cambiar_sin_guardar(page)
    m1 = page.evaluate(MEDIR)
    ok('cambios hechos sin guardar (medidas y posición)', m1['dims'] == [91, 94.55, 4.93] and m1['edits'] >= 1, **m1)
    # 1) Mismo archivo, con él todavía abierto y cambiado.
    abrir_archivo(page, ARO)
    m2 = page.evaluate(MEDIR)
    ok('«Abrir proyecto» con el mismo archivo abierto: vuelve el original (sin medidas ni posición cambiadas)', not m2['dims'] and not m2['plateDims'] and m2['edits'] == 0 and cerca(m2['size'], m0['size']) and m2['pos'] == m0['pos'], **m2)
    page.screenshot(path=str(OUT / 'e2e_053_abrir_original.png'))
    # 2) Cambiado otra vez, se abre otro archivo y luego el mismo de nuevo (como cerrar y volver a abrir).
    cambiar_sin_guardar(page)
    abrir_archivo(page, comun.FIX / 'referencia_u1.3mf')
    abrir_archivo(page, ARO)
    m3 = page.evaluate(MEDIR)
    ok('«Abrir proyecto» después de otro archivo: vuelve el original', not m3['dims'] and not m3['plateDims'] and m3['edits'] == 0 and cerca(m3['size'], m0['size']), **m3)
    # 3) Lo que se cambia después de abrir sigue guardándose mientras se trabaja (cambiar de impresora y volver no lo pierde).
    cambiar_sin_guardar(page)
    pr = page.evaluate("() => [state.selected, (state.printers || state.slicer?.printers || []).map(x => x.id)]")
    otra = next((x for x in pr[1] if x != pr[0]), None)
    if otra:
        page.evaluate("id => { const s = document.querySelector('#destination'); s.value = id; s.dispatchEvent(new Event('change', {bubbles: true})) }", otra); page.wait_for_timeout(4000)
        page.wait_for_function("() => !state.loading && state.form", timeout=120000)
        page.evaluate("id => { const s = document.querySelector('#destination'); s.value = id; s.dispatchEvent(new Event('change', {bubbles: true})) }", pr[0]); page.wait_for_timeout(4000)
        page.wait_for_function("() => !state.loading && state.form", timeout=120000); page.wait_for_timeout(1500)
    m4 = page.evaluate(MEDIR)
    ok('mientras se trabaja, los cambios no se pierden al cambiar de impresora y volver', m4['dims'] == [91, 94.55, 4.93], otra=bool(otra), **m4)
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

fallas = [r for r in R if not r['ok']]
(OUT / 'e2e_053_abrir.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"{len(R) - len(fallas)}/{len(R)}")
sys.exit(1 if fallas else 0)
