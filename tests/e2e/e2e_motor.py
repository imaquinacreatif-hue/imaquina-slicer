"""E2E con el motor Orca 2.5.3 incluido: las transformaciones del editor llegan al G-code, una edición
invalida el laminado (no se puede enviar) y la disposición se conserva al reabrir.

Nunca se pulsa "Enviar a impresora": solo se comprueba que está deshabilitado o habilitado.
"""
import json, math, re, sys
import comun
from comun import *

FIXTURE = sys.argv[1] if len(sys.argv) > 1 else 'Letter_and_Name.3mf'
PLACA = sys.argv[2] if len(sys.argv) > 2 else '1'
R = []


def ok(nombre, cond, **datos):
    R.append({'prueba': nombre, 'ok': bool(cond), **datos})
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ' ' + json.dumps(datos, ensure_ascii=False)[:700])


def dbg(page):
    return page.evaluate('() => ImaquinaEditor.debug()')


HALLAZGOS = []


def colores_validos(page):
    """Hallazgo previo de 020: colores #RRGGBBAA del 3MF se rechazan al laminar. Se elige el color como lo haría el usuario."""
    malos = page.evaluate("() => state.form.colors.map((c, i) => [i, c]).filter(([i, c]) => !/^#[0-9a-fA-F]{6}$/.test(c))")
    for i, c in malos:
        comun.pestana(page, 'impresora'); el = page.locator(f'input[type=color][data-color="{i}"]')
        if el.count():
            HALLAZGOS.append(f'T{i + 1} trae {c} del 3MF; se eligió {c[:7].lower()} en el selector')
            el.fill(c[:7].lower()); el.dispatch_event('change')


def laminar(page):
    colores_validos(page)
    rv = page.locator('#reviewed-profiles')
    if not rv.is_visible():  # 059: el laminado se conserva y puede estar abierta la pestaña Resultado
        comun.pestana(page, 'impresora')
    if not rv.is_checked():
        rv.check()
    antes = set(page.evaluate("() => (state.slicer.jobs||[]).map(j => j.id)"))
    page.locator('[data-action="integrated-slice"]').click()
    # Espera a que la acción produzca algo (trabajo nuevo, error o aviso), no solo a que no haya preparación en curso.
    page.wait_for_function("""ids => !state.preparing && (state.prepareError || document.querySelector('#notice-dialog[open][data-level="error"], #notice-dialog[open][data-level="warning"]')
        || (state.slicer.jobs||[]).some(j => !ids.includes(j.id)))""", arg=list(antes), timeout=600000, polling=500)
    err = page.evaluate("() => state.prepareError")
    jobs = page.evaluate("() => (state.slicer.jobs||[]).map(j => ({id:j.id, status:j.status, message:j.message, plate:j.report?.plate, sig:j.report?.layoutSignature}))")
    nuevos = [j for j in jobs if j['id'] not in antes]
    if not nuevos:
        return None, err or page.evaluate("() => ({aviso: document.querySelector('#notice-dialog[open]')?.innerText || '', placa: (window.ImaquinaEditor?.plateIssues?.() || []).map(i => i.kind + ': ' + i.text)})")
    jid = nuevos[0]['id']
    for _ in range(600):
        j = page.evaluate("""async id => { await refreshSlicerJobs(); const j = state.slicer.jobs.find(j => j.id === id);
            return j && {id:j.id, status:j.status, message:j.message, plate:j.report?.plate, sig:j.report?.layoutSignature} }""", jid)
        if j and j['status'] != 'running':
            page.evaluate("() => render()"); page.wait_for_timeout(600)
            for _ in range(5):  # el visor puede redibujarse justo al terminar el laminado
                try:
                    page.locator('#model-preview').scroll_into_view_if_needed(timeout=5000); break
                except Exception:
                    page.wait_for_timeout(500)
            soltar_foco(page)
            return j, err
        page.wait_for_timeout(1000)
    return j, 'tiempo agotado'


