"""062: mide abrir un 3MF grande, crear la cama 2 y cambiar entre camas de la misma impresora: tiempo hasta ver el
modelo, peticiones más lentas y bloqueos de la pantalla (tareas largas del hilo principal). Solo sandbox."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, OUT
from playwright.sync_api import sync_playwright
ARCH = sys.argv[1] if len(sys.argv) > 1 else 'prueba1_pausa_u1.3mf'
LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"
OBS = """() => { window.__lt = []; try { new PerformanceObserver(l => l.getEntries().forEach(e => window.__lt.push(Math.round(e.duration))))
  .observe({type: 'longtask', buffered: false}) } catch (e) {} }"""


def paso(page, reqs, nombre, accion, espera, arg=None):
    reqs.clear(); page.evaluate("() => window.__lt = []"); t0 = time.time(); accion()
    page.wait_for_function(espera, arg=arg, timeout=180000); t1 = time.time() - t0
    page.wait_for_timeout(1500)
    lt = page.evaluate("() => window.__lt")
    r = dict(paso=nombre, segundos=round(t1, 2), bloqueo_max_ms=max(lt or [0]), bloqueo_total_ms=sum(lt), peticiones=len(reqs),
             lentas=sorted(reqs, key=lambda x: -x[1])[:5])
    print(json.dumps(r, ensure_ascii=False), flush=True); return r


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000))
    reqs = []
    page.on('requestfinished', lambda r: reqs.append((r.url.split('?')[0].split('8799')[-1], round(r.timing['responseEnd']), r.method)))
    page.evaluate(OBS)
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id")
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)
    res = []
    res.append(paso(page, reqs, 'abrir archivo', lambda: page.set_input_files('#file', str(Path(__file__).parents[3] / 'fixtures' / ARCH)), LISTO))
    page.wait_for_timeout(1500)
    res.append(paso(page, reqs, 'nueva cama 2', lambda: page.locator('#camas [data-cama-add]').click(), "() => state.bed === '2' && !state.project"))
    res.append(paso(page, reqs, 'abrir archivo en cama 2', lambda: page.set_input_files('#file', str(Path(__file__).parents[3] / 'fixtures' / ARCH)), LISTO))
    for destino in ['1', '2', '1', '2']:
        page.evaluate("() => { window.__g = state.geometry }")
        res.append(paso(page, reqs, 'cambiar a cama ' + destino, lambda: page.locator(f'#camas [data-cama="{destino}"]').click(),
                        "d => state.bed === d && !state.loading && state.geometry && state.geometry !== window.__g && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)", destino))
    b.close()
(OUT / f'medir_062_{Path(ARCH).stem}.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
