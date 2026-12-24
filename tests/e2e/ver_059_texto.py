"""059: «Añadir › Texto / SVG…» en el Laminador y laminado real con el motor (sandbox; no se envía nada)."""
import sys,json,re,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import comun,e2e_motor
from comun import abrir,cargar,errores
from playwright.sync_api import sync_playwright
OUT=comun.DEV/'pruebas/salida/e059'
SVG=OUT/'corazon.svg';SVG.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="M12 21s-7-4.6-9.3-9A5.3 5.3 0 0 1 12 6a5.3 5.3 0 0 1 9.3 6C19 16.4 12 21 12 21z"/></svg>',encoding='utf-8')
with sync_playwright() as p:
    b,page=abrir(p,viewport=(1700,1000))
    cargar(page,'Tres_cuerpos_028.stl');page.wait_for_timeout(800)
    k=page.evaluate("() => window.ImaquinaEditor.instanceList()[0].key")
    def menu(arg):
        page.evaluate("k => window.ImaquinaEditor.select([k])",k);page.wait_for_timeout(300)
        c=page.evaluate("k => window.ImaquinaEditor.probe([]).centers[k]",k)
        page.mouse.click(c[0],c[1],button='right');page.wait_for_selector('.ctx-menu')
        role=arg.split(':')[0];i=['normal_part','negative_part','modifier_part'].index(role)
        page.locator('.ctx-menu .ctx-fly').nth(i).hover();page.wait_for_timeout(200)
        return page.locator(f'.ctx-menu [data-ctx-arg="{arg}"]')
    m=menu('normal_part:text');print('items',page.evaluate("()=>[...document.querySelectorAll('.ctx-menu .ctx-fly')[0].querySelectorAll('.ctx-flyout button')].map(b=>b.innerText)"))
    m.click();page.wait_for_function("()=>(state.form.addedParts||[]).some(s=>s.gen?.kind==='text')",timeout=30000);page.wait_for_timeout(1500)
    s=page.evaluate("()=>state.form.addedParts.find(s=>s.gen?.kind==='text')");print('texto',{k:s[k] for k in ('role','size','at','name','gen')})
    page.wait_for_selector('#added-panel input[name=g_text]',timeout=15000)
    page.fill('#added-panel input[name=g_text]','IMAQUINA');page.locator('#added-panel input[name=g_text]').press('Enter');page.locator('#added-panel input[name=g_text]').evaluate('e=>e.dispatchEvent(new Event("change",{bubbles:true}))')
    page.wait_for_function("()=>state.form.addedParts.find(s=>s.gen?.kind==='text')?.gen.text==='IMAQUINA'",timeout=30000);page.wait_for_timeout(1500)
    print('fuentes',page.locator('#added-panel select[name=g_family] option').count())
    page.screenshot(path=str(OUT/'texto_panel.png'))
    # grabado SVG
    m=menu('negative_part:svg')
    with page.expect_file_chooser() as fc: m.click()
    fc.value.set_files(str(SVG));page.wait_for_function("()=>(state.form.addedParts||[]).some(s=>s.gen?.kind==='svg')",timeout=30000);page.wait_for_timeout(1500)
    s2=page.evaluate("()=>state.form.addedParts.find(s=>s.gen?.kind==='svg')");print('svg',{k:s2[k] for k in ('role','size','at','name')})
    page.click('#added-panel [data-ap-role="normal_part"]');page.wait_for_timeout(800)
    print('svg rol',page.evaluate("()=>state.form.addedParts.find(s=>s.gen?.kind==='svg').role"))
    page.screenshot(path=str(OUT/'svg_panel.png'))
    job,err=e2e_motor.laminar(page)
    print('laminado',job and job['status'],err)
    if job and job['status']=='completed':
        g=e2e_motor.gcode(page,job['id']);print('lineas gcode',g.count('\n'))
    print('errores',[e for e in errores(page) if '404' not in e][:5])
    b.close()
