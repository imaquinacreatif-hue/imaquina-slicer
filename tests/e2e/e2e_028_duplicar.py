"""028b: «Duplicar» crea un objeto independiente (colores propios); «Añadir instancia» sigue compartiendo el original."""
import json, sys
from comun import *
from e2e_motor import laminar, gcode

R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]))


with sync_playwright() as p:
    b, page = abrir(p)
    cargar(page, 'Tres_cuerpos_028.stl'); page.wait_for_timeout(600)
    k0 = page.evaluate("() => ImaquinaEditor.instanceList()[0].key")
    page.evaluate("k => { ImaquinaEditor.select([k]); ImaquinaEditor.action('duplicate') }", k0); page.wait_for_timeout(600)
    info = page.evaluate("() => ({keys: ImaquinaEditor.instanceList().map(i => [i.key, !!i.copy]), clones: state.form.objectClones, parts: state.geometry.parts.map(p => p.id)})")
    ok('Duplicar crea un objeto nuevo, no una instancia', len(info['keys']) == 2 and info['keys'][1] == [k0 + '#k1', False] and info['parts'] == ['0', '0#k1'], info=info)
    ok('el duplicado hereda la asignación de color del original', page.evaluate("() => state.form.mapping['0#k1'] === state.form.mapping['0']"))
    page.evaluate("() => { state.form.mapping['0#k1'] = state.form.mapping['0'] === 2 ? 1 : 2; refreshColorRows(); drawPreview() }"); page.wait_for_timeout(500)
    m = page.evaluate("() => [state.form.mapping['0'], state.form.mapping['0#k1']]")
    ok('el duplicado puede tener otro color sin cambiar el original', m[0] != m[1], mapeo=m)
    filas = page.evaluate("() => [...document.querySelectorAll('select[data-part]')].map(e => e.dataset.part)")
    ok('Colores por pieza lista el original y el duplicado por separado', '0' in filas and '0#k1' in filas, filas=filas)
    page.locator('#model-workspace').screenshot(path=str(OUT / 'e2e028_duplicado_independiente.png'))
    page.evaluate("() => ImaquinaEditor.action('arrange')"); page.wait_for_timeout(500)
    job, err = laminar(page)
    g = gcode(page, job['id']) if job else ''
    ok('el laminado recibe los dos objetos con sus slots', bool(g) and (g.count('EXCLUDE_OBJECT_DEFINE') >= 2 or g.count('; stop printing object') >= 2), err=err)
    ok('el G-code usa los dos slots elegidos', bool(g) and all(f'T{s - 1}' in g for s in m), mapeo=m)
    page.evaluate("() => { for (let i = 0; i < 6 && state.form.objectClones?.length; i++) ImaquinaEditor.undo() }"); page.wait_for_timeout(500)
    ok('Deshacer quita el duplicado', page.evaluate("() => ImaquinaEditor.instanceList().length") == 1 and not page.evaluate("() => state.form.objectClones?.length"))
    page.evaluate("() => ImaquinaEditor.redo()"); page.wait_for_timeout(400)
    page.evaluate("k => { ImaquinaEditor.select([k + '#k1']); ImaquinaEditor.action('delete') }", k0); page.wait_for_timeout(500)
    ok('Eliminar el duplicado lo quita del proyecto', page.evaluate("() => ImaquinaEditor.instanceList().length") == 1 and not page.evaluate("() => state.form.objectClones?.length") and page.evaluate("() => state.geometry.parts.length") == 1)
    page.evaluate("k => { ImaquinaEditor.select([k]); ImaquinaEditor.action('add-instance') }", k0); page.wait_for_timeout(400)
    inst = page.evaluate("() => ImaquinaEditor.instanceList().map(i => [i.key, !!i.copy])")
    ok('Añadir instancia sigue creando una copia que comparte el original', len(inst) == 2 and inst[1][1], inst=inst)
    err = errores(page)
    ok('consola sin errores', not err, errores=err[:5])
    b.close()

(OUT / 'e2e_028_duplicar.json').write_text(json.dumps(R, ensure_ascii=False, indent=1, default=str), encoding='utf8')
print(f"{sum(r['ok'] for r in R)}/{len(R)} OK")
sys.exit(0 if all(r['ok'] for r in R) else 1)
