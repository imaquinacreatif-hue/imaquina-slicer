"""Recorre el programa en inglés (o en el idioma que se pase: en, fr) y lista los textos que siguen en español (Laminador y Monitor)."""
import json, re, sys
from comun import *
ES = re.compile(r"[ñ¿¡áéíóú]|\b(el|la|los|las|del|una|para|con|sin|por|que|este|esta|pieza|piezas|cama|capa|placa|impresora|impresoras|guardar|abrir|cerrar|buscar|agregar|añadir|quitar|estado|color de|archivo|hoy|semana|horas|trabajo|trabajos|ninguna?|todos|todas)\b", re.I)
vistos = {}
LANG = sys.argv[1] if len(sys.argv) > 1 else 'en'
JS = r"""(main) => { const out=[]; const skip=e=>e&&e.closest('script,style,[data-no-translate],[data-user-content],textarea'); const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
 for(let n=w.nextNode();n;n=w.nextNode()){const s=n.nodeValue.replace(/\s+/g,' ').trim(); if(s&&!skip(n.parentElement)) out.push(s)}
 for(const e of document.querySelectorAll('[title],[placeholder],[aria-label],[alt]')) if(!skip(e)) for(const a of ['title','placeholder','aria-label','alt']) if(e.hasAttribute(a)) out.push(e.getAttribute(a)); return out }"""


def mira(page, donde):
    for f in page.frames:
        try:
            for s in f.evaluate(JS, f == page.main_frame):
                if ES.search(s): vistos.setdefault(('M ' if f != page.main_frame else 'L ') + s, donde)
        except Exception as e:
            print('!', donde, e)


with sync_playwright() as p:
    b, page = abrir(p); cargar(page, 'Starship.3mf', placa='1'); page.evaluate("() => ImaquinaSetup.setLanguage('%s')" % LANG); page.wait_for_timeout(1500)
    mira(page, 'laminador vacío')
    page.wait_for_timeout(2500); mira(page, 'proyecto')
    acciones = page.evaluate("() => [...new Set([...document.querySelectorAll('[data-action]')].map(b=>b.dataset.action))]"); print(acciones)
    seguras = [a for a in acciones if not re.search(r'slice|send|delete|remove|print|restore|import|save|cancel|start|sync|clear', a)]
    for a in seguras:
        try:
            page.evaluate("(a) => [...document.querySelectorAll(`[data-action=\"${a}\"]`)].find(x=>x.offsetParent)?.click()", a); page.wait_for_timeout(600); mira(page, a)
            page.evaluate("() => { for (const d of document.querySelectorAll('dialog[open]')) d.close() }")
            if page.evaluate("() => state.page") != 'preparar': page.locator('#nav button[data-page="preparar"]').click(); page.wait_for_timeout(500)
        except Exception as e:
            print('!', a, str(e)[:100])
    page.keyboard.press('Control+a'); page.wait_for_timeout(500); mira(page, 'todo seleccionado')
    page.evaluate("() => { const c=document.querySelector('#model-preview').getBoundingClientRect(); document.querySelector('#model-preview').dispatchEvent(new MouseEvent('contextmenu',{bubbles:true,clientX:c.x+c.width/2,clientY:c.y+c.height/2})) }"); page.wait_for_timeout(500); mira(page, 'menú')
    page.screenshot(path=str(OUT/'cob.png')); print('abiertos', page.evaluate("() => [...document.querySelectorAll('dialog[open]')].map(d=>d.id+d.className+d.innerText.slice(0,200))"))
    for nav in page.locator('#nav button').all():
        try:
            n = nav.get_attribute('data-page') + '/' + (nav.get_attribute('data-view') or ''); nav.evaluate('b=>b.click()'); page.wait_for_timeout(3000); mira(page, n)
        except Exception as e: print('!', str(e)[:100])
    fr = [f for f in page.frames if f != page.main_frame]
    if fr:
        fr = fr[0]
        for go in fr.evaluate("() => [...new Set([...document.querySelectorAll('[data-go]')].map(x=>x.dataset.go))]"):
            fr.evaluate("g => document.querySelector(`[data-go=\"${g}\"]`).click()", go); page.wait_for_timeout(1500); mira(page, 'mon ' + go)
        for fn in ['openConfig()', 'openPrinterDiscovery()', "openCalibrationGuide((typeof db!=='undefined'?db:state).printers[0].id)"]:
            try:
                fr.evaluate(fn + ';0'); page.wait_for_timeout(1500); mira(page, fn); fr.evaluate("() => { for (const d of document.querySelectorAll('dialog[open]')) d.close() }")
            except Exception as e: print('!', fn, str(e)[:120])
    page.evaluate("() => ImaquinaSetup.setLanguage('es')"); page.wait_for_timeout(800)
    b.close()
(OUT / f'idiomas_cobertura_{LANG}.json').write_text(json.dumps(vistos, ensure_ascii=False, indent=0), encoding='utf8')
for s, d in vistos.items(): print(d, '|', s[:300])
