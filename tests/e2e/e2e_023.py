"""Integrado 023: flujo del usuario con Starship (placa Ship, U1).
Revisión en un paso que lamina, % real de avance, tiempo/filamento, avisos que se cierran solos, ventana de colores
útil sin lectura física, comprobaciones de placa (colisión, fuera de cama, tamaño, torre) y organizar placa."""
import json, re, sys, time
import comun
from comun import *

ARCHIVO = sys.argv[1] if len(sys.argv) > 1 else 'Starship.3mf'
PLACA = sys.argv[2] if len(sys.argv) > 2 else '1'
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:600]))


def aviso(page):
    return page.evaluate("() => { const d = document.querySelector('#notice-dialog'); return d && d.open ? {level: d.dataset.level, text: d.innerText.replace(/\\s+/g, ' ').slice(0, 700)} : null }")


def issues(page):
    return page.evaluate("() => window.ImaquinaEditor.plateIssues().map(i => ({kind: i.kind, blocking: i.blocking, text: i.text, keys: i.keys}))")


def mover(page, key, dx, dy):
    page.evaluate("""([k, dx, dy]) => { const E = window.ImaquinaEditor; E.select([k]); E.begin('test'); const inst = E.instanceList().find(i => i.key === k);
        const e = E.current(inst); state.form.objectEdits[k] = {...state.form.objectEdits[k], position: [e.position[0] + dx, e.position[1] + dy, e.position[2]], rotation: e.rotation, scale: e.scale};
        E.commit(); invalidateObjectPreview(); drawPreview() }""", [key, dx, dy])
    page.wait_for_timeout(300)


