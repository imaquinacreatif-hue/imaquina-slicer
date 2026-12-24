"""Capturas del programa para la página web (con nombres de muestra, en los tres idiomas). No envía nada."""
import sys
from comun import *
from e2e_motor import laminar
DEST = DEV.parent / 'imaquina_web' / 'slicer' / 'img'
NOMBRES = """() => { const c = {'PRUEBA Snapmaker U1': 'Snapmaker U1', 'PRUEBA Flashforge AD5X': 'Flashforge AD5X', 'PRUEBA Creator 5 Pro original': 'Creator 5 Pro', 'PRUEBA Ender-3 V3 KE': 'Ender-3 V3 KE'};
 for (const x of state.fleet.printers) if (c[x.name]) x.name = c[x.name]; state.fleet.printers = state.fleet.printers.filter(x => !x.name.startsWith('PRUEBA')); }"""


def foto(page, nombre):
    page.evaluate("() => { scrollTo(0, 0); document.querySelectorAll('option').forEach(o => o.textContent = o.textContent.replace(/^PRUEBA /, '')) }"); page.wait_for_timeout(300); page.screenshot(path=str(DEST / (nombre + '.jpg')), type='jpeg', quality=82)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1440, 900))
    post = lambda d: page.evaluate("d => fetch('/slicer-api/spools', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)}).then(r => r.json())", d)
    ids = [post(dict(action='save', **x))['id'] for x in (dict(brand='Snapmaker', material='PLA', name='Rojo', color='#d8262c', remaining=640), dict(brand='Flashforge', material='PETG', name='Negro', color='#1b1b1f', remaining=85), dict(brand='eSun', material='PLA+', name='Azul', color='#2569d8', remaining=410))]
    for i, (pr, sl) in enumerate((('printer-test-u1', 1), ('printer-test-ad5x', 1), ('printer-test-u1', 2))):
        post(dict(action='load', printer=pr, slot=sl, spool=ids[i]))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1'); page.select_option('#destination', 'printer-test-u1')
    page.wait_for_function("state.selected === 'printer-test-u1' && state.form && state.options?.machine && !state.loading", timeout=60000); laminar(page)
    for idioma in ('es', 'en', 'fr'):
        page.select_option('#language-select', idioma); page.wait_for_function('l => ImaquinaI18n.language === l', arg=idioma)
        page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(2500); page.evaluate(NOMBRES); foto(page, 'laminador-' + idioma)
        for pag in ('bobinas', 'avisos'):
            page.locator(f'#nav button[data-page="{pag}"]').click(); page.wait_for_timeout(1200); page.evaluate(NOMBRES); page.evaluate("ImaquinaTaller.load()"); page.wait_for_timeout(700); foto(page, f'{pag}-{idioma}')
    page.select_option('#language-select', 'es'); page.wait_for_timeout(800)
    for i in ids:
        post(dict(action='archive', id=i))
    b.close()
