"""Integrado 031: colores con la impresora apagada y visor como OrcaSlicer (sin enviar nada a ninguna impresora).
Reproduce el caso real del usuario: U1 sin responder, espacio de trabajo guardado con una asignación vieja."""
import json, sys
from collections import Counter
from comun import *
from png_min import png_rgb

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


SPOOLS = ['#F55A7C', '#000000', '#F55A7C', '#D81B60']   # la lectura real de la U1 del usuario
ESTADO = """() => ({disp: !!state.palette?.available, items: printableParts().flatMap(q => [[q.id, '', sourceColor(q.slot), state.form.mapping[q.id]], ...(q.paintZones || []).map(z => [q.id, z.slot, sourceColor(z.slot), state.form.paintMapping[q.id]?.[z.slot]])])})"""


def vuelve(p):
    b, page = abrir(p, limpio=False); cargar(page, 'Starship.3mf', placa='1'); page.wait_for_timeout(1500); return b, page


def correcto(e):
    return all(m == (2 if c in ('#000000', '#161616') else 0) for _, _, c, m in e['items'])


with sync_playwright() as p:
    b, page = abrir(p); cargar(page, 'Starship.3mf', placa='1')
    page.evaluate("""c => { const f = state.form; f.colors = c; for (const q of state.allGeometry.parts) { f.mapping[q.id] = 2 + Number(q.id) % 2; for (const z of q.paintZones || []) (f.paintMapping[q.id] ??= {})[z.slot] = [2, 4, 3, 4][(z.slot - 1) % 4] } delete f.colorChoice; saveWorkspaceSoon() }""", SPOOLS)
    page.wait_for_timeout(1200); b.close()

    b, page = vuelve(p)
    e = page.evaluate(ESTADO)
    ok('impresora apagada: la asignación vieja guardada se descarta (negro a T2; el resto pendiente)', not e['disp'] and correcto(e), estado=e)
    ok('Colores por pieza marca lo pendiente', page.evaluate("() => !!document.querySelector('#unassigned-slots')"))
    page.locator('.slice-toolbar [data-action="integrated-slice"]').first.click(); page.wait_for_timeout(1500)
    ok('con colores pendientes no se lamina nada', not page.evaluate("() => state.preparing || state.slicer.jobs.some(j => j.status === 'running')"))
    if page.locator('#dismiss-notice').count() and page.locator('#dismiss-notice').is_visible(): page.locator('#dismiss-notice').click()

    # visor como Orca: tonos medidos en la captura del usuario
    page.evaluate("() => { state.form.reviewed = false; drawPreview() }"); page.wait_for_timeout(600)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e031_visor.png'))
    page.add_style_tag(content='.stage>*:not(#model-preview){visibility:hidden!important}'); page.wait_for_timeout(300)
    n = Counter(tuple(x) for x in png_rgb(page.locator('#model-preview').screenshot()))
    cerca = lambda c, t: sum(v for k, v in n.items() if max(abs(a - d) for a, d in zip(k, c)) <= t)
    ok('fondo del visor igual al de Orca (#e7e7e7)', cerca((231, 231, 231), 1) > 50000, n=cerca((231, 231, 231), 1))
    ok('cama del gris de Orca (#414343)', cerca((65, 67, 67), 3) > 3000, n=cerca((65, 67, 67), 3))
    ok('piezas negras como en Orca (#171717–#242424)', sum(v for k, v in n.items() if 18 <= min(k) and max(k) <= 38 and max(k) - min(k) < 5) > 2000)
    ok('piezas blancas con su color original (grises sombreados de Orca)', sum(v for k, v in n.items() if 114 <= min(k) and max(k) <= 205 and max(k) - min(k) < 6) > 2000)
    ok('nada se dibuja rosa o magenta (los spools de la impresora)', sum(v for k, v in n.items() if k[0] > 110 and k[0] > k[1] * 2 and k[0] > k[2] * 1.3 and k[2] > 40) < 60, n=[(k, v) for k, v in n.most_common(4)])

    # elección del usuario, guardada y reabierta con la impresora apagada
    pid = e['items'][0][0]
    page.evaluate("id => { setPieceSlot(id, 4); saveWorkspaceSoon() }", pid); page.wait_for_timeout(1200); b.close()
    b, page = vuelve(p)
    ok('lo que eligió el usuario se conserva al reabrir', page.evaluate("id => state.form.mapping[id]", pid) == 4 and page.evaluate("id => !!state.form.colorChoice?.[id]", pid))
    b.close()

    # proyecto nuevo, impresora apagada con última lectura conocida
    b, page = abrir(p)
    page.evaluate("s => { rememberPalette(state.selected || printers()[0].id, {slots: s.map((color, i) => ({slot: i + 1, color, material: 'PLA'}))}) }", SPOOLS)
    cargar(page, 'Starship.3mf', placa='1'); page.wait_for_timeout(1200)
    e = page.evaluate(ESTADO); ok('proyecto nuevo con la impresora apagada: usa su última lectura', correcto(e), estado=e)
    todo = page.evaluate("() => state.allGeometry.parts.flatMap(q => [...(q.paintZones || []).map(z => [z.slot, state.form.paintMapping[q.id]?.[z.slot]]), [q.slot, state.form.mapping[q.id]]])")
    ok('ningún color se recorta a otro slot en ninguna placa', all(m in (0, 2, None) for _, m in todo), todo=todo)
    b.close()

    # sin ninguna lectura: color del archivo, y los que pasan de los slots quedan pendientes
    b, page = abrir(p); cargar(page, 'Starship.3mf', placa='1')
    v = page.evaluate("() => state.allGeometry.parts.filter(isPrintable).flatMap(q => [[q.slot, state.form.mapping[q.id]], ...(q.paintZones || []).map(z => [z.slot, state.form.paintMapping[q.id][z.slot]])]).map(([s, m]) => [s, m, m ? state.form.colors[m - 1] : sourceColor(s), sourceColor(s)])")
    ok('sin lectura alguna: todas las piezas conservan el color del archivo', v and all(a == d for _, _, a, d in v), malos=[x for x in v if x[2] != x[3]])
    err = errores(page); ok('consola sin errores', not err, errores=err[:5]); b.close()

(OUT / 'e2e_031.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
