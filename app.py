# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Alebrije Slicer phase 0: new UI and slicer processes over immutable Monitor r19."""
import argparse
import hmac
import json
import mimetypes
import os
from pathlib import Path
import shutil
import socket
import time
import sqlite3
import sys
import threading
import urllib.parse
import uuid
import webbrowser

ROOT = Path(__file__).resolve().parent
VERSION = '0.1.0-integrado.73'
RELEASE = 'Alebrije 1.0'          # 066: versión de producto que ve el usuario (la de arriba es el sello de build/entrega)
# 065: sello de build visible. Instalado, ROOT es «versions\0.1.0-integrado.65-<hash>»: el hash del contenido
# cambia en cada build, así el usuario ve de un vistazo si la versión que corre es la recién instalada.
BUILD_ID = ROOT.name.split('-')[-1][:8] if '-' in ROOT.name else ''
TARGETS = [
    dict(id='ad5x', brand='Flashforge', model='AD5X', engine='flashforge', protocol='flashforge', port=8898, image='flashforge-ad5x.webp'),
    dict(id='c5p',brand='Flashforge',model='Creator 5 Pro',engine='flashforge',protocol='flashforge',port=8898,image='flashforge-creator-5-pro.webp'),
    dict(id='c5p-opencreator',brand='Flashforge',model='Creator 5 Pro',engine='orca',protocol='moonraker',port=7125,image='flashforge-creator-5-pro.webp'),
    dict(id='u1', brand='Snapmaker', model='U1', engine='snapmaker', protocol='moonraker', port=7125, image='snapmaker-u1.webp'),
    dict(id='ke', brand='Creality', model='Ender-3 V3 KE', engine='creality', protocol='creality', port=9999, image='creality-ender-3-v3-ke.webp'),
] + [dict(id='bambu-'+m.lower().replace(' ','-'), brand='Bambu Lab', model=m, engine='bambu', protocol='bambu', port=8883,
          image=('catalog-bambu-lab-'+m.lower().replace(' ','-')+'.webp') if m not in ('P3C', 'H3C') else '',
          validation='Sin prueba física; perfil de laminado pendiente') for m in ['A1 mini','A1','A2L','H2D','H2D Pro','H2S','H2C','P3C','H3C']]


def data_directory():
    default = Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'ImaquinaSlicer' / 'datos'
    return Path(os.environ.get('IMAQUINA_SLICER_DATA', str(default))).expanduser().resolve()


def import_monitor_data(destination, progress=None):
    from startup_recovery import ensure_import
    return ensure_import(destination, progress=progress)


WEB_MIME = {'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.webp':'image/webp','.png':'image/png','.svg':'image/svg+xml','.stl':'model/stl','.json':'application/json; charset=utf-8'}


