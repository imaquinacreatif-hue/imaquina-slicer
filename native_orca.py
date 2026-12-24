"""Host the unmodified Orca editor as a Windows child window.

Only a process launched for a validated prepared project may be hosted. No global
window-title matching, termination, simulated keystrokes or source-file rewrites.
The editor keeps its own message loop, toolbars, menus and OpenGL viewport.
"""
import ctypes,hashlib,json,logging,math,os,shutil,subprocess,threading,time,uuid
from pathlib import Path

def editor_rect(payload,client):
    """CSS viewport coordinates -> host client pixels, including display scaling."""
    keys=('x','y','width','height','viewportWidth','viewportHeight')
    if not isinstance(payload,dict) or any(type(payload.get(k)) not in (float,int) or not math.isfinite(payload[k]) for k in keys):raise ValueError('Rectángulo del editor no válido')
    if payload['viewportWidth']<=0 or payload['viewportHeight']<=0:raise ValueError('Viewport no válido')
    sx=client[0]/payload['viewportWidth'];sy=client[1]/payload['viewportHeight']
    left=max(0,round(payload['x']*sx));top=max(0,round(payload['y']*sy))
    right=min(client[0],round((payload['x']+max(0,payload['width']))*sx));bottom=min(client[1],round((payload['y']+max(0,payload['height']))*sy))
    return left,top,max(0,right-left),max(0,bottom-top)

