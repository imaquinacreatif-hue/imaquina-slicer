"""Integrado 037: inventario de bobinas con carretes, pregunta al cambiar, alerta con cuenta atrás y calibrar cámara.
Las alertas y preguntas se simulan en el navegador; no se envía nada a ninguna impresora."""
import json, sys, time
import comun
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


def api(page, payload=None, ruta='spools'):
    return page.evaluate("([r, d]) => fetch('/slicer-api/' + r, d ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)} : {}).then(r => r.json())", [ruta, payload])


def ir(page, cual):
    page.locator('#nav button[data-page="%s"]' % cual).click(); page.wait_for_timeout(1500)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950)); extra = dict(alarms=[], asks=[]); enviados = []

    def avisos(route):
        r = route.fetch(); d = r.json(); d.update(alarms=extra['alarms'], asks=extra['asks'] or d.get('asks', [])); route.fulfill(response=r, json=d)

    def orden(route):
        d = route.request.post_data_json or {}
        if d.get('action') not in ('control', 'acknowledge-alert'):
            return route.fallback()
        enviados.append((d['action'], d['payload'])); extra['alarms'] = []; route.fulfill(json=dict(ok=True))
    page.route('**/slicer-api/notices*', avisos); page.route('**/api', orden)
    for s in api(page)['spools']:
        api(page, dict(action='archive', id=s['id']))
    ids = {}
    for m, c, left in (('PLA', '#e02020', 640), ('PLA Silk', '#d4af37', 250), ('PETG', '#2040e0', 90), ('ABS', '#101010', 1000), ('ASA', '#ffffff', 500)):
        ids[m] = api(page, dict(action='save', material=m, color=c, separate=True, initial=1000, remaining=left))['id']
    api(page, dict(action='load', printer='printer-test-u1', slot=1, spool=ids['PLA']))
    ir(page, 'bobinas')
    comun.bobinas_pestana(page, 'imp')  # 058: las ranuras van en «En las impresoras»
    caja = page.locator('[data-place="printer-test-u1|1"]'); t = caja.inner_text()
    ok('carrete en la ranura con porcentaje y gramos', '64 %' in t and '640' in t and caja.locator('svg.reel').count() == 1, t=t)
    ok('el carrete lleva el color del filamento', caja.locator('svg.reel circle[fill="#e02020"]').count() == 1)
    # 058: el inventario va en grupos plegables por tipo (material + acabado), con todas las bobinas, también las puestas.
    comun.bobinas_pestana(page, 'inv'); grupos = comun.bobinas_grupos(page)
    ok('inventario por materiales', sorted(grupos) == ['ABS', 'ASA', 'PETG', 'PLA', 'PLA Silk'], grupos=grupos)
    comun.bobinas_grupo(page, 'PETG'); ok('se abre un material con sus bobinas', page.locator(f'.sp-card[data-spool="{ids["PETG"]}"]').count() == 1)
    page.screenshot(path=str(OUT / '037_bobinas.png'), full_page=True); comun.bobinas_pestana(page, 'imp')
    caja.locator('[data-spool-left]').click(); page.fill('#spool-ask input', '410'); page.locator('#spool-ask button').click(); page.wait_for_timeout(1200)
    ok('se escribe a mano lo que queda', '41 %' in page.locator('[data-place="printer-test-u1|1"]').inner_text())
    page.select_option('[data-spool-load="printer-test-u1|1"]', ids['ABS']); page.wait_for_timeout(1200)
    comun.bobinas_pestana(page, 'inv'); comun.bobinas_grupo(page, 'PLA'); carta = page.locator('.sp-card[data-spool="%s"]' % ids['PLA'])
    ok('al cambiarla, la anterior vuelve al inventario', carta.count() == 1 and '410' in carta.inner_text() and 'on' not in (carta.get_attribute('class') or '').split(), t=carta.inner_text() if carta.count() else '')
    comun.bobinas_pestana(page, 'imp')

    extra['asks'] = [dict(key='printer-test-u1|1', spool=ids['ABS'], previous=ids['PLA'], at=1, made=False)]
    page.wait_for_selector('#spool-question', timeout=9000); t = page.locator('#spool-question').inner_text(); ok('pregunta si la bobina es correcta', '¿Es esta la bobina?' in t and 'ABS' in t and page.locator('#spool-question select option').count() >= 5, t=t)
    page.wait_for_timeout(2500); ok('una sola pregunta a la vez', page.locator('#spool-question').count() == 1); page.screenshot(path=str(OUT / '037_pregunta.png'))
    extra['asks'] = []; page.wait_for_selector('#spool-question', state='detached', timeout=9000)

    # 040: la ventana de alerta se prueba en e2e_040.py

    page.locator('#nav button[data-monitor-view="dashboard"]').click(); page.wait_for_timeout(2500); n = page.locator('.calib-bar [data-calibrate]').count(); ok('botón de calibrar cámara a la vista', n >= 1, n=n, p=page.evaluate("state.monitor?.printers?.length"))
    page.screenshot(path=str(OUT / '037_monitor.png'))
    if n:
        page.locator('.calib-bar [data-calibrate]').first.click(); page.wait_for_timeout(2500); t = page.locator('#setup-wizard, .setup-shell, dialog[open]').first.inner_text() if page.locator('#setup-wizard, .setup-shell, dialog[open]').count() else page.locator('body').inner_text()
        ok('abre la calibración de ese equipo', page.evaluate("ImaquinaSetup.isOpen()"), t=t[:400]); page.screenshot(path=str(OUT / '037_calibrar.png')); print(t[:500])
    ok('sin errores de consola', not [l for l in page.logs if l.startswith('pageerror')], l=[l for l in page.logs if l.startswith('pageerror')][:3])
    for s in api(page)['spools']:
        api(page, dict(action='archive', id=s['id']))
    b.close()
(OUT / 'e2e_037.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf8')
n = sum(r['ok'] for r in R); print(f'{n}/{len(R)}'); sys.exit(n != len(R))