AUTH_BOOTSTRAP = '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><title>Alebrije Slicer</title><style>body{background:#101822;color:#edf2f7;font:18px 'Segoe UI',sans-serif;padding:8vw}a,button{color:#3bddbb}button{background:#203346;border:1px solid #52677e;padding:12px;border-radius:8px}</style><h1>ALEBRIJE SLICER</h1><p id="message">Preparando la sesión local…</p><button id="retry" hidden onclick="window.location.reload()">Reintentar sesión</button><script>
(async()=>{
 const message=document.getElementById('message');
 for(let attempt=0;attempt<3;attempt++){
  try{
   const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),2500);
   let response;try{response=await fetch('/slicer-api/session',{credentials:'same-origin',cache:'no-store',signal:controller.signal});}finally{clearTimeout(timer);}
   if(response.ok){window.location.replace('/slicer');return;}
  }catch(error){}
  await new Promise(resolve=>setTimeout(resolve,250));
 }
 message.textContent='No se pudo establecer la sesión local. Pulsa Reintentar sesión o cierra y abre Alebrije Slicer desde su acceso directo.';
 document.getElementById('retry').hidden=false;
})();
</script></html>'''


SESSION_HELP = '''<!doctype html><html lang="es"><meta charset="utf-8"><title>Alebrije Slicer</title><style>body{background:#101822;color:#edf2f7;font:18px 'Segoe UI',sans-serif;padding:8vw}</style><h1>Sesión local pendiente</h1><p>Cierra y abre Alebrije Slicer desde su acceso directo para recuperar la sesión.</p><p>Los datos y las impresoras registradas se conservan.</p></html>'''


def make_handler(b, engines):
    def lang():
        import idiomas
        return idiomas.current(b.DATA)
    class Handler(b.Handler):
        def send_bytes(self, data, mime):
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(data)

        def send_file(self,path):
            self.send_response(200);self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(path.stat().st_size));self.send_header('Cache-Control','no-store');self.end_headers()
            with path.open('rb') as src:
                while chunk:=src.read(1024*1024):self.wfile.write(chunk)

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            if u.path == '/' and hmac.compare_digest(urllib.parse.parse_qs(u.query).get('access',[''])[0], b.TOKEN):
                # Commit a document on the local HTTP origin before navigating.
                # A redirect from the native/file splash can omit SameSite=Strict
                # cookies on its first cross-site redirect chain.
                page = AUTH_BOOTSTRAP.encode('utf-8')
                self.send_response(200)
                self.send_header('Content-Type','text/html; charset=utf-8')
                self.send_header('Content-Length',str(len(page)))
                self.send_header('Set-Cookie',f'imaquina_access={b.TOKEN}; HttpOnly; SameSite=Strict; Path=/')
                self.send_header('Referrer-Policy','no-referrer')
                self.send_header('Cache-Control','no-store')
                self.end_headers()
                self.wfile.write(page)
                return
            if u.path.startswith('/slicer-api/') or u.path in ('/slicer','/slicer/','/slicer/app.js','/slicer/ajustes.js','/slicer/taller.js','/slicer/costos.js','/slicer/mezclas.js','/slicer/mesas.js','/slicer/colores.js','/slicer/anadir.js','/slicer/corte.js','/slicer/gcode_ritmo.js','/slicer/seguimiento.js','/slicer/camara_fluida.js','/slicer/camara_fluida_worker.js','/slicer/archivo.js','/slicer/style.css','/slicer/model_viewer.js','/slicer/transform_core.js','/slicer/editor3d.js','/slicer/i18n.js','/slicer/setup.js','/slicer/calibracion.js','/slicer/barra.js','/slicer/tema.js','/slicer/tema.css','/slicer/estudio.css','/slicer/resaltado.css','/slicer/tema_monitor.css','/slicer/alebrije-logo.png','/slicer/idiomas.json','/slicer/aviso_legal.json','/translations.json','/slicer-api/status','/slicer-api/session') or u.path.startswith('/slicer-assets/'):
                if not self.authorized():
                    if u.path in ('/slicer','/slicer/'):
                        page = SESSION_HELP.encode('utf-8')
                        self.send_response(401)
                        self.send_header('Content-Type','text/html; charset=utf-8')
                        self.send_header('Content-Length',str(len(page)))
                        self.send_header('Cache-Control','no-store')
                        self.end_headers()
                        self.wfile.write(page)
                    else:
                        self.send_json(dict(error='La sesión local no está activa. Cierra y abre Alebrije Slicer desde su acceso directo.'),401)
                    return
                query=urllib.parse.parse_qs(u.query)
                if u.path=='/translations.json':  # 032: catálogo del Monitor + los textos que le faltaban
                    import idiomas
                    self.send_bytes(json.dumps(idiomas.monitor_translations(),ensure_ascii=False).encode('utf-8'),'application/json; charset=utf-8')
                    return
                if u.path=='/slicer-api/costs':  # 043: costo de cada impresión en vivo
                    import costos
                    self.send_json(costos.view(b,engines));return
                if u.path=='/slicer-api/costs-month':  # 044: acumulado del mes por máquina y del taller
                    import costos
                    try:self.send_json(costos.month(b,engines,query.get('month',[None])[0]))
                    except (ValueError,OSError) as error:self.send_json(dict(error=str(error)),400)
                    return
                if u.path=='/slicer-api/costs-history':  # 048: historial de impresiones de una máquina
                    import costos
                    try:self.send_json(costos.history(b,engines,query.get('printer',[''])[0],query.get('kind',['week'])[0],query.get('value',[None])[0]))
                    except (ValueError,OSError) as error:self.send_json(dict(error=str(error)),400)
                    return
                if u.path=='/slicer-api/fonts':  # 059: fuentes instaladas en Windows para «Añadir › Texto»
                    import texto_svg
                    self.send_json(dict(fonts=[dict(family=f['family'],style=f['style']) for f in texto_svg.fonts()]));return
                if u.path=='/slicer-api/machine-live':  # 059: estado en vivo de la máquina para la animación del G-code
                    import salud_conexion
                    self.send_json(dict(machines=salud_conexion.live()));return
                if u.path in ('/slicer-api/spools','/slicer-api/spools-live','/slicer-api/notices','/slicer-api/notice-photo','/slicer-api/guard-photo','/slicer-api/phone'):  # 036: bobinas y avisos
                    import bobinas, avisos
                    if u.path=='/slicer-api/spools':
                        try:bobinas.sync(b,engines)
                        except Exception:pass
                        view=bobinas.open_store(b.DATA).view()
                        # 058: el consumo muestra el archivo del usuario, no «Imaquina_<id>.gcode» (como Costos desde la 050).
                        try:
                            import costos;titles=costos._titles(engines)
                            for row in view.get('ledger') or []:
                                shown=costos._shown(row.get('name'),titles)
                                if shown!=row.get('name'):row['title']=shown
                        except Exception:pass
                        self.send_json(view);return
                    if u.path=='/slicer-api/spools-live':  # 039: lo que se lleva gastado en la impresión de ahora
                        import consumo_vivo
                        self.send_json(dict(ok=True,live=consumo_vivo.view(b,engines)));return
                    if u.path=='/slicer-api/phone':self.send_json(avisos.CONFIG.public());return
                    if u.path=='/slicer-api/notices':
                        since=query.get('since',['0'])[0];import alerta_ia;self.send_json(dict(avisos.recent(int(since) if since.isdigit() else 0),asks=bobinas.open_store(b.DATA).asks(),alarms=alerta_ia.pending(b),health=__import__('salud_conexion').view(b)));return
                    if u.path=='/slicer-api/guard-photo':  # 040: la captura de la alerta, con el sitio señalado
                        import alerta_ia
                        image=alerta_ia.store(b).photo(query.get('id',[''])[0])
                    else:image=avisos.photo(query.get('id',[''])[0])
                    if image is None:self.send_json(dict(error='No encontrado'),404)
                    else:self.send_bytes(image,'image/jpeg')
                    return
                if u.path=='/slicer-api/setup':
                    import setup_wizard
                    self.send_json(setup_wizard.status(b.DATA));return
                if u.path=='/slicer-api/project-download':  # 044: copia del archivo creado con «Guardar como»
                    try:
                        target=Path(query.get('path',[''])[0]).resolve();root=(engines.directory/'proyectos').resolve()
                        if not target.is_relative_to(root) or target.suffix.lower()!='.3mf' or not target.is_file():raise ValueError('Archivo no disponible')
                        body=target.read_bytes();self.send_response(200);self.send_header('Content-Type','application/vnd.ms-package.3dmanufacturing-3dmodel+xml')
                        self.send_header('Content-Disposition',"attachment; filename*=UTF-8''"+urllib.parse.quote(target.name));self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
                    except (ValueError,OSError) as error:self.send_json(dict(error=str(error)),400)
                    return
                if u.path=='/slicer-api/workspace':
                    try:
                        import project_workspace
                        printer=b.printer(query.get('printer',[''])[0])
                        if not printer:raise ValueError('Selecciona una impresora registrada')
                        self.send_json(dict(ok=True,workspace=project_workspace.read(engines,printer,query.get('project',[''])[0],fresh=query.get('fresh',[''])[0]=='1',bed=query.get('bed',['1'])[0])))
                    except (ValueError,OSError) as error:self.send_json(dict(error=str(error)),400)
                    return

                if u.path in ('/slicer-api/preview-start','/slicer-api/preview-operation','/slicer-api/preview-data','/slicer-api/preview-cancel'):
                    try:
                        store=engines.preview_store
                        if u.path=='/slicer-api/preview-start':result=store.start(query.get('job',[''])[0],query.get('project',[''])[0],query.get('printer',[''])[0],query.get('plate',['1'])[0])
                        elif u.path=='/slicer-api/preview-operation':result=store.operation(query.get('id',[''])[0])
                        elif u.path=='/slicer-api/preview-cancel':result=store.cancel(query.get('id',[''])[0])
                        else:self.send_file(store.binary(query.get('id',[''])[0]));return
                        self.send_json(result)
                    except (ValueError,OSError,KeyError,TypeError) as e:self.send_json(dict(error=str(e)),400)
                    return
                if u.path in ('/slicer-api/geometry','/slicer-api/profiles','/slicer-api/layers','/slicer-api/artifact','/slicer-api/operation','/slicer-api/profile-editor','/slicer-api/scene','/slicer-api/palette','/slicer-api/layout-settings'):
                    try:
                        if u.path=='/slicer-api/palette':
                            from printer_palette import read
                            printer=b.printer(query.get('printer',[''])[0])
                            if not printer:raise ValueError('Impresora no válida')
                            palette=read(b,printer)
                            try:  # 058: la bobina que la persona confirmó en «¿Es esta la bobina?» manda hasta el siguiente cambio
                                import bobinas;palette=bobinas.with_told(palette,bobinas.open_store(b.DATA).told(printer['id']))
                            except Exception:pass
                            with engines.lock:
                                if not hasattr(engines,'palettes'):engines.palettes={}
                                engines.palettes[printer['id']]=palette
                            self.send_json(palette);return
                        if u.path=='/slicer-api/scene':
                            path=engines.scene_file(query.get('project',[''])[0]);self.send_file(path);return
                        if u.path=='/slicer-api/operation':result=engines.operation(query.get('id',[''])[0])
                        elif u.path=='/slicer-api/profile-editor':result=engines.catalog.editor(query.get('id',[''])[0],query.get('kind',[''])[0],lang())
                        elif u.path=='/slicer-api/geometry':result=engines.geometry(query.get('project',[''])[0])
                        elif u.path=='/slicer-api/layout-settings':result=engines.layout_settings(query.get('model',[''])[0],query.get('machine',[''])[0],query.get('process',[''])[0],query.get('project',[None])[0] or None,query.get('keep',['0'])[0]=='1',query.get('printer',[None])[0],lang(),query.get('once',[''])[0])
                        elif u.path=='/slicer-api/profiles':result=engines.options(query.get('model',[''])[0],query.get('machine',[None])[0],query.get('printer',[None])[0],lang())
                        elif u.path=='/slicer-api/layers':result=engines.layers(query.get('job',[''])[0],query.get('project',[None])[0],query.get('printer',[None])[0],query.get('plate',[None])[0])
                        else:
                            path=engines.artifact(query.get('job',[''])[0],query.get('kind',['output'])[0])
                            self.send_file(path);return
                        self.send_json(result)
                    except (ValueError,OSError,KeyError,TypeError) as e:self.send_json(dict(error=str(e)),400)
                    return
                if u.path == '/slicer-api/session':
                    self.send_json(dict(ok=True));return
                if u.path == '/slicer-api/status':
                    from print_transport import reconcile
                    reconcile(engines,b)
                    # 062: la lista de proyectos recientes se lee del disco como mucho cada 3 s (antes, en cada consulta de estado,
                    # cada 1,5 s y por cada ventana: con muchos proyectos y un 3MF grande abriéndose, el servicio se saturaba).
                    cache = getattr(engines, '_recent_projects', None)
                    if cache and time.time() - cache[0] < 3:
                        recent = cache[1]
                    else:
                        recent = []
                        for path in sorted((engines.directory / 'proyectos').glob('*/proyecto.json'),key=lambda p:p.stat().st_mtime,reverse=True)[:20]:
                            try:
                                recent.append(json.loads(path.read_text(encoding='utf-8')))
                            except (ValueError,OSError):
                                continue
                        engines._recent_projects = (time.time(), recent)
                    self.send_json(dict(ok=True,version=VERSION,release=RELEASE,build=BUILD_ID,targets=TARGETS,projects=recent,**engines.snapshot()))
                    return
                static = {'/slicer':'index.html','/slicer/':'index.html','/slicer/app.js':'app.js','/slicer/ajustes.js':'ajustes.js','/slicer/taller.js':'taller.js','/slicer/colores.js':'colores.js','/slicer/anadir.js':'anadir.js','/slicer/costos.js':'costos.js','/slicer/mezclas.js':'mezclas.js','/slicer/mesas.js':'mesas.js','/slicer/corte.js':'corte.js','/slicer/gcode_ritmo.js':'gcode_ritmo.js','/slicer/seguimiento.js':'seguimiento.js','/slicer/camara_fluida.js':'camara_fluida.js','/slicer/camara_fluida_worker.js':'camara_fluida_worker.js','/slicer/archivo.js':'archivo.js','/slicer/style.css':'style.css','/slicer/model_viewer.js':'model_viewer.js','/slicer/transform_core.js':'transform_core.js','/slicer/editor3d.js':'editor3d.js','/slicer/i18n.js':'i18n.js','/slicer/setup.js':'setup.js','/slicer/calibracion.js':'calibracion.js','/slicer/barra.js':'barra.js','/slicer/tema.js':'tema.js','/slicer/tema.css':'tema.css','/slicer/estudio.css':'estudio.css','/slicer/alebrije-logo.png':'alebrije-logo.png','/slicer/resaltado.css':'resaltado.css','/slicer/tema_monitor.css':'tema_monitor.css','/slicer/idiomas.json':'idiomas.json','/slicer/aviso_legal.json':'aviso_legal.json'}
                if u.path in static:
                    p = ROOT / 'web' / static[u.path]
                else:
                    name = u.path.removeprefix('/slicer-assets/')
                    if Path(name).name != name or not name.endswith(('.webp','.png','.svg','.stl')):
                        self.send_json(dict(error='No encontrado'),404)
                        return
                    if name.endswith('.stl'):  # 030: modelo 3D de la cama (forma real de la placa)
                        import profile_catalog
                        p = profile_catalog.bed_model_file(name.removeprefix('bedmodel_').removesuffix('.stl')) if name.startswith('bedmodel_') else None
                        if p is None:
                            self.send_json(dict(error='No encontrado'),404)
                            return
                    else:
                        p = ROOT / 'bed_assets' / name[4:] if name.startswith('bed_') else ROOT / 'monitor_core' / 'assets' / 'printers' / name
                if not p.is_file():
                    self.send_json(dict(error='No encontrado'),404)
                    return
                if p.name == 'index.html':  # 032: la interfaz se abre ya en el idioma elegido
                    import idiomas
                    self.send_bytes(p.read_text(encoding='utf-8').replace('<html lang="es">','<html lang="'+idiomas.current(b.DATA)+'">',1).encode('utf-8'),WEB_MIME['.html'])
                    return
                self.send_bytes(p.read_bytes(), WEB_MIME.get(p.suffix.lower(), 'application/octet-stream'))
                return
            # Authenticated legacy index remains available inside the Monitor section.
            return super().do_GET()

        def do_POST(self):
            route = urllib.parse.urlsplit(self.path).path
            if not route.startswith('/slicer-api/'):
                return super().do_POST()
            if not self.authorized():
                self.send_json(dict(error='Acceso no autorizado'),401)
                return
            if self.headers.get('Origin') not in (None,'http://'+self.headers.get('Host','')):
                self.send_json(dict(error='Origen no permitido'),403)
                return
            try:
                length = int(self.headers.get('Content-Length','0'))
                if route == '/slicer-api/svg-part':  # 059: «Añadir › SVG…»: el dibujo se convierte en una malla (texto_svg.py)
                    if not 0 < length <= 5*1024*1024:raise ValueError('El SVG debe pesar menos de 5 MB')
                    self.connection.settimeout(30)
                    data = self.rfile.read(length)
                    opts = json.loads(urllib.parse.unquote(self.headers.get('X-Imaquina-Options','{}')) or '{}')
                    import texto_svg
                    self.send_json(texto_svg.svg_part(data,opts if isinstance(opts,dict) else {},engines.directory / 'proyectos' / 'piezas'));return
                if route == '/slicer-api/project':
                    if length<=0:raise ValueError('Selecciona un archivo que contenga datos')
                    name = urllib.parse.unquote(self.headers.get('X-Filename','modelo.stl'))
                    name = Path(name.replace('\\','/')).name
                    if Path(name).suffix.lower() not in ('.stl','.3mf','.obj'):
                        raise ValueError('Usa STL, 3MF u OBJ')
                    part_file = self.headers.get('X-Imaquina-Part') == '1'  # 058: «Añadir pieza › Cargar archivo…» (no va a Recientes)
                    folder = engines.directory / 'proyectos' / ('piezas' if part_file else '') / uuid.uuid4().hex
                    folder.mkdir(parents=True)
                    path = folder / name
                    try:
                        self.connection.settimeout(30)
                        remaining = length
                        with path.open('wb') as out:
                            while remaining:
                                chunk = self.rfile.read(min(1024*1024,remaining))
                                if not chunk:
                                    raise ValueError('Transferencia incompleta')
                                out.write(chunk)
                                remaining -= len(chunk)
                        if part_file:
                            engines.model(path)      # que se pueda leer; si no, se borra y se avisa
                            self.send_json(dict(ok=True,path=str(path),name=name));return
                        from engines import inspect_project
                        project = inspect_project(path)
                        self.send_json(engines.import_project(path,project))
                    except Exception:
                        shutil.rmtree(folder,ignore_errors=True)
                        raise
                    return
                if not 0 < length <= 100000:
                    raise ValueError('Solicitud demasiado grande')
                if 'application/json' not in self.headers.get('Content-Type',''):
                    raise ValueError('Se requiere JSON')
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload,dict):
                    raise ValueError('Solicitud no válida')
                printers = b.printers()
                if route == '/slicer-api/frontend-report':
                    report = dict(message=str(payload.get('message',''))[:2000],phase=str(payload.get('phase',''))[:80])
                    folder = b.DATA.parent / 'registros'
                    folder.mkdir(parents=True,exist_ok=True)
                    if report['phase']=='tiempos':  # 061: tiempos de la interfaz (cambio de máquina, de pantalla), los 200 últimos
                        target = folder / 'tiempos-interfaz.json'
                        try: rows = json.loads(target.read_text(encoding='utf-8'))
                        except (OSError,ValueError): rows = []
                        rows = (rows if isinstance(rows,list) else [])[-199:] + [dict(at=__import__('time').strftime('%Y-%m-%d %H:%M:%S'),**{k:v for k,v in (payload.get('data') or {}).items() if isinstance(k,str) and isinstance(v,(int,float,str)) and len(str(v))<200})]
                        target.write_text(json.dumps(rows,ensure_ascii=False,indent=0),encoding='utf-8')
                    else:
                        (folder / 'interfaz-web.json').write_text(json.dumps(report,ensure_ascii=False),encoding='utf-8')
                    result = dict(ok=True)
                elif route=='/slicer-api/pauses':
                    from job_pauses import apply
                    result=apply(engines,payload.get('job'),payload.get('layers'))
                elif route=='/slicer-api/accessories':  # 063: accesorios de la impresora (render Z)
                    import accesorios
                    printer=next((p for p in printers if p['id']==payload.get('printer')),None)
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    if payload.get('action')=='save':accesorios.save(engines.directory,printer,payload.get('value'))
                    result=dict(ok=True,**accesorios.view(engines.directory,printer))
                elif route in ('/slicer-api/prepare','/slicer-api/slice-prepared','/slicer-api/send','/slicer-api/prepare-start','/slicer-api/profile-save','/slicer-api/machine-settings'):
                    printer=next((p for p in printers if p['id']==payload.get('printer')),None)
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    if route=='/slicer-api/prepare-start':result=engines.start_operation(printer,payload,payload.get('operation','slice'))
                    elif route=='/slicer-api/machine-settings':result=engines.machine_editor(printer,payload,lang())
                    elif route=='/slicer-api/profile-save':result=engines.save_profile(printer,payload)
                    elif route=='/slicer-api/prepare':result=engines.prepare(printer,payload)
                    elif route=='/slicer-api/slice-prepared':result=engines.slice_prepared(printer,payload.get('prepared'))
                    else:
                        from print_transport import send_job
                        if engines.jobs.get(payload.get('job'),{}).get('schemaVersion') not in (13,14,15,17):raise ValueError('Vuelve a laminar con esta revisión antes de enviar el archivo.')
                        result=send_job(engines,b,printer,payload)
                elif route == '/slicer-api/text-part':  # 059: «Añadir › Texto» (texto_svg.py)
                    import texto_svg
                    result = texto_svg.text_part(payload, engines.directory / 'proyectos' / 'piezas')
                elif route == '/slicer-api/svg-part-again':  # 059: cambiar medidas de un SVG ya añadido
                    import texto_svg
                    result = texto_svg.svg_again(payload, engines.directory / 'proyectos' / 'piezas')
                elif route == '/slicer-api/setup':
                    import setup_wizard
                    result=setup_wizard.action(b.DATA,payload);b.notify()
                elif route == '/slicer-api/print-options':  # 039: casillas de la ventana de envío
                    import impresion_opciones
                    printer=b.printer(payload.get('printer'))
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    result=impresion_opciones.ask(b,printer)
                elif route == '/slicer-api/spools':
                    import bobinas
                    result=bobinas.action(b,engines,payload)
                elif route == '/slicer-api/costs':  # 043: costos de cada máquina
                    import costos
                    result=costos.save(b,payload)
                elif route == '/slicer-api/guard':  # 040: respuesta a una alerta de la vigilancia
                    import alerta_ia
                    result=alerta_ia.answer(b,payload.get('id'),payload.get('answer'))
                elif route == '/slicer-api/phone':
                    import avisos
                    result=avisos.action(b,payload)
                elif route == '/slicer-api/import-into':  # 044: «Importar» piezas de otro archivo al proyecto abierto
                    import importar
                    printer=b.printer(payload.get('printer'))
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    result=importar.merge(engines,printer,payload)
                elif route == '/slicer-api/save-as':
                    import guardar_como
                    printer=b.printer(payload.get('printer'))
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    result=guardar_como.save(engines,printer,payload)
                elif route == '/slicer-api/workspace':
                    import project_workspace
                    printer=b.printer(payload.get('printer'))
                    if not printer:raise ValueError('Selecciona una impresora registrada')
                    result=project_workspace.write(engines,printer,payload)
                # 028: sin sección Laminadores (rutas configure/detect/open/slice retiradas); el motor incluido se detecta al arrancar.
                else:
                    self.send_json(dict(error='Ruta no encontrada'),404)
                    return
                self.send_json(result)
            except (ValueError, OSError, KeyError, TypeError) as e:
                self.send_json(dict(error=str(e)),400)
    return Handler


