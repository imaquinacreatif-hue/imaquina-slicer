"""Integrado 041: el panel dice «Conectando…» mientras el servicio no responde, y la alerta del Monitor vuelve si la ventana de avisos no los recibe. No se envía nada a ninguna impresora."""
import json, sys, time
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950)); corte = dict(taller=True, avisos=False)

    def taller(route):
        if corte['taller'] and route.request.frame != page.main_frame:
            route.abort(); return
        route.fallback()

    def avisos(route):
        if corte['avisos']:
            route.abort(); return
        route.fallback()
    page.route('**/api/taller*', taller); page.route('**/slicer-api/notices*', avisos)
    page.locator('#nav button[data-page="monitor"]').first.click()
    marco = lambda: next(f for f in page.frames if f != page.main_frame and '/api' not in f.url and f.url.startswith('http'))
    page.wait_for_timeout(9000); f = marco(); t = f.evaluate("() => document.getElementById('imaquina-connecting')?.textContent || ''")
    ok('mientras no responde dice que está conectando', 'Conectando con el servicio' in t and 'siguen registradas' in t, t=t); page.screenshot(path=str(OUT / '041_conectando.png'))
    corte['taller'] = False; page.wait_for_timeout(9000)
    ok('al responder aparecen las impresoras', f.evaluate("() => !document.getElementById('imaquina-connecting')") and 'PRUEBA' in f.evaluate("() => document.body.innerText"), t=f.evaluate("() => document.body.innerText.slice(0, 400)"))
    alerta = "() => { floatingAlerts([['printer-test-u1', {incident: {id: 't1', job: 'j', status: 'alerting', count: 1, deadline: Date.now() + 60000}}]]); const d = document.getElementById('floating-vision-alert'); const o = !!d?.open; d?.close(); return o }"
    page.wait_for_timeout(2500); ok('con los avisos funcionando, la del Monitor no se repite', f.evaluate(alerta) is False)
    corte['avisos'] = True; page.wait_for_timeout(12000); ok('si la ventana de avisos no los recibe, se ve la del Monitor', f.evaluate(alerta) is True)
    corte['avisos'] = False; page.wait_for_timeout(3000); ok('y al volver, otra vez una sola', f.evaluate(alerta) is False)
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'en'}).then(() => ImaquinaI18n.set('en'))"); corte['taller'] = True
    page.reload(); page.wait_for_timeout(2500); page.locator('#nav button[data-page="monitor"]').first.click(); page.wait_for_timeout(9000); f = marco()
    t = f.evaluate("() => document.getElementById('imaquina-connecting')?.textContent || ''"); ok('en inglés', 'Connecting to the program service' in t, t=t)
    corte['taller'] = False; page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'es'}).then(() => ImaquinaI18n.set('es'))"); page.wait_for_timeout(1500)
    errs = [l for l in page.logs if 'pageerror' in l]; ok('sin errores', not errs, errs=errs[:4]); esperar_guardado(page); b.close()
print('%d/%d' % (sum(r['ok'] for r in R), len(R)))
sys.exit(0 if all(r['ok'] for r in R) else 1)
