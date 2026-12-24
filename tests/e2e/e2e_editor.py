"""E2E del editor 3D con ratón y teclado reales (Playwright + Chromium WebGL2, sandbox).

Cada comprobación lee el estado con ImaquinaEditor.debug()/probe() (solo lectura); las acciones son eventos reales.
Salida: pruebas/salida/e2e_editor.json y capturas e2e_*.png. Código de salida 1 si algo falla.
"""
import json, math, sys
from comun import *

FIXTURE = sys.argv[1] if len(sys.argv) > 1 else 'Letter_and_Name.3mf'
PLACA = sys.argv[2] if len(sys.argv) > 2 else '1'
R = []


def ok(nombre, cond, **datos):
    R.append({'prueba': nombre, 'ok': bool(cond), **datos})
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(datos, ensure_ascii=False)[:600]))


def dbg(page):
    return page.evaluate('() => ImaquinaEditor.debug()')


def probe(page, pts=None):
    return page.evaluate('p => ImaquinaEditor.probe(p)', pts or [])


def inst(page, key):
    return next(i for i in dbg(page)['instances'] if i['key'] == key)


def builds(page):
    return page.evaluate("() => Number(document.querySelector('#model-preview').dataset.meshBuilds||0)")


def punto_en(page, key):
    """Busca un píxel cuyo picking GPU devuelva la instancia (las letras tienen huecos)."""
    cx, cy = probe(page)['centers'][key]
    for r in range(0, 160, 6):
        for a in range(0, 360, 20):
            x, y = cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
            h = page.evaluate('([x,y]) => ImaquinaEditor.pickAt(x,y)', [x, y])
            if h and h.get('instance') == key and libre(page, x, y):
                return x, y
    return None


def libre(page, x, y):
    return page.evaluate("([x,y]) => document.elementFromPoint(x,y)?.id === 'model-preview'", [x, y])


def punto_vacio(page):
    x0, y0, w, h = probe(page)['rect']
    for fy in [.85, .7, .5, .3, .15]:
        for fx in [.55, .7, .4, .85, .25]:
            x, y = x0 + w * fx, y0 + h * fy
            if libre(page, x, y) and not page.evaluate('([x,y]) => ImaquinaEditor.pickAt(x,y)', [x, y]):
                return x, y


def arrastrar(page, a, b, pasos=12, shift=False):
    if shift:
        page.keyboard.down('Shift')
    page.mouse.move(*a); page.mouse.down()
    for i in range(1, pasos + 1):
        page.mouse.move(a[0] + (b[0] - a[0]) * i / pasos, a[1] + (b[1] - a[1]) * i / pasos)
    page.mouse.up()
    if shift:
        page.keyboard.up('Shift')
    page.wait_for_timeout(120)


def cerca(a, b, tol=1e-3):
    return all(abs(x - y) <= tol for x, y in zip(a, b))


