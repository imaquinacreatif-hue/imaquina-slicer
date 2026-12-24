"""Disk-backed, deduplicated preview preparation. No nested JSON of all toolpaths."""
import hashlib,json,os,struct,threading,time,uuid
from pathlib import Path
from gcode_preview import FEATURES
from gcode_preview_fast import parse  # 030: misma salida, lectura en paralelo
RECORD=struct.Struct('<8fHH');FEATURE_KEYS=list(FEATURES)
class Sink:
 def __init__(self,file):self.file=file;self.offset=0
 def write(self,s):
  self.file.write(RECORD.pack(s[0],s[1],s[2],s[3],s[5],s[7],s[8],s[9],s[4],FEATURE_KEYS.index(s[6])));self.offset+=RECORD.size
class PreviewStore:
 def __init__(self,engines):self.engines=engines;self.lock=threading.RLock();self.states={};self.keys={}
 def start(self,uid,project,printer,plate):
  job=self.engines.jobs.get(uid)
  if not job or job.get('status')!='completed':raise ValueError('El laminado no ha terminado')
  if job.get('printer')!=printer or job.get('report',{}).get('plate','1')!=plate:raise ValueError('El laminado pertenece a otra impresora o placa')
  source=Path(project).resolve();expected=job.get('report',{}).get('sourceSha256')
  if not source.is_relative_to(self.engines.directory/'proyectos'):raise ValueError('Abre el proyecto original')
  with source.open('rb') as f:
   if hashlib.file_digest(f,'sha256').hexdigest()!=expected:raise ValueError('El laminado corresponde a otro archivo')
  path=self.engines.artifact(uid,'gcode');stamp=[path.stat().st_mtime_ns,path.stat().st_size,job.get('gcodeSha256'),'packed19'];key=uid+json.dumps(stamp)
  with self.lock:
   old=self.states.get(self.keys.get(key,''))
   if old and old['state'] not in ('failed','cancelled'):return dict(ok=True,id=old['id'])
   oid=uuid.uuid4().hex;state=dict(id=oid,job=uid,state='running',percent=0,message='Verificando G-code del laminado',created=time.time(),cancel=threading.Event());self.states[oid]=state;self.keys[key]=oid
  threading.Thread(target=self._build,args=(state,path,job,stamp),daemon=True).start();return dict(ok=True,id=oid)
 @staticmethod
 def _shift(path,origin):
  # Cama con el cero en el centro: la vista se dibuja desde la esquina, como el resto (el G-code no se toca).
  with path.open('r+b') as file:
   while chunk:=file.read(RECORD.size*8192):
    rows=b''.join(RECORD.pack(v[0]-origin[0],v[1]-origin[1],v[2]-origin[0],v[3]-origin[1],*v[4:]) for v in RECORD.iter_unpack(chunk))
    file.seek(-len(chunk),1);file.write(rows);file.flush()
 def _build(self,state,path,job,stamp):
  suffix=(job.get('gcodeSha256') or hashlib.sha256(str(stamp).encode()).hexdigest())[:16];binary=path.with_name('vista-v19-'+suffix+'.bin');metadata=binary.with_suffix('.json');pending=binary.with_name(binary.name+'.'+state['id']+'.pending')
  def progress(percent,message='Analizando recorridos reales'):
   if state['cancel'].is_set():raise InterruptedError('Vista previa cancelada')
   with self.lock:state.update(percent=percent,message=message)
  try:
   saved=None
   if metadata.is_file() and binary.is_file():
    try:
     cached=json.loads(metadata.read_text())
     if cached.get('stamp')==stamp and binary.stat().st_size==cached['metadata']['segments']*RECORD.size:saved=cached['metadata']
    except (ValueError,OSError,KeyError):pass
   if saved is None:
    digest=hashlib.sha256();size=path.stat().st_size;read=0
    with path.open('rb') as stream:
     while chunk:=stream.read(1024*1024):digest.update(chunk);read+=len(chunk);progress(int(read/max(1,size)*10),'Verificando integridad del G-code')
    if job.get('gcodeSha256') and digest.hexdigest()!=job['gcodeSha256']:raise ValueError('El G-code cambió fuera del programa; vuelve a laminar')
    report=job.get('report',{})
    with pending.open('wb',buffering=1024*1024) as output:
     saved=parse(path,report.get('colors',[]),dict(job=job['id'],name=job['name'],sourceSha256=report.get('sourceSha256'),bed=report.get('bed',[270,270,270]),printer=job['printer']),sink=Sink(output),progress=lambda p:progress(10+int(p*.85)))
    origin=report.get('bedOrigin') or [0,0]
    if origin[0] or origin[1]:self._shift(pending,origin)
    heights=report.get('sourcePauses',[])
    for e in saved['pauseEvents']:e['origin']='original' if saved['layers'] and any(e['layer']==min(range(1,len(saved['layers'])+1),key=lambda n:abs(saved['layers'][n-1]['z']-z)) for z in heights) else 'added'
    saved.update(packedVersion=19,recordBytes=RECORD.size,featureKeys=FEATURE_KEYS)
    progress(97,'Guardando índice de capas');os.replace(pending,binary)
    temp=metadata.with_suffix('.pending');temp.write_text(json.dumps(dict(stamp=stamp,metadata=saved)),encoding='utf8');os.replace(temp,metadata)
   if 'bounds' not in saved:
    bounds=[[float('inf'),float('inf'),0.],[-float('inf'),-float('inf'),0.]];normal=[[float('inf'),float('inf'),0.],[-float('inf'),-float('inf'),0.]];read=0;total=binary.stat().st_size
    with binary.open('rb') as file:
     while chunk:=file.read(RECORD.size*8192):
      for v in RECORD.iter_unpack(chunk):
       for box in (bounds,normal) if FEATURE_KEYS[v[9]]!='purge' else (bounds,):
        box[0][0]=min(box[0][0],v[0],v[2]);box[0][1]=min(box[0][1],v[1],v[3]);box[1][0]=max(box[1][0],v[0],v[2]);box[1][1]=max(box[1][1],v[1],v[3]);box[1][2]=max(box[1][2],v[6],v[7])
      read+=len(chunk);progress(95+int(read/max(1,total)*4),'Indexando límites del volumen')
    for box in (bounds,normal):
     if box[0][0]==float('inf'):box[:]=[[0,0,0],[1,1,.01]]
    saved.update(bounds=bounds,normalBounds=normal)
    temp=metadata.with_suffix('.bounds.pending');temp.write_text(json.dumps(dict(stamp=stamp,metadata=saved)),encoding='utf8');os.replace(temp,metadata)
   progress(100,'Capas listas')
   with self.lock:state.update(state='completed',metadata=saved,path=str(binary))
  except InterruptedError as e:
   with self.lock:state.update(state='cancelled',message=str(e))
  except Exception as e:
   with self.lock:state.update(state='failed',message='No se pudo preparar la vista de capas: '+str(e))
  finally:pending.unlink(missing_ok=True)
 def operation(self,oid):
  with self.lock:
   if oid not in self.states:raise ValueError('Operación de capas no encontrada')
   return dict(ok=True,operation={k:v for k,v in self.states[oid].items() if k not in ('cancel','path')})
 def binary(self,oid):
  with self.lock:
   state=self.states.get(oid,{})
   if state.get('state')!='completed':raise ValueError('Las capas todavía no están listas')
   return Path(state['path'])
 def cancel(self,oid):
  with self.lock:
   if oid not in self.states:raise ValueError('Operación no encontrada')
   self.states[oid]['cancel'].set()
  return dict(ok=True)
