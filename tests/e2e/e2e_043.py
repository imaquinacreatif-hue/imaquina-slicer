"""Integrado 043: último laminado al abrir, Monitor que no se congela, costos en vivo y genéricos. Nada se envía a impresoras."""
import json, sys
import comun
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950), limpio=False); page.wait_for_timeout(2500)
    # 1) Al abrir el programa (sin proyecto) se puede ver el último laminado.
    btn = page.locator('[data-action=last-slice]')
    ok('al abrir, «Ver último laminado» disponible', btn.count() == 1 and btn.is_enabled())
    btn.click(); page.wait_for_function("() => state.project && state.geometry && !state.loading", timeout=180000)
    page.wait_for_function("() => state.view === 'layers'", timeout=300000)
    ok('abre su proyecto y enseña sus capas', page.evaluate("() => Boolean(state.layers && state.layerJob)"))
    page.screenshot(path=str(OUT / '043_ultimo_laminado.png'))
    # 2) Genéricos del programa oficial en la AD5X.
    ad = page.evaluate("() => printers().find(p => /AD5X/.test(p.model || ''))?.id")
    names = page.evaluate("id => api('/slicer-api/profiles?model=' + encodeURIComponent(printers().find(p => p.id === id).model === 'AD5X' ? 'Flashforge AD5X' : printers().find(p => p.id === id).model) + '&printer=' + encodeURIComponent(id)).then(o => o.filaments.map(f => f.name)).catch(() => null)", ad) if ad else None
    if names is None:
        names = page.evaluate("async id => { state.selected = id; render(); await new Promise(r => setTimeout(r, 4000)); return (state.options?.filaments || []).map(f => f.name) }", ad)
    ok('la AD5X ofrece Generic PETG @System', 'Generic PETG @System' in (names or []), n=(names or [])[:60])
    # 3) El Monitor se queda andando y del mismo tamaño al ir a otro módulo.
    page.evaluate("() => go('monitor', 'dashboard')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentDocument && f.contentDocument.readyState === 'complete' && f.contentWindow.innerWidth > 0 }", timeout=60000)
    page.wait_for_timeout(1200)
    antes = page.evaluate("() => { const w = document.querySelector('.monitor-frame iframe').contentWindow; w.__t = 0; (function f() { w.__t++; w.requestAnimationFrame(f) })(); return [w.innerWidth, w.innerHeight] }")
    page.evaluate("() => go('bobinas')"); page.wait_for_timeout(2500)
    oculto = page.evaluate("() => { const w = document.querySelector('.monitor-frame iframe').contentWindow, f = document.querySelector('.monitor-frame'); return {t: w.__t, size: [w.innerWidth, w.innerHeight], vis: getComputedStyle(f).visibility, hidden: f.hidden} }")
    ok('oculto sigue andando con el mismo tamaño', oculto['t'] > 20 and oculto['size'] == antes and oculto['vis'] == 'hidden' and oculto['hidden'], antes=antes, oculto=oculto)
    ok('oculto no tapa los clics', page.evaluate("() => !document.elementFromPoint(innerWidth / 2, innerHeight / 2).closest('.monitor-frame')"))
    # 4) Bobinas: el centro es de la impresión; lo de la bobina dice «Queda».
    vivo = {'live': {'printer-test-u1|1': dict(percent=88, grams=343.5, meters=115.2, total=389.8, active=True, paused=False)}}
    page.route('**/slicer-api/spools-live', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, **vivo))))
    page.evaluate("() => go('bobinas')"); page.wait_for_selector('.sp-tabs', timeout=15000); comun.bobinas_pestana(page, 'imp'); page.wait_for_selector('[data-wheel="printer-test-u1|1"] .reel-live', timeout=15000)
    t = page.locator('[data-wheel="printer-test-u1|1"]').inner_text()
    ok('centro: Impresión 88 % · 343,5 g de 389,8 g', 'Impresión' in t and '88 %' in t and 'de 389' in t, t=t)
    page.locator('[data-place="printer-test-u1|1"]').screenshot(path=str(OUT / '043_bobina.png')); page.unroute('**/slicer-api/spools-live')
    # 5) Costos: página, registro de una máquina y cálculo en vivo (datos simulados de una impresión).
    page.evaluate("() => go('costos')"); page.wait_for_selector('[data-cost-gear]', timeout=15000)   # 044: el engrane abre los costos
    pid = page.evaluate("() => printers()[0].id")
    page.locator(f'[data-cost-gear="{pid}"]').first.click(); f = page.locator('[data-cost-form]').first
    for k, v in dict(price='1200', lifeHours='3000', watts='200', kwh='0.1', maintenancePct='15', partsPct='10').items():
        f.locator(f'input[name={k}]').fill(v)
    f.locator('button.primary').click(); page.wait_for_timeout(1500)
    real = page.evaluate("() => api('/slicer-api/costs')"); h = real['machines'][pid]['hourly']
    ok('guarda y calcula por hora', abs(h['wear'] - .4) < 1e-6 and abs(h['power'] - .02) < 1e-6 and abs(h['maintenance'] - .06) < 1e-6 and abs(h['parts'] - .04) < 1e-6, h=h)
    fake = dict(real); fake['printing'] = {pid: dict(name='PRUEBA', file='pieza.gcode', status='printing', elapsed=7200, remaining=3600, priced=True,
        filament=[dict(slot=1, grams=100., total=150., color='#101010', spool=dict(number=1, brand='Generic', material='PLA', name='Negro'), perGram=.025, cost=2.5, costTotal=3.75)],
        time=dict(wear=.8, power=.04, maintenance=.12, parts=.08), timeEnd=dict(wear=1.2, power=.06, maintenance=.18, parts=.12), now=3.54, end=5.31)}
    page.route('**/slicer-api/costs', lambda r: r.fulfill(json=fake) if r.request.method == 'GET' else r.continue_())
    page.evaluate("() => go('bobinas')"); page.evaluate("() => go('costos')"); page.wait_for_selector('[data-cost-live]', timeout=15000)
    t = page.locator('[data-cost-live]').inner_text()
    ok('en vivo: gramos y costo por color, tiempo y total', '100 g' in t and '2,50' in t and '2 h 00 min' in t and '3,54' in t and '5,31' in t, t=t)
    page.screenshot(path=str(OUT / '043_costos.png'), full_page=True)
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'en'}).then(() => ImaquinaI18n.set('en'))")
    try: page.wait_for_function("() => document.querySelector('#content').innerText.includes('Workshop total')", timeout=20000)
    except Exception: pass
    t = page.locator('#content').inner_text(); ok('en inglés', 'Print in progress' in t and 'Workshop total' in t and 'Filament' in t and 'Wear' in t, t=t[:500])
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'es'}).then(() => ImaquinaI18n.set('es'))"); page.unroute('**/slicer-api/costs')
    errs = errores(page); ok('sin errores', not errs, errs=errs[:4]); esperar_guardado(page); b.close()
print('%d/%d' % (sum(r['ok'] for r in R), len(R)))
sys.exit(0 if all(r['ok'] for r in R) else 1)
