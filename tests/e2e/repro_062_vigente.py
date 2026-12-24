"""062: tras laminar, cambiar de vista o de máquina y volver no debe pedir laminar otra vez. Solo sandbox."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, OUT
from playwright.sync_api import sync_playwright
ARCH = sys.argv[1] if len(sys.argv) > 1 else 'Tres_cuerpos_028.stl'
LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"
INFO = """async () => { await refreshSlicerJobs(); const all = (state.slicer.jobs||[]).filter(j => j.status === 'completed');
  const m = all.filter(j => j.printer === state.selected && jobMatches(j)).sort((a, b) => b.created - a.created);
  return {sel: state.selected, bed: state.bed, plate: state.plate, overview: !!state.overview, page: state.page, matches: m.length,
    current: m.filter(j => jobCurrent(j)).length, sig: window.ImaquinaEditor.layoutSignature(), jobSig: m[0]?.report?.layoutSignature,
    layerJob: !!state.layerJob, newest: m[0] && (Date.now() - m[0].created) / 1000 | 0, newestCurrent: !!m[0] && jobCurrent(m[0]), err: state.prepareError || null, stale: !!document.querySelector('.job-stale'), slice: document.querySelector('[data-action="integrated-slice"]')?.outerHTML.slice(0, 160)} }"""


def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.wait_for_timeout(1500)
    if page.evaluate("() => !!currentSliceJob()"):
        print('ya había un laminado vigente: el botón Laminar está inhabilitado', page.locator('[data-action="integrated-slice"]').first.is_disabled())
        page.evaluate("() => { state.autoLayerJob = currentSliceJob().id; maybeAutoPreview() }"); return
    page.locator('[data-action="integrated-slice"]').first.click()
    page.wait_for_function("ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))", arg=list(antes), timeout=600000, polling=500)
    for _ in range(900):
        if page.evaluate("async () => { await refreshSlicerJobs(); return !(state.slicer.jobs||[]).some(j => j.status === 'running') }"): break
        time.sleep(1)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000), vigente=True)
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id"); otra = page.evaluate("() => printers().find(p => /ad5x/i.test(p.model||''))?.id")
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)
    cargar(page, ARCH); page.wait_for_function(LISTO, timeout=180000); page.wait_for_timeout(1500)
    laminar(page); page.wait_for_timeout(2500)
    out = {'tras laminar': page.evaluate(INFO)}
    for nombre, ir, volver in [
        ('vista monitor y volver', lambda: page.locator('[data-page="monitor"]').first.click(), lambda: page.locator('[data-page="preparar"]').first.click()),
        ('vista costos y volver', lambda: page.locator('[data-page="costos"]').first.click(), lambda: page.locator('[data-page="preparar"]').first.click()),
        ('otra máquina y volver', lambda: page.locator(f'#mesas [data-mesa="{otra}"]').click(), lambda: page.locator(f'#mesas [data-mesa="{u1}"]').click()),
        ('cama 2 y volver', lambda: page.locator('#camas [data-cama-add]').click(), lambda: page.locator('#camas [data-cama="1"]').click()),
    ]:
        try:
            ir(); page.wait_for_timeout(2500); volver(); page.wait_for_function(LISTO, timeout=120000); page.wait_for_timeout(3500)
            out[nombre] = page.evaluate(INFO)
        except Exception as e:
            out[nombre] = 'error ' + str(e)[:200]
        print(nombre, json.dumps(out[nombre], ensure_ascii=False)[:600], flush=True)
    b.close()
(OUT / 'repro_062_vigente.json').write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')
