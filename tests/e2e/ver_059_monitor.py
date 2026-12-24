"""059: inspección del Monitor (vista normal) para la barra en vivo y «Vista libre». Sandbox; no se envía nada."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import comun
from comun import abrir,errores,OUT
from playwright.sync_api import sync_playwright
DEV=comun.DEV
GC=DEV/'pruebas/salida/oficial/hf3_Snapmaker_U1HighFlow1/wf/laminados/67414898ee314e3eae3adc6b047651ed/plate_1.gcode'
PID='printer-test-u1'
with sync_playwright() as p:
    b,page=abrir(p,viewport=(1900,1000),limpio=False)
    page.evaluate("() => go('monitor', 'gcodes')")
    page.wait_for_function("() => { const f = document.querySelector('.monitor-frame iframe'); return f && f.contentWindow && f.contentWindow.ImaquinaGcodeRitmo && f.contentDocument.querySelector('[data-model-panel]') }", timeout=60000)
    f=next(x for x in page.frames if 'panel' in x.url)
    f.evaluate("pid => { viewerPrinter = pid }",PID)
    before=f.evaluate("pid => state.models?.[pid]?.updated || 0",PID)
    f.set_input_files('#gcode-file',str(GC))
    f.wait_for_function("([pid, b]) => (state.models?.[pid]?.updated || 0) > b",arg=[PID,before],timeout=300000,polling=1000)
    page.keyboard.press('Escape');page.wait_for_timeout(1000)
    page.evaluate("pid => openPrinterMonitor(pid)",PID);page.wait_for_timeout(4000)
    f=next(x for x in page.frames if 'panel' in x.url)
    f.evaluate("pid => { modelBlocked = () => false; ensureModel(pid, true) }",PID);page.wait_for_timeout(5000)
    info=f.evaluate("""pid=>{const el=document.querySelector(`#floor-view [data-model-panel="${pid}"]`);if(!el)return null;
      const top=el.querySelector('.model-top');const r=x=>(q=>q&&[Math.round(q.x),Math.round(q.y),Math.round(q.width),Math.round(q.height)])(x?.getBoundingClientRect());
      return {top:r(top),topHtml:top?top.outerHTML.slice(0,1500):null,btn:[...el.querySelectorAll('button')].map(b=>[b.textContent.trim(),b.className,r(b),getComputedStyle(b).display])}}""",PID)
    print(info and info['top'], info and info['topHtml'][:600])
    f.locator('.station-visual').first.screenshot(path=str(DEV/'pruebas/salida/e059/monitor_normal.png'))
    shots={}
    for name,rd,lv in [('reposo',None,None),
      ('homing',dict(ok=True,status='printing',layer=0,layers=30,timestamp=0,thermals=[dict(name='Cama',actual=30,target=65),dict(name='Cabezal T3',actual=25,target=0)]),dict(main=1,action=1,extruder='extruder3')),
      ('cama',dict(ok=True,status='printing',layer=0,layers=30,timestamp=0,thermals=[dict(name='Cama',actual=48,target=65),dict(name='Cabezal T3',actual=25,target=220)]),dict(main=1,action=257,extruder='extruder3')),
      ('imprimiendo',dict(ok=True,status='printing',layer=7,layers=30,progress=23,timestamp=0,thermals=[dict(name='Cama',actual=65,target=65),dict(name='Cabezal T3',actual=220,target=220)]),dict(main=1,action=0,extruder='extruder3'))]:
        r=f.evaluate("""([pid,rd,lv])=>{if(rd){rd.timestamp=Date.now();state.readings[pid]=rd}else delete state.readings[pid];
          window.ImaquinaSeguimiento._setLive(lv?{[pid]:Object.assign({at:Date.now()/1000,age:1},lv)}:{});window.ImaquinaSeguimiento.bars();
          const el=document.querySelector(`#floor-view [data-model-panel="${pid}"] .imq-live`);const tg=document.querySelector(`#floor-view [data-model-panel="${pid}"] .imq-views`);
          return {bar:el&&el.innerText,tone:el&&el.dataset.tone,tg:tg&&[...tg.querySelectorAll('button')].map(b=>b.textContent+':'+b.getAttribute('aria-pressed'))}}""",[PID,rd,lv])
        print(name,r)
        f.locator('.station-visual').first.screenshot(path=str(DEV/f'pruebas/salida/e059/monitor_{name}.png'))
    # cambiar a vista libre con el selector nuevo
    f.locator(f'#floor-view [data-model-panel="{PID}"] .imq-views [data-imq-view="orbit"]').click();page.wait_for_timeout(1500)
    print('tras clic', f.evaluate("pid=>[creatorPresentationMode,[...document.querySelectorAll(`#floor-view [data-model-panel='${pid}'] .imq-views button`)].map(b=>b.getAttribute('aria-pressed'))]",PID))
    f.locator('.station-visual').first.screenshot(path=str(DEV/'pruebas/salida/e059/monitor_libre.png'))
    f.locator(f'#floor-view [data-model-panel="{PID}"] .imq-views [data-imq-view="machine"]').click();page.wait_for_timeout(800)
    print('vuelta', f.evaluate("()=>creatorPresentationMode"))
    print([e for e in errores(page) if '404' not in e][:5])
    b.close()