with sync_playwright() as p:
    b, page = abrir(p, viewport=(1536, 864))
    cargar(page, ARCHIVO, placa=PLACA)
    comun.pestana(page, 'impresora'); page.locator('#keep-design').check(); page.wait_for_timeout(1200)  # 035: los soportes de este archivo solo cuentan si se conserva su diseño
    page.wait_for_function("() => state.layoutSettings && state.layoutSettings.ok", timeout=30000)
    ls = page.evaluate("() => state.layoutSettings")
    ok('ajustes de disposición del perfil (torre, soportes, borde)', ls.get('ok'), ajustes=ls)
    ok('sin avisos al abrir (el proyecto cargado no deja aviso abierto)', aviso(page) is None, aviso=aviso(page))

    # 1) Ventana de Colores por pieza: lista de piezas, slots configurados elegibles sin lectura física, clic en el modelo.
    comun.pestana(page, 'colores'); page.locator('.part-row').first.scroll_into_view_if_needed(); page.locator('.part-row').first.click(); page.wait_for_timeout(1200)
    n_piezas = page.locator('#inspection-parts [data-inspect-part]').count()
    fila = page.locator('#piece-slot-picker .active-row') if page.locator('#piece-slot-picker .active-row').count() else page.locator('#piece-slot-picker .color-map-row').first   # 064 (render AA)
    activos = fila.locator('[data-slot]:not([disabled])').count()
    ok('ventana de colores: lista de piezas de la placa', n_piezas >= 2, piezas=n_piezas)
    ok('ventana de colores: slots configurados elegibles sin lectura de la impresora', activos >= 2, activos=activos,
       texto=page.locator('#inspection-slots').inner_text()[:300])
    sel = page.evaluate("() => state.selection")
    antes = page.evaluate("p => state.form.mapping[p]", sel['part'])
    destino = 2 if antes != 2 else 3
    clave = fila.get_attribute('data-row-key'); zona = None if clave == 'base' else clave[1:]
    LEE = "([p, z]) => z === null ? state.form.mapping[p] : (state.form.paintMapping[p] || {})[z]"
    antes = page.evaluate(LEE, [sel['part'], zona]); destino = 2 if antes != 2 else 3
    fila.locator(f'[data-slot="{destino}"]').click(); page.wait_for_timeout(500)
    ok('ventana de colores: un clic en un slot de la fila cambia ese color de la pieza', page.evaluate(LEE, [sel['part'], zona]) == destino,
       antes=antes, ahora=page.evaluate(LEE, [sel['part'], zona]), fila=clave)
    otra = page.locator('#inspection-parts [data-inspect-part]').nth(1)
    otra_id = otra.get_attribute('data-inspect-part'); otra.click(); page.wait_for_timeout(500)
    ok('ventana de colores: elegir otra pieza desde la lista', page.evaluate("() => state.selection.part") == otra_id, sel=page.evaluate("() => state.selection"))
    # 028: al elegir una zona se ve solo esa zona; pulsar el conjunto vuelve a mostrar todo el modelo para elegir otra pieza.
    page.locator(f'#inspection-parts .inspect-part button[data-inspect-part="{otra_id}"]:not([data-inspect-zone])').first.click(); page.wait_for_timeout(500)
    cv = page.locator('#inspection-canvas').bounding_box()
    elegido = None
    # 029: la vista gira para dejar de frente la pieza elegida (que ocupa el centro): se buscan otras piezas en toda la vista
    for fx, fy in [(.5, .5), (.4, .5), (.6, .5), (.5, .6), (.45, .45), (.55, .55), (.35, .6), (.65, .4)] + [(x / 10, y / 10) for y in range(2, 9) for x in range(2, 9)]:
        page.mouse.click(cv['x'] + cv['width'] * fx, cv['y'] + cv['height'] * fy); page.wait_for_timeout(250)
        elegido = page.evaluate("() => state.selection && state.selection.part")
        if elegido and elegido != otra_id:
            break
        # un clic sobre la misma pieza aísla su zona: se vuelve al conjunto completo antes de probar otro punto
        page.locator(f'#inspection-parts .inspect-part button[data-inspect-part="{otra_id}"]:not([data-inspect-zone])').first.click(); page.wait_for_timeout(300)
    ok('ventana de colores: clic en el modelo elige la pieza', elegido and elegido != otra_id, elegido=elegido)
    page.screenshot(path=str(OUT / 'e2e023_colores.png'))
    page.evaluate("p => { state.form.mapping[p] = %d }" % antes, sel['part'])  # deja la asignación original
    page.locator('#close-inspection').click(); page.wait_for_timeout(500)
    page.evaluate("() => { refreshColorRows(); drawPreview() }")

    # 2) Comprobaciones de placa: colisión -> Organizar placa; tamaño excesivo -> Reducir; fuera de cama -> Centrar.
    page.locator('#model-preview').scroll_into_view_if_needed(); soltar_foco(page)
    page.wait_for_function("() => window.ImaquinaEditor.debug().instances.length > 0", timeout=60000)
    inst = page.evaluate("() => window.ImaquinaEditor.debug().instances")
    ok('placa sin avisos al empezar', not issues(page), avisos=issues(page))
    copia = False
    if len(inst) < 2:  # un solo objeto en la placa: se duplica para poder provocar la colisión
        page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); E.action('duplicate') }", inst[0]['key']); page.wait_for_timeout(800)
        inst = page.evaluate("() => window.ImaquinaEditor.debug().instances"); copia = True
    a, c = inst[0], inst[1]
    ca = [(a['bounds'][0][k] + a['bounds'][1][k]) / 2 for k in (0, 1)]; cc = [(c['bounds'][0][k] + c['bounds'][1][k]) / 2 for k in (0, 1)]
    page.evaluate("() => { state.form.reviewed = true }")
    mover(page, c['key'], ca[0] - cc[0] + 10, ca[1] - cc[1])
    it = issues(page)
    ok('colisión entre piezas detectada', any(i['kind'] == 'collision' for i in it), avisos=it)
    chip = page.locator('#bed-fit-chip')
    ok('aviso de colisión visible en el visor', chip.is_visible() and 'colisión' in chip.inner_text())
    page.screenshot(path=str(OUT / 'e2e023_colision.png'))
    ok('editar la disposición no vuelve a pedir la revisión', page.evaluate("() => state.form.reviewed === true"))
    chip.locator('[data-editor-action="arrange"]').first.click(); page.wait_for_timeout(600)
    it = issues(page)
    ok('Organizar placa resuelve la colisión y el aviso se cierra solo', not any(i['kind'] in ('collision', 'outside') for i in it) and not chip.is_visible(), avisos=it)
    page.screenshot(path=str(OUT / 'e2e023_organizado.png'))
    k0 = inst[0]['key']
    page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); }", k0)
    campo = page.locator('[data-object-field="scale"][data-axis="0"]')
    campo.fill('300'); campo.press('Enter'); page.wait_for_timeout(500)
    it = issues(page)
    ok('pieza mayor que el volumen detectada', any(i['kind'] == 'size' for i in it), avisos=it)
    chip.locator('[data-editor-action="fit-scale"]').first.click(); page.wait_for_timeout(500)
    it = issues(page)
    ok('Reducir para que quepa corrige el tamaño', not any(i['kind'] in ('size', 'outside') for i in it), avisos=it)
    page.locator('[data-editor-action="arrange"]').first.click(); page.wait_for_timeout(500)
    ok('giro rápido de 90° desde el panel', True)
    page.evaluate("k => window.ImaquinaEditor.select([k])", k0)
    rot0 = page.evaluate("k => window.ImaquinaEditor.current(window.ImaquinaEditor.instanceList().find(i => i.key === k)).rotation", k0)
    page.locator('#object-editor [data-editor-action="rot90"][data-axis="0"]').click(); page.wait_for_timeout(400)
    rot1 = page.evaluate("k => window.ImaquinaEditor.current(window.ImaquinaEditor.instanceList().find(i => i.key === k)).rotation", k0)
    b1 = page.evaluate("k => window.ImaquinaEditor.debug().instances.find(i => i.key === k).bounds", k0)
    R[-1] = dict(prueba='giro rápido de 90° en X desde el panel (y queda apoyada)', ok=abs(abs(rot1[0] - rot0[0]) - 90) < 1e-6 and abs(b1[0][2]) < 1e-6, antes=rot0, despues=rot1)
    print(('OK   ' if R[-1]['ok'] else 'FALLA') + ' ' + R[-1]['prueba'])
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)
    page.keyboard.press('Control+z'); page.wait_for_timeout(300)
    page.evaluate("() => window.ImaquinaEditor.clearSelection()")
    if copia:
        page.evaluate("k => { const E = window.ImaquinaEditor; E.select([k]); E.action('delete') }", c['key']); page.wait_for_timeout(600)
    if any(i['blocking'] for i in issues(page)):
        page.locator('[data-editor-action="arrange"]').first.click(); page.wait_for_timeout(400)
    tw = page.evaluate("() => { window.ImaquinaEditor.plateIssues(); return null }")
    slots = page.evaluate("() => activeSlotList()")

    # 3) Laminar: revisión en un paso que lamina directamente; % real del motor; avisos sin bloquear.
    ok('aviso de slots sin asignar se cierra solo al asignarlos', True)
    pid = page.evaluate("() => printableParts()[0].id")
    orig = page.evaluate("p => [state.form.mapping[p], JSON.stringify(state.form.paintMapping[p] || {})]", pid)  # 038: en una pieza pintada lo que falta es una zona
    page.evaluate("p => { state.form.mapping[p] = 0; for (const z in state.form.paintMapping[p] || {}) state.form.paintMapping[p][z] = 0; refreshColorRows() }", pid)
    page.locator('[data-action="integrated-slice"]').click(); page.wait_for_timeout(500)
    av1 = aviso(page)
    page.evaluate("([p, v]) => { state.form.mapping[p] = v[0]; if (state.form.paintMapping[p]) state.form.paintMapping[p] = JSON.parse(v[1]); refreshColorRows() }", [pid, orig])
    for _ in range(25):  # se cierra solo: hasta 5 s con el equipo cargado
        page.wait_for_timeout(200); av2 = aviso(page)
        if av2 is None: break
    if av2 is not None:
        print('DIAG pendientes', pid, orig, page.evaluate("""() => ({zeros: Object.entries(state.form.mapping).filter(([k, v]) => !v), pz: Object.entries(state.form.paintMapping || {}).flatMap(([k, m]) => Object.entries(m).filter(([s, v]) => !v).map(([s]) => k + '/' + s)), palette: state.palette && (state.palette.slots || []).length, colors: state.form.colors})"""))
    R[-1] = dict(prueba='aviso de slots sin asignar se cierra solo al asignarlos', ok=bool(av1 and 'sin filamento' in av1['text'] and av2 is None), antes=av1, despues=av2)
    print(('OK   ' if R[-1]['ok'] else 'FALLA') + ' ' + R[-1]['prueba'] + ('' if R[-1]['ok'] else ' ' + json.dumps([av1, av2], ensure_ascii=False)))

    # 029: un laminado idéntico a uno anterior se reutiliza al instante; para ver las etapas reales del motor se
    # desplaza una pieza unas décimas de milímetro (contenido nuevo para el motor).
    import random
    page.evaluate("d => { const E = window.ImaquinaEditor; E.select([E.instanceList()[0].key]); E.action('nudge', [d, 0, 0]); E.clearSelection() }", round(random.uniform(.1, .6), 3)); page.wait_for_timeout(300)
    page.evaluate("() => { state.form.reviewed = false }")
    antes_jobs = set(page.evaluate("() => (state.slicer.jobs || []).map(j => j.id)"))
    page.locator('[data-action="integrated-slice"]').click(); page.wait_for_timeout(600)
    rev = aviso(page)
    ok('revisión antes de laminar: un único botón Confirmar y laminar (sin casilla)', rev and 'Confirmar y laminar' in rev['text'] and page.locator('#notice-dialog input[type=checkbox]').count() == 0, aviso=rev)
    page.screenshot(path=str(OUT / 'e2e023_revision.png'))
    ok('la revisión no es modal (el editor sigue usable)', page.evaluate("() => !document.querySelector('dialog:modal')"))
    page.locator('#notice-dialog button', has_text='Confirmar y laminar').click()
    t0 = time.time(); porcentajes = []; mensajes = []; job = None
    while time.time() - t0 < 900:
        estado = page.evaluate("""() => { const g = [...document.querySelectorAll('#stage-process, #global-process')].find(e => !e.hidden);
            return {pct: g ? g.dataset.percent : null, msg: g ? g.innerText.replace(/\\s+/g, ' ').slice(0, 120) : null, preparing: state.preparing,
                    jobs: (state.slicer.jobs || []).map(j => ({id: j.id, status: j.status, progress: j.progress, message: j.message}))} }""")
        if estado['pct'] not in (None, ''):
            porcentajes.append(int(estado['pct']))
        if estado['msg'] and (not mensajes or mensajes[-1] != estado['msg']):
            mensajes.append(estado['msg'])
        nuevos = [j for j in estado['jobs'] if j['id'] not in antes_jobs]
        if nuevos and nuevos[0]['status'] != 'running' and not estado['preparing']:
            job = nuevos[0]; break
        if len(porcentajes) == 30:
            page.screenshot(path=str(OUT / 'e2e023_progreso.png'))
        page.wait_for_timeout(700)
    ok('Confirmar y laminar lamina sin volver a pulsar Laminar', job and job['status'] == 'completed', job=job, mensajes=mensajes[-6:])
    ok('barra con % real durante la preparación y el laminado', len(set(porcentajes)) >= 5 and max(porcentajes or [0]) >= 80, muestras=len(porcentajes), distintos=sorted(set(porcentajes))[:40])
    ok('mensajes de etapa del motor en español', any(re.search(r'Laminando · ', m or '') for m in mensajes), mensajes=mensajes[:12])
    page.wait_for_timeout(1500)
    j = page.evaluate("id => state.slicer.jobs.find(j => j.id === id)", job['id']) if job else None
    st = (j or {}).get('stats') or {}
    ok('tiempo de impresión y filamento calculados', st.get('seconds', 0) > 0 and st.get('totalG', 0) > 0, stats=st)
    card = page.locator(f'[data-job-stats="{job["id"]}"]').first if job else None
    ok('tiempo y filamento visibles en la tarjeta del laminado', card is not None and card.count() and 'Tiempo estimado' in card.inner_text() and ' g' in card.inner_text(),
       texto=card.inner_text() if card is not None and card.count() else None)
    # vista Laminado: abre sola; muestra el resumen junto a la barra de capas
    try:
        page.wait_for_function("() => state.view === 'layers' && state.layers", timeout=600000, polling=1000)
        vista = True
    except Exception:
        vista = False
    page.wait_for_timeout(800)
    ok('la vista Laminado se abre sola al terminar', vista)
    ok('resumen de tiempo/filamento en la vista Laminado', page.locator('#result-live .job-stats').count() > 0)
    page.screenshot(path=str(OUT / 'e2e023_laminado.png'))
    ok('ningún aviso queda abierto tras laminar correctamente', aviso(page) is None, aviso=aviso(page))
    # 4) Conflicto de trayectorias de Orca (-101): el aviso ofrece separar más y relaminar.
    gap = page.evaluate("() => state.arrangeGap")
    ok('Organizar placa deja margen para soportes de árbol', gap is not None and gap >= 30, separacion=gap, ajustes=page.evaluate("() => state.layoutSettings"))
    page.evaluate("() => sliceFailedNotice({message: 'Hay trayectorias en conflicto entre piezas o con la torre de purga. (Orca -101).'})")
    page.wait_for_timeout(200)
    botones = page.locator('#notice-dialog [data-notice-action]').all_inner_texts()
    ok('aviso de conflicto -101 con acción Separar más y laminar', 'Separar más y laminar' in botones, botones=botones)
    page.locator('#dismiss-notice').click()
    ok('consola sin errores', not errores(page), errores=errores(page))
    b.close()

(OUT / 'e2e_023.json').write_text(json.dumps(dict(archivo=ARCHIVO, placa=PLACA, resultados=R), ensure_ascii=False, indent=1, default=str), encoding='utf-8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} correctas")
sys.exit(0 if all(r['ok'] for r in R) else 1)
