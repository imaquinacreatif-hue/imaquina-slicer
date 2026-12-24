"""Integrado 040: ventana de alerta de la IA (secuencia, imagen, respuestas, cualquier pantalla). No se envía nada a ninguna impresora."""
import base64, json, time
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


import sys; sys.path[:0] = [str(Path(__file__).resolve().parents[2])]
PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==')
FOTO = DEV / 'pruebas' / 'salida' / '040_captura.jpg'

with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950)); extra = dict(alarms=[]); enviados = []; falla = {}

    def notices(route):
        r = route.fetch(); d = r.json(); d.update(alarms=extra['alarms'], asks=[]); route.fulfill(response=r, json=d)

    def guard(route):
        d = json.loads(route.request.post_data); enviados.append(('guard', d)); extra['alarms'] = []; route.fulfill(json=dict(ok=True))

    def api(route):
        try: d = json.loads(route.request.post_data or '{}')
        except ValueError: d = {}
        if d.get('action') in ('control', 'acknowledge-alert'):
            enviados.append((d['action'], d['payload']))
            if falla: route.fulfill(status=400, json=dict(error='La impresora no aceptó la solicitud')); return
            route.fulfill(json=dict(ok=True)); return
        route.continue_()
    page.route('**/slicer-api/notices*', notices); page.route('**/slicer-api/guard', guard); page.route('**/api', api)
    page.route('**/slicer-api/guard-photo*', lambda r: r.fulfill(body=FOTO.read_bytes() if FOTO.exists() else PNG, content_type='image/jpeg'))
    base = dict(printer='printer-test-u1', job='j1', name='plástico enredado', why='Dentro de la marca se ven hilos enredados que no parecen parte de la pieza.', hasPhoto=True, ring=0, rings=5)
    ahora = lambda s: int((time.time() + s) * 1000)
    d = page.locator('#guard-alarm')

    for vista in ('inicio', 'preparar', 'bobinas', 'monitor'):
        boton = page.locator('#nav button[data-page="%s"]' % vista).first
        if not boton.count(): ok('existe ' + vista, vista == 'inicio', vista=vista); continue
        boton.click(); page.wait_for_timeout(700); extra['alarms'] = [dict(base, id='v-' + vista, state='alert', reviewAt=ahora(170), deadline=ahora(270))]
        page.wait_for_selector('#guard-alarm[open]', timeout=9000); page.wait_for_timeout(700); t = d.inner_text(); ok('se ve en ' + vista, 'plástico enredado' in t and 'hilos' in t and 'seguirá revisando' in t and ' min' in t, t=t)
        page.keyboard.press('Escape'); page.wait_for_timeout(250); ok('no se cierra sin responder en ' + vista, d.evaluate('x => x.open'))
        if vista == 'preparar': page.screenshot(path=str(OUT / '040_alerta.png'))
        enviados.clear(); page.locator('[data-guard="ok"]').click(); page.wait_for_timeout(1500); ok('«No es un fallo» cierra en ' + vista, enviados == [('guard', dict(id='v-' + vista, answer='ok'))] and not d.evaluate('x => x.open'), e=enviados)
        page.wait_for_timeout(2300); ok('y no vuelve en ' + vista, not d.evaluate('x => x.open'))

    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(600)
    if page.locator('#dismiss-notice').is_visible(): page.locator('#dismiss-notice').click()
    extra['alarms'] = [dict(base, id='x', state='alert', reviewAt=ahora(3), deadline=ahora(100))]; page.wait_for_selector('#guard-alarm[open]', timeout=9000)
    page.evaluate("() => { const o = document.createElement('dialog'); o.id = 'otra'; o.textContent = 'otra ventana'; document.body.append(o); o.showModal(); }")
    extra['alarms'] = [dict(base, id='x', state='insist', ring=2, reviewAt=0, deadline=ahora(70))]; page.wait_for_timeout(3000); t = d.inner_text(); ok('insiste con la cuenta atrás', 'se pausará en' in t and ('1:' in t or ' s' in t), t=t)
    ok('queda por encima de otra ventana', page.evaluate("() => { const r = document.querySelector('[data-guard=ok]').getBoundingClientRect(); return !!document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2)?.closest('#guard-alarm') }")); page.evaluate("() => document.querySelector('#otra').remove()")
    enviados.clear(); page.locator('[data-guard="pause"]').click(); page.wait_for_timeout(1500); ok('«Sí, es un fallo» pausa', [e[0] for e in enviados] == ['control', 'guard'] and enviados[0][1] == dict(id='printer-test-u1', command='pause', job='j1') and enviados[1][1]['answer'] == 'fault', e=enviados)

    extra['alarms'] = [dict(base, id='y', state='paused', reviewAt=0, deadline=0, status='paused')]; page.wait_for_selector('#guard-alarm[open]', timeout=9000); page.wait_for_timeout(500); t = d.inner_text()
    ok('dice por qué la pausó', 'Máquina pausada por posible fallo de: plástico enredado' in t and 'reanudar' in t, t=t); page.screenshot(path=str(OUT / '040_pausada.png'))
    for l, frase in (('en', 'Machine paused due to a possible failure: tangled plastic'), ('fr', 'Machine en pause pour un possible défaut : plastique emmêlé')):
        page.evaluate("l => fetch('/slicer-api/setup', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'language', language: l})}).then(() => ImaquinaI18n.set(l))", l); page.wait_for_timeout(900); t = d.inner_text(); i = page.evaluate('() => ImaquinaI18n.language'); ok('en ' + l, frase in t and 'Por qué' not in t and 'fallo' not in t, t=t, i=i)
    page.evaluate("() => fetch('/slicer-api/setup', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action: 'language', language: 'es'})}).then(() => ImaquinaI18n.set('es'))"); page.wait_for_timeout(300)
    page.evaluate("() => { const p = printers().find(v => v.id === 'printer-test-u1'); if (p) state.fleet.readings[p.id] = Object.assign({}, state.fleet.readings[p.id], {status: 'paused'}) }")
    falla['x'] = 1; enviados.clear(); page.evaluate("() => { window.reading0 = reading; window.reading = p => ({...reading0(p), status: 'paused'}) }"); page.locator('[data-guard="resume"]').click(); page.wait_for_timeout(1200); t = d.inner_text(); ok('si la impresora no acepta, se dice y se puede cerrar', 'no aceptó' in t and d.evaluate('x => x.open') and page.locator('[data-guard="seen"]').is_enabled(), t=t, e=enviados)
    falla.clear(); enviados.clear(); page.locator('[data-guard="resume"]').click(); page.wait_for_timeout(1500); ok('reanudar', [e[0] for e in enviados] == ['control', 'guard'] and enviados[0][1]['command'] == 'resume', e=enviados)
    extra['alarms'] = [dict(base, id='z', state='alert', reviewAt=ahora(100), deadline=ahora(200))]; page.wait_for_selector('#guard-alarm[open]', timeout=9000); page.wait_for_timeout(300); extra['alarms'] = []; page.wait_for_timeout(3000); ok('si se descarta, se cierra sola', not d.evaluate('x => x.open'))
    page.locator('#nav button[data-page="monitor"]').first.click(); page.wait_for_timeout(3500); ok('el Monitor no abre su propia alerta', page.evaluate("() => monitorPane.querySelector('iframe')?.contentWindow?.floatingAlerts?.imaquina === true"))
    errs = [l for l in page.logs if 'pageerror' in l]; ok('sin errores', not errs, errs=errs[:4]); esperar_guardado(page); b.close()
print('%d/%d' % (sum(r['ok'] for r in R), len(R)))
sys.exit(0 if all(r['ok'] for r in R) else 1)
