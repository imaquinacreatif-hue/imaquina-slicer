"""Integrado 027: mover cada parte del modelo (también el volumen negativo) por separado.
Se elige con el ratón (clic sobre la parte del objeto seleccionado) o en el árbol de la derecha; sin parte elegida se
mueve el conjunto completo. El laminado usa la posición movida. No se envía nada a ninguna impresora."""
import json, sys
from comun import *
from e2e_motor import laminar, gcode

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


def caja_imprimible(page):
    return page.evaluate("() => { const E = window.ImaquinaEditor, i = E.instanceList()[0]; return E.worldBounds([i.key]) }")


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1600, 950))
    page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)
    cargar(page, 'Llavero_unas_seguras_bambu_nfcf.3mf', placa='1')
    page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(800)
    # Laminado de referencia (sin mover partes)
    job0, err0 = laminar(page); g0 = gcode(page, job0['id']) if job0 else ''
    page.locator('[data-action="view-model"]').first.click(); page.wait_for_timeout(800)
    page.wait_for_function("() => document.querySelectorAll('.tool-strip [data-editor-action]').length > 0", timeout=15000)

    inst = page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => window.ImaquinaEditor.select([k])", inst); page.wait_for_timeout(400)
    page.evaluate("() => window.setObjectTree?.(true)"); page.wait_for_timeout(200)  # 055: la lista de objetos empieza plegada
    partes = page.evaluate("() => [...document.querySelectorAll('#object-tree [data-tree-part]')].map(b => ({id: b.dataset.treePart, rol: [...b.classList].find(c => c.startsWith('role-'))}))")
    neg = next((x['id'] for x in partes if x['rol'] == 'role-negative_part'), None)
    pieza = next((x['id'] for x in partes if x['rol'] == 'role-normal_part'), None)
    ok('el árbol de la derecha lista las partes del objeto, incluido el volumen negativo', neg and pieza and len(partes) >= 2, partes=partes)

    # 1) Elegir el negativo en el árbol y moverlo con el ratón
    page.locator(f'#object-tree [data-tree-part="{neg}"]').click(); page.wait_for_timeout(400)
    act = page.evaluate("() => window.ImaquinaEditor.activePart()")
    ok('elegir el negativo en el árbol lo selecciona solo a él', act and act['part'] == neg, activa=act)
    hint = page.locator('#tool-hint').inner_text()
    ok('la barra indica que se moverá solo esa parte y cómo volver al objeto', 'Parte' in hint and 'Esc' in hint, ayuda=hint)
    antes = caja_imprimible(page)
    nb = page.evaluate("id => window.ImaquinaEditor.partBounds(id)", neg)
    centro = [(nb[0][i] + nb[1][i]) / 2 for i in range(3)]
    sx, sy = page.evaluate("c => window.ImaquinaEditor.screenOf(c)", centro)
    page.mouse.move(sx, sy); page.mouse.down()
    for i in range(1, 16):
        page.mouse.move(sx + 4 * i, sy); page.wait_for_timeout(15)
    page.mouse.up(); page.wait_for_timeout(500)
    off = page.evaluate("id => window.ImaquinaEditor.partOffset(id)", neg)
    despues = caja_imprimible(page)
    ok('arrastrar con el ratón mueve solo el negativo (la pieza no se mueve)', off and abs(off[0]) + abs(off[1]) > 2 and antes == despues, desplazamiento=off, antes=antes, despues=despues)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e027_negativo_movido.png'))
    page.keyboard.press('ArrowUp'); page.wait_for_timeout(300)
    off2 = page.evaluate("id => window.ImaquinaEditor.partOffset(id)", neg)
    ok('las flechas mueven la parte elegida', off2 and abs((off2[1] - off[1]) - 10) < .01, antes=off, despues=off2)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)
    ok('Deshacer revierte el movimiento de la parte', page.evaluate("id => window.ImaquinaEditor.partOffset(id)", neg) == off)
    ok('el árbol marca la parte como movida', 'movida' in page.locator(f'#object-tree [data-tree-part="{neg}"]').inner_text())

    # 2) Al deseleccionar la parte se mueve el conjunto completo
    page.keyboard.press('Escape'); page.wait_for_timeout(300)
    ok('Esc deselecciona la parte y deja el objeto seleccionado', page.evaluate("() => window.ImaquinaEditor.activePart()") is None and page.evaluate("() => window.ImaquinaEditor.selection().length") == 1)
    pos0 = page.evaluate("k => (state.form.objectEdits?.[k]?.position || null)", inst)
    page.keyboard.press('ArrowRight'); page.wait_for_timeout(300)
    pos1 = page.evaluate("k => state.form.objectEdits?.[k]?.position", inst)
    ok('sin parte elegida, mover desplaza todo el conjunto y conserva la posición relativa del negativo',
       pos1 and (pos0 is None or abs(pos1[0] - pos0[0] - 10) < .01) and page.evaluate("id => window.ImaquinaEditor.partOffset(id)", neg) == off, antes=pos0, despues=pos1)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)

    # 3) Elegir una parte con el ratón: clic sobre la pieza del objeto ya seleccionado
    pb = page.evaluate("() => { const E = window.ImaquinaEditor, i = E.instanceList()[0]; return E.worldBounds([i.key]) }")
    candidatos = []
    for fx, fy in ((.5, .5), (.3, .5), (.7, .5), (.5, .3), (.5, .7), (.2, .4), (.8, .6)):
        candidatos.append([pb[0][0] + (pb[1][0] - pb[0][0]) * fx, pb[0][1] + (pb[1][1] - pb[0][1]) * fy, pb[1][2]])
    elegida = None
    for c in candidatos:
        x, y = page.evaluate("c => window.ImaquinaEditor.screenOf(c)", c)
        h = page.evaluate("([x, y]) => window.ImaquinaModelViewer.pickGPU(document.querySelector('#model-preview'), x, y, {instances: window.ImaquinaEditor.scene(), auxiliary: true})", [x, y])
        if h and h.get('part'):
            page.mouse.click(x, y); page.wait_for_timeout(400)
            elegida = page.evaluate("() => window.ImaquinaEditor.activePart()")
            if elegida: break
    ok('clic sobre una parte del objeto seleccionado la elige para moverla sola', elegida and elegida['instance'] == inst, elegida=elegida)
    page.locator('.tool-strip [data-editor-action="clear"]').click(); page.wait_for_timeout(300)
    ok('«Deseleccionar» suelta primero la parte (vuelve a mover el objeto completo)', page.evaluate("() => window.ImaquinaEditor.activePart()") is None and page.evaluate("() => window.ImaquinaEditor.selection().length") == 1)

    # 4) El laminado usa el negativo movido
    job, err = laminar(page); g1 = gcode(page, job['id']) if job else ''
    ok('el laminado con el negativo movido es distinto del original (Orca recibe la nueva posición)', g0 and g1 and g0 != g1, err=err, err0=err0, tam=(len(g0), len(g1)))
    err = errores(page)
    ok('consola sin errores (salvo el 404 previo de motion_live.js del Monitor)', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_027_partes.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
