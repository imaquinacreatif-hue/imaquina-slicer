"""062 (render W aprobado): alertas de las impresoras en cualquier módulo, laminado que se conserva al cambiar de vista, cama o
máquina, y botón «✓ Laminado» inhabilitado mientras nada cambie. Solo navegador de pruebas y servidor de sandbox; las alertas
se simulan respondiendo en el navegador a la consulta de avisos. No se envía nada a ninguna impresora."""
import json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

LISTO = "() => !state.loading && state.geometry && state.form && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)"
BOTON = "() => { const b = document.querySelector('[data-action=\"integrated-slice\"]'); return b ? {disabled: b.disabled, text: b.innerText.trim(), done: b.classList.contains('is-done')} : null }"


def laminar(page):
    page.evaluate("() => { state.form.reviewed = true; const r = document.querySelector('#reviewed-profiles'); if (r) r.checked = true }")
    page.wait_for_timeout(1500)
    # Se lamina siempre de verdad (aunque ya hubiera un laminado vigente de otra ejecución): así se prueba que el servicio
    # guarda con qué ajustes se laminó. Mientras, el botón se deja pulsable como en 061.
    page.evaluate("() => { window.__vigente = window.currentSliceJob; window.currentSliceJob = () => null; render() }"); page.wait_for_timeout(800)
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="integrated-slice"]').first.click()
    page.wait_for_function("ids => !state.preparing && (state.prepareError || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))", arg=list(antes), timeout=600000, polling=500)
    for _ in range(900):
        if page.evaluate("async () => { await refreshSlicerJobs(); return !(state.slicer.jobs||[]).some(j => j.status === 'running') }"): break
        time.sleep(1)
    page.evaluate("() => { window.currentSliceJob = window.__vigente; render() }")
    return 'laminado'


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1700, 1000), vigente=True)
    u1 = page.evaluate("() => printers().find(p => /u1/i.test(p.model||''))?.id"); otra = page.evaluate("() => printers().find(p => /ad5x/i.test(p.model||''))?.id")
    page.locator(f'#mesas [data-mesa="{u1}"]').click(); page.wait_for_function("d => state.selected === d", arg=u1)
    cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_function(LISTO, timeout=180000)
    como = laminar(page); page.wait_for_function("() => !!currentSliceJob()", timeout=60000); page.wait_for_timeout(2500)
    bt = page.evaluate(BOTON)
    firma = page.evaluate("() => { const j = currentSliceJob(); return j && [j.report?.settingsSignature, settingsSignature(), state.prepareError] }")
    ok('el servicio guarda con qué ajustes se laminó', firma and firma[0] and firma[0] == firma[1], firma=firma)
    ok('laminado: el botón queda «✓ Laminado» e inhabilitado', bt and bt['disabled'] and bt['done'] and 'Laminado' in bt['text'], boton=bt, como=como)

    # Vista, máquina y cama: al volver se ve el laminado (capas) y el botón sigue inhabilitado.
    for nombre, ir, volver in [
        ('Monitor', lambda: page.locator('[data-page="monitor"]').first.click(), lambda: page.locator('[data-page="preparar"]').first.click()),
        ('Costos', lambda: page.locator('[data-page="costos"]').first.click(), lambda: page.locator('[data-page="preparar"]').first.click()),
        ('otra máquina', lambda: page.locator(f'#mesas [data-mesa="{otra}"]').click(), lambda: page.locator(f'#mesas [data-mesa="{u1}"]').click()),
        ('cama 2', lambda: page.locator('#camas [data-cama-add]').click(), lambda: page.locator('#camas [data-cama="1"]').click()),
    ]:
        ir(); page.wait_for_timeout(2500); volver(); page.wait_for_function(LISTO, timeout=120000)
        try: page.wait_for_function("() => !!state.layerJob", timeout=30000)
        except Exception: pass
        page.wait_for_timeout(1500); bt = page.evaluate(BOTON)
        ok(f'{nombre} y volver: se conserva el laminado', page.evaluate("() => !!state.layerJob && !!currentSliceJob()") and bt['disabled'], boton=bt)

    # Cambiar un ajuste del perfil: se puede volver a laminar; al dejarlo como estaba, vuelve a valer el laminado.
    sel = page.locator('#process-profile')
    opciones = sel.evaluate("s => [...s.options].map(o => o.value).filter(Boolean)"); antes = sel.input_value()
    otro = next((o for o in opciones if o != antes), None)
    if otro:
        cambiar = lambda v: sel.evaluate("(s, v) => { s.value = v; s.dispatchEvent(new Event('change', {bubbles: true})) }", v)
        cambiar(otro); page.wait_for_timeout(3000); bt = page.evaluate(BOTON)
        ok('cambiar el perfil habilita «Laminar» otra vez', not bt['disabled'] and not bt['done'], boton=bt)
        cambiar(antes); page.wait_for_timeout(3000); bt = page.evaluate(BOTON)
        ok('volver al mismo perfil: el laminado vuelve a valer', bt['disabled'] and bt['done'], boton=bt)
    else:
        ok('hay otro perfil para probar el cambio', False, opciones=opciones)

    # Alertas en cualquier módulo: se responde a la consulta de avisos con una pausa, un error y una detección de la IA.
    ahora = int(time.time() * 1000); filas = [
        dict(id='a1', at=ahora + 1, kind='pausa', printer=otra, name='AD5X', text='La impresión está en pausa', hasPhoto=False, pause=False),
        dict(id='a2', at=ahora + 2, kind='error', printer=u1, name='lava', text='La impresora se detuvo por un error', hasPhoto=False, pause=False),
        dict(id='a3', at=ahora + 3, kind='ia', printer=u1, name='lava', text='Algo cambió en la impresión y sigue así', hasPhoto=False, pause=False)]
    enviado = {'n': 0}
    def responder(route):
        if enviado['n'] == 0:
            enviado['n'] = 1; route.fulfill(status=200, content_type='application/json', body=json.dumps(dict(ok=True, now=ahora, rows=filas, alarms=[], asks=[], health={})))
        else:
            route.fallback()
    page.locator('[data-page="costos"]').first.click(); page.wait_for_timeout(1000)
    page.route('**/slicer-api/notices*', responder)
    page.wait_for_function("() => document.querySelectorAll('#printer-alerts .printer-alert').length >= 3", timeout=20000)
    tarjetas = page.evaluate("() => [...document.querySelectorAll('#printer-alerts .printer-alert')].map(c => ({kind: c.dataset.kind, text: c.innerText.replace(/\\s+/g, ' ').slice(0, 90)}))")
    caja = page.evaluate("() => { const r = document.querySelector('#printer-alerts').getBoundingClientRect(); return {top: r.top, right: innerWidth - r.right} }")
    ok('en Costos se ven las tres alertas (IA, error, pausa), la más nueva arriba', [t['kind'] for t in tarjetas] == ['ia', 'error', 'pausa'], tarjetas=tarjetas)
    ok('arriba a la derecha', caja['top'] < 120 and caja['right'] < 40, caja=caja)
    page.screenshot(path=str(OUT / 'e2e_062_alertas_costos.png'))
    page.wait_for_timeout(4500)
    ok('se quedan hasta que se atienden', page.evaluate("() => document.querySelectorAll('#printer-alerts .printer-alert').length") == 3)
    page.locator('#printer-alerts .printer-alert[data-kind="pausa"] button', has_text='Entendido').click()
    ok('«Entendido» quita solo esa alerta', page.evaluate("() => [...document.querySelectorAll('#printer-alerts .printer-alert')].map(c => c.dataset.kind)") == ['ia', 'error'])
    page.locator('#printer-alerts .printer-alert[data-kind="error"] button', has_text='Ver en Monitor').click(); page.wait_for_timeout(1200)
    ok('«Ver en Monitor» lleva al Monitor', page.evaluate("() => state.page") == 'monitor', page=page.evaluate("() => state.page"))
    ok('sin errores de la página', not errores(page), errores=errores(page)[:5])
    b.close()

(OUT / 'e2e_062.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'{len(R) - len(fallas)}/{len(R)} correctas'); sys.exit(1 if fallas else 0)