def start_service(port=8765, no_workers=False, progress=None):
    args = argparse.Namespace(port=port, no_workers=no_workers, progress=progress)
    return _start_service(args)


def _start_service(args):
    # Reserve the same Monitor port before importing data or starting device workers.
    reservation = socket.socket()
    if os.name == 'nt':
        reservation.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
    try:
        reservation.bind(('127.0.0.1',args.port))
    except OSError:
        raise SystemExit('Cierra Imaquina Monitor/Print antes de abrir esta fase integrada. El puerto está ocupado.')
    try:
        data = data_directory()
        report = args.progress or (lambda **fields: None)
        report(stage="import", message="Recuperando registros locales")
        import_monitor_data(data, progress=report)
        report(stage="backend", message="Cargando el motor del Monitor")
        os.environ['IMAQUINA_DATA_DIR'] = str(data)
        sys.path.insert(0,str(ROOT / 'monitor_core'))
        import bridge as b
        import geometria_rapida
        geometria_rapida.install(b)  # 041: el G-code se lee una vez y fuera del servicio; redes con un núcleo
        import salud_conexion
        salud_conexion.install(b,not args.no_workers)  # 042: salud de la conexión y una sola consulta de estado en la U1
        import u1_camera
        u1_camera.install()  # 033: la cámara de la U1, como en Fluidd
        import bed_calibration
        bed_calibration.install()  # 034: esquinas en el borde de la imagen o fuera de ella
        import calibration_preview
        calibration_preview.install()  # 035: la pieza real, semitransparente, en la calibración
        import avisos
        avisos.install(b,not args.no_workers)  # 036: avisos en el programa y en el celular
        import failure_guard
        failure_guard.install(b,not args.no_workers)  # 036: vigilancia que no depende de ver las esquinas de la cama
        import impresion_opciones
        impresion_opciones.install(b,not args.no_workers)  # 039: timelapse grabado por el programa
        import printer_recognition
        printer_recognition.install(b)  # 034: reconoce las impresoras registradas aunque cambien de dirección
        import moonraker_identity
        moonraker_identity.install()  # 065: completa el modelo de una Moonraker que no lo declara (p. ej. U1), para todas las marcas
        from workflow import Workflow as Engines
        report(stage="engines", message="Preparando la configuración de laminadores")
        engines = Engines(data / 'slicer', auto_detect=False)
        b.TOKEN = b.desktop_token()
        b.vision.PORT = args.port
        # Use the already-reserved socket; no bind race and no double connection process.
        server = b.ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(b,engines),bind_and_activate=False)
        server.socket.close()
        server.socket = reservation
        server.server_address = reservation.getsockname()
        server.server_port = server.server_address[1]
        server.server_name = 'localhost'
        server.server_activate()
        if not args.no_workers:
            import bobinas
            bobinas.install(b,engines)  # 036: consumo de cada bobina
            import costos
            costos.install(b,engines)  # 044: costo de cada impresión al terminar
            from printer_palette import install_live_palette
            install_live_palette(b,engines)
            bobinas.install_bambu()  # 038: marca y tipo que informa el AMS
            threading.Thread(target=b.loop_thread,daemon=True).start()
        threading.Thread(target=server.serve_forever,daemon=True).start()
        report(stage="service", message="Servicio local disponible")
        service = LocalService(b, engines, server, args.no_workers)
        threading.Thread(target=engines.detect, daemon=True).start()
        return service
    except BaseException:
        reservation.close()
        raise


class LocalService:
    def __init__(self, bridge, engines, server, no_workers):
        self.bridge = bridge
        self.engines = engines
        self.server = server
        self.no_workers = no_workers
        self._closed = False
        self.url = f'http://127.0.0.1:{server.server_port}/?access={bridge.TOKEN}'

    def close(self):
        if self._closed:
            return
        self._closed = True
        if hasattr(self.engines,'palette_stop'):self.engines.palette_stop.set()
        self.server.shutdown()
        self.server.server_close()
        if not self.no_workers:
            for module in ('video_recording', 'lan_reception'):
                try:
                    __import__(module).shutdown(self.bridge)
                except Exception:
                    pass
            self.bridge.LOOP.call_soon_threadsafe(self.bridge.LOOP.stop)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--no-workers', action='store_true')
    args = parser.parse_args()
    service = start_service(args.port, args.no_workers)
    print(f'Alebrije Slicer {VERSION} · puerto {args.port}', flush=True)
    print('Servicio local iniciado. Ctrl+C para cerrar.', flush=True)
    if not args.no_browser:
        webbrowser.open(service.url)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    finally:
        service.close()


if __name__ == '__main__':
    main()
