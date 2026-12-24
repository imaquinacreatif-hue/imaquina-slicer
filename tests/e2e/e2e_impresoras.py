"""Matriz de impresoras: el mismo editor y la misma tubería para cada familia, más una unidad registrada después.

Por impresora: cama real del perfil, girar 90° + mover, laminar con Orca 2.5.3, comparar el perímetro exterior
del G-code con el editor y comprobar que editar bloquea el envío. Nunca se pulsa "Enviar a impresora".
IPs de prueba 192.0.2.x (RFC 5737) y 127.0.0.2 para la unidad nueva (el puente solo acepta red local o loopback): ninguna orden puede llegar a una máquina real.
"""
import json, math, re, sys
import comun
from comun import *
import e2e_motor as M  # reutiliza laminar/analizar/estado_envio (el módulo no ejecuta nada al importarse)

FIXTURE = 'Letter_and_Name.3mf'
NUEVA = {'id': 'printer-' + 'c0de' * 8, 'name': 'PRUEBA U1 registrada después', 'brand': 'Snapmaker', 'model': 'U1', 'protocol': 'moonraker',
         'ip': '127.0.0.2', 'port': 7125, 'serial': '', 'code': '', 'apiKey': '', 'camera': '', 'catalogId': '', 'cameraEnabled': False,
         'visionEnabled': False, 'slotCount': 4, 'refreshSeconds': 3, 'visualMode': 'auto', 'autoPort': True, 'test': True}
R = []


def ok(nombre, cond, **datos):
    R.append({'prueba': nombre, 'ok': bool(cond), **datos})
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ' ' + json.dumps(datos, ensure_ascii=False)[:500])


def elegir(page, pid):
    comun.pestana(page, 'impresora'); page.select_option('#destination', pid)
    page.wait_for_function("pid => state.selected === pid && !state.loading && state.form && state.options?.processes?.length && window.ImaquinaEditor.debug().instances.length", arg=pid, timeout=180000)
    page.wait_for_timeout(500)


with sync_playwright() as p:
    b, page = abrir(p, (1600, 1100))
    # Unidad registrada después de instalar: misma llamada de guardado que usa el formulario tras su comprobación.
    if not page.evaluate("id => printers().some(p => p.id === id)", NUEVA['id']):
        try:
            page.evaluate("p => native('printer', p)", NUEVA)
        except Exception as e:  # el guardado intenta verificar contra 127.0.0.2 y puede tardar más que el límite de la interfaz
            print('aviso al registrar:', e)
    page.evaluate("() => refresh()"); page.wait_for_timeout(500)
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(300)
    ids = page.evaluate("() => printers().filter(p => String(p.ip).startsWith('192.0.2.') || p.ip === '127.0.0.2').map(p => [p.id, p.name, p.model])")
    ok('impresoras de prueba disponibles (incluida la nueva)', NUEVA['id'] in [i[0] for i in ids], impresoras=ids)
    cargar(page, FIXTURE, placa='1')
    for pid, nombre, modelo in ids:
        M.R.clear()
        elegir(page, pid)
        page.locator('#model-preview').scroll_into_view_if_needed()
        cama = page.evaluate("() => (document.querySelector('.object-toolbar span')?.textContent || '')")
        maquina = page.evaluate("() => state.options.machines.find(m => m.id === state.form.machine)?.name")
        if page.evaluate('() => state.view') != 'model':
            page.locator('[data-action="view-model"]').click(); page.wait_for_timeout(300)
        key = page.evaluate('() => ImaquinaEditor.debug().instances[0].key')
        page.evaluate('k => ImaquinaEditor.select([k])', key); page.wait_for_timeout(150)
        bw = float(re.findall(r'[\d.]+', cama)[0])
        for campo, eje, valor in (('rotation', 2, '90'), ('position', 0, f'{bw / 2 + 5:.1f}')):
            el = page.locator(f'[data-object-field="{campo}"][data-axis="{eje}"]'); el.fill(valor); el.press('Tab'); soltar_foco(page); page.wait_for_timeout(150)
        dentro = not any(i['outside'] for i in page.evaluate('() => ImaquinaEditor.debug().instances'))
        job, err = M.laminar(page)
        fila = {'impresora': nombre, 'modelo': modelo, 'perfil': maquina, 'cama': cama, 'dentro': dentro, 'error': err}
        if job and job['status'] == 'completed':
            g = M.analizar(M.gcode(page, job['id'])); eb, _ = M.bounds_editor(page)
            dif = max(abs(g['bbox'][a][k] - eb[a][k]) for a in range(2) for k in range(2))
            fila.update(gcode=g['bbox'], editor=[[round(v, 2) for v in q] for q in eb], dif_mm=round(dif, 3), objetos=g['objetos'], herramientas=g['herramientas'])
            M.a_modelo(page)
            page.evaluate('k => ImaquinaEditor.select([k])', key); page.wait_for_timeout(100)
            antes = M.estado_envio(page)
            el = page.locator('[data-object-field="position"][data-axis="1"]'); el.fill(str(float(el.input_value()) + 3)); el.press('Tab'); soltar_foco(page); page.wait_for_timeout(200)
            despues = M.estado_envio(page)
            page.keyboard.press('Control+z'); page.wait_for_timeout(200)
            fila.update(enviar_vigente=antes['enviar'] == 1, enviar_tras_editar_bloqueado=despues['enviar'] == 0 and despues['bloqueado'] == 1)
            ok(f'{nombre}: G-code = editor y envío ligado a la disposición', dif <= 0.8 and fila['enviar_vigente'] and fila['enviar_tras_editar_bloqueado'], **fila)
        else:
            ok(f'{nombre}: laminado', False, job=job, **fila)
        # Deja la placa sin ediciones para la siguiente impresora (las ediciones se guardan por archivo + impresora).
        page.keyboard.press('Control+a'); page.locator('#object-editor [data-editor-action="reset"]').click(); soltar_foco(page)
    ok('consola sin errores', not errores(page), errores=errores(page))
    page.screenshot(path=str(OUT / 'e2e_impresoras.png'))
    b.close()

(OUT / 'e2e_impresoras.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
f = [r for r in R if not r['ok']]
print(f'{len(R) - len(f)}/{len(R)} correctas')
sys.exit(1 if f else 0)
