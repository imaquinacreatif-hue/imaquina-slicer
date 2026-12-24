"""055: la marca de una pausa (la que trae el archivo o la que pone el usuario) se dibuja a la altura de su capa en la
barra de capas, en la vista normal y en la ampliada (antes quedaba arriba del todo). Sandbox: no se envía nada."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, OUT
from playwright.sync_api import sync_playwright

def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
    page.locator('.viewport-rail .rail-slice').click()
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    nuevos = [j for j in page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)") if j not in antes]
    for _ in range(900):
        if not nuevos: break
        if page.evaluate("async id => { await refreshSlicerJobs(); return state.slicer.jobs.find(j => j.id === id)?.status }", nuevos[0]) != 'running': break
        time.sleep(1)
    return nuevos[0] if nuevos else None

MIDE = """() => { const l=state.layers, m=[...document.querySelectorAll('[data-pause-marker]')].map(b=>{const r=b.getBoundingClientRect(),cs=getComputedStyle(b);return {n:b.dataset.pauseMarker,style:b.getAttribute('style'),top:r.top,bottom:r.bottom,cssBottom:cs.bottom,cssTop:cs.top,parent:b.parentElement.id,pr:(()=>{const p=b.parentElement.getBoundingClientRect();return [p.top,p.bottom,p.height]})(),rail:b.closest('.lam-layers,.viewport-rail')?.className}});
 const s=document.querySelector('#layer-slider')?.getBoundingClientRect(); return {capas:l?.layers.length, pausas:l?.pauses, eventos:l?.pauseEvents, slider:s&&[s.top,s.bottom], stageFull:state.stageFull, view:state.view, m} }"""

R = []
def ok(nombre, cond, **info):
    R.append(cond); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:300], flush=True)

def revisa(page, vista):
    d = page.evaluate(MIDE); top, bot = d['slider']; n = len(d['capas'] and d['m'] or [])
    for m in d['m']:
        esperado = bot - (int(m['n']) - 1) / (d['capas'] - 1) * (bot - top); centro = (m['top'] + m['bottom']) / 2
        ok(f'{vista}: pausa de la capa {m["n"]} de {d["capas"]} a la altura de su capa', abs(centro - esperado) < 12, centro=round(centro), esperado=round(esperado))
    page.evaluate("async () => { await savePauseLayers([...state.layers.pauses, 20]) }"); page.wait_for_timeout(800)
    m = page.evaluate(MIDE)['m']; m20 = [x for x in m if x['n'] == '20']
    ok(f'{vista}: una pausa añadida en la capa 20 también va en su capa', m20 and abs((m20[0]['top'] + m20[0]['bottom']) / 2 - (bot - 19 / (d['capas'] - 1) * (bot - top))) < 12)
    page.evaluate("async () => { await savePauseLayers(state.layers.pauses.filter(n => n !== 20)) }"); page.wait_for_function("() => !state.pauseSaving", timeout=120000)
    return n

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    job = laminar(page); print('job', job)
    page.evaluate("async id => { await loadJobLayers(id) }", job); page.wait_for_timeout(1500)
    if page.evaluate("() => state.view") != 'layers': page.locator('[data-action="view-layers"]').first.click(); page.wait_for_timeout(800)
    ok('el archivo trae una pausa y se detecta', page.evaluate("() => state.layers.pauses.length") >= 1)
    revisa(page, 'vista ampliada'); page.screenshot(path=str(OUT / 'e2e_055_pausa_ampliada.png'))
    page.evaluate("() => setStageFull(false)"); page.wait_for_timeout(1000)
    revisa(page, 'vista normal'); page.screenshot(path=str(OUT / 'e2e_055_pausa_normal.png'))
    b.close()
print(f'{sum(map(bool, R))}/{len(R)} correctas')
