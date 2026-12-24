"""059: reproduce «al cambiar de vista o de programa pide laminar de nuevo»."""
import json
from playwright.sync_api import sync_playwright
from comun import abrir, cargar, OUT
import e2e_motor

ESTADO = """() => ({view: state.view, layers: !!state.layers, prepared: !!state.prepared, layerJob: state.layerJob||null,
  boton: document.querySelector('[data-action=integrated-slice]')?.innerText || '',
  aviso: [...document.querySelectorAll('.floating-notice, #notice-dialog[open]')].map(e => e.innerText.slice(0, 120)),
  key: state.workspaceKey})"""

with sync_playwright() as p:
    b, page = abrir(p)
    cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_timeout(800)
    job, err = e2e_motor.laminar(page)
    print('laminado', job and job['status'], err)
    page.wait_for_timeout(4000)
    print('tras laminar', json.dumps(page.evaluate(ESTADO), ensure_ascii=False))
    for destino in ('monitor', 'costos', 'bobinas'):
        page.locator(f'#nav button[data-page="{destino}"]').first.click(); page.wait_for_timeout(2500)
        page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(3000)
        print('volver de', destino, json.dumps(page.evaluate(ESTADO), ensure_ascii=False))
    # Otro programa: la ventana pierde el foco y se oculta.
    page.evaluate("() => { Object.defineProperty(document, 'visibilityState', {value: 'hidden', configurable: true}); document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('blur')) }")
    page.wait_for_timeout(1500)
    page.evaluate("() => { Object.defineProperty(document, 'visibilityState', {value: 'visible', configurable: true}); document.dispatchEvent(new Event('visibilitychange')); window.dispatchEvent(new Event('focus')); window.dispatchEvent(new Event('resize')) }")
    page.wait_for_timeout(3000)
    print('otro programa', json.dumps(page.evaluate(ESTADO), ensure_ascii=False))
    page.evaluate("() => document.querySelector('[data-action=view-model]')?.click()"); page.wait_for_timeout(1500)
    page.evaluate("() => document.querySelector('[data-action=view-layers]')?.click()"); page.wait_for_timeout(2500)
    print('modelo y laminado', json.dumps(page.evaluate(ESTADO), ensure_ascii=False))
    page.screenshot(path=str(OUT / 'repro_059.png'))
    b.close()
