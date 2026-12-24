"""Bounded, read-only local slicer discovery; never uploads or executes toolpaths."""
import os,time,zipfile,hashlib
from pathlib import Path
LIMIT=__import__('gcode_limits').MAX_GCODE_BYTES
STATUS={}

def roots(p):
 result=[]
 if p.get('gcodeFolder'):result.append(Path(p['gcodeFolder']).expanduser())
 # Candidate locations only; actual slicer cache layouts vary by installation.
 for variable in ('APPDATA','LOCALAPPDATA','TEMP'):
  base=Path(os.environ[variable]) if os.environ.get(variable) else None
  if not base or not base.is_dir():continue
  try:
   for child in base.iterdir():
    if child.is_dir() and any(v in child.name.lower() for v in ('flash','orca','bambu','prusa')):result.append(child)
  except OSError:pass
 return list(dict.fromkeys(result))

def candidates(p,name,limit=LIMIT,normalize=None):
 basename=normalize(name) if normalize else Path(name.replace('\\','/')).name.casefold();stem=Path(basename).stem
 deadline=time.monotonic()+2;seen=0;found=[]
 for root in roots(p):
  for folder,dirs,files in os.walk(root,followlinks=False):
   dirs[:]=[d for d in dirs if not d.startswith('.') and d.lower() not in ('node_modules','logs','plugins') and not (Path(folder)/d).is_symlink()]
   if len(Path(folder).relative_to(root).parts)>=5:dirs[:]=[]
   for file in files:
    seen+=1
    if seen>5000 or time.monotonic()>deadline:return found
    path=Path(folder)/file
    if path.is_symlink() or path.suffix.lower() not in ('.gcode','.gco','.gc','.3mf'):continue
    local_name=normalize(file) if normalize else file.casefold()
    if local_name!=basename and Path(local_name).stem!=stem:continue
    try:
     stat=path.stat()
     if stat.st_size<=0 or stat.st_size>max(50_000_000,limit):continue
     if path.suffix.lower()=='.3mf':
      with zipfile.ZipFile(path) as archive:
       members=[i for i in archive.infolist() if i.filename.lower().endswith(('.gcode','.gco','.gc'))]
       # Multiple plates cannot be bound safely from the outer name alone.
       if len(members)!=1 or members[0].file_size>limit:continue
       text=archive.read(members[0]).decode('utf-8-sig');export_name=Path(file).stem+'.gcode'
     else:
      if stat.st_size>limit:continue
      text=path.read_text(encoding='utf-8-sig');export_name=file
     after=path.stat()
     if (stat.st_size,stat.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):continue
     found.append((export_name,text))
    except (OSError,UnicodeError,zipfile.BadZipFile,RuntimeError):continue
 return found

def find_local(p,name,reading=None):
 matches=candidates(p,name)
 if reading is not None:matches=[item for item in matches if not __import__('candidate_materials').conflicts(item[1],reading)]
 if not matches:raise ValueError('No se encontró el archivo activo. Configura la carpeta donde el laminador guarda el G-code o 3MF de una sola placa.')
 hashes={hashlib.sha256(text.encode()).digest() for _,text in matches}
 if len(hashes)!=1:raise ValueError('Hay archivos distintos con el mismo nombre. Usa una carpeta específica con el archivo enviado a esta impresora.')
 return matches[0]

