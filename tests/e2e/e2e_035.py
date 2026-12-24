"""Integrado 035: perfil oficial por defecto, avisos en el campo, ajustes de la impresora, alisado, generador de perímetros,
patrones de soporte y nombres del laminador original. No se envía nada a ninguna impresora."""
import json, sys
from comun import *
from e2e_motor import laminar

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


def destino(page, pid):
    page.select_option('#destination', pid)
    page.wait_for_function("id => state.selected === id && state.form && state.options?.machine && !state.loading", arg=pid, timeout=60000)
    page.wait_for_timeout(700)


def gcode(page, jid, *claves):
    return page.evaluate("""([id, ks]) => fetch('/slicer-api/artifact?job=' + id + '&kind=gcode').then(r => r.text()).then(t => Object.fromEntries(ks.map(k => [k, (t.match(new RegExp('^; ' + k + ' = (.*)$', 'm')) || [])[1]])))""", [jid, claves])


def cerrar(page):
    page.evaluate("() => document.querySelector('#modal').close()"); page.wait_for_timeout(200)


def maquina(page):
    pestana(page, 'impresora')  # 052: el editor de la impresora está en la pestaña Impresora
    page.locator('[data-action="machine-editor"]').click(); page.wait_for_selector('#modal[open] .machine-tabs', timeout=15000)


