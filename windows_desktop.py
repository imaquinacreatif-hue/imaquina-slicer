"""Native Windows window for the integrated application. No system Python required."""
import ctypes
import html
import logging
import os
import re
from pathlib import Path
import sys

from app import VERSION, data_directory, start_service


def acquire_mutexes():
    from ctypes import wintypes
    kernel = ctypes.windll.kernel32
    kernel.CreateMutexW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CreateMutexW.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    handles = []
    for name in ('Local\\ImaquinaSlicerDesktop', 'Local\\ImaquinaPrintDesktop'):
        handle = kernel.CreateMutexW(None, False, name)
        exists = kernel.GetLastError() == 183
        if not handle or exists:
            if handle:
                kernel.CloseHandle(handle)
            for previous in handles:
                kernel.CloseHandle(previous)
            raise RuntimeError('Cierra Imaquina Monitor/Print y cualquier otra ventana de Alebrije Slicer antes de abrir esta aplicación.')
        handles.append(handle)
    return handles


def self_check():
    """Installer check: isolated data, ephemeral port, no device workers or commands."""
    import tempfile
    import urllib.request
    import http.cookiejar
    import json
    from installation_check import CheckReport
    report=CheckReport()
    report.stage('service', 'Comprobando servicio local e interfaz')
    with tempfile.TemporaryDirectory(prefix='ImaquinaSlicer-check-') as folder:
        os.environ['IMAQUINA_SLICER_DATA'] = folder
        # Existing empty database prevents first-run copying during installation checks.
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(Path(folder) / 'taller.sqlite3')):
            pass
        service = start_service(port=0, no_workers=True)
        try:
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),
                urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
            with opener.open(service.url, timeout=10) as response:
                assert response.status == 200 and b'ALEBRIJE' in response.read()
            base = f'http://127.0.0.1:{service.server.server_port}'
            with opener.open(base + '/slicer-api/session', timeout=10) as response:
                assert json.load(response) == {'ok': True}
            asset_types = {'/slicer':'text/html','/slicer/style.css':'text/css','/slicer/app.js':'text/javascript','/slicer/model_viewer.js':'text/javascript','/panel.html':'text/html'}
            for path in asset_types:
                with opener.open(base + path, timeout=10) as response:
                    assert response.status == 200 and response.read(), 'No se pudo cargar ' + path
                    assert response.headers.get_content_type() == asset_types[path], 'Tipo incorrecto de recurso: ' + path
            with opener.open(base + '/api/taller', timeout=10) as response:
                assert json.load(response)['printers'] == []
            with opener.open(base + '/slicer-api/status', timeout=10) as response:
                assert json.load(response)['version'] == VERSION
            with opener.open(base + '/slicer-api/profiles?model=U1', timeout=20) as response:
                profiles=json.load(response)
                assert profiles['machines'] and profiles['processes'] and profiles['filaments'], 'No se cargaron los perfiles de U1'
            report.stage('profiles','Comprobando perfiles de destino')
            service.engines.detect()
            from motor_check import verify_motor
            verify_motor(service.engines,Path(__file__).resolve().parent/'tests/fixtures/referencia_u1.3mf',progress=report.stage)
            report.stage('runtime','El motor generó G-code con las herramientas esperadas; comprobando dependencias')
            print('IMAQUINA_MOTOR_3MF_CHECK_OK',VERSION,flush=True)
            import flashforge, websocket, paho.mqtt.client, aiortc, PIL, onnxruntime, cv2, webview
            import native_detector
            native_detector.DETECTOR.load()
            report.success(VERSION)
            print('IMAQUINA_SLICER_SELF_CHECK_OK', VERSION, flush=True)
        finally:
            service.close()


