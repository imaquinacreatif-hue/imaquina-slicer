"""Captura, desde la interfaz real, la carga de "Laminar" (colores, slots, zonas pintadas, perfiles) por archivo/placa/impresora.

Es la misma construcción que integratedAction() de app.js; sirve de entrada idéntica para comparar 020 con la versión actual.
"""
import json, sys
import comun
from comun import *

CASOS = ['Letter_and_Name.3mf', 'All-In-One+Shoes.3mf', 'Llavero_unas_seguras_bambu_nfcf.3mf', 'Lampada+cerchio.3mf',
         'sponch-loteria-fichas-tokens_Snapmaker_U1.3mf', 'Barrilitos_CREATOR5_PRO.3mf', 'referencia_u1.3mf']
IMPRESORAS = ['printer-test-u1', 'printer-test-ad5x', 'printer-test-ke']
JS = """() => { const f = state.form, n = usedSlots();
  return {printer: printers().find(p => p.id === state.selected), payload: {printer: state.selected, project: state.project.path, ...f,
    plate: state.plate, filaments: f.filaments.slice(0, n), colors: f.colors.slice(0, n), dimensions: state.dimensions, reviewed: true}} }"""

salida = []
with sync_playwright() as p:
    b, page = abrir(p, (1600, 1100))
    for nombre in CASOS:
        cargar(page, nombre)
        placas = page.evaluate("() => (state.allGeometry.plates || [{id: '1'}]).map(p => p.id)")[:2]
        for pid in IMPRESORAS:
            comun.pestana(page, 'impresora'); page.select_option('#destination', pid)
            page.wait_for_function("pid => state.selected === pid && !state.loading && state.form && state.options?.processes?.length", arg=pid, timeout=180000)
            for placa in placas:
                if len(placas) > 1 or placa != page.evaluate('() => state.plate'):
                    page.locator(f'.plate-tabs [data-plate="{placa}"]').first.click(); page.wait_for_timeout(500)
                c = page.evaluate(JS)
                c.update(archivo=nombre, placa=placa)
                salida.append(c)
                print(nombre, pid, placa, 'slots', len(c['payload']['filaments']), 'colores', c['payload']['colors'])
    print('errores consola:', errores(page))
    b.close()
(OUT / 'cargas.json').write_text(json.dumps(salida, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(salida), 'cargas')
