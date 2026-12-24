"""061: mide cuánto tarda el Laminador al cambiar de impresora (ida y vuelta) y qué peticiones se llevan el tiempo.
Solo navegador de pruebas y servidor de sandbox."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, OUT
from playwright.sync_api import sync_playwright
ARCH = sys.argv[1] if len(sys.argv) > 1 else 'Starship.3mf'
LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"
with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000))
    reqs = []
    page.on('requestfinished', lambda r: reqs.append((r.url.split('?')[0].split('8799')[-1], round(r.timing['responseEnd']), r.method)))
    cargar(page, ARCH); page.wait_for_function(LISTO, timeout=180000); page.wait_for_timeout(1500)
    pids = page.evaluate("() => printers().map(p => p.id)"); u1 = page.evaluate("() => state.selected"); otra = next(i for i in pids if 'ad5x' in i)
    page.locator(f'#mesas [data-mesa="{otra}"]').click(); page.wait_for_function("d => state.selected === d && !state.project", arg=otra, timeout=60000)
    cargar(page, sys.argv[2] if len(sys.argv) > 2 else 'Tres_cuerpos_028.stl'); page.wait_for_function(LISTO, timeout=180000); page.wait_for_timeout(1500)
    res = []
    for destino in [u1, otra, u1, otra]:
        page.evaluate("() => { window.__g = state.geometry; document.querySelectorAll('canvas').forEach(c => c.dataset.medido = '1') }")
        reqs.clear(); t0 = time.time()
        page.locator(f'#mesas [data-mesa="{destino}"]').click()
        try: page.wait_for_function("d => state.selected === d && !state.loading && state.geometry && state.geometry !== window.__g && state.form", arg=destino, timeout=30000)
        except Exception: print('ESTADO', page.evaluate("() => ({sel: state.selected, loading: state.loading, g: !!state.geometry, same: state.geometry === window.__g, form: !!state.form, proj: state.project?.name, page: state.page, mesas: JSON.stringify(ImaquinaMesas._mesas()).slice(0, 300)})")); raise
        t1 = time.time() - t0
        page.wait_for_function("() => !document.querySelector('.processing:not([hidden]), #processing:not([hidden])')", timeout=60000)
        dt = time.time() - t0; page.wait_for_timeout(1200)
        tops = sorted(reqs, key=lambda x: -x[1])[:6]
        res.append(dict(destino=destino, modelo_visible=round(t1, 2), segundos=round(dt, 2), peticiones=len(reqs), lentas=tops)); print(json.dumps(res[-1], ensure_ascii=False), flush=True)
    b.close()
(OUT / f'medir_061_{Path(ARCH).stem}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
