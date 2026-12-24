"""Local original-JPEG recording, sharing the existing camera hub.
No camera connection/commands/AI decisions are implemented here. MP4 exports
run separately, one at a time, with bounded frame memory.
"""
import asyncio,atexit,concurrent.futures,hashlib,json,math,os,re,threading,time,uuid
from pathlib import Path
import recording_destinations as destinations
STOPPING=threading.Event();LOCK=threading.RLock();SESSIONS={};EXPORTS={};AUTOSKIP={};RECORDING_ERRORS={};EXECUTOR=concurrent.futures.ThreadPoolExecutor(max_workers=1,thread_name_prefix='video-export')
MAX_RECORD_BYTES=20_000_000_000;MAX_FRAME=8_000_000

def root(b):
 p=Path(b.DATA)/'videos';p.mkdir(exist_ok=True,parents=True)
 if p.is_symlink():raise ValueError('Directorio de video no válido')
 return p

def ident(value):
 if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):raise ValueError('Grabación no válida')
 return value

def folder(b,rid):
 p=root(b)/ident(rid)
 if p.is_symlink():raise ValueError('Grabación no válida')
 location=p/'location.json'
 if location.exists():
  if location.is_symlink() or location.stat().st_size>16000:raise ValueError('Grabación no válida')
  target=Path(json.loads(location.read_text(encoding='utf-8'))['path'])
  if not target.is_absolute() or (target.name!=rid and not target.name.endswith('-'+rid)) or target.is_symlink():raise ValueError('Grabación no válida')
  return target
 return p

def save_meta(b,row):
 p=root(b)/ident(row['id']);tmp=p/'meta.tmp';tmp.write_text(json.dumps({k:v for k,v in row.items() if not k.startswith('_')},ensure_ascii=False),encoding='utf-8');tmp.replace(p/'meta.json')

def available(p,r):return p.get('cameraEnabled',True) and bool(p.get('camera') or r.get('cameraReported'))

def start(b,p,automatic=False):
 import camera
 if not available(p,b.READINGS.get(p['id'],{})):raise ValueError('Esta impresora no tiene una cámara disponible')
 with LOCK:
  if p['id'] in SESSIONS:return public(SESSIONS[p['id']])
  rid=uuid.uuid4().hex;index=root(b)/rid;path,cfg=destinations.create_media_folder(b,p['id'],rid)
  try:
   index.mkdir(exist_ok=True)
   (index/'location.json').write_text(json.dumps({'path':str(path)},ensure_ascii=False),encoding='utf-8')
  except OSError:
   path.rmdir();raise
  r=b.READINGS.get(p['id'],{});job=b.vision.current_job(b,p['id'])
  row=dict(id=rid,printer=p['id'],printerName=p.get('name') or p.get('model') or p['id'],job=job,filename=r.get('filename') or '',startedAt=time.time(),endedAt=None,frames=0,bytes=0,state='waiting-camera',automatic=automatic,lastFrameAt=None,destinationDirectory=cfg['directory'],storagePath=str(path),destinationContext=cfg['context']['key'],_lastStamp=None,_lastSave=0)
  if destinations.context(b,p['id'])['key']!=cfg['context']['key']:raise ValueError('El trabajo cambió; vuelve a elegir la carpeta para la impresión actual')
  RECORDING_ERRORS.pop(p['id'],None)
  # This is the same hub used by live video and detectors, never another stream.
  camera.hub(dict(p,cameraReported=r.get('cameraReported','')))
  save_meta(b,row);SESSIONS[p['id']]=row
 return public(row)

def public(row):return {k:v for k,v in row.items() if not k.startswith('_')}

def stop(b,pid,reason='stopped'):
 with LOCK:
  row=SESSIONS.pop(pid,None)
  if reason in ('stopped','write-error','storage-limit') and row:AUTOSKIP[pid]=row['job']
  if row:row.update(state=reason,endedAt=time.time());save_meta(b,row)
  if row and reason in ('write-error','storage-limit'):RECORDING_ERRORS[pid]=dict(contextKey=row.get('destinationContext'),message='Error al guardar la grabación' if reason=='write-error' else 'Se alcanzó el límite local de grabación')
 return public(row) if row else None

