"""Integrado 042: aviso de conexión inestable junto al estado del servicio. No se envía nada a ninguna impresora."""
import json, sys, time
from comun import *
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra)); print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 950)); extra = dict(health={}, rows=[])

    def notices(route):
        r = route.fetch(); d = r.json(); d.update(health=extra['health'], alarms=[], asks=[]); d['rows'] = d.get('rows', []) + extra['rows']; extra['rows'] = []; route.fulfill(response=r, json=d)
    page.route('**/slicer-api/notices*', notices); page.wait_for_timeout(2500)
    chip = page.locator('#link-health')
    ok('con todo bien no se enseña nada', chip.count() == 0)
    extra['health'] = {'u1': dict(level='unstable', loss=40, ms=290, upload=3.2, name='PRUEBA Snapmaker U1'), 'ad': dict(level='good', loss=0, ms=5, name='PRUEBA AD5X')}
    page.wait_for_timeout(3000); t = chip.inner_text() if chip.count() else ''
    ok('se ve cuál va mal', 'PRUEBA Snapmaker U1: conexión inestable (40 % perdido)' in t and 'AD5X' not in t, t=t)
    ok('el detalle al pasar el ratón', '3.2 MB/s' in (chip.get_attribute('title') or ''), title=chip.get_attribute('title'))
    texto = 'La conexión con PRUEBA Snapmaker U1 es inestable: pierde el 40 % de los mensajes y tarda 290 ms. Está enviando 3.2 MB por segundo: probablemente alguien ve su cámara desde otro equipo (Fluidd en un celular, por ejemplo). Cierra las aplicaciones que la estén viendo desde otros equipos y, si sigue igual, reinicia el wifi o la impresora'
    extra['rows'] = [dict(id='c1', at=int(time.time() * 1000) + 5000, kind='conexion', printer='u1', name='PRUEBA Snapmaker U1', text=texto, pause=False)]
    page.wait_for_timeout(3000); body = page.locator('body').inner_text(); ok('aviso con qué hacer', 'Fluidd en un celular' in body, body=body[-600:])
    page.screenshot(path=str(OUT / '042_conexion.png'))
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'en'}).then(() => ImaquinaI18n.set('en'))"); page.wait_for_timeout(3500)
    t = chip.inner_text() if chip.count() else ''; ok('en inglés', 'unstable connection (40 % lost)' in t, t=t)
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'es'}).then(() => ImaquinaI18n.set('es'))"); extra['health'] = {}
    page.wait_for_timeout(3000); ok('al arreglarse desaparece', chip.count() == 0)
    errs = [l for l in page.logs if 'pageerror' in l]; ok('sin errores', not errs, errs=errs[:4]); esperar_guardado(page); b.close()
print('%d/%d' % (sum(r['ok'] for r in R), len(R)))
sys.exit(0 if all(r['ok'] for r in R) else 1)