def main():
    if '--self-check' in sys.argv:
        try:
            self_check()
        except BaseException as error:
            from installation_check import CheckReport
            CheckReport().failure(error)
            raise
        return
    if os.name != 'nt':
        raise SystemExit('La ventana de escritorio requiere Windows x64; para desarrollo usa app.py.')
    # 065: identidad estable de la aplicación para la barra de tareas. El lanzador se reutiliza byte a byte del instalador
    # anterior y conserva su icono incrustado (genérico); sin una AppUserModelID propia, Windows ancla la ventana con el
    # icono de ese .exe. Con una identidad explícita el botón anclado usa el icono de la ventana (web\alebrije.ico, que pone
    # put_icon) y agrupa todas las ventanas de Alebrije. Debe fijarse antes de crear la ventana. Vale para cualquier equipo.
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ImaquinaCreatif.AlebrijeSlicer')
    except Exception:
        pass
    import faulthandler
    import threading
    import time
    from startup_status import StartupStatus
    handles, service, audio = [], None, None
    editor = None
    trace = None
    boot = StartupStatus(timeout=90)
    closed = threading.Event()
    try:
        handles = acquire_mutexes()
        logs = data_directory().parent / 'registros'
        logs.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(filename=str(logs / 'aplicacion.log'), level=logging.INFO,
                            format='%(asctime)s %(levelname)s %(message)s', force=True)
        logging.getLogger('flashforge').setLevel(logging.CRITICAL)
        logging.info('Inicio Alebrije Slicer %s', VERSION)
        trace = (logs / 'inicio-pilas.log').open('w', encoding='utf-8')
        faulthandler.dump_traceback_later(25, repeat=True, file=trace)
        import webview
        import idiomas
        language = idiomas.current(data_directory())
        say = lambda text: idiomas.translate(text, language)
        splash = re.sub(r"(?<=[>'])([^<>'{}]*[A-Za-z]{3}[^<>'{}]*)(?=[<'])", lambda m: localized_splash(m.group(1), say), SPLASH_HTML)
        view = dict(expanded=False, window=None)

        class DesktopAPI:
            def __init__(self):
                self.delegate = None

            def set_expanded(self, on):
                # 026: con una vista ampliada la ventana pasa a pantalla completa (sin la X de cerrar).
                on = bool(on)
                if on != view['expanded'] and view['window'] is not None:
                    view['expanded'] = on
                    try:
                        view['window'].toggle_fullscreen()
                    except Exception:
                        logging.exception('No se pudo cambiar la ventana a pantalla completa')
                return dict(ok=True, expanded=view['expanded'])

            def elegir_guardar(self, nombre):
                # 051: «Guardar como» abre primero la ventana de Windows para elegir nombre y carpeta.
                name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', str(nombre or 'proyecto')).strip(' .') or 'proyecto'
                if not name.lower().endswith('.3mf'):
                    name += '.3mf'
                start = view.get('save_dir') or str(Path.home() / 'Documents')
                chosen = view['window'].create_file_dialog(webview.FileDialog.SAVE, directory=start,
                                                           save_filename=name, file_types=('3MF (*.3mf)',))
                if not chosen:
                    return dict(ok=False, path=None)
                target = Path(chosen if isinstance(chosen, str) else chosen[0])
                if target.suffix.lower() != '.3mf':
                    target = target.with_suffix('.3mf')
                view['save_dir'] = str(target.parent)
                return dict(ok=True, path=str(target), name=target.stem)

            def guardar_copia(self, path, destino=None):
                # 044: «Guardar como» → copia del archivo nuevo donde el usuario elija (diálogo de Windows).
                # Solo archivos 3MF creados dentro de los proyectos de la aplicación; nunca se sobrescribe el origen.
                # 051: con destino (elegido antes en elegir_guardar) se copia ahí sin volver a preguntar.
                import shutil
                source = Path(str(path or '')).resolve()
                root = (data_directory() / 'slicer' / 'proyectos').resolve()
                if not source.is_relative_to(root) or source.suffix.lower() != '.3mf' or not source.is_file():
                    raise ValueError(say('Archivo no disponible'))
                if destino:
                    target = Path(str(destino))
                    if not target.is_absolute() or target.resolve().is_relative_to(root):
                        raise ValueError(say('Destino no válido'))
                    if target.suffix.lower() != '.3mf':
                        target = target.with_suffix('.3mf')
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
                    return dict(ok=True, path=str(target))
                chosen = view['window'].create_file_dialog(webview.FileDialog.SAVE, directory=str(Path.home() / 'Documents'),
                                                           save_filename=source.name, file_types=('3MF (*.3mf)',))
                if not chosen:
                    return dict(ok=False, path=None)
                target = Path(chosen if isinstance(chosen, str) else chosen[0])
                if target.suffix.lower() != '.3mf':
                    target = target.with_suffix('.3mf')
                if target.resolve() == source:
                    return dict(ok=True, path=str(target))
                shutil.copyfile(source, target)
                return dict(ok=True, path=str(target))

            def startup_status(self):
                state = boot.snapshot()
                return dict(state, message=say(state.get('message')))

            def startup_logs(self):
                os.startfile(str(logs))
                return dict(ok=True)

            def audio_status(self):
                return self.delegate.audio_status() if self.delegate else dict(enabled=False, native=True)

            def test_sound(self):
                return self.delegate.test_sound() if self.delegate else dict(enabled=False, native=True)

            def choose_video_folder(self, pid):
                # 065: diálogo nativo de Windows para elegir la carpeta del video (el navegador usa el explorador propio).
                # El método vive en el delegado (DesktopRecordingApi); hay que exponerlo aquí para que pywebview lo publique
                # en window.pywebview.api, también dentro del iframe del Monitor donde corre recording_ui.js.
                if not self.delegate:
                    raise ValueError(say('El servicio de grabación aún no está listo'))
                return self.delegate.choose_video_folder(pid)
        api = DesktopAPI()
        window = webview.create_window(say('Alebrije Slicer 1.0'),
            html=splash, width=1480, height=960, min_size=(900, 650), background_color='#101822', text_select=True, js_api=api)
        view['window'] = window

        def report(**fields):
            boot.report(**fields)
            logging.info('Inicio etapa=%s mensaje=%s archivo=%s bytes=%s', fields.get('stage'),
                         fields.get('message'), fields.get('file', ''), fields.get('bytes', ''))

        def initialize():
            nonlocal service, audio, editor
            try:
                service = start_service(progress=report)
                if closed.is_set() or boot.snapshot()['state'] != 'starting':
                    service.close()
                    return
                from desktop_audio import DesktopAudio
                from recording_destinations import DesktopRecordingApi
                import failure_guard
                audio = DesktopAudio(failure_guard.alerts)  # 037: 5 pitidos, uno cada 3 segundos
                api.delegate = DesktopRecordingApi(audio, service.bridge)
                audio.start()
                try:  # 062: alertas en una ventana pequeña encima de todo cuando el programa está minimizado
                    import alerta_escritorio
                    alerta_escritorio.Desktop(webview, window, window.title, say).start()
                except Exception:
                    logging.exception('No se pudo preparar la alerta de escritorio')
                if boot.ready(service.url):
                    logging.info('Servicio local listo; se entrega la navegación al panel')
            except BaseException as error:
                logging.exception('No se pudo iniciar el taller')
                boot.fail(error)
            finally:
                faulthandler.cancel_dump_traceback_later()

        def begin():
            # Do not let an OS/file/network wait keep the app alive after the window closes.
            threading.Thread(target=initialize, name='Imaquina-startup', daemon=True).start()

        def closing():
            if view['expanded']:
                # Alt+F4 con una vista ampliada: primero se vuelve a la vista original; el programa sigue abierto.
                threading.Thread(target=lambda: window.evaluate_js('window.__imaquinaRestoreView&&window.__imaquinaRestoreView()'),
                                 daemon=True).start()
                return False
            if service and (service.engines.running or service.engines.preparing or any(v.get('state')=='running' for v in service.engines.operations.values()) or any(j.get('transfer',{}).get('status')=='sending' for j in service.engines.jobs.values())):
                ctypes.windll.user32.MessageBoxW(None, say('Hay un laminado o transferencia en curso. Espera a que termine antes de cerrar.'), say('Laminado en curso'), 0x40)
                return False
            closed.set()
            return True
        window.events.closing += closing
        def put_icon():
            # 065: el lanzador reutilizado conserva el icono anterior; aquí se pone el de Alebrije en la ventana y la barra de tareas.
            # 068: SIN bloquear nunca. pywebview dispara el evento 'shown' en un hilo aparte (webview/event.py);
            # asignar native.Icon desde ese hilo hace un envío síncrono WM_SETICON al hilo de la interfaz, que
            # durante 'shown' todavía no bombea mensajes, así que ese hilo queda bloqueado RETENIENDO EL GIL y
            # congela TODO el arranque: la ventana se queda en negro y el entorno no carga (bug de 065-067,
            # intermitente según el tiempo; con más trabajo de arranque —p. ej. una impresora registrada— caía
            # siempre). Se encola en el hilo de la interfaz con BeginInvoke (asíncrono: devuelve de inmediato y no
            # bloquea); si no se pudiera, se omite el icono sin colgar. Vale para todos los equipos.
            try:
                from System.Drawing import Icon  # pythonnet (backend edgechromium)
                from System import Action
                icon_file = Path(__file__).resolve().parent / 'web' / 'alebrije.ico'
                native = getattr(window, 'native', None)
                if not icon_file.exists() or native is None:
                    return
                def apply():
                    try:
                        native.Icon = Icon(str(icon_file))
                    except Exception:
                        logging.exception('No se pudo aplicar el icono de la ventana')
                native.BeginInvoke(Action(apply))  # al hilo de la interfaz, sin esperar
            except Exception:
                logging.exception('No se pudo encolar el icono de la ventana')
        try:
            window.events.shown += put_icon
        except Exception:
            logging.exception('Evento shown no disponible para el icono')
        webview.settings['ALLOW_DOWNLOADS'] = True
        webview.start(begin, gui='edgechromium', private_mode=False,
                      storage_path=str(data_directory().parent / 'webview'))
    except Exception as error:
        ctypes.windll.user32.MessageBoxW(None, localized_error(error), 'Alebrije Slicer', 0x10)
    finally:
        closed.set()
        from startup_recovery import cancel_imports
        cancel_imports()
        faulthandler.cancel_dump_traceback_later()
        if audio:
            audio.stop()
        if editor:
            editor.release()
        if service:
            service.close()
        if trace:
            trace.close()
        for handle in handles:
            ctypes.windll.kernel32.CloseHandle(handle)


