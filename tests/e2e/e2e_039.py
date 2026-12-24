"""Integrado 039: ver solo la placa elegida, casillas al imprimir, consumo en el carrete. No se envía nada a ninguna impresora."""
import json, sys
import comun
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950))
    enviados = []
    page.route('**/slicer-api/send', lambda r: (enviados.append(json.loads(r.request.post_data)), r.fulfill(status=200, content_type='application/json', body='{"ok":true,"message":"Prueba"}')))
    cargar(page, 'Starship.3mf')
    page.select_option('#destination', 'printer-test-u1')
    page.wait_for_function("() => state.options?.machine?.bed && !state.loading", timeout=60000); page.wait_for_timeout(1200)
    lee = lambda: page.evaluate("() => ({n: imaquinaPlates.list().length, vecinas: ImaquinaEditor.neighbors ? ImaquinaEditor.neighbors().length : null, dibujadas: document.querySelector('#model-preview').dataset.plates, placa: state.plate, solo: !!state.soloPlate, vista: state.overview})")
    e0 = lee(); ok('al abrir se ven todas las placas', not e0['solo'] and e0['n'] > 1, e=e0)
    page.screenshot(path=str(OUT / 'e2e039_todas.png'))
    page.locator('.plate-tabs [data-plate="2"]').click(); page.wait_for_timeout(1200); e1 = lee()
    page.screenshot(path=str(OUT / 'e2e039_sola.png'))
    ok('al pulsar una placa se ve solo esa', e1['solo'] and e1['placa'] == '2' and e1['dibujadas'] != e0['dibujadas'], e0=e0, e1=e1)
    page.locator('.plate-tabs [data-plate="3"]').click(); page.wait_for_timeout(900); e2 = lee(); ok('al pulsar otra se ve solo la otra', e2['solo'] and e2['placa'] == '3' and e2['dibujadas'] == e1['dibujadas'], e=e2)
    page.locator('[data-plate-all]').click(); page.wait_for_timeout(1200); e3 = lee(); ok('«Todas las placas» las muestra todas', not e3['solo'] and e3['dibujadas'] == str(e0['n']) and not e3['vista'], e=e3)
    page.locator('[data-plate-overview]').click(); page.wait_for_timeout(1200); ok('las miniaturas siguen estando', page.locator('.plate-card').count() == e0['n'])
    page.locator('.plate-card').nth(1).click(); page.wait_for_timeout(900); ok('una miniatura abre solo esa placa', lee()['solo'] and lee()['placa'] == '2')

    # casillas al imprimir
    for destino, flujo in (('printer-test-u1', True), ('printer-test-ke', False)):
        page.evaluate("""d => { state.slicer.jobs = [{id: 'prueba-039', printer: d, name: 'prueba', status: 'completed', schemaVersion: 1, report: {materials: ['PLA'], colors: ['#fff']}}, ...state.slicer.jobs.filter(j => j.id !== 'prueba-039')]; sendDialog('prueba-039') }""", destino)
        page.wait_for_selector('[data-print-option="flow"]'); v = page.evaluate("() => Object.fromEntries([...document.querySelectorAll('[data-print-option]')].map(i => [i.dataset.printOption, i.disabled]))")
        ok('sin pedir inicio las casillas no se usan ' + destino, all(v.values()), v=v)
        page.check('#start-print'); ok('flujo según el equipo ' + destino, page.locator('[data-print-option="flow"]').is_enabled() == flujo)
        if flujo:
            page.check('[data-print-option="timelapse"]'); page.check('[data-print-option="flow"]'); page.locator('#modal').screenshot(path=str(OUT / 'e2e039_casillas.png')); page.check('#confirm-transfer'); page.click('#send-confirm'); page.wait_for_timeout(900)
            ok('se manda justo lo elegido', len(enviados) == 1 and enviados[0].get('options') == dict(timelapse=True, flow=True, level=False) and enviados[0].get('start') is True, e=enviados)
        else:
            page.keyboard.press('Escape')

    # carrete en vivo
    vivo = {'live': {'printer-test-u1|1': dict(percent=37.4, grams=145.8, meters=48.9, total=389.8, active=True, paused=False), 'printer-test-u1|2': dict(percent=4.2, grams=0.24, meters=.08, total=5.65, active=False, paused=False)}}
    page.route('**/slicer-api/spools-live', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, **vivo))))
    page.locator('#nav button[data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs'); comun.bobinas_pestana(page, 'imp'); page.wait_for_selector('[data-wheel="printer-test-u1|1"] .reel-live.on'); t = page.locator('[data-wheel="printer-test-u1|1"]').inner_text()
    ok('en el centro van %, peso y metros', '37 %' in t and '145' in t and '48' in t, t=t)
    ok('043: dice que es de la impresión y de cuánto', 'Impresión' in t and 'de 389' in t, t=t)
    def con_bobina(route):      # el sandbox no tiene bobinas: se simula una cargada en la ranura 1 de la U1
        r = route.fetch(); d = r.json(); d.setdefault('spools', []).append(dict(id='prueba-043', number=99, brand='Generic', material='PLA', name='Prueba', color='#ff6600', initial=1000, remaining=600, unknown=False))
        d.setdefault('slots', {})['printer-test-u1|1'] = 'prueba-043'; route.fulfill(response=r, json=d)
    page.route('**/slicer-api/spools', lambda r: con_bobina(r) if r.request.method == 'GET' else r.continue_())
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(800); page.locator('#nav button[data-page="bobinas"]').click()
    page.wait_for_selector('[data-place="printer-test-u1|1"] .spool-left-label', timeout=15000)
    q = page.locator('[data-place="printer-test-u1|1"] .spool-left').inner_text()
    ok('043: lo de la bobina dice «Queda»', ('Queda' in q or 'QUEDA' in q) and '60 %' in q, q=q)
    page.locator('[data-place="printer-test-u1|1"]').screenshot(path=str(OUT / '043_bobina_queda.png')); page.unroute('**/slicer-api/spools')
    vivo['live']['printer-test-u1|1'].update(percent=52.1, grams=203.); page.wait_for_function("() => document.querySelector('[data-wheel=\"printer-test-u1|1\"]').textContent.includes('52 %')", timeout=12000); ok('se actualiza solo', True)
    page.locator('[data-place="printer-test-u1|1"]').scroll_into_view_if_needed(); page.screenshot(path=str(OUT / 'e2e039_bobinas.png'))
    vivo['live'] = {}; page.wait_for_function("() => !document.querySelector('.reel-live')", timeout=12000); ok('al terminar vuelve el carrete normal', True)
    page.unroute('**/slicer-api/spools-live'); r = page.evaluate("() => fetch('/slicer-api/spools-live').then(r => r.json())"); ok('el servicio responde', r.get('ok') is True and isinstance(r.get('live'), dict), r=r)
    ok('sin errores', not errores(page), err=errores(page)); b.close()
print('%d de %d' % (sum(r['ok'] for r in R), len(R))); (OUT / 'e2e_039.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8'); sys.exit(0 if all(r['ok'] for r in R) else 1)
