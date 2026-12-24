"""060: la ventana de inicio espera a que pywebview añada startup_status y reintenta fallos pasajeros
(antes: «El inicio dejó de responder · startup_status is not a function» con el servicio ya listo)."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright
src = open(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'windows_desktop.py', encoding='utf-8').read()
malos = 0
i = src.index("<!doctype html>") if "<!doctype html>" in src else src.lower().index("<!doctype html>")
html = src[i:src.index("</script></html>") + len("</script></html>")].replace('\\\\', '\\')
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    for caso, init in [('funcion_tardia', "window.pywebview={api:{}};setTimeout(()=>{window.pywebview.api.startup_status=async()=>({state:'ready',url:'http://listo.test/',elapsed:2})},2500)"),
                       ('fallo_pasajero', "let n=0;window.pywebview={api:{startup_status:async()=>{if(++n<4)throw new Error('pasajero');return {state:'ready',url:'http://listo.test/',elapsed:3}}}}")]:
        pg = b.new_page(); pg.route('http://listo.test/**', lambda r: r.fulfill(body='listo', content_type='text/html')); pg.on('pageerror', lambda e: print('  error:', e)); pg.set_content(html.replace('<!doctype html>', '<!doctype html><script>' + init + '</script>', 1))
        try: pg.wait_for_url('http://listo.test/', timeout=15000); print('OK', caso)
        except Exception: malos += 1; print('FALLA', caso, pg.inner_text('body')[:200])
    b.close()
sys.exit(1 if malos else 0)