def gcode(page, job):
    return page.evaluate("id => fetch('/slicer-api/artifact?job=' + id + '&kind=gcode').then(r => r.text())", job)


def analizar(txt):
    """Extensión XY del perímetro exterior (;TYPE:Outer wall) desde la capa 3: excluye falda, borde y soportes."""
    x0 = y0 = math.inf; x1 = y1 = -math.inf; capa = 0; X = Y = 0.0; rel = False; E = 0.0; tipo = ''; herr = '0'; obj = None; por_obj = {}
    objetos = re.findall(r'EXCLUDE_OBJECT_DEFINE NAME=(\S+) CENTER=([-\d.]+),([-\d.]+)', txt)
    herramientas = sorted(set(re.findall(r'^T(\d+)\s*$', txt, re.M)))
    for line in txt.splitlines():
        if line.startswith(';LAYER_CHANGE'):
            capa += 1; continue
        if line.startswith('M83'):
            rel = True
        if line.startswith(';TYPE:'):
            tipo = line[6:].strip()
        mt = re.match(r'^T(\d+)\s*$', line)
        if mt:
            herr = mt.group(1)
        mo = re.match(r'EXCLUDE_OBJECT_START NAME=(\S+)', line)
        if mo:
            obj = mo.group(1)
        if line.startswith('EXCLUDE_OBJECT_END'):
            obj = None
        if not (line.startswith('G1 ') or line.startswith('G0 ') or line.startswith('G2 ') or line.startswith('G3 ')):
            continue
        m = dict((k, float(v)) for k, v in re.findall(r'([XYEZ])([-\d.]+)', line.split(';')[0]))
        nx, ny = m.get('X', X), m.get('Y', Y)
        extr = 'E' in m and ((m['E'] > 0) if rel else (m['E'] > E))
        if not rel and 'E' in m:
            E = m['E']
        if extr and obj:
            por_obj.setdefault(obj, set()).add(herr)
        if extr and capa >= 3 and tipo == 'Outer wall' and ('X' in m or 'Y' in m):
            for px, py in ((X, Y), (nx, ny)):
                x0, y0, x1, y1 = min(x0, px), min(y0, py), max(x1, px), max(y1, py)
        X, Y = nx, ny
    return {'bbox': [[round(x0, 2), round(y0, 2)], [round(x1, 2), round(y1, 2)]], 'objetos': [(n, float(a), float(b)) for n, a, b in objetos], 'herramientas': herramientas, 'herramientas_por_objeto': {k: sorted(v) for k, v in por_obj.items()}, 'capas': capa}


def bounds_editor(page):
    inst = dbg(page)['instances']
    lo = [min(i['bounds'][0][k] for i in inst) for k in range(2)]
    hi = [max(i['bounds'][1][k] for i in inst) for k in range(2)]
    return [lo, hi], inst


def compara(nombre, g, eb, tol=0.8):
    d = max(abs(g['bbox'][a][k] - eb[a][k]) for a in range(2) for k in range(2))
    ok(nombre, d <= tol, gcode=g['bbox'], editor=[[round(v, 2) for v in p] for p in eb], dif_max_mm=round(d, 3), objetos=g['objetos'], herramientas=g['herramientas'])


def a_modelo(page):
    """Tras laminar la app abre Laminado; la edición vive en Modelo 3D (estados separados, como Orca)."""
    try:  # la vista Laminado se abre sola al terminar; esperar a que ocurra para no competir con ella
        page.wait_for_function("() => state.view === 'layers' && !state.previewLoading", timeout=20000, polling=250)
    except Exception:
        pass
    if page.evaluate("() => state.view") != 'model':
        R.append({'prueba': 'tras laminar se muestra Laminado y la edición queda en Modelo 3D', 'ok': page.evaluate("() => !document.querySelector('#object-editor') && !document.querySelector('.gizmo-bar')")})
        page.locator('[data-action="view-model"]').click(); page.wait_for_timeout(300)
    soltar_foco(page)


