"""052: el diseño aprobado en los renders aplicado a la estructura (no solo al color).
Laminador: cabecera del proyecto, fila de placas, herramientas | visor | barra de capas | panel con pestañas
Impresora · Colores · Resultado y «Laminar» siempre visible; todo cabe en la ventana sin desplazar la página.
Bobinas e Avisos en dos columnas; Costos con el total en la fila de las máquinas; Monitor con tarjetas horizontales.
Sandbox: no se envía nada a ninguna impresora."""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import comun
from comun import abrir, cargar, errores, OUT
from playwright.sync_api import sync_playwright

R = []
def ok(nombre, cond, **info):
    R.append(dict(nombre=nombre, ok=bool(cond), info=info)); print(('OK   ' if cond else 'FALLA'), nombre, json.dumps(info, ensure_ascii=False)[:400], flush=True)

DEV = Path(__file__).resolve().parents[3]
USUARIO = DEV / 'pruebas/salida/e050/U1_Starship.3mf'
CAJA = """sel => { const e = document.querySelector(sel); if (!e) return null; const r = e.getBoundingClientRect(); return [Math.round(r.left), Math.round(r.top), Math.round(r.right), Math.round(r.bottom)] }"""

with sync_playwright() as p:
    comun.FIX = USUARIO.parent
    b, page = abrir(p, viewport=(1600, 950))
    cargar(page, USUARIO.name, placa='4'); page.wait_for_timeout(1200)
    page.locator('.lam-plates [data-plate="4"]').click(); page.wait_for_timeout(2500)
    c = {k: page.evaluate(CAJA, s) for k, s in dict(cabecera='.lam-head', placas='.lam-plates', herramientas='.stage>.gizmo-bar', visor='#model-preview', capas='#lam-layers', panel='.lam-panel', laminar='[data-action="integrated-slice"]').items()}
    ok('Laminador por columnas: herramientas | visor | capas | panel', all(c.values()) and c['herramientas'][2] <= c['visor'][0] and c['visor'][2] <= c['capas'][0] and c['capas'][2] <= c['panel'][0], **c)
    ok('cabecera del proyecto y fila de placas arriba del visor', c['cabecera'][3] <= c['placas'][1] and c['placas'][3] <= c['visor'][1], titulo=page.locator('.lam-title h1').inner_text())
    alto = page.evaluate("() => [document.scrollingElement.scrollHeight, innerHeight]")
    ok('todo cabe en la ventana (1600 × 950) sin desplazar la página', alto[0] <= alto[1] + 1 and c['laminar'][3] <= 950, alto=alto, laminar=c['laminar'])
    ok('el botón dice qué placa se lamina', 'placa 4' in page.locator('[data-action="integrated-slice"]').first.inner_text().lower())
    vis = lambda pane: page.locator(f'.panel-pane[data-pane="{pane}"]').is_visible()
    ok('pestaña Impresora: impresora, perfiles y materiales', vis('impresora') and not vis('colores') and page.locator('#destination').is_visible())
    page.locator('[data-panel-tab="colores"]').click(); page.wait_for_timeout(300)
    ok('pestaña Colores: piezas de la placa con su slot', vis('colores') and not vis('impresora') and page.locator('.panel-pane[data-pane="colores"] [data-part]').count() >= 2)
    sel = page.locator('.panel-pane[data-pane="colores"] [data-part]').first
    ok('los campos conservan su estado al cambiar de pestaña', page.locator('#destination').count() == 1 and sel.count() == 1)
    ok('vista (Modelo 3D / Laminado) y lista de objetos dentro del visor, arriba a la derecha', page.evaluate(CAJA, '.viewport-rail .view-tabs')[2] <= c['visor'][2] and page.evaluate(CAJA, '.viewport-rail .view-tabs')[1] < c['visor'][1] + 60)
    ok('sin laminado, la columna de capas lo indica', 'Lamina' in page.locator('#lam-layers').inner_text())
    job = page.evaluate("async () => { await refreshSlicerJobs(); const j = state.slicer.jobs.find(j => j.status === 'completed' && jobMatches(j) && jobCurrent(j)); return j?.id }")
    if job:
        page.evaluate("async id => { await loadJobLayers(id) }", job); page.wait_for_timeout(2000)
        ok('al abrir un laminado se ve la pestaña Resultado con tiempo, filamento y «Enviar a impresora»', vis('resultado') and page.locator('#result-live .job-stats').is_visible() and page.locator('#result-live .rail-send').is_visible())
        cap = page.evaluate(CAJA, '#lam-layers #layer-slider')
        ok('barra de capas en su propia columna, con número de capa', cap and cap[0] >= c['capas'][0] and cap[2] <= c['capas'][2] and page.locator('#layer-thumb').is_visible(), slider=cap)
        ok('sin la barra de herramientas (vista Laminado) el visor usa ese espacio', page.evaluate(CAJA, '#preview')[0] <= c['herramientas'][0] + 2)
        page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(1000)
        full = {k: page.evaluate(CAJA, s) for k, s in dict(cuerpo='.lam-body', panel='.lam-panel', capas='#lam-layers').items()}
        ok('pantalla completa: visor, capas y panel ocupan la ventana', full['cuerpo'][0] <= 1 and full['cuerpo'][1] <= 1 and full['panel'][3] <= 951 and page.locator('.viewport-rail .rail-slice').is_visible(), **full)
        page.locator('[data-action="stage-full"]').first.click(); page.wait_for_timeout(600)
    else:
        ok('hay un laminado de la placa 4 para revisar Resultado', False)
    page.screenshot(path=str(OUT / 'e2e_052_laminador.png'))
    # Bobinas
    # 058 (render M aprobado): Bobinas pasa a pestañas Inventario / En las impresoras / Precios / Consumo.
    page.locator('#nav [data-page="bobinas"]').click(); page.wait_for_selector('.sp-tabs', timeout=20000)
    pest = page.evaluate("() => [...document.querySelectorAll('.sp-tabs [data-sp-tab]')].map(b => b.dataset.spTab)")
    ok('Bobinas: pestañas Inventario, En las impresoras, Precios y Consumo', pest == ['inv', 'imp', 'precios', 'consumo'], pestanas=pest)
    # Avisos
    page.locator('#nav [data-page="avisos"]').click(); page.wait_for_selector('.phone-cols', timeout=20000)
    q, w = page.evaluate(CAJA, '.phone-what'), page.evaluate(CAJA, '.phone-ways')
    ok('Avisos: qué te avisa a la izquierda, Telegram y celular a la derecha', q and w and q[2] <= w[0], izquierda=q, derecha=w)
    # Costos
    page.locator('#nav [data-page="costos"]').click(); page.wait_for_selector('.cost-with-shop .cost-shop', timeout=30000)
    s, m = page.evaluate(CAJA, '.cost-with-shop .cost-shop'), page.evaluate(CAJA, '.cost-with-shop .cost-mach')
    ok('Costos: el total del taller en la misma fila que las máquinas', s and m and abs(s[1] - m[1]) < 6 and s[2] <= m[0], total=s, maquina=m)
    # Monitor: tarjetas horizontales (imagen a la izquierda del nombre)
    page.locator('#nav [data-monitor-view="dashboard"]').click(); page.wait_for_timeout(5000)
    mon = page.evaluate("""() => { const d = monitorPane.querySelector('iframe')?.contentDocument; const c = d?.querySelector('.home-machine'); if (!c) return null;
      const im = c.querySelector('.home-machine-image').getBoundingClientRect(), t = c.querySelector('.home-machine-title').getBoundingClientRect(); return {img: [im.left, im.right], titulo: [t.left, t.top]} }""")
    ok('Impresoras: tarjeta con la imagen a la izquierda y el nombre a su lado', mon and mon['img'][1] <= mon['titulo'][0], **(mon or {}))
    # 053: el programa es solo oscuro: la estructura es la misma
    page.locator('#nav [data-page="preparar"]').click(); page.wait_for_timeout(2500)
    ok('modo oscuro con la misma estructura', not page.evaluate("() => document.body.classList.contains('light')") and page.locator('.lam-panel').is_visible() and page.locator('#lam-layers').is_visible())
    ok('sin errores en la consola', not errores(page), e=errores(page)[:5])
    b.close()

ok_all = all(x['ok'] for x in R)
(OUT / 'e2e_052.json').write_text(json.dumps(dict(ok=ok_all, resultados=R), ensure_ascii=False, indent=2), encoding='utf8')
print(f"{sum(x['ok'] for x in R)}/{len(R)}")
sys.exit(0 if ok_all else 1)
