"""Integrado 032: primer arranque guiado desde cero (idioma, aviso, impresoras, IA) e idiomas.
Levanta su propio servidor con datos vacíos en ../sandbox_arranque (puerto 8797). La búsqueda en la red y el alta se
simulan en el navegador: no se toca ninguna impresora real."""
import uuid, json, os, shutil, subprocess, sys, time, urllib.request
from pathlib import Path
DEV = Path(os.environ.get('IMAQUINA_DEV') or Path(__file__).resolve().parents[3])
SB = DEV / 'sandbox_arranque' / str(int(time.time()))
srv = subprocess.Popen([str(DEV / '.venv-app/Scripts/python.exe'), str(DEV / 'tools/dev_server.py'), '--port', '8797', '--sandbox', str(SB)],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
OUT = DEV / 'pruebas' / 'salida'
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


FRASES = {'es': 'Añadir objeto', 'en': None, 'fr': None}
try:
    key = SB / 'datos' / 'acceso-local.key'
    for _ in range(120):
        time.sleep(.5)
        try:
            urllib.request.urlopen('http://127.0.0.1:8797/', timeout=2)
        except urllib.error.HTTPError:
            break
        except Exception:
            continue
    tok = key.read_text().strip()
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu'])
        page = b.new_page(viewport={'width': 1500, 'height': 920})
        logs = []
        page.on('pageerror', lambda e: logs.append(str(e)))
        pedidos = []

        def api(route):
            try:
                d = json.loads(route.request.post_data or '{}')
            except ValueError:
                d = {}
            a = d.get('action')
            if a == 'discover-printers':
                pedidos.append(a); time.sleep(.3)
                return route.fulfill(json={'printers': [dict(token='t1', name='Ender-3 V3 KE', ip='10.255.255.50', port=7125, protocol='moonraker', brand='Creality', model='Ender-3 V3 KE', credentialKind='none', support='ready'),
                                                       dict(token='t3', name='Ender-3 V3 KE', ip='10.255.255.50', port=80, protocol='moonraker', brand='Creality', model='Ender-3 V3 KE', credentialKind='none', support='ready'),
                                                       dict(token='t2', name='AD5X', ip='10.255.255.51', port=8898, protocol='flashforge', brand='FlashForge', model='AD5X', credentialKind='lanCode', support='ready')], 'message': '', 'limited': False})
            if a == 'pair-discovered-printer':
                pedidos.append(d); cuerpo = d['payload']
                import sqlite3
                pr = dict(id='printer-' + uuid.uuid4().hex, name='Equipo ' + cuerpo['token'], brand='Flashforge', model='AD5X', protocol='flashforge', ip='192.0.2.5' + cuerpo['token'][1], port=8898, camera='', catalogId='', cameraEnabled=True, visionEnabled=True, slotCount=4, refreshSeconds=3, visualMode='auto', serial='', code='')
                with sqlite3.connect(SB / 'datos' / 'taller.sqlite3') as c:
                    c.execute('INSERT INTO records VALUES(?,?,?)', (pr['id'], 'printer', json.dumps(pr)))
                return route.fulfill(json=dict(ok=True, id=pr['id']))
            return route.continue_()
        page.route('**/api', api)
        page.goto('http://127.0.0.1:8797/?access=' + tok); page.wait_for_load_state('networkidle')
        w = page.locator('#setup-wizard'); w.wait_for(state='visible', timeout=15000)
        ok('arranque desde cero: lo primero es elegir idioma', w.locator('[data-w="pick"]').count() == 3 and page.evaluate("() => ImaquinaSetup.view") == 'language')
        page.screenshot(path=str(OUT / 'e2e032_a1_idioma.png'))
        page.keyboard.press('Escape'); ok('el asistente no se salta con Escape', w.is_visible())
        w.locator('[data-arg="fr"]').click(); w.locator('[data-w="lang-ok"]').click(); w.locator('.w-terms').wait_for()
        ok('después el aviso, en el idioma elegido', 'responsabilité' in w.locator('h2').inner_text(), t=w.locator('h2').inner_text())
        ok('sin aceptar no se puede continuar', w.locator('[data-w="terms-ok"]').is_disabled())
        w.locator('[data-w="back-lang"]').click(); w.locator('[data-arg="es"]').click(); w.locator('[data-w="lang-ok"]').click(); w.locator('.w-terms').wait_for()
        t = w.inner_text()
        ok('el aviso dice: sin responsabilidad por daños, sin acceso a datos y bajo propio riesgo', all(x in t for x in ['No somos responsables de daños', 'No tenemos acceso a tus datos', 'bajo tu propio riesgo']))
        page.screenshot(path=str(OUT / 'e2e032_a2_aviso.png'))
        page.reload(); w.wait_for(state='visible', timeout=15000)
        ok('al reabrir sin aceptar vuelve al aviso y no deja pasar', page.evaluate("() => ImaquinaSetup.view") in ('terms', 'language'), v=page.evaluate("() => ImaquinaSetup.view"))
        if page.evaluate("() => ImaquinaSetup.view") == 'language': w.locator('[data-w="lang-ok"]').click(); w.locator('.w-terms').wait_for()
        w.locator('#w-accept').check(); w.locator('[data-w="terms-ok"]').click(); w.locator('[data-w="scan-prep"]').wait_for()
        ok('después agregar impresoras: buscar en la red, manual o después', w.locator('[data-w="manual-prep"]').count() == 1 and w.locator('[data-w="to-ai"]').inner_text() == 'Agregar después')
        page.screenshot(path=str(OUT / 'e2e032_a3_impresoras.png'))
        w.locator('[data-w="scan-prep"]').click(); ok('guía paso a paso con indicaciones por marca', w.locator('.w-list li').count() == 3 and w.locator('.w-brands details').count() >= 5)
        page.screenshot(path=str(OUT / 'e2e032_a4_preparar.png'))
        w.locator('[data-w="scan"]').click(); w.locator('[data-w="choose"]').first.wait_for()
        ok('muestra las impresoras encontradas', w.locator('[data-w="choose"]').count() == 2)
        w.locator('[data-w="choose"]').nth(1).click(); ok('solo pide el dato necesario (código LAN)', w.locator('#w-form input').count() == 1)
        page.screenshot(path=str(OUT / 'e2e032_a5_conectar.png'))
        w.locator('#w-form input').fill('abcd'); w.locator('#w-form [type=submit]').click(); w.locator('.w-ok').wait_for(timeout=120000)
        ok('agregada la primera, pregunta si quieres otra', 'otra impresora' in w.locator('h2').inner_text() and w.locator('[data-w="to-ai"]').inner_text() == 'No, continuar')
        page.screenshot(path=str(OUT / 'e2e032_a6_otra.png'))
        w.locator('[data-w="manual-prep"]').click(); w.locator('[data-w="manual"]').click(); w.locator('[data-w="target"]').first.wait_for()
        w.locator('[data-w="target"]').first.click(); ok('alta manual con modelo e IP', w.locator('input[name=ip]').count() == 1)
        w.locator('[data-w="home"]').click(); w.locator('[data-w="to-ai"]').click(); w.locator('[data-w="ai-now"]').wait_for()
        t = w.inner_text(); ok('IA: explica qué detecta y deja elegir ahora o después', all(x in t for x in ['Espagueti', 'Cuerpos extraños', 'boquilla', 'torre', 'Boquilla tapada', 'Configurar después', 'Configurar ahora']))
        page.screenshot(path=str(OUT / 'e2e032_a7_ia.png'))
        w.locator('[data-w="ai-now"]').click(); w.locator('[data-w="calib"]').wait_for(); page.screenshot(path=str(OUT / 'e2e032_a8_ia.png'))
        # 033: pantalla previa clara, una cosa a la vez: cama visible, objeto con marcas a 2 y 4 cm y G-code
        camara = {'ok': False}
        foto = page.screenshot(type='jpeg', quality=40)
        page.route('**/api/camera-frame*', lambda r: r.fulfill(body=foto, content_type='image/jpeg') if camara['ok'] else r.fulfill(status=502, json={'error': 'x'}))
        w.locator('[data-w="calib"]').click(); g = page.locator('#ai-guide'); page.wait_for_timeout(1500)
        ok('033 · 1: sin imagen de la cama no deja seguir', 'cuatro esquinas' in w.inner_text().lower() and w.locator('#w-cam-ok').is_disabled(), t=w.inner_text()[:400])
        camara['ok'] = True; page.wait_for_function("() => !document.querySelector('#w-cam-ok').disabled", timeout=9000)
        w.locator('[data-w="calib-move"]').click(); ok('033 · 1: si no se ve, explica que hay que mover la cama', 'Mueve la cama' in w.inner_text())
        page.wait_for_timeout(1200); page.screenshot(path=str(OUT / 'e2e033_c1_cama.png'))
        w.locator('#w-cam-ok').click(); page.wait_for_timeout(1200)
        ok('033 · 2: pide el objeto con marcas a 2 y 4 cm', '2 cm' in w.inner_text() and '4 cm' in w.inner_text() and w.locator('svg.w-obj').is_visible())
        page.screenshot(path=str(OUT / 'e2e033_c2_objeto.png')); w.locator('.primary[data-w="calib-next"]').click()
        ok('033 · 3: explica el G-code y no deja seguir sin él', 'NO se imprime' in w.inner_text() and w.locator('[data-w="calib-go"]').is_disabled())
        w.locator('#w-gcode').set_input_files(files=[dict(name='foto.png', mimeType='image/png', buffer=b'x')])
        ok('033 · 3: rechaza lo que no es G-code', 'no es un G-code' in w.inner_text())
        gc = ';LAYER_CHANGE\n;Z:0.2\n;HEIGHT:0.2\nG90\nM83\nG1 Z0.2\n;TYPE:Outer wall\n' + ''.join(f'G1 X{x} Y{y} E1 F1200\n' for x, y in [(50, 50), (90, 50), (90, 90), (50, 90), (50, 50)])
        w.locator('#w-gcode').set_input_files(files=[dict(name='referencia.gcode', mimeType='text/plain', buffer=gc.encode())])
        page.screenshot(path=str(OUT / 'e2e033_c3_gcode.png'))
        w.locator('[data-w="calib-go"]').click()
        try:
            page.wait_for_function("() => document.querySelector('#monitor-pane iframe, iframe')?.contentDocument?.querySelector('#layer-camera-dialog[open]')", timeout=45000); paso = True
        except Exception: paso = False
        page.wait_for_timeout(1500)
        ok('033 · el G-code se carga solo y abre los 7 puntos con la guía', paso and g.is_visible(), t=g.inner_text() if g.count() else '')
        page.screenshot(path=str(OUT / 'e2e032_a9_guia.png'))
        fr = [f for f in page.frames if f != page.main_frame][0]
        fr.evaluate("() => { cameraCalibration = {...cameraCalibration, points:[[1,1],[2,2]], image:{}} }"); page.wait_for_timeout(1500)
        ok('la guía sigue los puntos que faltan', '3 de 7' in g.inner_text(), t=g.inner_text())
        fr.evaluate("() => { document.querySelectorAll('dialog[open]').forEach(d => d.close()); openCalibrationGuide(state.printers[0].id) }"); page.wait_for_timeout(300)
        g.locator('[data-w="guide-back"]').click(force=True); w.wait_for(state='visible')
        page.wait_for_timeout(500)
        if page.evaluate("() => ImaquinaSetup.view") != 'aiSetup': w.locator('[data-w="calib-back"]').click()
        w.locator('[data-w="finish"]').click(); page.wait_for_timeout(800)
        ok('al terminar abre el Laminador', not w.is_visible() and page.evaluate("() => state.page") == 'preparar')
        page.screenshot(path=str(OUT / 'e2e032_a10_laminador.png'))
        page.reload(); page.wait_for_load_state('networkidle'); page.wait_for_timeout(1500)
        ok('en los siguientes arranques no vuelve a aparecer', not w.is_visible())
        for lang in ('en', 'fr', 'es'):
            page.select_option('#language-select', lang); page.wait_for_timeout(1200)
            h = page.evaluate("() => ({lang: document.documentElement.lang, texto: document.querySelector('#view,main').innerText})")
            page.screenshot(path=str(OUT / f'e2e032_l_{lang}.png'))
            esperado = {'en': 'Open project', 'fr': 'Ouvrir', 'es': 'Abrir proyecto'}[lang]
            ok(f'cambiar el idioma después ({lang})', h['lang'] == lang and esperado.lower() in h['texto'].lower(), h=h['texto'][:400])
        page.select_option('#language-select', 'en'); page.wait_for_timeout(800)
        falt = {}
        for pg in ('preparar', 'monitor', 'materiales', 'trabajos', 'catalogo', 'conexiones'):
            if page.locator(f'#nav button[data-page="{pg}"]').count():
                page.locator(f'#nav button[data-page="{pg}"]').first.click(); page.wait_for_timeout(1200); page.screenshot(path=str(OUT / f'e2e032_en_{pg}.png'))
                falt[pg] = page.evaluate("() => ImaquinaI18n.missing()")
        print(json.dumps(falt, ensure_ascii=False)[:3000])
        page.reload(); page.wait_for_load_state('networkidle'); page.wait_for_timeout(800)
        ok('el idioma elegido se recuerda', page.evaluate("() => document.documentElement.lang") == 'en')
        ok('sin errores de JavaScript', not logs, logs=logs[:5])
        b.close()
finally:
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(srv.pid)], capture_output=True)  # el python del venv lanza un hijo
    (OUT / 'e2e_032_arranque.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"{sum(r['ok'] for r in R)}/{len(R)}")
sys.exit(0 if R and all(r['ok'] for r in R) else 1)
