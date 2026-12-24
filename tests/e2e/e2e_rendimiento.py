"""Rendimiento del editor con modelos grandes: apertura, ms por fotograma al arrastrar y mallas reconstruidas."""
import json, math, statistics, sys, time
from comun import *

CASOS_TODOS = [('Barrilitos_CREATOR5_PRO.3mf', '1'), ('sponch-loteria-fichas-tokens_Snapmaker_U1.3mf', '1'), ('imaquina_exact_style.stl', None)]
CASOS = [c for c in CASOS_TODOS if len(sys.argv) < 2 or c[0].startswith(sys.argv[1])]
R = []

JS_FRAME = """async ([x,y]) => {
  const t0 = performance.now();
  document.querySelector('#model-preview').dispatchEvent(new PointerEvent('pointermove', {clientX:x, clientY:y, bubbles:true, pointerId:1, buttons:1}));
  await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
  return performance.now() - t0;
}"""


def fixture(nombre):
    if (FIX / nombre).exists():
        return nombre
    pref = nombre.split('-')[0].split('.')[0].lower()
    return next(f.name for f in FIX.iterdir() if f.name.lower().startswith(pref))


with sync_playwright() as p:
    for nombre, placa in CASOS:
        nombre = fixture(nombre)
        b, page = abrir(p, (1600, 1100))
        t = cargar(page, nombre, placa=placa)
        page.locator('#model-preview').scroll_into_view_if_needed(); page.wait_for_timeout(500)
        d = page.evaluate('() => ImaquinaEditor.debug()')
        mb0 = page.evaluate("() => Number(document.querySelector('#model-preview').dataset.meshBuilds||0)")
        tris = page.evaluate("() => document.querySelector('#model-preview').dataset.triangles || ''")
        page.keyboard.press('Control+a'); page.wait_for_timeout(200)
        pr = page.evaluate('() => ImaquinaEditor.probe([])')
        key = d['instances'][0]['key']
        cx, cy = pr['centers'][key]
        # Busca un punto de la selección para arrastrar libremente.
        pt = None
        for r in range(0, 200, 5):
            for a in range(0, 360, 30):
                x, y = cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))
                h = page.evaluate('([x,y]) => ImaquinaEditor.pickAt(x,y)', [x, y])
                if h and h.get('instance') and page.evaluate("([x,y]) => document.elementFromPoint(x,y)?.id==='model-preview'", [x, y]):
                    pt = (x, y); break
            if pt: break
        tiempos = []
        if pt:
            page.mouse.move(*pt); page.mouse.down()
            for i in range(1, 31):
                page.mouse.move(pt[0] + i * 2, pt[1] + i)
                tiempos.append(page.evaluate("() => new Promise(r => { const t0 = performance.now(); requestAnimationFrame(() => requestAnimationFrame(() => r(performance.now() - t0))) })"))
            page.mouse.up(); page.wait_for_timeout(200)
        mb1 = page.evaluate("() => Number(document.querySelector('#model-preview').dataset.meshBuilds||0)")
        undo = page.evaluate('() => ImaquinaEditor.debug().history.undo')
        res = {'archivo': nombre, 'placa': placa, 'apertura_s': round(t, 2), 'instancias': len(d['instances']), 'seleccion': len(page.evaluate('() => ImaquinaEditor.debug().selection')),
               'arrastre_ms_mediana': round(statistics.median(tiempos), 1) if tiempos else None,
               'arrastre_ms_p95': round(sorted(tiempos)[int(len(tiempos) * .95) - 1], 1) if tiempos else None,
               'mallas_antes': mb0, 'mallas_despues': mb1, 'pasos_historial': undo, 'errores': errores(page)}
        res['ok'] = bool(pt) and mb1 == mb0 and undo == 1 and not res['errores']
        R.append(res); print(json.dumps(res, ensure_ascii=False))
        page.screenshot(path=str(OUT / f'rend_{nombre[:20]}.png'))
        b.close()

(OUT / 'e2e_rendimiento.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
sys.exit(0 if all(r['ok'] for r in R) else 1)