def localized_splash(text, say):
    # Conserva los espacios de los extremos: son parte de la frase compuesta en JavaScript.
    core = text.strip()
    return text.replace(core, say(core).replace("'", '’')) if core else text


def localized_error(error):
    try:
        import idiomas
        return idiomas.translate(str(error), idiomas.current(data_directory()))
    except Exception:
        return str(error)


SPLASH_HTML = r'''<!doctype html><html lang="es"><meta charset="utf-8"><style>
body{background:#101822;color:#edf2f7;font:17px 'Segoe UI',sans-serif;padding:10vh 8vw}
h1{font-size:36px}b{color:#ed258b}p{color:#a8bbd1;max-width:850px}.bar{height:5px;background:#26384c;width:320px;overflow:hidden;border-radius:4px}
.bar:after{content:'';display:block;background:#3bddbb;height:100%;width:30%;animation:move 1.6s infinite alternate}
@keyframes move{to{transform:translateX(230%)}}button{background:#21384a;color:white;border:1px solid #558378;padding:12px 20px;border-radius:8px;cursor:pointer}#details{font-size:14px}#error{color:#ffb0c9;white-space:pre-wrap}
</style><h1><b>A</b> ALEBRIJE SLICER</h1><p id="message">Preparando el taller…</p><div class="bar" id="bar"></div><p id="details">Iniciando comunicación con la aplicación</p><p id="error"></p><button id="logs" hidden>Ver registros de inicio</button><script>
let count=0,fails=0,stopped=false;
const message=document.getElementById('message'),details=document.getElementById('details'),error=document.getElementById('error');
document.getElementById('logs').onclick=()=>window.pywebview?.api.startup_logs();
async function poll(){
 if(stopped)return;
 /* 060: pywebview puede crear window.pywebview.api antes de añadir sus funciones; se espera a que estén */
 if(typeof window.pywebview?.api?.startup_status!=='function'){
  count++; if(count>120){message.textContent='No se pudo establecer la comunicación de inicio';error.textContent='Cierra la aplicación y revisa %LOCALAPPDATA%\\ImaquinaSlicer\\registros';document.getElementById('bar').hidden=true;stopped=true;return;}
 }else{
  try{
   const state=await Promise.race([window.pywebview.api.startup_status(),new Promise((_,reject)=>setTimeout(()=>reject(new Error('Sin respuesta del inicio')),4000))]);
   fails=0;message.textContent=state.message||'Preparando el taller';
   details.textContent='Tiempo: '+state.elapsed+' s'+(state.file?' · Archivo: '+state.file:'')+(state.bytes?' · Copiado: '+(state.bytes/1048576).toFixed(1)+' MB':'')+(state.totalPages?' · Base: '+state.pages+'/'+state.totalPages+' páginas':'');
   if(state.state==='ready'){stopped=true;window.location.replace(state.url);return;}
   if(state.state==='error'){stopped=true;error.textContent='Los datos originales se conservaron. Puedes cerrar esta ventana y consultar los registros.';document.getElementById('logs').hidden=false;document.getElementById('bar').hidden=true;return;}
  }catch(e){if(++fails<20){setTimeout(poll,500);return}stopped=true;message.textContent='El inicio dejó de responder';error.textContent=String(e);document.getElementById('logs').hidden=false;document.getElementById('bar').hidden=true;return;}
 }
 setTimeout(poll,500);
}
poll();
</script></html>'''


if __name__ == '__main__':
    main()
