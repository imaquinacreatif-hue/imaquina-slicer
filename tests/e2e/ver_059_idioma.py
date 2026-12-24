"""059: textos nuevos que siguen en español con la interfaz en inglés (Laminador con piezas y Texto, Costos, Máquina)."""
import sys,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import comun
from comun import abrir,cargar,errores
from playwright.sync_api import sync_playwright
TEXTOS = '''() => { const out=new Set(); const root=document.querySelector('#main, main, body'); const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
  for(let n=w.nextNode();n;n=w.nextNode()){const e=n.parentElement;if(!e||e.closest('script,style,[data-no-translate],[data-user-content],textarea,#nav,.printer-strip')||!e.checkVisibility())continue;const t=n.nodeValue.replace(/\\s+/g,' ').trim();if(t)out.add(t)}
  for(const e of document.querySelectorAll('[placeholder],[title],[aria-label]'))if(e.checkVisibility()&&!e.closest('[data-no-translate],[data-user-content]'))for(const a of ['placeholder','title','aria-label'])if(e.getAttribute(a))out.add(e.getAttribute(a));
  return [...out] }'''
DIC=json.load(open(Path(__file__).resolve().parents[2]/'web'/'idiomas.json',encoding='utf-8-sig'))
ESW=re.compile(r"[ñ¿¡áéíóú]|\b(los|las|del|una|para|con|sin|por|que|esta|pieza|piezas|colores|Texto|Fuente|Estilo|Profundidad|Giro|Espaciado|Relieve|Grabado|Tipo|Archivo|Ancho|Pendientes|Todas|Plegar|Desplegar|Esperando|datos|impresora|Guardar|guardado|Costo|costo|hora|Precio|precio|Mantenimiento|Luz|máquina|taller|Moneda|capa|estimado|Ahora|Mes|Historial|Ajustes|Vista|libre|Máquina)\b")
leftover=set()
def take(page,where):
    for t in page.evaluate(TEXTOS):
        if t in DIC and DIC[t].get('en')!=t: leftover.add((where,t))
        elif t not in DIC and ESW.search(t) and not re.fullmatch(r'[\d\s.,:%°·×→()+\-/mmgh$€]*',t): leftover.add((where,t))
with sync_playwright() as p:
    b,page=abrir(p,viewport=(1700,1000))
    cargar(page,'Tres_cuerpos_028.stl');page.wait_for_timeout(800)
    page.evaluate("() => ImaquinaSetup.setLanguage('en')");page.wait_for_timeout(2500)
    try:
        k=page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")
        page.evaluate("k => window.ImaquinaEditor.select([k])",k);page.wait_for_timeout(300)
        c=page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]",k)
        page.mouse.click(c[0],c[1],button='right');page.wait_for_selector('.ctx-menu');page.locator('.ctx-menu .ctx-fly').nth(0).hover();page.wait_for_timeout(300)
        take(page,'menu');page.locator('.ctx-menu [data-ctx-arg="normal_part:text"]').click()
        page.wait_for_selector('#added-panel input[name=g_text]',timeout=30000);page.wait_for_timeout(2500)
        take(page,'laminador')
        page.click('[data-ps-fold]');page.wait_for_timeout(400);take(page,'tira');page.click('[data-ps-fold]')
        page.screenshot(path=str(comun.DEV/'pruebas/salida/e059/en_laminador.png'))
        for pg in ('costos','monitor'):
            page.locator(f'#nav button[data-page="{pg}"]').first.click();page.wait_for_timeout(5000);take(page,pg)
            page.screenshot(path=str(comun.DEV/f'pruebas/salida/e059/en_{pg}.png'),full_page=True)
        print('\n'.join(sorted({x for _,x in leftover})))
    finally:  # 062: volver al español aunque la prueba falle (si no, las pruebas siguientes corren en inglés)
        page.evaluate("() => ImaquinaSetup.setLanguage('es')");page.wait_for_timeout(800)
    b.close()