def append(b,row,jpeg,stamp):
 if not isinstance(jpeg,bytes) or not 4<len(jpeg)<=MAX_FRAME or not jpeg.startswith(b'\xff\xd8') or not jpeg.endswith(b'\xff\xd9'):return
 if stamp==row['_lastStamp'] or not 0<=time.time()-stamp<=5:return
 if row['bytes']+len(jpeg)>MAX_RECORD_BYTES:
  stop(b,row['printer'],'storage-limit');return
 path=folder(b,row['id']);data=path/'frames.mjpeg';index=path/'frames.jsonl'
 if data.is_symlink() or index.is_symlink():raise ValueError('Archivo de video no válido')
 with data.open('ab') as out:
  offset=out.tell();out.write(jpeg)
 with index.open('a',encoding='utf-8') as out:out.write(json.dumps([stamp,offset,len(jpeg)])+'\n')
 row.update(frames=row['frames']+1,bytes=row['bytes']+len(jpeg),lastFrameAt=stamp,state='recording',_lastStamp=stamp)
 if time.monotonic()-row['_lastSave']>=2:save_meta(b,row);row['_lastSave']=time.monotonic()

def tick(b):
 if STOPPING.is_set():return
 import camera
 fleet={p['id']:p for p in b.printers()}
 for pid,p in fleet.items():
  r=b.READINGS.get(pid,{})
  if p.get('videoAutoRecord') is True and pid not in SESSIONS and AUTOSKIP.get(pid,'unset')!=b.vision.current_job(b,pid) and r.get('ok') and r.get('status') in ('printing','heating') and 0<=time.time()*1000-r.get('timestamp',0)<15000:
   if available(p,r):
    try:
     if not destinations.state(b,pid)['required']:start(b,p,True)
    except (OSError,ValueError):
     RECORDING_ERRORS[pid]=dict(contextKey=destinations.context(b,pid)['key'],message='No se pudo iniciar la grabación en la carpeta elegida');AUTOSKIP[pid]=b.vision.current_job(b,pid)
 with LOCK:
  for pid,row in list(SESSIONS.items()):
   p=fleet.get(pid);r=b.READINGS.get(pid,{})
   if not p:stop(b,pid,'printer-removed');continue
   fresh=r.get('ok') and 0<=time.time()*1000-r.get('timestamp',0)<15000
   if row['job'] is not None and fresh and r.get('status') in ('completed','idle'):stop(b,pid,'job-ended');continue
   if fresh and ((row.get('destinationContext') and destinations.context(b,pid)['key']!=row['destinationContext']) or b.vision.current_job(b,pid)!=row['job']):stop(b,pid,'job-changed');continue
   if row['automatic'] and fresh and r.get('status') not in ('printing','heating','paused'):stop(b,pid,'job-ended');continue
   with camera.LOCK:entry=camera.HUBS.get(pid)
   if not entry:
    row['state']='waiting-camera';continue
   h=entry[1];h.used=time.monotonic()
   with h.condition:jpeg,stamp=h.frame,h.updated
   try:
    if jpeg and stamp and 0<=time.time()-stamp<=5:append(b,row,jpeg,stamp)
    else:row['state']='waiting-camera'
   except (OSError,ValueError):stop(b,pid,'write-error')

async def worker(b):
 # Raw JPEG/index writes finish each frame. An interrupted session remains
 # exportable without depending on finalization of a video container.
 while True:
  try:await asyncio.to_thread(tick,b)
  except Exception:pass
  await asyncio.sleep(.15)

def read_meta(b,rid):
 path=root(b)/ident(rid)/'meta.json'
 if path.is_symlink() or path.stat().st_size>16000:raise ValueError('Grabación no válida')
 row=json.loads(path.read_text(encoding='utf-8'))
 if row.get('id')!=rid:raise ValueError('Grabación no válida')
 return row