with sync_playwright() as p:
    b, page = abrir(p, (1600, 1100))
    t = cargar(page, FIXTURE, placa=PLACA)
    page.locator('#model-preview').scroll_into_view_if_needed()
    page.wait_for_timeout(300)
    d = dbg(page)
    key = d['instances'][0]['key']
    ok('carga y una instancia en la placa', len(d['instances']) >= 1, segundos=round(t, 2), instancias=len(d['instances']))
    mb0 = builds(page)

    # Selección por clic, deselección con clic en vacío y con Esc.
    pt = punto_en(page, key)
    ok('picking GPU encuentra la pieza', pt is not None)
    page.mouse.click(*pt); page.wait_for_timeout(150)
    ok('clic selecciona', dbg(page)['selection'] == [key], sel=dbg(page)['selection'])
    ok('panel numérico visible', page.locator('#object-editor').is_visible())
    vacio = punto_vacio(page)
    page.mouse.click(*vacio); page.wait_for_timeout(150)
    ok('clic en vacío deselecciona', dbg(page)['selection'] == [], sel=dbg(page)['selection'])
    page.mouse.click(*pt); page.keyboard.press('Escape'); page.wait_for_timeout(100)
    ok('Esc deselecciona', dbg(page)['selection'] == [])

    # Mover por eje X con el manipulador (M).
    page.mouse.click(*pt); page.keyboard.press('m'); page.wait_for_timeout(150)
    ok('tecla M activa mover', dbg(page)['gizmo'] == 'move')
    b0 = inst(page, key)['bounds']; u0 = dbg(page)['history']['undo']
    g = probe(page)['gizmo']; ax = g['axes'][0]; c = g['center']
    dx, dy = ax[0] - c[0], ax[1] - c[1]; n = math.hypot(dx, dy)
    arrastrar(page, ax, (ax[0] + dx / n * 80, ax[1] + dy / n * 80))
    b1 = inst(page, key)['bounds']
    ok('eje X mueve solo X', b1[0][0] - b0[0][0] > 1 and cerca(b1[0][1:], b0[0][1:]) and cerca(b1[1][1:], b0[1][1:]),
       antes=b0, despues=b1)
    ok('un paso de historial por gesto', dbg(page)['history']['undo'] == u0 + 1, undo=dbg(page)['history'])
    page.keyboard.press('Control+z'); page.wait_for_timeout(100)
    ok('Ctrl+Z restaura exacto', cerca(sum(inst(page, key)['bounds'], []), sum(b0, []), 1e-6))
    page.keyboard.press('Control+y'); page.wait_for_timeout(100)
    ok('Ctrl+Y rehace', cerca(sum(inst(page, key)['bounds'], []), sum(b1, []), 1e-6))

    # Eje Y y plano XY.
    b0 = inst(page, key)['bounds']; g = probe(page)['gizmo']; ay = g['axes'][1]; c = g['center']
    dx, dy = ay[0] - c[0], ay[1] - c[1]; n = math.hypot(dx, dy)
    arrastrar(page, ay, (ay[0] + dx / n * 60, ay[1] + dy / n * 60))
    b1 = inst(page, key)['bounds']
    ok('eje Y mueve solo Y', b1[0][1] - b0[0][1] > 1 and abs(b1[0][0] - b0[0][0]) < 1e-3 and abs(b1[0][2] - b0[0][2]) < 1e-3, antes=b0, despues=b1)
    b0 = b1; g = probe(page)['gizmo']
    arrastrar(page, g['plane'], (g['plane'][0] - 50, g['plane'][1] + 30))
    b1 = inst(page, key)['bounds']
    ok('plano XY conserva Z', abs(b1[0][2] - b0[0][2]) < 1e-6 and (abs(b1[0][0] - b0[0][0]) > .5 or abs(b1[0][1] - b0[0][1]) > .5), antes=b0, despues=b1)

    # Eje Z: como ensure_on_bed de Orca, al soltar vuelve a apoyarse en la cama.
    g = probe(page)['gizmo']; az = g['axes'][2]; c = g['center']
    dx, dy = az[0] - c[0], az[1] - c[1]; n = math.hypot(dx, dy)
    page.mouse.move(*az); page.mouse.down(); page.mouse.move(az[0] + dx / n * 60, az[1] + dy / n * 60, steps=8)
    zdrag = inst(page, key)['bounds'][0][2]; page.mouse.up(); page.wait_for_timeout(120)
    ok('eje Z eleva durante el arrastre y apoya al soltar', zdrag > 1 and abs(inst(page, key)['bounds'][0][2]) < 1e-6, z_arrastre=zdrag)

    # Arrastre libre sobre la pieza (modo seleccionar).
    page.keyboard.press('Escape'); page.keyboard.press('Escape')
    # 024: arrastrar una pieza sin seleccionar gira la vista (útil con zoom); primero se selecciona con un clic.
    pt = punto_en(page, key); b0 = inst(page, key)['bounds']; vista0 = page.evaluate("() => [state.angle, state.tilt]")
    arrastrar(page, pt, (pt[0] + 40, pt[1] + 25))
    ok('arrastrar una pieza sin seleccionar gira la vista y no la mueve', inst(page, key)['bounds'] == b0 and page.evaluate("() => [state.angle, state.tilt]") != vista0)
    page.evaluate("v => { state.angle = v[0]; state.tilt = v[1]; drawPreview() }", vista0); page.wait_for_timeout(150)
    pt = punto_en(page, key); page.mouse.click(*pt); page.wait_for_timeout(150)
    ok('clic sobre la pieza la selecciona', key in page.evaluate("() => ImaquinaEditor.selection()"))
    b0 = inst(page, key)['bounds']; u0 = dbg(page)['history']['undo']
    arrastrar(page, pt, (pt[0] + 40, pt[1] + 25))
    b1 = inst(page, key)['bounds']
    ok('arrastre libre mueve en la cama', abs(b1[0][2] - b0[0][2]) < 1e-6 and abs(b1[0][0] - b0[0][0]) > .5 and dbg(page)['history']['undo'] == u0 + 1, antes=b0, despues=b1)

    # Valores numéricos: posición X (centro de caja) en mm.
    campo = page.locator('[data-object-field="position"][data-axis="0"]')
    campo.fill('120'); campo.press('Tab'); soltar_foco(page); page.wait_for_timeout(150)
    bb = inst(page, key)['bounds']
    ok('campo X coloca el centro en 120 mm', abs((bb[0][0] + bb[1][0]) / 2 - 120) < 1e-3, bounds=bb)

    # Rotar (R) con anillo Z.
    page.keyboard.press('r'); page.wait_for_timeout(120)
    g = probe(page)['gizmo']; ring = g['rings'][2]
    b0 = inst(page, key)['bounds']; u0 = dbg(page)['history']['undo']
    a, z = ring[5], ring[14]  # fuera de los cruces con los anillos X/Y (puntos ambiguos)
    arrastrar(page, a, z, pasos=16)
    rot = float(page.locator('[data-object-field="rotation"][data-axis="2"]').input_value())
    b1 = inst(page, key)['bounds']
    ok('anillo Z gira', abs(rot) > 5 and abs(b1[0][2]) < 1e-3 and dbg(page)['history']['undo'] == u0 + 1, rotZ=rot, despues=b1)
    campo = page.locator('[data-object-field="rotation"][data-axis="2"]'); campo.fill('90'); campo.press('Tab'); soltar_foco(page); page.wait_for_timeout(120)
    ok('campo rotación Z absoluto', abs(float(campo.input_value()) - 90) < 1e-6)
    page.keyboard.press('Control+z'); page.wait_for_timeout(100)

    # Escalar (S) con manipulador uniforme y por campo de tamaño.
    page.keyboard.press('s'); page.wait_for_timeout(120)
    g = probe(page)['gizmo']; hu = next(h for h in g['scale'] if h['kind'] == 'uniform')['at']; c = g['center']
    if not libre(page, *hu):
        # Pieza grande en un visor pequeño: el usuario pliega el panel para liberar el manipulador.
        page.locator('#object-editor [data-object-action="collapse"]').click(); page.wait_for_timeout(150)
        plegado = page.evaluate("() => document.querySelector('#object-editor').classList.contains('collapsed')")
        ok('plegar el panel de objeto libera el visor', plegado and libre(page, *hu), plegado=plegado)
        g = probe(page)['gizmo']; hu = next(h for h in g['scale'] if h['kind'] == 'uniform')['at']; c = g['center']
    s0 =[x1 - x0 for x0, x1 in zip(*inst(page, key)['bounds'])]
    arrastrar(page, hu, (hu[0] + (hu[0] - c[0]) * .4, hu[1] + (hu[1] - c[1]) * .4))
    bb = inst(page, key)['bounds']; s1 = [x1 - x0 for x0, x1 in zip(*bb)]
    k = [s1[i] / s0[i] for i in range(3)]
    ok('escala uniforme proporcional y apoyada', k[0] > 1.05 and max(k) - min(k) < 1e-3 and abs(bb[0][2]) < 1e-3, factores=k, punto=hu,
       elemento=page.evaluate("([x, y]) => { const e = document.elementFromPoint(x, y); return e && (e.id || e.className || e.tagName) }", hu), panel=page.evaluate("() => { const b = document.querySelector('#object-editor')?.getBoundingClientRect(); const s = document.querySelector('.stage')?.getBoundingClientRect(); return b && [b.left, b.top, b.right, b.bottom, s.top, s.bottom, getComputedStyle(document.querySelector('#object-editor')).maxHeight] }"))
    page.keyboard.press('Control+z'); page.wait_for_timeout(100)  # deshace la escala uniforme
    if page.evaluate("() => document.querySelector('#object-editor')?.classList.contains('collapsed')"):
        page.locator('#object-editor [data-object-action="collapse"]').click(); page.wait_for_timeout(150)
    tam = page.locator('[data-object-field="size"][data-axis="0"]')
    if tam.count():
        tam.fill('50'); tam.press('Tab'); soltar_foco(page); page.wait_for_timeout(120)
        bb = inst(page, key)['bounds']
        ok('campo tamaño X = 50 mm (caja real)', abs(bb[1][0] - bb[0][0] - 50) < 1e-2, bounds=bb)
    ax_h = [h for h in g['scale'] if h['kind'] == 'axis']
    ok('manipuladores por eje presentes', len(ax_h) == 6)
    page.keyboard.press('Control+z'); page.wait_for_timeout(100)
    g = probe(page)['gizmo']; hx = next(h for h in g['scale'] if h['kind'] == 'axis' and h['axis'] == 0 and h['sign'] == 1)['at']; c = g['center']
    page.locator('#object-uniform').uncheck(); soltar_foco(page)
    s0 = [x1 - x0 for x0, x1 in zip(*inst(page, key)['bounds'])]
    sc0 = [float(page.locator(f'[data-object-field="scale"][data-axis="{i}"]').input_value()) for i in range(3)]
    arrastrar(page, hx, (hx[0] + (hx[0] - c[0]) * .5, hx[1] + (hx[1] - c[1]) * .5))
    s1 = [x1 - x0 for x0, x1 in zip(*inst(page, key)['bounds'])]
    sc = [float(page.locator(f'[data-object-field="scale"][data-axis="{i}"]').input_value()) for i in range(3)]
    ok('escala por eje X local', sc[0] > sc0[0] + 1 and abs(sc[1] - sc0[1]) < 1e-6 and abs(sc[2] - sc0[2]) < 1e-6 and abs(s1[2] - s0[2]) < 1e-6, escala_antes=sc0, escala=sc, antes=s0, despues=s1)
    page.locator('#object-uniform').check(); soltar_foco(page)

    # Apoyar cara (F): clic sobre la pieza.
    page.keyboard.press('Control+z'); page.keyboard.press('Control+z'); page.wait_for_timeout(100)
    page.keyboard.press('f'); page.wait_for_timeout(120)
    pt = punto_en(page, key); r0 = [float(page.locator(f'[data-object-field="rotation"][data-axis="{i}"]').input_value()) for i in range(3)]
    u0 = dbg(page)['history']['undo']
    page.mouse.click(*pt); page.wait_for_timeout(200)
    r1 = [float(page.locator(f'[data-object-field="rotation"][data-axis="{i}"]').input_value()) for i in range(3)]
    bb = inst(page, key)['bounds']
    ok('apoyar cara gira y deja la pieza en la cama', abs(bb[0][2]) < 1e-3 and r1 != r0 and dbg(page)['history']['undo'] == u0 + 1, rot_antes=r0, rot_despues=r1)
    page.screenshot(path=str(OUT / 'e2e_apoyar.png'))
    page.keyboard.press('Escape'); page.keyboard.press('Escape')

    # Vistas y zoom.
    page.keyboard.press('Control+1'); page.wait_for_timeout(100)
    cam = dbg(page)['camera']; ok('Ctrl+1 vista superior', cam['view'] == 'top' and abs(cam['tilt'] - math.pi / 2) < .02, cam=cam)
    page.screenshot(path=str(OUT / 'e2e_superior.png'))
    page.keyboard.press('Control+3'); page.wait_for_timeout(100); ok('Ctrl+3 frontal', dbg(page)['camera']['view'] == 'front')
    page.keyboard.press('Control+0'); page.wait_for_timeout(100); ok('Ctrl+0 iso', dbg(page)['camera']['view'] == 'iso')
    z0 = dbg(page)['camera']['zoom']; x0, y0, w, h = probe(page)['rect']
    page.mouse.move(x0 + w / 2, y0 + h / 2); page.mouse.wheel(0, -300); page.wait_for_timeout(150)
    ok('rueda acerca', dbg(page)['camera']['zoom'] > z0, antes=z0, despues=dbg(page)['camera']['zoom'])
    page.keyboard.press('Control+0'); page.wait_for_timeout(100)

    # Copias, selección múltiple, marco y estrechar con clic.
    pt = punto_en(page, key); page.mouse.click(*pt); page.keyboard.press('Control+k'); page.wait_for_timeout(200)
    keys = [i['key'] for i in dbg(page)['instances']]
    # 028/029: Ctrl+K = «Duplicar» crea un objeto independiente (clave «#kN»), como «Clonar» en Orca
    copia = next((k2 for k2 in keys if '#k' in k2), None)
    ok('Ctrl+K duplica como objeto independiente', copia is not None, keys=keys)
    page.keyboard.press('Control+a'); page.wait_for_timeout(100)
    ok('Ctrl+A selecciona todo', len(dbg(page)['selection']) == len(keys))
    _p = punto_en(page, key)
    if _p is None:
        cx, cy = probe(page)['centers'][key]
        print('DIAG', cx, cy, page.evaluate('([x,y]) => [ImaquinaEditor.pickAt(x,y), (document.elementFromPoint(x,y)||{}).id, innerWidth, innerHeight, scrollY]', [cx, cy]), dbg(page)['instances'])
    page.mouse.click(*_p); page.wait_for_timeout(120)
    ok('clic sin Ctrl estrecha la selección', dbg(page)['selection'] == [key], sel=dbg(page)['selection'])
    page.keyboard.down('Control'); page.mouse.click(*punto_en(page, copia)); page.keyboard.up('Control'); page.wait_for_timeout(120)
    ok('Ctrl+clic añade', sorted(dbg(page)['selection']) == sorted([key, copia]))
    page.keyboard.press('Escape')
    x0, y0, w, h = probe(page)['rect']
    arrastrar(page, (x0 + 8, y0 + 8), (x0 + w - 170, y0 + h - 8), shift=True)
    ok('Shift+arrastre selecciona por marco', len(dbg(page)['selection']) == len(keys), sel=dbg(page)['selection'])
    page.keyboard.press('m'); g = probe(page)['gizmo']; ax = g['axes'][0]; c = g['center']
    bs = {k2: inst(page, k2)['bounds'] for k2 in keys}
    dx, dy = ax[0] - c[0], ax[1] - c[1]; n = math.hypot(dx, dy)
    arrastrar(page, ax, (ax[0] + dx / n * 40, ax[1] + dy / n * 40))
    dxs = [inst(page, k2)['bounds'][0][0] - bs[k2][0][0] for k2 in keys]
    ok('mover selección múltiple con un pivote', max(dxs) - min(dxs) < 1e-6 and dxs[0] > .5, deltas=dxs)

    # Fuera de cama: aviso con acciones correctivas (antes se restablecen giros y escalas).
    page.keyboard.press('Control+a'); page.locator('#object-editor [data-editor-action="reset"]').click(); soltar_foco(page); page.wait_for_timeout(150)
    page.keyboard.press('Escape'); page.mouse.click(*punto_en(page, key))
    campo = page.locator('[data-object-field="position"][data-axis="0"]'); campo.fill('400'); campo.press('Tab'); soltar_foco(page); page.wait_for_timeout(200)
    chip = page.locator('#bed-fit-chip')
    ok('aviso fuera de volumen visible', chip.is_visible() and inst(page, key)['outside'])
    page.screenshot(path=str(OUT / 'e2e_fuera.png'))
    chip.locator('[data-editor-action="center-outside"]').click(); page.wait_for_timeout(200)
    # 023: el recuadro también muestra colisiones; lo que debe desaparecer es el aviso de fuera de cama.
    ok('Centrar en la cama corrige', 'outside' not in (chip.get_attribute('data-kinds') or '') and not inst(page, key)['outside'], avisos=chip.get_attribute('data-kinds'))

    # Eliminar y deshacer.
    n0 = len(dbg(page)['instances']); page.mouse.click(*punto_en(page, copia)); page.keyboard.press('Delete'); page.wait_for_timeout(150)
    ok('Supr elimina', len(dbg(page)['instances']) == n0 - 1)
    page.keyboard.press('Control+z'); page.wait_for_timeout(150)
    ok('deshacer recupera', len(dbg(page)['instances']) == n0)

    ok('sin reconstruir mallas durante la edición', builds(page) == mb0, antes=mb0, despues=builds(page))
    gl = page.evaluate("() => { const c=document.querySelector('#model-preview'); const gl=c.getContext('webgl'); return gl ? gl.getError() : -1 }")
    ok('WebGL sin errores', gl == 0, glError=gl)
    ok('consola sin errores nuevos', not errores(page), errores=errores(page))
    page.screenshot(path=str(OUT / 'e2e_final.png'))
    b.close()

(OUT / 'e2e_editor.json').write_text(json.dumps({'fixture': FIXTURE, 'placa': PLACA, 'resultados': R}, ensure_ascii=False, indent=1), encoding='utf-8')
fallas = [r for r in R if not r['ok']]
print(f'{len(R) - len(fallas)}/{len(R)} correctas')
sys.exit(1 if fallas else 0)
