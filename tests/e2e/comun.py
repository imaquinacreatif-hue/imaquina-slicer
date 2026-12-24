"""Utilidades comunes de las pruebas E2E del editor 3D (sandbox, servidor ya iniciado)."""
import os, time
from pathlib import Path
from playwright.sync_api import sync_playwright

# Carpeta de desarrollo (sandbox, entornos, fixtures, salida). Por defecto: la que contiene el repositorio.
DEV = Path(os.environ.get('IMAQUINA_DEV') or Path(__file__).resolve().parents[3])
SANDBOX = Path(os.environ.get('IMAQUINA_SANDBOX') or DEV / 'sandbox')
TOKEN = (SANDBOX / 'datos' / 'acceso-local.key').read_text().strip()
BASE = os.environ.get('IMAQUINA_URL', 'http://127.0.0.1:8799')
OUT = DEV / 'pruebas' / 'salida'; OUT.mkdir(parents=True, exist_ok=True)
FIX = Path(os.environ.get('IMAQUINA_FIXTURES') or DEV / 'fixtures')


def limpiar_espacios():
    """Borra solo los espacios de trabajo del sandbox para empezar cada prueba sin ediciones previas."""
    d = DEV / 'sandbox' / 'datos' / 'slicer' / 'espacios'
    assert 'sandbox' in d.parts
    for f in d.glob('*.json'):
        f.unlink()


def esperar_guardado(page):
    """029: espera a que terminen los guardados del espacio de trabajo pendientes antes de cerrar el navegador. Si no,
    con el equipo cargado el servidor podía escribirlos después de que la prueba siguiente limpiara los espacios."""
    try:
        page.wait_for_timeout(700)  # el guardado se agenda 450 ms después del último cambio
        page.evaluate("() => typeof workspaceChain !== 'undefined' ? workspaceChain.catch(() => {}) : null")
    except Exception:
        pass


def soltar_foco(page):
    page.evaluate('() => document.activeElement && document.activeElement.blur()')


def abrir(p, viewport=(1600, 950), limpio=True, vigente=False):
    if limpio:
        limpiar_espacios()
    b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu'])
    page = b.new_page(viewport={'width': viewport[0], 'height': viewport[1]})
    page.logs = []
    page.on('console', lambda m: page.logs.append(f'{m.type}: {m.text}'))
    page.on('pageerror', lambda e: page.logs.append(f'pageerror: {e}'))
    page.missing = []
    page.on('response', lambda r: page.missing.append(r.url) if r.status == 404 else None)
    if not vigente:
        # 062: las pruebas anteriores a 062 pulsan «Laminar» aunque el mismo laminado ya exista (de otra ejecución); el
        # programa ahora lo inhabilita («✓ Laminado»). Para ellas se vuelve al comportamiento de 061 (ningún laminado
        # cuenta como vigente). e2e_062 usa vigente=True y prueba el comportamiento nuevo.
        page.add_init_script("document.addEventListener('DOMContentLoaded', () => { window.currentSliceJob = () => null })")
    page.goto(f'{BASE}/?access={TOKEN}')
    page.wait_for_load_state('networkidle')
    page.locator('#nav button[data-page="preparar"]').click()
    page.wait_for_timeout(500)
    cerrar = b.close
    def close(*args, **kwargs):  # 029: no cerrar con guardados pendientes (ver esperar_guardado)
        esperar_guardado(page)
        return cerrar(*args, **kwargs)
    b.close = close
    return b, page


def cargar(page, nombre, placa=None):
    t0 = time.time()
    page.set_input_files('#file', str(FIX / nombre))
    page.wait_for_function("""n => typeof state !== 'undefined' && state.project && String(state.project.path).split(String.fromCharCode(92)).join('/').endsWith('/' + n)
        && state.allGeometry && state.geometry && !state.loading && [...document.querySelectorAll('canvas')].some(c => c.dataset.renderer)""", arg=nombre, timeout=180000)
    dt = time.time() - t0
    page.wait_for_timeout(600)
    cerrar = page.locator('dialog[open] button', has_text='Cerrar')
    if cerrar.count():
        cerrar.first.click()
    if placa is not None:
        page.locator(f".plate-tabs [data-plate=\"{placa}\"]").first.click()
        # 039: al elegir una placa se ve solo esa; las pruebas anteriores trabajan con todas a la vista.
        page.evaluate("() => { if (state.soloPlate) { state.soloPlate = false; render(); drawPreview() } }")
        page.wait_for_timeout(700)
    # 052: si el proyecto ya tenía laminado, el panel abre en Resultado; las pruebas parten de la pestaña Impresora.
    pestana(page, 'impresora')
    return dt


def errores(page):
    # 026: Inicio abre el Monitor (sin modificar), que pide motion_live.js y su servidor no la sirve (404 previo, ver 024).
    previo = bool(getattr(page, 'missing', None)) and all(u.endswith('/motion_live.js') for u in page.missing)
    return [l for l in page.logs if l.startswith(('error', 'pageerror')) and 'FFFFFFFF' not in l and not (previo and '404' in l)]


def pestana(page, nombre):
    """052: muestra una pestaña del panel del Laminador («impresora», «colores» o «resultado»), como haría el usuario."""
    page.evaluate("n => document.querySelector(`[data-panel-tab=\"${n}\"]`)?.click()", nombre)


# 058: Bobinas va en pestañas (Inventario / En las impresoras / Precios / Consumo) y el inventario en grupos plegables.
def bobinas_pestana(page, t):
    page.locator(f'.sp-tabs [data-sp-tab="{t}"]').first.click(); page.wait_for_timeout(400)


def bobinas_grupo(page, g):
    page.evaluate("""g => { const b = [...document.querySelectorAll('[data-sp-group]')].find(x => x.dataset.spGroup === g || x.dataset.spGroup === 'tipo:' + g);
        if (b && !b.closest('.sp-group').classList.contains('open')) b.click() }""", g); page.wait_for_timeout(300)


def bobinas_grupos(page):
    return page.evaluate("() => [...document.querySelectorAll('[data-sp-pane=inv] [data-sp-group]')].map(b => b.dataset.spGroup.replace(/^tipo:/, '')).filter(g => !g.startsWith('~'))")