def acquire(b,p,job,filename):
 def current():
  r=b.READINGS.get(p['id'],{})
  return r.get('ok') and r.get('filename')==filename and r.get('status') in ('printing','paused','heating') and b.vision.current_job(b,p['id'])==job and time.time()*1000-r.get('timestamp',0)<15000
 if not current():return
 try:
  import lan_reception,flashstudio_relay,current_file
  lan_on=lan_reception.applies(b,p);relay_on=flashstudio_relay.enabled(p)
  if lan_on or relay_on:
   failures=[]
   # A configured relay must not be shadowed by the default passive LAN route.
   # Passive captures retain their original session guard; never bypass it.
   if relay_on and flashstudio_relay.record(b,p['id']).get('receivedVia')!='passive-lan':
    try:
     flashstudio_relay.acquire(b,p,job,filename)
     if current():STATUS[p['id']]={'job':job,'message':'G-code del envío exacto de Flash Studio aceptado por la impresora','ok':True}
     b.notify();return
    except ValueError as error:failures.append('Flash Studio: '+str(error))
    except OSError:failures.append('Flash Studio: copia temporalmente inaccesible; se reintentará')
   if lan_on:
    try:
     lan_reception.acquire(b,p,job,filename)
     if current():STATUS[p['id']]={'job':job,'message':'G-code recibido del envío LAN exacto aceptado por la impresora','ok':True}
     b.notify();return
    except ValueError as error:failures.append('LAN: '+str(error))
    except OSError:failures.append('LAN: copia temporalmente inaccesible; se reintentará')
   # Recover the previously approved late-open path when no live transfer
   # exists. A native thumbnail is mandatory here; matching only a name or
   # cached material metadata may not substitute an unrelated job.
   import creator_gcode
   if creator_gcode.recovery_needed(b,p):
    try:
     name,text=creator_gcode.match(b,p,dict(b.READINGS.get(p['id'],{})),require_thumbnail=True)
     b.valid_gcode(text,limit=LIMIT)
     if not current():return
     b.save_gcode(p['id'],name,text,expected_job=job)
     STATUS[p['id']]={'job':job,'message':'Trabajo en curso recuperado de la copia laminada y verificado con la miniatura de la impresora','ok':True}
     b.notify();return
    except ValueError as error:failures.append('Recuperación del trabajo actual: '+str(error))
    except OSError:failures.append('Recuperación del trabajo actual: copia temporalmente inaccesible; se reintentará')
   raise ValueError(' · '.join(failures) or 'La copia proviene del receptor LAN; activa esa recepción para verificar su sesión')
  if __import__('fleet_runtime').supports(p.get('protocol')):
   b.fetch_job_gcode(p,expected_job=job)
   if current():STATUS[p['id']]={'job':job,'message':'G-code del trabajo actual obtenido por su conector y revalidado en la impresora','ok':True}
   b.notify();return
  remote=False
  if p.get('protocol') in ('moonraker','octoprint'):
   try:
    b.fetch_job_gcode(p,expected_job=job);source='Descargado automáticamente del servidor de impresión';remote=True
   except (ValueError,OSError):pass
  if not remote:
   if p.get('protocol')=='flashforge':
    import slicer_cache,creator_support
    if p.get('protocol')=='flashforge':
     import creator_gcode
     name,text=creator_gcode.match(b,p,dict(b.READINGS.get(p['id'],{})))
    else:name,text=slicer_cache.match(b,p,dict(b.READINGS.get(p['id'],{})))
    source='Archivo Creator vinculado automáticamente por miniatura o nombre exacto y placa' if creator_support.is_creator(p,b.READINGS.get(p['id'],{})) else 'Placa vinculada por miniatura y metadatos de la impresora'
   else:
    name,text=find_local(p,filename,b.READINGS.get(p['id'],{}));source='G-code local vinculado automáticamente por nombre'
   import creator_support
   b.valid_gcode(text,limit=LIMIT)
   if not current():return
   b.save_gcode(p['id'],name,text,expected_job=job)
  if current():STATUS[p['id']]={'job':job,'message':source,'ok':True}
 except (ValueError,OSError) as error:
  if current() and current_file.acquire(b,p,job,filename):
   if current():STATUS[p['id']]={'job':job,'message':'Archivo actual recuperado de una descarga anunciada por la impresora','ok':True}
   b.notify();return
  if current():
   diagnosis=__import__('fleet_resilience').file_diagnosis(b,p)
   STATUS[p['id']]={'job':job,'message':str(error) if isinstance(error,ValueError) else 'No se pudo obtener el archivo. La recuperación automática continuará.','ok':False,'diagnosis':diagnosis}
 b.notify()

async def worker(b):
 from fleet_resilience import FileQueue
 await FileQueue(acquire,STATUS).run(b)