def poner(page, clave, valor):
    page.evaluate("""([k, v]) => { const el = document.querySelector('#modal [data-setting="' + k + '"]'); el.value = v; el.dispatchEvent(new Event('change', {bubbles: true})) }""", [clave, valor])


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1500, 900))
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    destino(page, 'printer-test-u1')

    # 4) botones
    textos = page.locator('.settings-buttons button').all_inner_texts()
    ok('los 3 botones: Ajustes de la impresora, Ajustes de impresión, Editar perfiles de filamento', textos == ['Ajustes de la impresora', 'Ajustes de impresión', 'Editar perfiles de filamento'], textos=textos)
    ok('064: sin «Escalar» en la barra; escalar sigue en las herramientas del editor (S)', page.locator('[data-workspace="scale"]').count() == 0 and page.locator('[data-gizmo="scale"]').count() >= 1)

    # 1) perfil oficial
    ok('por defecto manda el perfil oficial', not page.locator('#keep-design').is_checked() and page.evaluate('() => state.form.keepDesign') is False)
    page.wait_for_selector('#file-differences:not([hidden]) summary', timeout=15000)
    ok('se avisa de los ajustes del archivo que no se usan', page.evaluate('() => state.layoutSettings.fileDifferences.length') >= 1)
    page.evaluate("""async () => { const w = {form: {machine: state.form.machine, process: state.form.process, keepDesign: true}, plate: '1'}; await api('/slicer-api/workspace', {printer: state.selected, project: state.project.path, workspace: w}) }""")
    page.evaluate("() => { state.form = null; state.allGeometry = null; state.workspaceKey = ''; return ensureWorkspace() }"); page.wait_for_timeout(1500)
    ok('un proyecto guardado por versiones anteriores también usa el perfil oficial', page.evaluate('() => state.form.keepDesign') is False)

    # 3) avisos en el campo (por la interfaz, escribiendo como el usuario)
    page.locator('[data-action="process-editor"]').click(); page.wait_for_selector('#modal[open] #once-editor', timeout=15000)
    for malo, motivo in (('', 'vacío'), ('abc', 'no es un número'), ('9', 'entre 0 y 2 mm')):
        page.locator('[data-editor-tab]', has_text='Soportes').click(); page.locator('[data-setting="support_top_z_distance"]').fill(malo)
        page.locator('[data-editor-tab]', has_text='Calidad').click(); page.locator('#once-editor').click(); page.wait_for_timeout(150)
        v = page.evaluate("""() => { const el = document.querySelector('[data-setting="support_top_z_distance"]'), row = el.closest('label'); return {visible: el.offsetParent !== null, rojo: row.classList.contains('invalid-field') && getComputedStyle(el).borderTopColor, nota: row.querySelector('.field-problem')?.textContent, foco: document.activeElement === el, tab: document.querySelector('[data-editor-tab].active').textContent, abajo: document.querySelector('#editor-error').innerText} }""")
        ok(f'valor «{malo}»: abre Soportes, marca el campo en rojo y explica', v['visible'] and v['rojo'] == 'rgb(255, 92, 108)' and motivo in (v['nota'] or '') and v['foco'] and v['tab'] == 'Soportes' and 'Distancia Z superior' in v['abajo'], v=v)
    page.screenshot(path=str(OUT / 'e2e_035_aviso.png'))
    page.locator('[data-setting="support_top_z_distance"]').fill('0,185')
    page.locator('[data-editor-tab]', has_text='Fuerza').click(); page.locator('[data-setting="wall_loops"]').fill('2.5'); page.locator('#once-editor').click(); page.wait_for_timeout(150)
    ok('entero con decimales: se explica', 'entero' in page.locator('.field-problem').inner_text())
    page.locator('[data-setting="wall_loops"]').fill('3')
    # 6 y 7) ajustes nuevos
    page.locator('[data-editor-tab]', has_text='Calidad').click()
    ok('Calidad: alisado y generador de perímetros', page.locator('[data-setting="ironing_type"]').is_visible() and page.locator('[data-setting="wall_generator"]').is_visible())
    ok('los detalles del alisado solo salen al activarlo', not page.locator('[data-setting="ironing_flow"]').is_visible())
    page.select_option('[data-setting="ironing_type"]', 'top'); ok('… y al activarlo aparecen', page.locator('[data-setting="ironing_flow"]').is_visible())
    page.select_option('[data-setting="wall_generator"]', 'arachne'); ok('Arachne muestra sus parámetros', page.locator('[data-setting="wall_transition_angle"]').is_visible())
    page.screenshot(path=str(OUT / 'e2e_035_calidad.png'))
    page.locator('[data-editor-tab]', has_text='Soportes').click()
    op = page.evaluate("() => ['support_base_pattern', 'support_interface_pattern'].map(k => [...document.querySelector('[data-setting=\"' + k + '\"]').options].map(o => o.text))")
    ok('Soportes: patrón de base y patrón de interfaz con los nombres del laminador', len(op[0]) == 6 and len(op[1]) == 5 and op[0][0] == 'Por defecto' and 'default' not in op[0], op=op)
    page.select_option('[data-setting="support_base_pattern"]', 'lightning'); page.select_option('[data-setting="support_interface_pattern"]', 'grid')
    page.locator('[data-editor-tab]', has_text='Otros').click()
    op = page.evaluate("() => [...document.querySelectorAll('[data-editor-group]:not([hidden]) option')].map(o => o.text)")
    ok('Otros: opciones con los nombres del laminador original', 'Automático' in op and not any(x in op for x in ('auto_brim', 'no_brim', 'outer_only', 'High Temp Plate')), op=op)
    page.screenshot(path=str(OUT / 'e2e_035_otros.png'))
    page.locator('#once-editor').click(); page.wait_for_timeout(700)
    once = page.evaluate('() => state.form.onceSettings?.process')
    ok('se acepta coma y tres decimales', once and once.get('support_top_z_distance') == .185 and once.get('wall_loops') == 3, once=once)

    # 4) ajustes de la impresora en la U1
    maquina(page); tabs = page.locator('.machine-tabs button').all_inner_texts()
    ok('U1: mismas pestañas que Snapmaker Orca', tabs[:2] == ['Información básica', 'G-Code de la máquina'] and [t for t in tabs if t.startswith('Extrusor')] == ['Extrusor 1', 'Extrusor 2', 'Extrusor 3', 'Extrusor 4'] and 'Multimaterial' in tabs and 'Capacidad de movimiento' in tabs, tabs=tabs)
    etiquetas = page.locator('[data-editor-group="0"] .field-name > span').all_inner_texts()
    ok('U1: Información básica como en la imagen de referencia', all(x in etiquetas for x in ('Área imprimible', 'Área excluida de la cama', 'Altura imprimible', 'Usar tipos de cama múltiples', 'Volumen de la boquilla', 'Mejor posición de los objetos', 'Desplazamiento de Z', 'Orientación preferida', 'Tipo de G-Code', 'Impresora Modificada para Pellets', 'Desactivar tiempo de impresión restante', 'Miniaturas de G-Code')), etiquetas=etiquetas)
    ok('la ventana cabe (sin desbordar a lo ancho)', page.evaluate("() => { const d = document.querySelector('#modal'); return d.scrollWidth <= d.clientWidth + 1 && document.querySelector('#save-editor').getBoundingClientRect().bottom <= innerHeight }"))
    poner(page, 'retraction_length@1', 'x'); page.locator('#once-editor').click(); page.wait_for_timeout(200)
    ok('valor malo en Extrusor 2: abre esa pestaña y lo marca', page.locator('.machine-tabs .active').inner_text() == 'Extrusor 2' and page.locator('.invalid-field').count() == 1)
    poner(page, 'retraction_length@1', '1,25'); poner(page, 'machine_pause_gcode', 'PAUSE ; prueba035')
    ok('lo cambiado queda marcado', page.locator('.changed-field').count() == 2)
    page.locator('#once-editor').click(); page.wait_for_function("() => !document.querySelector('#modal').open", timeout=15000)
    ok('cambio de impresora solo para esta impresión', page.evaluate("() => state.form.onceSettings?.machine?.['retraction_length@1']") == '1.25')
    job, err = laminar(page)
    g = gcode(page, job['id'], 'retraction_length', 'machine_pause_gcode', 'ironing_type', 'wall_generator', 'support_base_pattern', 'support_interface_pattern', 'support_top_z_distance', 'wall_loops', 'layer_height', 'outer_wall_speed') if job else {}
    ok('el laminado usa los ajustes de la impresora y los de impresión', g.get('retraction_length') == '1.5,1.25,1.5,1.5' and 'prueba035' in (g.get('machine_pause_gcode') or '') and g.get('ironing_type') == 'top' and g.get('wall_generator') == 'arachne' and g.get('support_base_pattern') == 'lightning' and g.get('support_interface_pattern') == 'grid' and g.get('support_top_z_distance') == '0.185' and g.get('wall_loops') == '3', g=g, err=err)
    pestana(page, 'impresora')  # 052: tras laminar, el panel abre en Resultado
    page.locator('[data-action="clear-once"]').click(); page.wait_for_timeout(800)

    # Alto flujo permanente + altura; luego restaurar
    maquina(page)
    for i in range(4):
        poner(page, f'nozzle_volume_type@{i}', 'High Flow')
        page.wait_for_timeout(700)
    poner(page, 'printable_height', '250'); page.locator('#save-editor').click(); page.wait_for_function("() => !document.querySelector('#modal').open", timeout=15000); page.wait_for_timeout(500)
    ok('se guarda en la impresora y la cama dibujada lo refleja', page.evaluate('() => state.options.machine.bed[2]') == 250 and page.locator('.machine-chip').count() == 1)
    job, err = laminar(page); g = gcode(page, job['id'], 'outer_wall_speed', 'printable_height') if job else {}
    ok('U1 con boquilla de alto flujo: usa sus valores oficiales en los 4 cabezales', g.get('outer_wall_speed') == '500,500,500,500' and g.get('printable_height') == '250', g=g, err=err)
    maquina(page); page.locator('#restore-machine').click(); page.wait_for_timeout(900)
    ok('restaurar: todo vuelve al valor oficial', page.locator('.changed-field').count() == 0)
    page.locator('#save-editor').click(); page.wait_for_function("() => !document.querySelector('#modal').open", timeout=15000); page.wait_for_timeout(500)
    ok('tras restaurar, la impresora queda como su perfil oficial', page.locator('.machine-chip').count() == 0 and page.evaluate('() => state.options.machine.bed[2]') > 270)

    # Todas las impresoras registradas
    for pid in page.evaluate('() => printers().map(p => p.id)'):
        destino(page, pid); maquina(page)
        t = page.locator('.machine-tabs button').all_inner_texts(); vacios = page.evaluate("() => [...document.querySelectorAll('#modal .field-name > span')].filter(s => !s.textContent.trim()).length")
        ok(f'{pid}: ajustes de la impresora', len(t) >= 4 and any(x.startswith('Extrusor') for x in t) and not vacios and page.locator('.changed-field').count() == 0, t=t)
        page.screenshot(path=str(OUT / f'e2e_035_{pid[-8:]}.png')); cerrar(page)
    # Inglés y francés
    destino(page, 'printer-test-u1')
    for lang, titulo, tab in (('en', 'Printer settings', ('Basic information',)), ('fr', 'Réglages de l’imprimante', ('Informations de base', 'Informations basiques'))):
        page.evaluate("l => api('/slicer-api/setup', {action: 'language', language: l}).then(() => window.ImaquinaI18n.set(l))", lang); page.wait_for_timeout(500); maquina(page)
        ok(f'ventana en {lang}', page.locator('#modal h2').inner_text() == titulo and page.locator('.machine-tabs button').first.inner_text() in tab, h=page.locator('#modal h2').inner_text(), t=page.locator('.machine-tabs button').all_inner_texts()[:2]); cerrar(page)
    page.evaluate("() => api('/slicer-api/setup', {action: 'language', language: 'es'}).then(() => window.ImaquinaI18n.set('es'))")
    err = errores(page); ok('consola sin errores', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_035.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
