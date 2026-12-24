"""Integrado 036: bobinas, aviso de filamento antes de imprimir, avisos en el programa y en el celular, vigilancia. No se envía
nada a ninguna impresora ni a Internet."""
import json, sys, urllib.request
import comun
from comun import *
from e2e_motor import laminar

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


archivo = SANDBOX / 'datos' / 'bobinas.json'
assert 'sandbox' in str(archivo)


def api(page, payload=None, ruta='spools'):
    return page.evaluate("([r, d]) => fetch('/slicer-api/' + r, d ? {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)} : {}).then(r => r.json())", [ruta, payload])


def ir(page, cual):
    page.locator('#nav button[data-page="%s"]' % cual).click(); page.wait_for_timeout(1200)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 900))
    for s in api(page)['spools']:
        api(page, dict(action='archive', id=s['id']))
    ir(page, 'bobinas')
    ok('menú con Bobinas y Avisos', page.locator('#nav').inner_text().count('Bobinas') == 1 and page.locator('#nav').inner_text().count('Avisos') == 1)
    page.locator('[data-spool-new]').click(); page.wait_for_selector('#spool-form')
    page.select_option('#spool-form [name=material]', 'PLA')
    for k, v in dict(brand='Prueba <b>', name='Rojo', initial='1000', remaining='25', tare='200').items():
        page.fill('#spool-form [name=%s]' % k, v)
    page.locator('#spool-form button.primary').click(); comun.bobinas_pestana(page, 'inv'); page.wait_for_selector('.sp-card[data-spool]')  # 058: tarjetas del inventario
    s = [x for x in api(page)['spools'] if not x['archived']][0]
    ok('la bobina se guarda y queda marcada como poca', s['remaining'] == 25 and s['low_now'] and 'Prueba <b>' in page.locator('.sp-card[data-spool]').first.inner_text(), s=s)
    comun.bobinas_pestana(page, 'imp'); page.select_option('[data-spool-load="printer-test-u1|1"]', s['id']); page.wait_for_timeout(1000)
    ok('se asigna a una ranura', api(page)['slots'].get('printer-test-u1|1') == s['id'])
    ok('la ranura muestra el carrete', page.locator('[data-place="printer-test-u1|1"] svg.reel').count() == 1 and 'Ranura 1' in page.locator('[data-place="printer-test-u1|1"]').inner_text()); comun.bobinas_pestana(page, 'inv'); ok('y en el inventario sale como puesta en una impresora', 'on' in (page.locator('.sp-card[data-spool="%s"]' % s['id']).get_attribute('class') or '').split()); comun.bobinas_pestana(page, 'imp')
    page.screenshot(path=str(OUT / '036_bobinas.png'))
    page.locator('[data-spool-weigh]').first.click(); page.fill('#spool-ask input', '203'); page.locator('#spool-ask button').click(); page.wait_for_timeout(1000)
    ok('al pesar se descuenta el carrete', api(page)['spools'][0]['remaining'] == 3 or [x for x in api(page)['spools'] if x['id'] == s['id']][0]['remaining'] == 3)
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    page.select_option('#destination', 'printer-test-u1')
    page.wait_for_function("state.selected === 'printer-test-u1' && state.form && state.options?.machine && !state.loading", timeout=60000)
    laminar(page)
    trabajo = page.evaluate("state.slicer.jobs.filter(j => j.status === 'completed' && j.printer === 'printer-test-u1').slice(-1)[0] || null")
    page.evaluate("async () => { await refreshSlicerJobs() }"); page.wait_for_timeout(500)
    trabajo = page.evaluate("state.slicer.jobs.filter(j => j.status === 'completed' && j.printer === 'printer-test-u1').sort((a, b) => (a.created || 0) - (b.created || 0)).slice(-1)[0] || null")
    usa = [i + 1 for i, g in enumerate((trabajo.get('stats') or {}).get('filamentG') or []) if g > .004]
    for slot in usa:
        api(page, dict(action='load', printer='printer-test-u1', slot=slot, spool=s['id'])); break
    api(page, dict(action='save', id=s['id'], remaining=0))
    page.evaluate("id => sendDialog(id)", trabajo['id'])
    try:
        page.wait_for_selector('[data-spool-check]', timeout=8000); estado = page.locator('[data-spool-check]').get_attribute('data-spool-check')
    except Exception:
        estado = None
    ok('antes de imprimir avisa que no alcanza', estado == 'short', usa=usa, estado=estado)
    ok('y no impide enviar', page.locator('#send-confirm').is_enabled())
    page.screenshot(path=str(OUT / '036_aviso_filamento.png'))
    page.evaluate("document.querySelector('#modal').close()")
    api(page, dict(action='save', id=s['id'], remaining=900)); page.evaluate("id => sendDialog(id)", trabajo['id'])
    page.wait_for_selector('[data-spool-check]', timeout=8000); ok('si alcanza, lo dice sin alarmar', page.locator('[data-spool-check]').get_attribute('data-spool-check') == 'ok')
    page.evaluate("document.querySelector('#modal').close()")

    ir(page, 'avisos'); page.screenshot(path=str(OUT / '036_avisos.png'))
    ok('página de avisos', page.locator('[data-phone-kind]').count() == 6 and page.locator('#phone-token').count() == 1)
    page.locator('[data-phone-kind="inicio"]').check(); page.wait_for_timeout(800); ok('se guarda lo que se quiere recibir', api(page, None, 'phone')['kinds']['inicio'] is True)
    page.locator('[data-phone-kind="inicio"]').uncheck(); page.wait_for_timeout(500)
    page.fill('#phone-token', 'no-es-una-clave'); page.locator('[data-phone="telegram"]').click(); page.wait_for_timeout(1000)
    ok('clave equivocada se explica', 'BotFather' in page.locator('#phone-error').inner_text())
    ok('sin celular no se puede probar', page.locator('[data-phone="test"]').is_disabled())
    r = api(page, dict(action='phone-add', code='basura'), 'phone'); ok('código de celular falso rechazado', bool(r.get('error')), r=r)
    ok('los secretos no salen', not {'bot', 'vapid'} & set(json.dumps(api(page, None, 'phone')).replace('"bot": false', '').split('"')) or api(page, None, 'phone')['telegram']['bot'] is False)
    r = page.evaluate("fetch('/slicer-api/notices?since=0').then(r => r.json())"); ok('avisos del programa', r.get('ok') is True, r=r)
    for ruta in ('spools', 'phone', 'notices'):
        try:
            urllib.request.urlopen(f'{BASE}/slicer-api/{ruta}', timeout=5); c = 200
        except urllib.error.HTTPError as e:
            c = e.code
        ok('sin la clave local no se entra a ' + ruta, c == 401, c=c)

    for idioma, buscar in (('en', ('Spools', 'Add spool', 'In the printers', 'Inventory', 'Slot 1')), ('fr', ('Bobines', 'Ajouter une bobine', 'Emplacement 1'))):
        page.select_option('#language-select', idioma); page.wait_for_function('l => ImaquinaI18n.language === l', arg=idioma, timeout=20000); page.wait_for_timeout(500); ir(page, 'bobinas'); comun.bobinas_pestana(page, 'imp'); t = page.locator('#content').inner_text(); ok('Bobinas en ' + idioma, all(x in t for x in buscar), t=t[:700])
        ir(page, 'avisos'); t = page.locator('#content').inner_text(); ok('Avisos en ' + idioma, not any(x in t for x in ('Qué te', 'Conectar', 'celular')), t=t[:700])
    page.select_option('#language-select', 'es'); page.wait_for_timeout(600)
    page.set_viewport_size(dict(width=820, height=900)); ir(page, 'bobinas')
    ok('cabe en ventana pequeña', page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"))
    for x in api(page)['spools']:
        api(page, dict(action='archive', id=x['id']))
    ok('sin errores de consola', not [l for l in page.logs if l.startswith('pageerror')], l=[l for l in page.logs if l.startswith('pageerror')][:3])
    b.close()
(OUT / 'e2e_036.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf8')
n = sum(r['ok'] for r in R); print(f'{n}/{len(R)}'); sys.exit(n != len(R))
