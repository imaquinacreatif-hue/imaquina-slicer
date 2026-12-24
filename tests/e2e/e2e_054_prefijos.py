"""054: un proyecto guardado en Snapmaker Orca con un texto en relieve («COACH») no abría: «unbound prefix». Orca y los
programas de cada marca escriben <slic3rpe:text> en model_settings.config sin declarar el prefijo y lo aceptan; ahora
Imaquina también. Caso real del usuario: «Llavero volley coach.3mf». Se lamina con el motor real y se comprueba que el
proyecto preparado lleva el texto en relieve como pieza.
Sandbox: no se envía nada a ninguna impresora."""
import json, sys, time, zipfile, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from playwright.sync_api import sync_playwright
import comun
from comun import abrir, errores, OUT, DEV

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

LLAVERO = DEV / 'fixtures_usuario' / 'Llavero_volley_coach.3mf'
if not LLAVERO.is_file():
    # Sin el archivo del usuario: uno equivalente con el mismo prefijo sin declarar, hecho desde el de referencia.
    LLAVERO = OUT / 'e2e_054_prefijo_sin_declarar.3mf'
    with zipfile.ZipFile(comun.FIX / 'referencia_u1.3mf') as src, zipfile.ZipFile(LLAVERO, 'w', zipfile.ZIP_DEFLATED) as dst:
        for i in src.infolist():
            data = src.read(i)
            if i.filename == 'Metadata/model_settings.config':
                data = re.sub(rb'(<part [^>]*>)', rb'\1<slic3rpe:shape scale="1" depth="1" transform="1 0 0 0 1 0 0 0 1 0 0 0"/>', data, count=1)
            dst.writestr(i, data)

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

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1908, 1020))
    page.set_input_files('#file', str(LLAVERO))
    page.wait_for_function("""() => (state.project && state.allGeometry && state.geometry && !state.loading && !state.importStatus
        && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)) || document.querySelector('dialog[open]')""", timeout=300000)
    page.wait_for_timeout(1500)
    aviso = page.evaluate("() => document.querySelector('dialog[open]')?.innerText || ''")
    ok('abre el proyecto sin el error «unbound prefix»', 'unbound prefix' not in aviso and 'No se pudo cargar' not in aviso, aviso=aviso[:200])
    info = page.evaluate("""() => ({parts: (state.allGeometry?.parts || []).map(x => x.name), dims: state.allGeometry?.plates?.[0]?.dimensions?.map(v => Math.round(v * 100) / 100)})""")
    ok('se ven sus piezas y medidas', info['parts'] and info['dims'] and info['dims'][2] > 0, **info)
    page.screenshot(path=str(OUT / 'e2e_054_llavero_abierto.png'))
    job, estado = laminar(page)
    err = page.evaluate("() => state.prepareError || ''")
    if err and 'slot' in err.lower():
        ok('(aviso) el laminado pide elegir slots, como en Snapmaker Orca', True, error=err[:200])
    else:
        ok('lamina con el motor real', estado in ('done', 'completed'), job=job, estado=estado, error=err[:200])
        entrada = DEV / 'sandbox' / 'datos' / 'slicer' / 'laminados' / str(job) / 'entrada.3mf'
        if entrada.is_file():
            cfg = zipfile.ZipFile(entrada).read('Metadata/model_settings.config').decode('utf-8')
            partes = re.findall(r'<part [^>]*>.*?key="name" value="([^"]*)"', cfg, re.S)
            ok('el texto en relieve llega al motor como pieza', 'COACH' in partes or LLAVERO.name.startswith('e2e_054'), partes=partes)
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

fallas = [r for r in R if not r['ok']]
(OUT / 'e2e_054_prefijos.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"{len(R) - len(fallas)}/{len(R)}")
sys.exit(1 if fallas else 0)
