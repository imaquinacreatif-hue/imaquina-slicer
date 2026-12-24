"""Second local visual channel: observed deposits leaving a registered bed.
Not a second neural network. No printer commands or motion-clock writes.
"""
import hashlib,math,threading,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
import creator_optics as optics,layer_camera,layer_geometry,projection_check,vision_phase
from nozzle_attachment import components,align_reference
LOCK=threading.RLock();STATE={};STATUS={};PREFIX={}
SIZE=256;MAX_ANCHORS=12;MAX_GAP=3.5
EXECUTOR=ThreadPoolExecutor(max_workers=2,thread_name_prefix='secondary-vision')

def early_plan(path,layer):
 """Read only complete early layers; never parse a276MB job before watching layer2.
 In-file modes/coordinates stay original; no generated moves or modified file.
 """
 path=Path(path);stat=path.stat();key=(str(path),stat.st_mtime_ns,stat.st_size);target=int(layer)
 import geometry_cache
 with geometry_cache.LOCK:
  cached=geometry_cache.CACHE.get((str(path.resolve()),stat.st_mtime_ns,stat.st_size))
  if cached:return cached[0],True
 cache=PREFIX.get(key)
 if cache and cache['count']>=target:return cache['layers'][:target],False
 lines=[];count=0;size=0;stopped=False
 with path.open(encoding='utf-8-sig') as source:
  for raw in source:
   if __import__('re').match(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',raw,__import__('re').I):
    count+=1
    if count>target:stopped=True;break
   size+=len(raw)
   if size>24_000_000:raise ValueError('early-prefix-budget')
   lines.append(raw)
 text=''.join(lines);layers=layer_geometry.plan(text,max_segments=1_000_000)
 after=path.stat()
 if (stat.st_size,stat.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('gcode-changed')
 # Unmarked files need the complete geometry parser; a bounded prefix must not
 # invent layer counts. Marked prefixes remain explicitly marked as partial.
 if not count and stopped:raise ValueError('unmarked-prefix')
 if len(PREFIX)>=8:PREFIX.pop(next(iter(PREFIX)))
 PREFIX[key]=dict(layers=layers,count=len(layers));return layers[:target],not stopped

def bed_sample(image,reg,size=SIZE,outside=0):
 bed=reg.get('bedSize',256);bw,bh=bed if isinstance(bed,(list,tuple)) else (bed,bed)
 yy,xx=np.mgrid[:size,:size];points=np.stack((xx/(size-1)*bw,yy/(size-1)*bh,np.ones((size,size))),axis=-1)
 q=points@layer_geometry.homography(reg['corners'],bed).T
 xy=q[...,:2]/q[...,2:];h,w=image.shape[:2]
 x=np.clip(np.rint(xy[...,0]*w).astype(int),0,w-1);y=np.clip(np.rint(xy[...,1]*h).astype(int),0,h-1)
 sampled=image[y,x].copy();sampled[(xy[...,0]<0)|(xy[...,0]>1)|(xy[...,1]<0)|(xy[...,1]>1)]=outside;return sampled

def camera_region(mask,reg,shape):
 ys,xs=np.where(mask);bed=reg.get('bedSize',256);bw,bh=bed if isinstance(bed,(list,tuple)) else (bed,bed)
 points=np.array([[xs.min(),ys.min(),1],[xs.max()+1,ys.min(),1],[xs.max()+1,ys.max()+1,1],[xs.min(),ys.max()+1,1]],float);points[:,0]*=bw/(SIZE-1);points[:,1]*=bh/(SIZE-1)
 q=points@layer_geometry.homography(reg['corners'],bed).T;q=q[:,:2]/q[:,2:];lo=np.clip(q.min(0),0,1);hi=np.clip(q.max(0),0,1)
 return dict(x=float(lo[0]),y=float(lo[1]),w=float(hi[0]-lo[0]),h=float(hi[1]-lo[1]))

def analyze(s,image,reference,expected,blocked,stamp):
 """Inputs are bed-registered pixels, including the untrimmed material mask.
 A print must have been visibly stable; merely expected G-code is insufficient.
 Missing material must expose the known empty bed, not a dark head/shadow.
 """
 from layer_appearance import material_change
 if stamp<=s.get('stamp',-1):return dict(status='waiting-fresh-frame')
 if s.get('stamp') is not None and stamp-s['stamp']>MAX_GAP:s.clear()
 # Remove a common exposure offset estimated away from the expected print.
 background=~expected&~blocked;offset=np.median((image-reference)[background],axis=0) if background.sum()>100 else np.zeros(3)
 corrected=np.clip(image-offset,0,255);difference=np.linalg.norm(corrected-reference,axis=2)
 material=(difference>65)&~blocked;clear=(difference<30)&~blocked
 prior=s.get('material');s['stamp']=stamp;s['material']=material.copy();anchors=s.setdefault('anchors',[]);events=[]
 for anchor in anchors:
  mask=anchor['mask'];usable=mask&~blocked;area=int(mask.sum())
  if usable.sum()<area*.9:anchor['missing']=0;anchor['restored']=0;continue
  absent=float((mask&clear).sum()/max(1,area))
  if absent<.75:
   anchor['missing']=0
   anchor['restored']=anchor.get('restored',0)+1 if anchor.get('lost') and (mask&material).sum()>=area*.8 else 0
   if anchor['restored']>=3:anchor.update(lost=False,restored=0,episode=anchor.get('episode',0)+1)
   continue
  anchor['restored']=0
  anchor['missing']=anchor.get('missing',0)+1
  moved=None;template=anchor['template'];scores=optics.ncc(corrected,template)
  if scores is not None:
   y,x=np.unravel_index(np.argmax(scores),scores.shape);peak=float(scores[y,x]);hh,ww=template.shape[:2]
   # A second equally good piece means the location is ambiguous, not motion.
   scores[max(0,y-hh//2):y+hh//2+1,max(0,x-ww//2):x+ww//2+1]=-1
   unique=not scores.size or peak-float(scores.max())>=.04
   if peak>=.90 and unique and math.hypot(x-anchor['x'],y-anchor['y'])>=4:
    patch=corrected[y:y+hh,x:x+ww]
    if patch.shape==template.shape and np.mean(np.abs(patch-template))<30 and not blocked[y:y+hh,x:x+ww].any():moved=dict(x=int(x),y=int(y),pixels=float(math.hypot(x-anchor['x'],y-anchor['y'])))
  if anchor['missing']>=3:
   anchor['lost']=True
   events.append(dict(status='anomaly',kind='displaced-observed-part' if moved else 'missing-observed-part',mask=mask,confirmationFrames=anchor['missing'],observedFrames=anchor['observedFrames'],anchorId=anchor['id']+':'+str(anchor.get('episode',0)),missingFraction=absent,motionPixels=moved['pixels'] if moved else None,motionVerified=bool(moved)))
 # Whole changed components must fit expected geometry. Do not clip a large
 # hardware body into a tiny expected footprint and learn it as printed plastic.
 seeds=[]
 if prior is not None:
  for component in components(material):
   area=int(component.sum())
   if area<45 or area>10000 or (component&expected).sum()<area*.9 or (component&prior).sum()<area*.9:continue
   ys,xs=np.where(component);x0=max(0,int(xs.min())-2);x1=min(SIZE,int(xs.max())+3);y0=max(0,int(ys.min())-2);y1=min(SIZE,int(ys.max())+3)
   if max(x1-x0,y1-y0)>128 or blocked[y0:y1,x0:x1].any():continue
   if any((component&a['mask']).sum()>.4*min(area,a['mask'].sum()) for a in anchors):continue
   if not material_change(corrected,reference,component)['confirmed']:continue
   old=next((v for v in s.get('seeds',[]) if (v['mask']&component).sum()/max(1,(v['mask']|component).sum())>.8),None)
   count=old['count']+1 if old else 1;seed=dict(mask=component,count=count);seeds.append(seed)
   if count>=2 and len(anchors)<MAX_ANCHORS:
    anchors.append(dict(mask=component.copy(),template=corrected[y0:y1,x0:x1].copy(),x=x0,y=y0,missing=0,observedFrames=count+1,id=hashlib.sha256(component.tobytes()+str(stamp).encode()).hexdigest()[:16]))
 s['seeds']=seeds[:MAX_ANCHORS]
 if events:return max(events,key=lambda v:v['mask'].sum())
 return dict(status='monitoring' if anchors else 'learning-deposits',observedObjects=len(anchors),observedDepositPixels=sum(int(a['mask'].sum()) for a in anchors))

def _inspect(b,p,r,jpeg,stamp,job):
 pid=p['id'];meta=b.gcode_info(pid);cfg=p.get('layerCameraCalibration');base=dict(engine='temporal-bed-material-tracker',neuralModel=False,job=job,timestamp=int(stamp*1000))
 def wait(status):
  labels={'disabled':'desactivado','waiting-gcode':'esperando el G-code del trabajo actual','waiting-deposition':'esperando el comienzo de la deposición','stale':'esperando cámara y lectura recientes','calibration-required':'requiere calibración de cama, cámara y altura','waiting-layer':'esperando una capa nativa válida','registration-pending':'esperando registrar la cama en la imagen','layer-conflict':'las capas del archivo y la máquina no coinciden','waiting-fresh-frame':'esperando una imagen nueva'}
  return dict(base,status=status,message='Segundo análisis visual: '+labels.get(status,'no disponible'))
 if not p.get('layerInspectionEnabled',True):return wait('disabled')
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return wait('waiting-gcode')
 if not vision_phase.allows(r):return wait('waiting-deposition')
 if not 0<=time.time()-stamp<=2 or not 0<=time.time()-r.get('timestamp',0)/1000<=6:return wait('stale')
 if projection_check.problem(cfg):return wait('calibration-required')
 layer=r.get('layer')
 if type(layer) not in (int,float) or not float(layer).is_integer() or not 1<=layer<=r.get('layers',0):return wait('waiting-layer')
 native=(r.get('nativeNotices') or {}).get('detail') or {}
 if 'printLayer' in native and native['printLayer']!=layer:return wait('layer-conflict')
 image=optics.decode(jpeg);zones=p.get('_visionZones',[]);heads=p.get('_headZones',[])
 reg,message=layer_camera.registered(b,p,image,zones+heads)
 if not reg:return dict(wait('registration-pending'),message=message)
 path=b.DATA/'modelos'/(pid+'.gcode');layers,complete=early_plan(path,layer)
 if len(layers)<layer or complete and len(layers)!=r.get('layers'):return wait('layer-conflict')
 key=(job,meta['updated'],cfg['id'],repr(zones),p.get('serial'),p.get('camera'),p.get('ip'),p.get('port'),p.get('autoHeadExclusion',True));digest=hashlib.sha256(jpeg).hexdigest()
 with LOCK:
  s=STATE.get(pid)
  if not s or s['key']!=key or layer<s.get('layer',layer) or layer>s.get('layer',layer)+1:s=STATE[pid]=dict(key=key,layer=layer,track={})
  if stamp<=s.get('stamp',0) or digest==s.get('digest'):return wait('waiting-fresh-frame')
  s.update(stamp=stamp,digest=digest,layer=layer)
  expected=layer_geometry.raster(layers,int(layer),reg['corners'],image.shape[:2],reg['vertical'],projective=reg.get('projective'),bed=reg['bedSize'])
  blocked=optics.dilate(optics.exclusion(image.shape[:2],zones+heads),5)
  # The canonical bed plane removes bed motion; outside-camera areas are invalid.
  reference=align_reference(reg,image.shape[:2])
  result=analyze(s['track'],bed_sample(image,reg),bed_sample(reference,reg),bed_sample(expected,reg),bed_sample(blocked,reg,outside=True),stamp)
  mask=result.pop('mask',None)
  if mask is not None:result['region']=camera_region(mask,reg,image.shape[:2])
 result.update(base,gcodeUpdated=meta['updated'],reportedLayer=int(layer),completedLayer=int(layer)-1,geometryVerified=True,temporalMaterialEvidence=result['status']=='anomaly',secondaryDetectorEvidence=result['status']=='anomaly',calibrationId=cfg['id'],comparisonSources=['bound-job-gcode','native-layer','registered-bed-camera','previously-observed-material'],message='Material impreso previamente observado ya no está en su posición; posible desprendimiento' if result['status']=='anomaly' else ('Segundo análisis visual: '+str(result.get('observedObjects',0))+' estructuras visibles en seguimiento' if result.get('observedObjects',0) else 'Segundo análisis visual: esperando observar material estable para aprender su referencia.'))
 if result['status']=='anomaly':result['capture']=optics.mark(jpeg,result['region'],result['message'])
 return result

def inspect(b,p,r,jpeg,stamp,job):
 try:result=_inspect(b,p,r,jpeg,stamp,job)
 except Exception as error:result=dict(status='unavailable',engine='temporal-bed-material-tracker',neuralModel=False,message='Segundo análisis visual no disponible; consulta el diagnóstico',errorType=type(error).__name__,job=job,timestamp=int(stamp*1000))
 with LOCK:STATUS[p['id']]={k:v for k,v in result.items() if k!='capture'}
 return result

def dispatch(b,p,r,result,job):
 """Confirmed secondary result enters the EXISTING15s incident clock immediately.
 Called on the event loop after analysis; never waits for ONNX/full-file planning.
 """
 if not result.get('secondaryDetectorEvidence') or result.get('status')!='anomaly' or result.get('confirmationFrames',0)<3:return False
 import vision,vision_regions
 live=b.printer(p['id']);meta=b.gcode_info(p['id']);current=b.READINGS.get(p['id'],{})
 if not live or not live.get('visionEnabled') or not live.get('cameraEnabled',True) or not live.get('layerInspectionEnabled',True):return False
 if vision.current_job(b,p['id'])!=job or result.get('job')!=job or not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=current.get('filename') or meta.get('updated')!=result.get('gcodeUpdated'):return False
 if any(live.get(k)!=p.get(k) for k in ('ip','port','serial','protocol','camera','cameraEnabled')) or vision_regions.effective(b,live,job)!=p.get('_visionZones',[]):return False
 if (live.get('layerCameraCalibration') or {}).get('id')!=result.get('calibrationId') or result.get('reportedLayer')!=current.get('layer') or not vision_phase.allows(current):return False
 if not 0<=time.time()-current.get('timestamp',0)/1000<=6 or not 0<=time.time()-result.get('timestamp',0)/1000<2 or not result.get('capture') or not result.get('region'):return False
 item=vision.INCIDENTS.get(p['id'])
 event=(job,meta['updated'],result.get('anchorId'))
 if item and item.job==job and item.status!='closed':
  if item.status!='acknowledged' or getattr(item,'secondaryEvent',None) in (None,event):return False
 # One lost anchor cannot repeatedly restart a closed/attended incident.
 with LOCK:
  s=STATE.get(p['id'],{})
  if s.get('lastEvent')==event:return False
  s['lastEvent']=event
 item=vision.Incident(p['id'],job,time.time());item.capture=result['capture'];item.captureNote=result['message'];item.captureRegion=result['region'];item.captureReason=result['kind'];item.secondaryEvent=event;vision.INCIDENTS[p['id']]=item;b.notify();return True

def prune(eligible):
 with LOCK:
  for m in (STATE,STATUS):
   for pid in list(m):
    if pid not in eligible:m.pop(pid,None)

async def worker(b):
 """Independent bounded temporal channel; shares existing camera connection.
 A slow full-geometry/ONNX task cannot prevent this channel inspecting layer2.
 """
 import asyncio,camera,vision,vision_regions,creator_heads
 tasks={};due={};last={}
 async def examine(p,job):
  pid=p['id']
  try:
   hub=camera.hub(dict(p,cameraReported=b.READINGS.get(pid,{}).get('cameraReported','')))
   jpeg,stamp=await asyncio.get_running_loop().run_in_executor(EXECUTOR,camera.snapshot_with_timestamp,hub)
   if stamp<=last.get(pid,0) or not 0<=time.time()-stamp<=2:return
   last[pid]=stamp;raw=dict(b.READINGS.get(pid,{}));live=b.printer(pid)
   if not live or vision.current_job(b,pid)!=job:return
   prepared=vision_regions.prepare(b,live,job);prepared['_headZones']=[]
   tracked=creator_heads.STATUS.get(pid,{})
   if abs(tracked.get('timestamp',0)-stamp*1000)<300:prepared['_headZones']=tracked.get('zones',[])
   result=await asyncio.get_running_loop().run_in_executor(EXECUTOR,inspect,b,prepared,raw,jpeg,stamp,job)
   dispatch(b,prepared,raw,result,job)
   # Reuse existing bounded local inspection records, no image upload/service.
   if hasattr(b,'connect') and hasattr(b,'write'):
    record=dict(result,secondaryDetector={k:v for k,v in result.items() if k!='capture'})
    __import__('layer_runner').record_review(b,pid,record)
   b.notify()
  except Exception as error:
   with LOCK:STATUS[pid]=dict(status='unavailable',engine='temporal-bed-material-tracker',neuralModel=False,job=job,errorType=type(error).__name__,message='Segundo análisis visual no disponible; consulta el diagnóstico',timestamp=int(time.time()*1000))
 while True:
  now=time.time();fleet=b.printers();eligible={p['id'] for p in fleet if p.get('visionEnabled') and p.get('cameraEnabled',True) and p.get('layerInspectionEnabled',True)};prune(eligible)
  for pid,task in list(tasks.items()):
   if task.done():
    try:task.result()
    except (Exception,asyncio.CancelledError):pass
    tasks.pop(pid,None)
  for p in fleet:
   pid=p['id'];r=b.READINGS.get(pid,{})
   if pid not in eligible or pid in tasks or now<due.get(pid,0):continue
   if not r.get('ok') or r.get('status')!='printing' or not 0<=now-r.get('timestamp',0)/1000<=6:
    with LOCK:STATE.pop(pid,None);STATUS[pid]=dict(status='waiting-print',engine='temporal-bed-material-tracker',neuralModel=False,message='Segundo análisis visual: esperando una impresión activa y datos recientes')
    continue
   job=vision.current_job(b,pid)
   if not job:continue
   due[pid]=now+.3;tasks[pid]=asyncio.create_task(examine(dict(p),job))
  await asyncio.sleep(.2)