class WindowsChild:
    def __init__(self):
        if os.name!='nt':raise RuntimeError('El editor integrado requiere la aplicación Windows')
        from ctypes import wintypes as W
        self.W=W;self.api=ctypes.WinDLL('user32',use_last_error=True);u=self.api
        specs={'GetWindowThreadProcessId':([W.HWND,ctypes.POINTER(W.DWORD)],W.DWORD),'GetWindowLongPtrW':([W.HWND,ctypes.c_int],ctypes.c_ssize_t),'SetWindowLongPtrW':([W.HWND,ctypes.c_int,ctypes.c_ssize_t],ctypes.c_ssize_t),'SetParent':([W.HWND,W.HWND],W.HWND),'GetParent':([W.HWND],W.HWND),'GetClientRect':([W.HWND,ctypes.POINTER(W.RECT)],W.BOOL),'GetWindowRect':([W.HWND,ctypes.POINTER(W.RECT)],W.BOOL),'IsWindow':([W.HWND],W.BOOL),'GetWindowTextW':([W.HWND,W.LPWSTR,ctypes.c_int],ctypes.c_int),'GetClassNameW':([W.HWND,W.LPWSTR,ctypes.c_int],ctypes.c_int),'ShowWindow':([W.HWND,ctypes.c_int],W.BOOL),'PostMessageW':([W.HWND,W.UINT,W.WPARAM,W.LPARAM],W.BOOL),'SetWindowPos':([W.HWND,W.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,W.UINT],W.BOOL)}
        for name,(args,result) in specs.items():f=getattr(u,name);f.argtypes=args;f.restype=result
        self.callback=ctypes.WINFUNCTYPE(W.BOOL,W.HWND,W.LPARAM);u.EnumWindows.argtypes=[self.callback,W.LPARAM];u.EnumWindows.restype=W.BOOL
    def pid(self,hwnd):
        value=self.W.DWORD();self.api.GetWindowThreadProcessId(hwnd,ctypes.byref(value));return value.value
    def main_window(self,pid):
        matches=[]
        @self.callback
        def visit(hwnd,_):
            if self.pid(hwnd)!=pid:return True
            title=ctypes.create_unicode_buffer(1024);kind=ctypes.create_unicode_buffer(256);r=self.W.RECT();self.api.GetWindowTextW(hwnd,title,1024);self.api.GetClassNameW(hwnd,kind,256);self.api.GetWindowRect(hwnd,ctypes.byref(r))
            if 'orca' in title.value.lower() and kind.value.startswith('wxWindow') and r.right-r.left>=500 and r.bottom-r.top>=350 and self.api.GetWindowLongPtrW(hwnd,-16)&0x00C00000:matches.append((int(hwnd),(r.right-r.left)*(r.bottom-r.top)))
            return True
        self.api.EnumWindows(visit,0);return max(matches,key=lambda x:x[1])[0] if matches else None
    def client(self,hwnd):
        r=self.W.RECT()
        if not self.api.GetClientRect(hwnd,ctypes.byref(r)):raise ctypes.WinError(ctypes.get_last_error())
        return r.right-r.left,r.bottom-r.top
    def attach(self,hwnd,parent,pid):
        if not self.api.IsWindow(parent) or self.pid(hwnd)!=pid:raise RuntimeError('La ventana no pertenece al proceso de Orca iniciado por Imaquina')
        original=self.api.GetWindowLongPtrW(hwnd,-16);extended=self.api.GetWindowLongPtrW(hwnd,-20)
        previous_parent=self.api.GetParent(hwnd)
        self.api.ShowWindow(hwnd,0)
        try:
            ctypes.set_last_error(0);self.api.SetParent(hwnd,parent)
            if ctypes.get_last_error() or self.api.GetParent(hwnd)!=parent:raise RuntimeError('Windows no permitió integrar la ventana de Orca (DPI o permisos)')
            # Retain menus and client content; remove only the outer OS frame.
            for index,value in [(-16,(original&~(0x80000000|0x00C00000|0x00040000|0x00080000|0x00020000|0x00010000))|0x40000000|0x04000000),(-20,extended&~0x00040000)]:
                ctypes.set_last_error(0);self.api.SetWindowLongPtrW(hwnd,index,value)
                if ctypes.get_last_error():raise ctypes.WinError(ctypes.get_last_error())
            if not self.api.SetWindowPos(hwnd,0,0,0,0,0,0x0020|0x0010|0x0001|0x0002):raise ctypes.WinError(ctypes.get_last_error())
            return original,extended
        except Exception:
            self.api.SetParent(hwnd,previous_parent);self.api.SetWindowLongPtrW(hwnd,-16,original);self.api.SetWindowLongPtrW(hwnd,-20,extended);self.api.ShowWindow(hwnd,5)
            raise
    def layout(self,hwnd,parent,rect,visible):
        x,y,w,h=editor_rect(rect,self.client(parent))
        if not self.api.IsWindow(hwnd):raise RuntimeError('Se cerró el editor de Orca')
        if visible and w>100 and h>100:
            if not self.api.SetWindowPos(hwnd,0,x,y,w,h,0x0010|0x0040):raise ctypes.WinError(ctypes.get_last_error())
        else:self.api.ShowWindow(hwnd,0)
    def detach(self,hwnd,styles):
        if not self.api.IsWindow(hwnd):return
        self.api.ShowWindow(hwnd,0);self.api.SetParent(hwnd,None);self.api.SetWindowLongPtrW(hwnd,-16,styles[0]);self.api.SetWindowLongPtrW(hwnd,-20,styles[1]);self.api.SetWindowPos(hwnd,0,70,70,1200,800,0x0020|0x0004|0x0040)
    def close(self,hwnd):self.api.ShowWindow(hwnd,5);self.api.PostMessageW(hwnd,0x0010,0,0) # Orca owns save/cancel dialogs.

