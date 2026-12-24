"""Captura la vista de una placa con la barra de gizmos, cámara y overlay."""
import sys, json
from comun import *
with sync_playwright() as p:
    b, page = abrir(p)
    print('apertura', round(cargar(page, sys.argv[1] if len(sys.argv)>1 else 'Letter_and_Name.3mf', placa='1'), 2))
    page.screenshot(path=str(OUT / 'editor_placa.png'))
    print(json.dumps(page.evaluate("() => window.ImaquinaEditor.debug()"), ensure_ascii=False)[:3000])
    print(errores(page))
    b.close()