def estado_envio(page):
    return page.evaluate("""() => ({enviar: [...document.querySelectorAll(':is(#job-latest,#result-live) [data-send]')].filter(b => !b.closest('details:not([open])')).length,
        bloqueado: [...document.querySelectorAll(':is(#job-latest,#result-live) [data-send-stale]')].filter(b => b.disabled && !b.closest('details:not([open])')).length,
        aviso: !!document.querySelector(':is(#job-latest,#result-live) .job-stale'),
        capas: !document.querySelector('[data-action="prepared-gui"]')?.disabled})""")


def main():
    with sync_playwright() as p:
        b, page = abrir(p, (1600, 1100))
        cargar(page, FIXTURE, placa=PLACA)
        page.locator('#model-preview').scroll_into_view_if_needed()
        ok('firma inicial sin cambios', page.evaluate('() => ImaquinaEditor.layoutSignature()') == 'sin-cambios')

        # 1) Laminado base.
        job, err = laminar(page)
        ok('laminado base completado', job and job['status'] == 'completed', job=job, error=err)
        g0 = analizar(gcode(page, job['id'])); eb, _ = bounds_editor(page)
        compara('G-code base coincide con el editor', g0, eb)
        ok('enviar habilitado con el laminado vigente', estado_envio(page)['enviar'] == 1, **estado_envio(page))

        # 2) Mover + girar con el editor: el laminado anterior queda invalidado.
        key = dbg(page)['instances'][0]['key']
        a_modelo(page); page.evaluate('k => ImaquinaEditor.select([k])', key); page.wait_for_timeout(150)
        for campo, valor in (('rotation', '90'), ('position', '150')):
            el = page.locator(f'[data-object-field="{campo}"][data-axis="{2 if campo == "rotation" else 0}"]')
            el.fill(valor); el.press('Tab'); soltar_foco(page); page.wait_for_timeout(150)
        e = estado_envio(page)
        ok('editar invalida: enviar bloqueado y aviso visible', e['enviar'] == 0 and e['bloqueado'] == 1 and e['aviso'], **e)  # 056: «Ver capas» del laminado anterior sigue disponible (tarjeta única)
        # 023: por petición del usuario, mover/girar/escalar NO anula la revisión de boquilla/material/slots.
        ok('editar la disposición conserva la revisión', page.evaluate('() => Boolean(state.form.reviewed)'))
        page.keyboard.press('Control+z'); page.keyboard.press('Control+z'); page.wait_for_timeout(200)
        ok('deshacer hasta la disposición laminada lo vuelve vigente', estado_envio(page)['enviar'] == 1, **estado_envio(page))
        page.keyboard.press('Control+y'); page.keyboard.press('Control+y'); page.wait_for_timeout(200)

        job2, err = laminar(page)
        ok('relaminado tras editar', job2 and job2['status'] == 'completed' and job2['sig'] != 'sin-cambios', job=job2, error=err)
        g1 = analizar(gcode(page, job2['id'])); eb, _ = bounds_editor(page)
        compara('G-code girado 90° y movido coincide con el editor', g1, eb)
        w0 = [g0['bbox'][1][k] - g0['bbox'][0][k] for k in range(2)]; w1 = [g1['bbox'][1][k] - g1['bbox'][0][k] for k in range(2)]
        ok('giro de 90° intercambia ancho y fondo en el G-code', abs(w0[0] - w1[1]) < 1.5 and abs(w0[1] - w1[0]) < 1.5, antes=w0, despues=w1)
        ok('enviar habilitado tras relaminar', estado_envio(page)['enviar'] == 1, **estado_envio(page))

        # 3) Copia: Orca recibe dos objetos.
        a_modelo(page); page.evaluate('k => ImaquinaEditor.select([k])', key)
        page.keyboard.press('Control+k'); page.wait_for_selector('#clone-go', timeout=5000); page.locator('#clone-go').click(); page.wait_for_timeout(300)  # 056: Ctrl+K abre «Clonar…» (1 copia)
        for _ in range(2):
            page.keyboard.press('Control+a'); page.locator('#object-editor [data-editor-action="center"]').click(); soltar_foco(page); page.wait_for_timeout(150)
        n = len(dbg(page)['instances']); fuera = [i['key'] for i in dbg(page)['instances'] if i['outside']]
        if fuera:
            # Si la copia no cabe junto al original se reduce la selección hasta que quepa.
            page.keyboard.press('Control+a')
            el = page.locator('[data-object-field="scale"][data-axis="0"]'); el.fill('60'); el.press('Tab'); soltar_foco(page)
            page.locator('#object-editor [data-editor-action="center"]').click(); page.wait_for_timeout(200)
        ok('copia dentro de la cama', not any(i['outside'] for i in dbg(page)['instances']), instancias=dbg(page)['instances'])
        job3, err = laminar(page)
        g2 = analizar(gcode(page, job3['id'])) if job3 else {'objetos': [], 'bbox': [[0, 0], [0, 0]], 'herramientas': []}
        ok('Orca recibe original + copia', job3 and job3['status'] == 'completed' and n == 2 and len(g2['objetos']) == n, job=job3, objetos=g2['objetos'], instancias=n, error=err)
        eb, inst = bounds_editor(page)
        compara('G-code con copia coincide con el editor', g2, eb)
        hpo = list(g2.get('herramientas_por_objeto', {}).values())
        ok('la copia conserva pintura y slots (mismas herramientas que el original)', len(hpo) == 2 and hpo[0] == hpo[1], por_objeto=g2.get('herramientas_por_objeto'))
        sig = page.evaluate('() => ImaquinaEditor.layoutSignature()')
        b.close()

        # 4) Reabrir: la disposición se conserva y el último laminado sigue vigente.
        # 053: se reabre desde «Proyectos recientes» (seguir donde se dejó). «+ Abrir proyecto» carga el archivo original,
        # sin cambios no guardados, a petición del usuario (e2e_053_abrir.py).
        b, page = abrir(p, (1600, 1100), limpio=False)
        page.locator('[data-action="recent-projects"]').first.click(); page.wait_for_selector('#modal[open] [data-project]')
        page.locator('#modal[open] .project-row', has_text=FIXTURE).locator('[data-project]').first.click()
        page.wait_for_function("n => state.project && String(state.project.path).endsWith(n) && state.allGeometry && state.geometry && !state.loading && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)", arg=FIXTURE, timeout=180000)
        page.wait_for_timeout(800)
        if page.locator('dialog[open] button', has_text='Cerrar').count(): page.locator('dialog[open] button', has_text='Cerrar').first.click()
        page.locator(f".plate-tabs [data-plate=\"{PLACA}\"]").first.click()
        page.evaluate("() => { if (state.soloPlate) { state.soloPlate = false; render(); drawPreview() } }"); page.wait_for_timeout(700)
        page.wait_for_timeout(800)
        ok('reabrir conserva la disposición', page.evaluate('() => ImaquinaEditor.layoutSignature()') == sig and len(dbg(page)['instances']) == n,
           firma=page.evaluate('() => ImaquinaEditor.layoutSignature()'), esperada=sig)
        ok('reabrir: el último laminado sigue enviable', estado_envio(page)['enviar'] == 1, **estado_envio(page))
        ok('consola sin errores', not errores(page), errores=errores(page))
        page.screenshot(path=str(OUT / 'e2e_motor_reabierto.png'))
        b.close()

    (OUT / 'e2e_motor.json').write_text(json.dumps({'fixture': FIXTURE, 'placa': PLACA, 'hallazgos': HALLAZGOS, 'resultados': R}, ensure_ascii=False, indent=1), encoding='utf-8')
    f = [r for r in R if not r['ok']]
    print(f'{len(R) - len(f)}/{len(R)} correctas')
    sys.exit(1 if f else 0)


if __name__ == '__main__':
    main()
