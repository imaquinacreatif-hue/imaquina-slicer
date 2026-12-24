"""059: Costos › Ajustes de costos (sandbox). Guarda en el costos.json del sandbox, nunca en los datos reales."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import comun
from comun import abrir,errores
from playwright.sync_api import sync_playwright
DEV=comun.DEV;OUT=DEV/'pruebas/salida/e059'
with sync_playwright() as p:
    b,page=abrir(p,viewport=(1600,1000),limpio=False)
    page.evaluate("() => go('costos')");page.wait_for_selector('[data-cost-settings] .cost-set',timeout=30000)
    page.click('[data-cost-jump="[data-cost-settings]"]');page.wait_for_timeout(800)
    n=page.locator('[data-cost-set]').count();first=page.locator('[data-cost-set]').first;pid=first.get_attribute('data-cost-set')
    before=first.locator('.cost-set-big').inner_text()
    inp=first.locator('input[name="price"]');old=inp.input_value();inp.fill(str(float(old or 0)+100));page.wait_for_timeout(300)
    mid=first.locator('.cost-set-big').inner_text()
    inp.press('Tab');page.wait_for_timeout(2500)
    saved=page.evaluate("pid=>fetch('/slicer-api/costs').then(r=>r.json()).then(d=>d.machines[pid].price)",pid)
    stt=page.locator(f'[data-cost-set="{pid}"] [data-cost-set-state]').inner_text()
    print(dict(cards=n,before=before,mid=mid,old=old,saved=saved,state=stt))
    mp=page.locator(f'[data-cost-set="{pid}"] input[name="maintenancePct"]');mp.fill('15');page.wait_for_timeout(400)
    print('warn',page.locator(f'[data-cost-set="{pid}"] .cost-set-f.warn').count(),page.locator(f'[data-cost-set="{pid}"] .cost-set-f.warn small').all_inner_texts())
    page.wait_for_timeout(2500)
    page.locator('[data-cost-settings]').screenshot(path=str(OUT/'costos_ajustes.png'))
    # restaurar
    page.locator(f'[data-cost-set="{pid}"] input[name="price"]').fill(old or '0');page.locator(f'[data-cost-set="{pid}"] input[name="maintenancePct"]').fill('15');page.locator(f'[data-cost-set="{pid}"] input[name="maintenancePct"]').press('Tab');page.wait_for_timeout(2500)
    page.screenshot(path=str(OUT/'costos_pagina.png'),full_page=True)
    print('errores',[e for e in errores(page) if '404' not in e][:5])
    b.close()
