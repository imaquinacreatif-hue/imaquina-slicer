"""Integrado 029: pedidos del usuario tras probar la 028 (sin enviar nada a ninguna impresora).
1) Primer arranque: buscar impresoras o saltar al laminador.  2) Colores asignados solos al spool del mismo color; sin
spool, pendiente y con su color original.  3) Revisión antes de laminar centrada.  4) Laminado: prioridad y reutilización
de un laminado idéntico.  5) Barra de avance al abrir con % real y tiempo.  6) Torre en 3D con profundidad y nunca sobre
una pieza.  7) Colores por pieza: la vista gira hacia la pieza elegida.  8) Contorno de alto contraste y encuadre de
piezas pequeñas.  9) Añadir placas y mover objetos entre placas.  10) Errores del motor marcados en el modelo."""
import json, struct, sys, time, zlib
from comun import *
from e2e_motor import laminar

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


def png_rgb(data):
    pos, idat = 8, b''
    while pos < len(data):
        n, t = struct.unpack('>I4s', data[pos:pos + 8]); body = data[pos + 8:pos + 8 + n]; pos += 12 + n
        if t == b'IHDR': w, h, depth, ctype = struct.unpack('>IIBB', body[:10])
        elif t == b'IDAT': idat += body
    bpp = 4 if ctype == 6 else 3; raw = zlib.decompress(idat); stride = w * bpp; prev = bytearray(stride); out = []; i = 0
    for _ in range(h):
        f = raw[i]; line = bytearray(raw[i + 1:i + 1 + stride]); i += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0; b = prev[x]; c = prev[x - bpp] if x >= bpp else 0
            if f == 1: line[x] = (line[x] + a) & 255
            elif f == 2: line[x] = (line[x] + b) & 255
            elif f == 3: line[x] = (line[x] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out.extend(tuple(line[k:k + 3]) for k in range(0, stride, bpp)); prev = line
    return out


with sync_playwright() as p:
    b, page = abrir(p)

    # 1) Primer arranque: desde la 032 es el asistente completo (e2e_032_arranque.py).

    # 5) Barra de avance al abrir: % real del servidor y tiempo transcurrido
    muestras = []
    page.evaluate("() => { window.__avance = []; const t = setInterval(() => { const el = document.querySelector('#global-process'); if (el && !el.hidden) window.__avance.push([el.dataset.percent, el.querySelector('.process-elapsed')?.textContent || '', !!el.querySelector('.process-bar i')]) }, 200); window.__avanceStop = () => clearInterval(t) }")
    # copia con otro contenido (comentario ZIP): obliga a leer el modelo entero, como un archivo nuevo, sin caché
    import shutil, zipfile
    nuevo = OUT / ('Starship_029_%d.3mf' % int(time.time())); shutil.copyfile(FIX / 'Starship.3mf', nuevo)
    with zipfile.ZipFile(nuevo, 'a') as z: z.comment = ('e2e029 %f' % time.time()).encode()
    page.set_input_files('#file', str(nuevo))
    page.wait_for_function("n => state.project && String(state.project.path).endsWith(n) && state.allGeometry && !state.loading && !state.importStatus", arg=nuevo.name, timeout=300000)
    page.wait_for_timeout(800)
    if page.locator('dialog[open] button', has_text='Cerrar').count(): page.locator('dialog[open] button', has_text='Cerrar').first.click()
    page.locator('.plate-tabs [data-plate="1"]').first.click(); page.wait_for_timeout(700)
    muestras = page.evaluate("() => { window.__avanceStop(); return window.__avance }")
    pcts = [int(m[0]) for m in muestras if m[0]]
    ok("al abrir: la barra avanza con % real (no se queda en 0 %)", len(set(pcts)) >= 3 and max(pcts) > 30, n=len(pcts), max=max(pcts or [0]), muestras=pcts[::max(1, len(pcts) // 60)], mensajes=sorted(set(m[1][:30] for m in muestras))[:5])
    ok('al abrir: barra animada y tiempo transcurrido visibles', any(m[2] for m in muestras) and any('s' in m[1] for m in muestras), muestras=muestras[-5:])

    # 8) Contorno de alto contraste + 6) torre en la escena 3D
    page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(800)
    page.evaluate("() => { state.form.colors = state.form.colors.map(() => '#14202b'); drawPreview() }"); page.wait_for_timeout(700)
    # 053: solo modo oscuro; el contorno blanco (92 % de opacidad) queda en ~235 sobre el fondo oscuro, no en 255.
    blancos = lambda: sum(1 for c in png_rgb(page.locator("#model-preview").screenshot()) if min(c) > 225)
    # 052: las tarjetas claras sobre el visor (vista, objetos, cámara) no cuentan como contorno: se ocultan al medir.
    page.evaluate("() => { const s = document.createElement('style'); s.id = 'e2e-medir'; s.textContent = '.stage>:not(canvas){visibility:hidden!important}'; document.head.append(s) }")
    page.evaluate("() => { ImaquinaEditor.clearSelection(); drawPreview() }"); page.wait_for_timeout(500); sin = blancos()
    page.evaluate("() => { ImaquinaEditor.select(ImaquinaEditor.instanceList().map(i => i.key)); drawPreview() }"); page.wait_for_timeout(500); con = blancos()
    claros = con - sin
    page.evaluate("() => document.getElementById('e2e-medir')?.remove()")
    ok('031: contorno blanco solo alrededor de los objetos seleccionados (como Orca)', claros > 600, sin=sin, con=con)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e029_contorno.png'))
    page.evaluate("() => ImaquinaEditor.clearSelection()")
    tb = page.evaluate("() => ImaquinaEditor.towerBox()")
    ok('la torre se dibuja en la escena 3D (con profundidad), no encima de todo', tb and tb['w'] > 0 and page.evaluate("() => !!window.ImaquinaEditor.towerBox") , torre=tb)
    # torre soltada encima de una pieza → espacio libre más cercano
    k0 = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    c0 = page.evaluate("k => { const b = ImaquinaEditor.worldBounds([k]); return [(b[0][0] + b[1][0]) / 2, (b[0][1] + b[1][1]) / 2] }", k0)
    info = page.evaluate("() => ImaquinaEditor.towerInfo()")
    sx, sy = info['screen']; tx, ty = page.evaluate("c => ImaquinaEditor.screenOf([c[0], c[1], 0])", c0)
    page.mouse.move(sx, sy); page.mouse.down(); page.mouse.move((sx + tx) / 2, (sy + ty) / 2, steps=5); page.mouse.move(tx, ty, steps=5); page.mouse.up(); page.wait_for_timeout(600)
    after = page.evaluate("() => { const t = ImaquinaEditor.towerInfo(); return {overlap: !!t.overlap, manual: !!t.manual, issues: ImaquinaEditor.plateIssues().filter(i => i.kind === 'tower').length} }")
    ok('la torre soltada encima de una pieza se coloca en el espacio libre más cercano', after['manual'] and not after['overlap'] and after['issues'] == 0, despues=after)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)

    # 7) Colores por pieza: la vista gira hacia la pieza elegida
    zona = page.evaluate("() => { const p = printableParts().find(p => p.paintZones?.length > 2); return [p.id, p.paintZones[2].slot] }")
    page.evaluate("z => selectPiece(z[0], z[1])", zona); page.wait_for_timeout(1200)
    cam1 = page.evaluate("() => [inspectionCamera.yaw, inspectionCamera.tilt]")
    otra = page.evaluate("() => { const p = printableParts().find(p => p.paintZones?.length > 1); return [p.id, p.paintZones[1].slot] }")
    page.evaluate("z => { const b = document.querySelector(`#inspection-parts [data-inspect-part=\"${z[0]}\"][data-inspect-zone=\"${z[1]}\"]`); if (b) b.click(); else selectPiece(z[0], z[1]) }", otra); page.wait_for_timeout(1200)
    cam2 = page.evaluate("() => [inspectionCamera.yaw, inspectionCamera.tilt]")
    ok('al elegir una pieza/zona la vista gira para dejarla de frente', abs(cam1[0] - 0.5) > 0.05 or abs(cam1[1] - 0.7) > 0.05 or abs(cam2[0] - cam1[0]) > 0.05, inicial=[0.5, 0.7], primera=cam1, segunda=cam2)
    page.locator('#piece-inspection').screenshot(path=str(OUT / 'e2e029_giro_inspeccion.png'))
    page.locator('#close-inspection').click(); page.wait_for_timeout(300)

    # 2) Asignación automática por color con una lectura física simulada (no se contacta ninguna impresora)
    page.evaluate("""() => { const f = state.form, src = state.allGeometry.colors; const n = slotCount();
        const slots = Array.from({length: n}, (_, i) => ({slot: i + 1, color: i === 0 ? src[1] : i === 1 ? src[0] : '#123456', material: 'PLA', present: true}));
        f.autoColorPending = true; state.palette = {available: true, slots}; state.palettePrinter = state.selected; applyPhysicalPalette(state.palette); render() }"""); page.wait_for_timeout(800)
    asig = page.evaluate("""() => { const src = state.allGeometry.colors, out = []; for (const p of printableParts()) { out.push([normColor(src[p.slot - 1]), state.form.mapping[p.id]]); for (const z of p.paintZones || []) out.push([normColor(src[z.slot - 1]), state.form.paintMapping[p.id]?.[z.slot]]) } return {out, s1: normColor(src[1]), s0: normColor(src[0])} }""")
    bien = all((c == asig['s1'] and m == 1) or (c == asig['s0'] and m == 2) or (c not in (asig['s0'], asig['s1']) and m == 0) for c, m in asig['out'])
    ok('cada pieza/zona se asigna al spool con su mismo color; sin ese color queda pendiente', bien and any(m == 0 for _, m in asig['out']), asig=asig)
    pend = page.evaluate("() => !!document.querySelector('#unassigned-slots')")
    ok('Colores por pieza marca lo pendiente de elegir spool', pend)
    vis = page.evaluate("""() => { const p = printableParts().find(p => !state.form.mapping[p.id]); if (!p) return null; const c = state.form.colors[(state.form.mapping[p.id] ?? p.slot) - 1] || sourceColor(p.slot); return [c, sourceColor(p.slot)] }""")
    ok('lo pendiente conserva su color original en el modelo', vis is None or vis[0] == vis[1], vis=vis)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e029_asignacion_color.png'))

    # 3) Revisión antes de laminar, centrada
    page.evaluate("() => { for (const p of printableParts()) { if (!state.form.mapping[p.id]) state.form.mapping[p.id] = 1; for (const z of p.paintZones || []) if (!state.form.paintMapping[p.id][z.slot]) state.form.paintMapping[p.id][z.slot] = 1 } state.form.reviewed = false; state.palette = null; refreshColorRows() }")
    page.locator('[data-action="integrated-slice"]').click(); page.wait_for_timeout(600)
    box = page.locator('#notice-dialog').bounding_box(); vp = page.viewport_size
    ok('la revisión antes de laminar aparece en el centro de la pantalla', box and abs(box['x'] + box['width'] / 2 - vp['width'] / 2) < 30 and abs(box['y'] + box['height'] / 2 - vp['height'] / 2) < 60, caja=box)
    page.screenshot(path=str(OUT / 'e2e029_revision_centrada.png'))
    page.locator('#dismiss-notice').click(); page.wait_for_timeout(200)

    # 9) Añadir placa y mover un objeto
    antes = page.evaluate("() => window.imaquinaPlates.list().map(p => [p.id, p.printableParts])")
    k = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => ImaquinaEditor.select([k])", k)
    pos0 = page.evaluate("k => ImaquinaEditor.worldBounds([k])", k)
    page.evaluate("""k => { const E = ImaquinaEditor; E.begin(); const id = window.imaquinaPlates.add(false); E.action('move-to-plate', id) }""", k); page.wait_for_timeout(900)
    despues = page.evaluate("() => ({placas: window.imaquinaPlates.list().map(p => [p.id, p.printableParts, !!p.added]), actual: state.plate, objetos: ImaquinaEditor.instanceList().map(i => i.key)})")
    nueva = despues['placas'][-1]
    ok('«Mover a la placa ＋ Nueva» crea la placa y lleva el objeto', len(despues['placas']) == len(antes) + 1 and nueva[2] and nueva[1] >= 1 and despues['actual'] == nueva[0] and despues['objetos'] == [k], antes=antes, despues=despues)
    pos1 = page.evaluate("k => ImaquinaEditor.worldBounds([k])", k)
    ok('el objeto conserva su sitio en la cama al cambiar de placa', all(abs(pos0[i][j] - pos1[i][j]) < 0.05 for i in range(2) for j in range(2)), antes=pos0, despues=pos1)
    ok('la pestaña «＋ Añadir placa» está disponible', page.locator('.plate-tabs [data-add-plate]').count() == 1)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e029_placa_nueva.png'))
    job, err = laminar(page)
    # solo el tamaño (el G-code de Starship es muy grande para pasarlo entero al controlador de la prueba)
    g = page.evaluate("id => fetch('/slicer-api/artifact?job=' + id + '&kind=gcode').then(r => r.blob()).then(b => b.size)", job['id']) if job else 0
    estado = page.evaluate("id => { const j = state.slicer.jobs.find(j => j.id === id); return j && [j.status, j.report?.plate] }", job['id']) if job else None
    ok('la placa nueva se lamina con su objeto', g > 100000 and estado and estado[0] == 'completed', bytes=g, estado=estado, err=err)
    # 4) laminar otra vez lo mismo: resultado reutilizado al instante
    t = time.time(); job2, err2 = laminar(page); dt = time.time() - t
    j2 = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)", job2['id']) if job2 else None
    ok('volver a laminar exactamente lo mismo reutiliza el resultado (idéntico)', bool(j2) and j2.get('reusedFrom') == job['id'] and j2.get('gcodeSha256') == page.evaluate("id => state.slicer.jobs.find(j => j.id === id).gcodeSha256", job['id']), segundos=round(dt, 1), err=err2)
    page.evaluate("() => { ImaquinaEditor.undo(); }"); page.wait_for_timeout(800)
    vuelta = page.evaluate("() => ({placas: window.imaquinaPlates.list().length, actual: state.plate})")
    ok('Deshacer devuelve el objeto y quita la placa añadida', vuelta['placas'] == len(antes), vuelta=vuelta)

    # 10) Error del motor marcado en el modelo (mensaje con el formato de Orca)
    nombre = page.evaluate("() => ImaquinaEditor.instanceList()[0].base.name")
    page.evaluate("n => window.imaquinaShowProblem({kind: 'conflict', text: 'Trayectorias en conflicto', objects: [n], z: [7.6]})", nombre); page.wait_for_timeout(700)
    pr = page.evaluate("() => ({keys: state.problem?.keys, sel: ImaquinaEditor.selection(), txt: document.querySelector('#notice-dialog')?.innerText || ''})")
    ok('un error del motor se marca en el modelo: objeto seleccionado y franja a esa altura', pr['keys'] and pr['sel'] == pr['keys'] and '7.60 mm' in pr['txt'] and 'rojo' in pr['txt'], pr=pr)
    rojos = sum(1 for r, g2, b2 in png_rgb(page.locator('#model-preview').screenshot()) if r > 170 and g2 < 110 and b2 < 140)
    ok('la franja roja del problema se ve en el modelo', rojos > 300, rojos=rojos)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e029_error_marcado.png'))
    page.locator('#notice-dialog [data-notice-action="0"]').click(); page.wait_for_timeout(300)
    ok('«Quitar la marca» la borra', page.evaluate("() => state.problem") is None)

    err = errores(page)
    ok('consola sin errores', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_029.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
