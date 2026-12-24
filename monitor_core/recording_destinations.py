"""Per-print local video destinations. No printer commands or camera transports."""
import hashlib,json,os,string,threading,uuid,re,time
from pathlib import Path
LOCK=threading.RLock()

def context(b,pid):
 r=b.READINGS.get(pid,{})
 job=b.vision.current_job(b,pid);filename=r.get('filename') or ''
 key=hashlib.sha256(json.dumps([job,filename],ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
 return dict(key=key,job=job,filename=filename)

def registry(b):
 root=Path(b.DATA)/'videos';root.mkdir(parents=True,exist_ok=True)
 if root.is_symlink():raise ValueError('Directorio de video no válido')
 return root

def read_choices(b):
 p=registry(b)/'destinations.json'
 if not p.exists():return {}
 if p.is_symlink() or p.stat().st_size>2_000_000:raise ValueError('Configuración de grabación no válida')
 data=json.loads(p.read_text(encoding='utf-8'))
 if not isinstance(data,dict):raise ValueError('Configuración de grabación no válida')
 return data

def state(b,pid):
 current=context(b,pid)
 with LOCK:choice=read_choices(b).get(pid,{})
 path=choice.get('directory') if choice.get('contextKey')==current['key'] else None
 return dict(context=current,required=not bool(path),directory=path,lastDirectory=choice.get('directory'),storageComputer='monitor-host')

def directory(value):
 if not isinstance(value,str) or not value.strip() or len(value)>2048 or '\x00' in value:raise ValueError('Selecciona una carpeta válida en la PC del monitor')
 p=Path(value).expanduser()
 if not p.is_absolute() or not p.is_dir():raise ValueError('La carpeta no existe o no permite guardar grabaciones')
 return p.resolve()

def configure(b,pid,key,value):
 p=directory(value)
 # The only temporary write is a unique probe, never an existing user file.
 probe=p/('.imaquina-write-test-'+uuid.uuid4().hex)
 try:
  with probe.open('xb') as f:f.write(b'')
 except OSError as e:raise ValueError('La carpeta no existe o no permite guardar grabaciones') from e
 finally:probe.unlink(missing_ok=True)
 with LOCK:
  if key!=context(b,pid)['key']:raise ValueError('El trabajo cambió; vuelve a elegir la carpeta para la impresión actual')
  choices=read_choices(b);choices[pid]=dict(contextKey=key,directory=str(p));dest=registry(b)/'destinations.json';temp=dest.with_name('destinations-'+uuid.uuid4().hex+'.tmp')
  try:temp.write_text(json.dumps(choices,ensure_ascii=False),encoding='utf-8');temp.replace(dest)
  finally:temp.unlink(missing_ok=True)
 return state(b,pid)

def create_media_folder(b,pid,rid):
 cfg=state(b,pid)
 if cfg['required']:raise ValueError('Elige dónde guardar las grabaciones de esta impresión')
 parent=directory(cfg['directory']);name=(cfg['context']['filename'] or 'grabacion').replace('\\','/').rsplit('/',1)[-1].rsplit('.',1)[0];name=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',name)[:32].strip(' ._') or 'grabacion';path=parent/(name+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+rid)
 try:path.mkdir()
 except OSError as e:raise ValueError('La carpeta no existe o no permite guardar grabaciones') from e
 return path,cfg

def browse(value=None):
 path=directory(value) if value else Path.home().resolve()
 try:children=sorted([p for p in path.iterdir() if not p.name.startswith('.') and p.is_dir()],key=lambda p:p.name.casefold())
 except OSError as e:raise ValueError('No se pudo abrir la carpeta seleccionada') from e
 roots=[str(Path(letter+':/')) for letter in string.ascii_uppercase if os.name=='nt' and Path(letter+':/').exists()] if os.name=='nt' else ['/']
 return dict(path=str(path),parent=str(path.parent),folders=[dict(name=p.name,path=str(p)) for p in children[:300]],more=len(children)>300,roots=roots,storageComputer='monitor-host')

# Only the embedded Windows window can open this native dialog. Browsers use
# the explicit monitor-host directory browser, never an upload-directory picker.
from desktop_audio import DesktopAudioApi
class DesktopRecordingApi(DesktopAudioApi):
 def __init__(self,audio,bridge):super().__init__(audio);self._bridge=bridge
 def choose_video_folder(self,pid):
  import webview
  if not self._bridge.printer(pid):raise ValueError('Impresora no válida')
  cfg=state(self._bridge,pid);suggested=cfg.get('directory') or cfg.get('lastDirectory') or str(Path.home())
  selected=webview.windows[0].create_file_dialog(webview.FileDialog.FOLDER,directory=suggested,allow_multiple=False)
  return dict(path=str(selected[0]) if selected else None,contextKey=cfg['context']['key'])