def snapshot(b,pid):
 rows=[]
 for path in root(b).glob('*/meta.json'):
  try:
   row=read_meta(b,path.parent.name)
   if row.get('printer')!=pid:continue
   if row['state'] in ('recording','waiting-camera') and pid not in SESSIONS:row['state']='interrupted'
   rows.append(public(SESSIONS[pid]) if pid in SESSIONS and SESSIONS[pid]['id']==row['id'] else row)
  except (OSError,ValueError,KeyError):continue
 rows.sort(key=lambda r:r['startedAt'],reverse=True)
 with LOCK:active=public(SESSIONS[pid]) if pid in SESSIONS else None;exports={k:dict(v) for k,v in EXPORTS.items() if v.get('printer')==pid}
 for row in rows:
  for factor in (1,10,30,60):
   video=folder(b,row['id'])/(str(factor)+'.mp4');key=row['id']+'-'+str(factor)
   if key not in exports and video.is_file() and not video.is_symlink():exports[key]=dict(state='ready',printer=pid,recording=row['id'],factor=factor)
 p=b.printer(pid) or {};cfg=destinations.state(b,pid);r=b.READINGS.get(pid,{});cfg['prompt']=bool(p.get('videoAutoRecord') is True and cfg['required'] and available(p,r) and r.get('ok') and r.get('status') in ('printing','heating','paused') and 0<=time.time()*1000-r.get('timestamp',0)<15000)
 return dict(active=active,recordings=rows[:100],exports=exports,automatic=p.get('videoAutoRecord') is True,available=available(p,b.READINGS.get(pid,{})),destination=cfg,recordingError=RECORDING_ERRORS.get(pid,{}).get('message') if RECORDING_ERRORS.get(pid,{}).get('contextKey')==cfg['context']['key'] else None)

def render_export(b,rid,factor):
 import cv2,numpy as np
 key=rid+'-'+str(factor);path=folder(b,rid);temp=path/(str(factor)+'.partial.mp4');target=path/(str(factor)+'.mp4');writer=None
 try:
  row=read_meta(b,rid)
  with LOCK:EXPORTS[key]['state']='processing'
  if any(v['id']==rid for v in SESSIONS.values()):raise ValueError('Detén la grabación antes de exportar')
  for n in ['frames.mjpeg','frames.jsonl']:
   if (path/n).is_symlink():raise ValueError('Archivo de video no válido')
  count=0;first=None;next_at=None;last_stamp=None;last_frame=None;fps=10.;written=0
  with (path/'frames.mjpeg').open('rb') as source,(path/'frames.jsonl').open(encoding='utf-8') as indices:
   for line in indices:
    if STOPPING.is_set():raise InterruptedError('app-closing')
    if not line.endswith('\n'):break
    if len(line)>300:raise ValueError('Índice de video no válido')
    stamp,offset,size=json.loads(line)
    if not row['startedAt']-5<=stamp<=(row.get('endedAt') or time.time())+5:raise ValueError('Horodatado de video no válido')
    if not all(type(v) in (int,float) and math.isfinite(v) for v in (stamp,offset,size)) or type(offset) is not int or type(size) is not int or offset<0 or not 4<size<=MAX_FRAME or last_stamp is not None and stamp<last_stamp:raise ValueError('Índice de video no válido')
    source.seek(offset);jpeg=source.read(size)
    if len(jpeg)!=size:break # Keep complete recorded frames after interruption.
    frame=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_COLOR)
    if frame is None:raise ValueError('Imagen de video no válida')
    if writer is None:
     h,w=frame.shape[:2];w-=w%2;h-=h%2
     if min(w,h)<2 or w*h>16_000_000:raise ValueError('Dimensiones de video no válidas')
     writer=cv2.VideoWriter(str(temp),cv2.VideoWriter_fourcc(*'mp4v'),fps,(w,h))
     if not writer.isOpened():raise ValueError('No se pudo iniciar el codificador MP4 local')
     first=next_at=stamp;shape=(w,h)
    # Zero-order hold reproduces source timestamps at normal speed; fast export
    # selects by elapsed source time, never by irregular camera frame count.
    if last_frame is not None:
     while next_at<stamp:
      if STOPPING.is_set():raise InterruptedError('app-closing')
      writer.write(last_frame);written+=1;next_at+=factor/fps
    last_frame=cv2.resize(frame,shape) if frame.shape[1::-1]!=shape else frame
    last_stamp=stamp;count+=1
    if count%50==0:
     with LOCK:EXPORTS[key].update(framesProcessed=count,totalFrames=row.get('frames',0))
  if writer is None or not count:raise ValueError('La grabación no contiene imágenes completas')
  writer.write(last_frame);written+=1;writer.release();writer=None;temp.replace(target)
  with LOCK:EXPORTS[key].update(state='ready',framesProcessed=count,totalFrames=count,outputFrames=written,durationSeconds=written/fps)
 except Exception as error:
  with LOCK:EXPORTS[key].update(state='cancelled' if isinstance(error,InterruptedError) else 'error',error=None if isinstance(error,InterruptedError) else 'No se pudo exportar el video local ('+type(error).__name__+').')
 finally:
  if writer is not None:writer.release()
  temp.unlink(missing_ok=True)

