"""Integrado 034: datos antiguos, impresoras que cambian de dirección, calibración y barra superior.
Servidor propio con datos vacíos en ../sandbox_034 (puerto 8796). Sin impresoras reales: búsqueda y cámara simuladas."""
import io, json, os, sqlite3, subprocess, sys, time, urllib.error, urllib.request, uuid
from pathlib import Path
DEV = Path(os.environ.get('IMAQUINA_DEV') or Path(__file__).resolve().parents[3])
SB = DEV / 'sandbox_034' / str(int(time.time()))
PID = 'printer-' + uuid.uuid4().hex
NUEVA = 'printer-' + uuid.uuid4().hex
viejo = SB / 'localappdata' / 'ImaquinaPrint' / 'datos'; viejo.mkdir(parents=True)
with sqlite3.connect(viejo / 'taller.sqlite3') as c:
    c.execute('CREATE TABLE records(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL)')
    c.execute('INSERT INTO records VALUES(?,?,?)', ('printer-' + 'a' * 32, 'printer', json.dumps(dict(id='printer-' + 'a' * 32, name='U1 antigua', brand='Snapmaker', model='U1', protocol='moonraker', ip='192.0.2.9', port=7125, slotCount=4))))
c.close()
srv = subprocess.Popen([str(DEV / '.venv-app/Scripts/python.exe'), str(DEV / 'base_020/tools/dev/dev_server.py'), '--port', '8796', '--sandbox', str(SB)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
from playwright.sync_api import sync_playwright
OUT = DEV / 'pruebas' / 'salida'
R = []


def ok(nombre, cond, **extra):
    R.append(dict(prueba=nombre, ok=bool(cond), **extra))
    print(('OK   ' if cond else 'FALLA') + ' ' + nombre + ('' if cond else ' ' + json.dumps(extra, ensure_ascii=False, default=str)[:900]), flush=True)


E = [(.12, .93), (.9, .97), (1.06, .25), (.2, .2)]  # la esquina 3 queda fuera de la imagen
foto = subprocess.run([str(DEV / '.venv-app/Scripts/python.exe'), '-c', "import sys;from PIL import Image,ImageDraw;im=Image.new('RGB',(1280,720),'#203040');ImageDraw.Draw(im).polygon([(x*1280,y*720) for x,y in eval(sys.argv[1])],fill='#c8c8c8',outline='#fff');im.save(sys.stdout.buffer,'JPEG')", repr(E)], capture_output=True, check=True).stdout
mix = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
try:
    key = SB / 'datos' / 'acceso-local.key'
    for _ in range(120):
        time.sleep(.5)
        try: urllib.request.urlopen('http://127.0.0.1:8796/', timeout=2)
        except urllib.error.HTTPError: break
        except Exception: continue
    tok = key.read_text().strip(); db = SB / 'datos' / 'taller.sqlite3'
    leer = lambda: [json.loads(r[0]) for r in sqlite3.connect(db).execute("SELECT data FROM records WHERE kind='printer'")]
    ok('instalación nueva: no trae nada del Monitor antiguo por su cuenta', not any(p['name'] == 'U1 antigua' for p in leer()), p=leer())
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=['--use-angle=d3d11', '--enable-gpu'])
        page = b.new_page(viewport={'width': 1500, 'height': 920}); logs = []
        page.on('pageerror', lambda e: logs.append(str(e)))
        dueño = {'pedido': None}

        def api(route):
            try: d = json.loads(route.request.post_data or '{}')
            except ValueError: d = {}
            base = dict(port=7125, protocol='moonraker', brand='Snapmaker', model='U1', credentialKind='none', support='supported')
            if d.get('action') == 'discover-printers':
                return route.fulfill(json={'printers': [dict(base, token='t1', name='A · ya registrada: Mi U1', foundName='A', ip='10.0.0.1', previousIp='10.0.0.9', registered=dict(id=PID, name='Mi U1', state='updated')),
                    dict(base, token='t2', name='B', foundName='B', ip='10.0.0.2', registered=dict(id=PID, name='Mi U1', state='here')),
                    dict(base, token='t3', name='C', foundName='C', ip='10.0.0.3', registered=dict(id=PID, name='Mi U1', state='maybe')),
                    dict(base, token='t4', name='D', foundName='D', ip='10.0.0.4', registered=dict(id=PID, name='Mi U1', state='confirm')),
                    dict(base, token='t5', name='Nueva', ip='10.0.0.5')], 'message': ''})
            if d.get('action') == 'pair-discovered-printer':
                dueño['pedido'] = d['payload']; return route.fulfill(json=dict(ok=True, id=PID, existing=True))
            return route.continue_()
        page.route('**/api', api); page.route('**/api/camera-frame*', lambda r: r.fulfill(body=foto, content_type='image/jpeg'))
        page.goto('http://127.0.0.1:8796/?access=' + tok); page.wait_for_load_state('networkidle')
        w = page.locator('#setup-wizard'); w.wait_for(state='visible', timeout=15000)
        w.locator('[data-arg="es"]').click(); w.locator('[data-w="lang-ok"]').click(); w.locator('.w-terms').wait_for(); w.locator('#w-accept').check(); w.locator('[data-w="terms-ok"]').click()
        w.locator('[data-w="legacy-no"]').wait_for(); ok('pregunta qué hacer con lo anterior y lo nombra', 'U1 antigua' in w.inner_text() and w.locator('[data-w="legacy-yes"]').count() == 1)
        page.screenshot(path=str(OUT / 'e2e034_1_anterior.png'))
        page.reload(); w.wait_for(state='visible', timeout=15000); w.locator('[data-w="legacy-no"]').wait_for()
        w.locator('[data-w="legacy-yes"]').click(); w.locator('[data-w="scan-prep"]').wait_for(timeout=60000)
        ok('si se pide, se trae', any(p['name'] == 'U1 antigua' for p in leer()), t=w.inner_text()[:300]); ok('el original queda intacto', (viejo / 'taller.sqlite3').exists())
        with sqlite3.connect(db) as c:
            c.execute("DELETE FROM records"); c.execute('INSERT INTO records VALUES(?,?,?)', (PID, 'printer', json.dumps(dict(id=PID, name='Mi U1', brand='Snapmaker', model='U1', protocol='moonraker', ip='192.0.2.9', port=7125, catalogId='', slotCount=4, camera='', cameraEnabled=True, visionEnabled=True, refreshSeconds=3, visualMode='auto', serial='', code='', apiKey=''))))
        w.locator('[data-w="scan-prep"]').click(); w.locator('[data-w="scan"]').click(); w.locator('[data-w="choose"]').first.wait_for()
        f = w.locator('[data-w="choose"]'); t = [f.nth(i).inner_text() for i in range(f.count())]
        ok('reconoce la registrada y su dirección nueva', 'actualizada' in t[0] and '10.0.0.9 → 10.0.0.1' in t[0] and f.nth(0).is_disabled() and f.nth(1).is_disabled(), t=t)
        ok('si solo se parece, pregunta', 'misma' in t[2] and f.nth(2).is_enabled() and f.nth(4).is_enabled() and '→' in t[4], t=t)
        page.screenshot(path=str(OUT / 'e2e034_2_busqueda.png'))
        f.nth(4).click(); ok('una impresora nueva no pregunta nada de eso', w.locator('select[name=owner]').count() == 0); w.locator('[data-w="back-scan"]').click()
        f.nth(2).click(); ok('deja decir que es otra', w.locator('select[name=owner] option').count() == 2); w.locator('[data-w="back-scan"]').click()
        f.nth(3).click(); w.locator('#w-form [type=submit]').click(); w.locator('.w-ok').wait_for()
        ok('al confirmar actualiza la misma, sin duplicar', dueño['pedido'].get('owner') == PID, d=dueño)
        w.locator('[data-w="to-ai"]').click(); w.locator('[data-w="finish"]').click(); page.wait_for_timeout(1200)

        # ---- Barra superior ----
        mod = page.locator('#nav button'); falla = []
        for i in range(mod.count()):
            mod.nth(i).click(); page.wait_for_timeout(1800)
            for s in ('#language-select', '#top-clock', '#top-fleet', '#connection', '#refresh', '#top-full', '#top-theme'):
                if not page.locator(s).is_visible(): falla.append((mod.nth(i).inner_text(), s))
            page.screenshot(path=str(OUT / f'e2e034_3_barra_{i}.png'))
            o = page.evaluate("() => document.documentElement.scrollHeight - innerHeight")
            if page.evaluate("() => state.page") == 'monitor' and o > 1: falla.append((mod.nth(i).inner_text(), 'desborda', o))
        ok('la barra se ve completa en todos los módulos', not falla, falla=falla)
        ok('muestra impresoras y cuántas dan datos', '1 impresora' in page.locator('#top-fleet').inner_text() and 'con datos' in page.locator('#top-fleet').inner_text())
        c1 = page.locator('#top-clock').inner_text(); page.wait_for_timeout(1500); ok('fecha y hora corren', c1 != page.locator('#top-clock').inner_text() and '202' in c1, c1=c1)
        ok('el idioma ya no está abajo a la izquierda', page.locator('.sidebar #language-select').count() == 0 and page.locator('#language-select').count() == 1)
        mod.nth(1).click(); page.wait_for_timeout(1500); fr = [x for x in page.frames if x != page.main_frame][0]
        ok('Impresoras: sin encabezado, sin INICIO. y sin su frase', not fr.locator('main > header').is_visible() and not fr.locator('#title').is_visible() and not fr.locator('#subtitle').is_visible())
        h = page.evaluate("() => document.querySelector('.home-bar').getBoundingClientRect().top - document.querySelector('main>header').getBoundingClientRect().bottom")
        ok('sin hueco sobre «Catálogo de impresoras»', abs(h) <= 2, h=h)
        page.locator('#top-theme').click(); page.wait_for_timeout(800); page.screenshot(path=str(OUT / 'e2e034_4_claro_imp.png'))
        lum = "e => { const m = getComputedStyle(e).backgroundColor.match(/[\\d.]+/g).map(Number); return m[0] + m[1] + m[2] }"
        ok('contraste claro también en el Monitor', fr.evaluate("() => document.body.classList.contains('light')") and page.locator('body').evaluate(lum) > 600)
        mod.nth(0).click(); page.wait_for_timeout(1500); page.screenshot(path=str(OUT / 'e2e034_4_claro_lam.png'))
        page.reload(); page.wait_for_load_state('networkidle'); page.wait_for_timeout(1000); ok('el contraste se recuerda', page.evaluate("() => document.body.classList.contains('light')"))
        page.locator('#top-theme').click()
        page.locator('#top-full').click(); page.wait_for_timeout(600); ok('pantalla completa', page.evaluate("() => state.shellFull && !!document.fullscreenElement && expandedViews().includes('shell')"))
        page.locator('#top-full').click(); page.wait_for_timeout(600); ok('y se sale', page.evaluate("() => !state.shellFull && !document.fullscreenElement"))
        for l, x in (('en', 'with data'), ('fr', 'avec données'), ('es', 'con datos')):
            page.select_option('#language-select', l); page.wait_for_timeout(1500); t = page.locator('#top-fleet').inner_text(); ok('barra en ' + l, x in t, t=t)
        page.locator('#top-prefs').click(); page.wait_for_timeout(3500); fr = [x for x in page.frames if x != page.main_frame][0]
        ok('privacidad y permisos siguen accesibles', fr.locator('dialog[open] [name=internet]').count() == 1); fr.locator('dialog[open] .close').first.click()

        # ---- Calibración ----
        m = SB / 'datos' / 'modelos'; m.mkdir(exist_ok=True)
        (m / (PID + '.gcode')).write_text(';LAYER_CHANGE\n;Z:0.2\n;HEIGHT:0.2\nG90\nM83\nG1 Z0.2\n;TYPE:Outer wall\n' + ''.join(f'G1 X{x} Y{y} E1 F1200\n' for x, y in [(50, 50), (90, 50), (90, 90), (50, 90), (50, 50)]))
        fr.wait_for_function("() => window.ImaquinaCalibracion && state.printers.length"); fr.evaluate("id => openCameraCalibration(id, true)", PID)
        fr.wait_for_function("() => cameraCalibration?.image", timeout=20000); page.wait_for_timeout(1500)
        ok('propone el tamaño real de la cama', fr.locator('#layer-camera-width').input_value() not in ('', '256'), v=fr.locator('#layer-camera-width').input_value())
        cv = fr.locator('#layer-camera-canvas')

        def clic(x, y):
            s = cv.bounding_box(); cv.click(position=dict(x=min(max(x * s['width'], .5), s['width'] - .5), y=min(max(y * s['height'], .5), s['height'] - .5)), force=True); page.wait_for_timeout(120)
        pts = lambda: fr.evaluate("() => cameraCalibration.points")
        ay = fr.locator('#layer-camera-help')
        clic(*E[0]); clic(E[0][0] + .005, E[0][1]); ok('marca en rojo y dice por qué, al momento', 'casi encima' in ay.inner_text() and 'bad' in ay.get_attribute('class'), t=ay.inner_text())
        page.screenshot(path=str(OUT / 'e2e034_5_rojo.png'))
        clic(*E[1]); ok('el siguiente clic sustituye al punto rojo', len(pts()) == 2 and abs(pts()[1][0] - .9) < .01, p=pts())
        fr.locator('[data-cal="hide"]').click(); ok('esquina que no se ve: pide su borde', 'borde derecho' in ay.inner_text(), t=ay.inner_text())
        page.wait_for_timeout(900); ok('la guía dice lo mismo', 'borde derecho' in page.locator('#ai-guide').inner_text(), t=page.locator('#ai-guide').inner_text())
        for t in (.15, .35, .55): clic(*mix(E[1], E[2], t))
        fr.locator('[data-cal="next"]').click(); ok('luego el otro borde', 'borde trasero' in ay.inner_text())
        for t in (.1, .3, .5): clic(*mix(E[2], E[3], t))
        page.screenshot(path=str(OUT / 'e2e034_6_oculta.png')); fr.locator('[data-cal="next"]').click()
        q = pts(); ok('calcula la esquina fuera de la imagen', len(q) == 3 and abs(q[2][0] - 1.06) < .02 and abs(q[2][1] - .25) < .02, q=q)
        clic(*E[3]); ok('dibuja la cama y pide confirmarla', 'coincide' in ay.inner_text()); page.screenshot(path=str(OUT / 'e2e034_7_cama.png'))
        clic(.5, .6); ok('sin confirmar no sigue', len(pts()) == 4)
        fr.locator('[data-cal="more"]').click(); antes = pts(); clic(*[mix(E[0], E[1], .5)[0], mix(E[0], E[1], .5)[1] - .02]); ok('más puntos por borde ajustan ese borde', pts()[0] != antes[0] and pts()[3] == antes[3])
        fr.locator('#layer-camera-undo').click(); ok('deshacer quita el ajuste', pts() == antes, a=antes, b=pts()); fr.locator('[data-cal="done"]').click(); fr.locator('[data-cal="yes"]').click()
        clic(.5, .6); clic(.5, .7); ok('altura en orden equivocado: rojo', 'bad' in (ay.get_attribute('class') or ''), t=ay.inner_text()); clic(.5, .5); clic(.5, .4)
        fr.locator('#layer-camera-preview').click(); page.wait_for_timeout(4000)
        ok('el servidor acepta la esquina fuera de la imagen', fr.evaluate("() => !!cameraCalibration.previewToken"), e=fr.locator('#layer-camera-error').inner_text())
        page.screenshot(path=str(OUT / 'e2e034_8_proyeccion.png'))
        fr.locator('#layer-camera-confirm').check(); fr.locator('#layer-camera-save').click(); page.wait_for_timeout(3000)
        ok('y se guarda', bool(next(p for p in leer() if p['id'] == PID).get('layerCameraCalibration')), e=fr.locator('#layer-camera-error').inner_text())
        ok('sin errores de JavaScript', not logs, logs=logs[:5])
        b.close()
finally:
    subprocess.run(['taskkill', '/F', '/T', '/PID', str(srv.pid)], capture_output=True)
    (OUT / 'e2e_034.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(f"{sum(r['ok'] for r in R)}/{len(R)}")
sys.exit(0 if R and all(r['ok'] for r in R) else 1)
