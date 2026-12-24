"""059: franja «Piezas y colores» bajo el visor (sandbox)."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import comun
from comun import abrir,cargar,errores
from playwright.sync_api import sync_playwright
OUT=comun.DEV/'pruebas/salida/e059'
with sync_playwright() as p:
    b,page=abrir(p,viewport=(1700,1000))
    cargar(page,'Starship.3mf',placa='1')
    page.wait_for_selector('#piece-strip',timeout=20000)
    info=page.evaluate("""()=>{const s=document.querySelector('#piece-strip');return {pieces:s.querySelectorAll('.ps-piece').length,rows:s.querySelectorAll('.ps-row').length,
      opts:[...s.querySelectorAll('select')].map(x=>x.options.length),pending:s.querySelector('[data-ps-filter=pending]')?.textContent}}""")
    print(info)
    page.screenshot(path=str(OUT/'piezas_franja.png'))
    # clic en una zona: se resalta en el visor sin abrir la ventana de inspección
    row=page.locator('#piece-strip .ps-row[data-ps-zone]').first
    row.locator('strong').click();page.wait_for_timeout(800)
    print('sel',page.evaluate("()=>[state.selection, !!document.querySelector('#piece-inspection[open]'), document.querySelector('#model-preview')?.dataset.selectedPart, document.querySelectorAll('#piece-strip .ps-row.active').length]"))
    page.screenshot(path=str(OUT/'piezas_franja_sel.png'))
    # cambiar el slot de esa zona desde la franja
    sel=page.locator('#piece-strip .ps-row.active select').first
    vals=sel.evaluate("s=>[...s.options].filter(o=>!o.disabled&&o.value!=='0').map(o=>o.value)")
    before=sel.input_value();new=[v for v in vals if v!=before][0];sel.select_option(new);page.wait_for_timeout(800)
    print('slot',before,'->',new,page.evaluate("([p,z])=>state.form.paintMapping[p][z]",[row.get_attribute('data-ps-part'),row.get_attribute('data-ps-zone')]))
    page.locator('[data-ps-fold]').click();page.wait_for_timeout(400)
    print('plegada',page.evaluate("()=>document.querySelector('#piece-strip').classList.contains('folded')"))
    page.locator('[data-ps-fold]').click();page.wait_for_timeout(400)
    print('errores',[e for e in errores(page) if '404' not in e][:5])
    b.close()