def action(b,payload):
 p=b.printer(payload.get('id'))
 if not p:raise ValueError('Impresora no válida')
 op=payload.get('operation')
 if op=='destination':
  if p['id'] in SESSIONS:raise ValueError('Detén la grabación antes de cambiar la carpeta')
  with LOCK:
   if p['id'] in SESSIONS:raise ValueError('Detén la grabación antes de cambiar la carpeta')
   result=destinations.configure(b,p['id'],payload.get('contextKey'),payload.get('directory'));AUTOSKIP.pop(p['id'],None);RECORDING_ERRORS.pop(p['id'],None)
 elif op=='start':result=start(b,p)
 elif op=='stop':result=stop(b,p['id'])
 elif op=='automatic':
  value=payload.get('enabled')
  if type(value) is not bool:raise ValueError('Opción de grabación no válida')
  p['videoAutoRecord']=value
  with b.LOCK,b.connect() as c:b.write(c,'printer',p)
  result={'automatic':value}
 elif op=='export':
  rid=ident(payload.get('recording'));row=read_meta(b,rid);factor=payload.get('factor',1)
  if row.get('printer')!=p['id'] or type(factor) is not int or factor not in (1,10,30,60):raise ValueError('Exportación no válida')
  if any(v['id']==rid for v in SESSIONS.values()):raise ValueError('Detén la grabación antes de exportar')
  key=rid+'-'+str(factor)
  with LOCK:
   if EXPORTS.get(key,{}).get('state') not in ('queued','processing','ready'):
    EXPORTS[key]=dict(state='queued',printer=p['id'],recording=rid,factor=factor);EXECUTOR.submit(render_export,b,rid,factor)
  result={'export':key}
 else:raise ValueError('Operación de video no válida')
 b.notify();return dict(ok=True,result=result)

def get(b,handler,u,q):
 if u.path=='/api/video-folders':
  try:handler.send_json(destinations.browse(q.get('path',[None])[0]))
  except (ValueError,OSError):handler.send_json({'error':'No se pudo abrir la carpeta seleccionada'},400)
  return True
 if u.path=='/api/videos':handler.send_json(snapshot(b,q.get('id',[''])[0]));return True
 if u.path!='/api/video-download':return False
 rid=ident(q.get('recording',[''])[0]);factor=q.get('factor',['1'])[0]
 if factor not in ('1','10','30','60'):raise ValueError('Exportación no válida')
 path=folder(b,rid)/(factor+'.mp4')
 if path.is_symlink() or not path.is_file():handler.send_json({'error':'El video todavía no está disponible'},404);return True
 handler.send_response(200);handler.send_header('Content-Type','video/mp4');handler.send_header('Content-Disposition','attachment; filename="imaquina-'+rid+'-x'+factor+'.mp4"');handler.send_header('Content-Length',str(path.stat().st_size));handler.send_header('Cache-Control','no-store');handler.end_headers()
 with path.open('rb') as source:
  while data:=source.read(1024*1024):handler.wfile.write(data)
 return True

def shutdown(b):
 STOPPING.set()
 with LOCK:
  for pid in list(SESSIONS):
   try:stop(b,pid,'app-closed')
   except (OSError,ValueError):SESSIONS.pop(pid,None)
 EXECUTOR.shutdown(wait=False,cancel_futures=True)