class OrcaEditor:
    def __init__(self,engines,parent,platform=None,launch=None):
        self.engines=engines;self.parent=parent;self.platform=platform;self.launch=launch or subprocess.Popen;self.lock=threading.RLock();self.process=None;self.hwnd=None;self.styles=None;self.path=None;self.rect=None;self.visible=False;self.state='closed';self.message='Editor cerrado';self.printer=None;self.stop=threading.Event();self.detached=False;self.source_sha=None
    def status(self):
        with self.lock:
            if self.process and self.process.poll() is not None:self.state='closed';self.hwnd=None;self.message='Orca se cerró; puedes abrir otro proyecto con el panel'
            return dict(ok=self.state!='failed',state=self.state,message=self.message,embedded=self.state=='ready',pid=self.process.pid if self.process and self.process.poll() is None else None,printer=self.printer,sourceSha256=self.source_sha)
    def start(self,prepared,printer):
        with self.lock:
            if self.process and self.process.poll() is None:raise ValueError('Ya hay un editor abierto. Guarda y ciérralo en Orca antes de aplicar otro proyecto; sus cambios no se sobrescribirán.')
            item=self.engines.prepared_file(prepared,printer)
            if item['report'].get('scope')!='workspace':raise ValueError('Prepara el proyecto completo para el editor')
            folder=self.engines.directory/'editor'/uuid.uuid4().hex;folder.mkdir(parents=True)
            self.path=folder/'Proyecto_Imaquina.3mf';shutil.copyfile(item['path'],self.path)
            config=self.engines.directory/'editor-config';config.mkdir(exist_ok=True)
            preference=config/'OrcaSlicer.conf'
            if not preference.exists():
                # Official JSON AppConfig format; absence of checksum is accepted
                # by Orca as a user-created configuration (AppConfig.cpp).
                preference.write_text(json.dumps(dict(app=dict(single_instance=False,language='es_ES',stealth_mode=True,sync_user_preset=False,sync_system_preset=False,show_hints=False))),encoding='utf8')
            self.platform=self.platform or WindowsChild()
            # Isolated editor config; never reuse another process's window or user config.
            args=[str(self.engines.executable('orca')),'--datadir',str(config),str(self.path)]
            self.process=self.launch(args,shell=False,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.source_sha=item['report'].get('sourceSha256');self.printer=printer;self.state='starting';self.message='Iniciando el editor completo de Orca…';self.stop.clear();self.detached=False
            threading.Thread(target=self._attach,name='Imaquina-Orca-editor',daemon=True).start()
            return self.status()
    def _attach(self):
        try:
            deadline=time.monotonic()+120
            while time.monotonic()<deadline and not self.stop.wait(.2):
                if self.process.poll() is not None:raise RuntimeError('Orca terminó antes de mostrar su editor. Revisa el diagnóstico de inicio.')
                hwnd=self.platform.main_window(self.process.pid)
                if not hwnd:continue
                with self.lock:
                    if self.stop.is_set():return
                    self.hwnd=hwnd;self.styles=self.platform.attach(hwnd,self.parent(),self.process.pid);self.state='ready';self.message='Editor nativo de Orca integrado'
                    if self.rect:self.platform.layout(hwnd,self.parent(),self.rect,self.visible)
                return
            if not self.stop.is_set():raise RuntimeError('No se encontró la ventana de Orca en 120 s. Completa su configuración inicial si aparece y revisa los registros.')
        except Exception as e:
            logging.exception('Fallo al integrar editor Orca')
            with self.lock:
                self.state='failed';self.message=str(e)
                if self.hwnd and self.styles:self.platform.detach(self.hwnd,self.styles);self.hwnd=None;self.detached=True
    def layout(self,payload):
        with self.lock:
            editor_rect(payload,(1000,1000)) # Reject malformed input even while launching.
            self.rect=dict(payload);self.visible=payload.get('visible') is True
            if self.hwnd and self.state=='ready':
                try:self.platform.layout(self.hwnd,self.parent(),payload,self.visible)
                except Exception as e:
                    logging.exception('Fallo al ajustar la ventana nativa de Orca')
                    self.state='failed';self.message=str(e)
                    if self.styles:self.platform.detach(self.hwnd,self.styles)
                    self.hwnd=None;self.detached=True
            return self.status()
    def request_close(self):
        with self.lock:
            if self.hwnd:self.platform.close(self.hwnd)
            return dict(ok=True,message='Guarda o cancela en el diálogo de Orca. El proceso no se forzará a cerrar.')
    def import_saved(self):
        with self.lock:
            if not self.path or not self.path.is_file():raise ValueError('No hay proyecto del editor para leer')
            from engines import inspect_project
            # Copy first: the renderer never follows a file concurrently being saved.
            folder=self.engines.directory/'proyectos'/uuid.uuid4().hex;folder.mkdir(parents=True);target=folder/'Proyecto_Editado_Orca.3mf'
            before=self.path.stat();shutil.copyfile(self.path,target);after=self.path.stat()
            if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size):shutil.rmtree(folder);raise ValueError('Orca está guardando. Espera a que termine y vuelve a leer.')
            try:info=inspect_project(target)
            except Exception:shutil.rmtree(folder);raise
            self.source_sha=info['sha256'];return self.engines.import_project(target,info)
    def release(self):
        # Preserve potentially unsaved native edits when the Imaquina window closes.
        self.stop.set()
        with self.lock:
            if self.hwnd and self.styles:self.platform.detach(self.hwnd,self.styles);self.hwnd=None;self.detached=True
