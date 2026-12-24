"""Independent second-network watcher and contextual decision, no camera rewiring.
Neither a second vote nor a lone network score is a proof of a physical fault.
The existing Incident clock/controller is reused only after current-job evidence.
"""
import asyncio,hashlib,threading,time
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image,ImageDraw
import failure_detector as model,creator_optics as optics,layer_camera,layer_geometry,projection_check,vision_phase,part_motion
LOCK=threading.RLock();STATE={};STATUS={};EXECUTOR=ThreadPoolExecutor(max_workers=2,thread_name_prefix='failure-network2')
ALERT_THRESHOLD=.80;MIN_MARGIN=.15;MIN_FRAMES=3;MAX_FRAME_GAP=3.5

LABEL_ES={'blobbing':'acumulación de plástico','layer shift':'desplazamiento de capas','normal':'normal','spaghetti':'espagueti','stringing':'hilos entre piezas','under extrusion':'falta de extrusión','warping':'levantamiento de bordes'}
def enabled(p):return p.get('visionEnabled') is True and p.get('cameraEnabled',True) and p.get('layerInspectionEnabled',True) and p.get('failureModelEnabled',True)
def config(b,payload):
 p=b.printer(payload.get('id'))
 if not p or type(payload.get('enabled')) is not bool:raise ValueError('Selecciona una impresora y una opción válida')
 p['failureModelEnabled']=payload['enabled']
 with b.LOCK,b.connect() as c:b.write(c,'printer',p)
 with LOCK:STATE.pop(p['id'],None)
 b.notify();return dict(ok=True,enabled=p['failureModelEnabled'])

def overlap(a,b):
 aa=[a['x'],a['y'],a['x']+a['w'],a['y']+a['h']];bb=[b['x'],b['y'],b['x']+b['w'],b['y']+b['h']];return model.iou(aa,bb)
def region_mask(shape,region):return optics.exclusion(shape,[region])

def make_context(b,p,r,jpeg,stamp,job):
 meta=b.gcode_info(p['id']);cfg=p.get('layerCameraCalibration')
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return None,'waiting-gcode'
 if projection_check.problem(cfg):return None,'calibration-required'
 layer=r.get('layer');detail=(r.get('nativeNotices') or {}).get('detail') or {}
 if type(layer) not in (int,float) or not float(layer).is_integer() or not 1<=layer<=r.get('layers',0) or 'printLayer' in detail and detail['printLayer']!=layer:return None,'layer-conflict'
 image=optics.decode(jpeg);zones=p.get('_visionZones',[]);heads=p.get('_headZones',[])
 reg,message=layer_camera.registered(b,p,image,zones+heads)
 if not reg or reg.get('projective') is None:return None,'registration-pending'
 layers,complete=part_motion.early_plan(b.DATA/'modelos'/(p['id']+'.gcode'),int(layer))
 if len(layers)<layer or complete and len(layers)!=r.get('layers'):return None,'layer-conflict'
 h,w=image.shape[:2];expected=layer_geometry.raster(layers,int(layer),reg['corners'],(h,w),reg['vertical'],projective=reg['projective'],bed=reg['bedSize'])
 # Full calibrated build volume, not a G-code-footprint exclusion.
 import bed_context
 volume=bed_context.context(b,p,jpeg,r)
 if not volume:return None,'registration-pending'
 from nozzle_attachment import align_reference
 mask=Image.new('1',(w,h));draw=ImageDraw.Draw(mask)
 # Same hull logic as bed_context.mask, using only image-sized temporary pixels.
 pts=sorted(set(tuple(v) for v in volume))
 def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
 lo=[];hi=[]
 for v in pts:
  while len(lo)>=2 and cross(lo[-2],lo[-1],v)<=0:lo.pop()
  lo.append(v)
 for v in reversed(pts):
  while len(hi)>=2 and cross(hi[-2],hi[-1],v)<=0:hi.pop()
  hi.append(v)
 points=lo[:-1]+hi[:-1]
 if len(points)<3:return None,'registration-pending'
 draw.polygon([(round(x*w),round(y*h)) for x,y in points],fill=1)
 excluded=optics.exclusion((h,w),zones+heads);manual=optics.exclusion((h,w),zones);allowed=np.asarray(mask,dtype=bool)&~excluded
 return dict(image=image,reference=align_reference(reg,(h,w)),expected=expected,allowed=allowed,manual=manual,heads=heads,reg=reg,meta=meta,layer=int(layer),volume=volume,calibrationId=cfg['id'],stamp=stamp),None

def material_evidence(context,detection):
 """Model2 localises; geometry/observed pixels must independently corroborate.
 No normal part, bed logo, smooth shadow or occluded hardware becomes a fault
 merely because a classifier assigned a label to its bounding rectangle.
 """
 import layer_appearance
 image=context['image'];reference=context['reference'];shape=image.shape[:2];box=region_mask(shape,detection['region']);usable=box&context['allowed']
 if usable.sum()<45 or (box&context['manual']).sum()>.1*max(1,box.sum()):return None,'excluded-or-outside-volume'
 background=context['allowed']&~context['expected'];offset=np.median((image-reference)[background],axis=0) if background.sum()>100 else np.zeros(3)
 corrected=np.clip(image-offset,0,255);material=np.linalg.norm(corrected-reference,axis=2)>65
 excess=material&usable&~optics.dilate(context['expected'],5)
 # For a blob, unknown moving hardware is not independently confirmed plastic.
 if detection['label']=='spaghetti' or detection['label']=='blobbing' and context['heads']:
  from nozzle_attachment import components
  choices=[]
  for component in components(excess):
   if component.sum()>=45 and layer_appearance.material_change(corrected,reference,component)['confirmed']:choices.append(component)
  if choices:
   component=max(choices,key=lambda v:v.sum());return dict(region=optics.region(component),pixels=int(component.sum()),reason='material-outside-current-gcode'),None
 # A warp/shift/under-extrusion claim needs observed loss/displacement or a
 # completed-layer anomaly, not just appearance inside the expected part.
 pid=context.get('printer')
 if detection['label'] in ('warping','layer shift','under extrusion','blobbing'):
  import nozzle_attachment,layer_inspection
  rows=[part_motion.STATUS.get(pid,{}),nozzle_attachment.STATUS.get(pid,{}),layer_inspection.STATUS.get(pid,{})]
  for row in rows:
   if row.get('status')!='anomaly' or not row.get('geometryVerified') or row.get('job')!=context.get('job') or row.get('gcodeUpdated')!=context['meta'].get('updated') or row.get('reportedLayer',row.get('completedLayer',-2)+1)!=context['layer']:continue
   if not 0<=time.time()-row.get('timestamp',0)/1000<2 or not row.get('region') or overlap(row['region'],detection['region'])<.15:continue
   return dict(region=row['region'],reason='independent-observed-geometry',pixels=row.get('bedLossPixels',0)),None
 return None,'head-localisation-required' if detection['label']=='blobbing' and not context['heads'] else 'geometry-not-corroborated'

def decide(state,detections,context,stamp):
 # Normal is a real model class; it is never remapped to a fault class.
 normals=[v for v in detections if v['label']=='normal'];candidates=[]
 for item in detections:
  if item['label']=='normal' or item['confidence']<ALERT_THRESHOLD or item.get('margin',0)<MIN_MARGIN:continue
  if any(v['confidence']>=item['confidence'] and overlap(v['region'],item['region'])>.5 for v in normals):continue
  evidence,reason=material_evidence(context,item)
  candidates.append((item,evidence,reason))
 state.setdefault('tracks',[]);tracks=[];confirmed=[]
 for item,evidence,reason in candidates:
  old=next((v for v in state['tracks'] if v['label']==item['label'] and overlap(v['region'],item['region'])>.3),None)
  count=old['count']+1 if old and evidence and old['evidence'] and 0<stamp-old['stamp']<=MAX_FRAME_GAP else 1 if evidence else 0
  track=dict(label=item['label'],region=item['region'],count=count,evidence=bool(evidence),stamp=stamp);tracks.append(track)
  if evidence and count>=MIN_FRAMES:confirmed.append(dict(item,evidence=evidence,confirmationFrames=count))
 state['tracks']=tracks[:32]
 if confirmed:return max(confirmed,key=lambda v:v['confidence']),'confirmed'
 if candidates:return max((dict(item,pendingReason=reason,corroborated=bool(evidence)) for item,evidence,reason in candidates),key=lambda v:v['confidence']),'candidate'
 return None,'monitoring'

def evidence_episode(state,phase):
 # Reappearance after three genuinely quiet frames is a new event even at the
 # same coordinates. A brief occlusion does not repeatedly restart an alert.
 if phase=='confirmed':
  if not state.get('latched'):state['episode']=state.get('episode',0)+1;state['latched']=True
  state['quiet']=0
 elif phase=='monitoring':
  state['quiet']=state.get('quiet',0)+1
  if state['quiet']>=3:state['latched']=False
 else:state['quiet']=0
 return state.get('episode',0)

def process(b,p,r,jpeg,stamp,job):
 pid=p['id'];base=dict(model=model.MODEL_NAME,modelSha256=model.MODEL_SHA256,neuralModel=True,job=job,timestamp=int(stamp*1000),actuatesPrinter=False)
 if not enabled(p):return dict(base,status='disabled',message='Modelo neuronal 2 desactivado')
 if not vision_phase.allows(r) or not 0<=time.time()-r.get('timestamp',0)/1000<=6:return dict(base,status='waiting-print',message='Modelo neuronal 2: esperando impresión y datos recientes')
 if not 0<=time.time()-stamp<=2:return dict(base,status='stale',message='Modelo neuronal 2: esperando una imagen reciente')
 context,reason=make_context(b,p,r,jpeg,stamp,job)
 # Even with missing G-code/calibration, execute the genuine second network,
 # while marking comparison unavailable and prohibiting automatic decisions.
 import bed_context,vision_regions
 inference_input=vision_regions.masked(bed_context.mask(jpeg,context['volume'] if context else None),p.get('_visionZones',[]))
 prediction=model.DETECTOR.analyze(inference_input);base.update(prediction)
 if context is None:return dict(base,status=reason,message='Modelo neuronal 2 analizando; comparación visual pendiente',comparisonReady=False)
 context.update(printer=pid,job=job)
 key=(job,context['meta']['updated'],context['calibrationId'],repr(p.get('_visionZones',[])),p.get('ip'),p.get('port'),p.get('serial'),p.get('camera'),p.get('failureModelEnabled',True));digest=hashlib.sha256(jpeg).hexdigest()
 with LOCK:
  state=STATE.get(pid)
  if not state or state['key']!=key or stamp-state.get('stamp',stamp)>MAX_FRAME_GAP or r['layer']<state.get('layer',r['layer']):state=STATE[pid]=dict(key=key,tracks=[])
  if stamp<=state.get('stamp',0) or digest==state.get('digest'):return dict(base,status='waiting-fresh-frame',message='Modelo neuronal 2: esperando una imagen nueva',comparisonReady=True)
  result,phase=decide(state,prediction['detections'],context,stamp);episode=evidence_episode(state,phase);state.update(stamp=stamp,digest=digest,layer=r['layer'])
 base.update(status=phase,evidenceEpisode=episode,comparisonReady=True,gcodeUpdated=context['meta']['updated'],calibrationId=context['calibrationId'],reportedLayer=context['layer'],geometryVerified=True)
 if result:
  base.update(label=result['label'],confidence=result['confidence'],region=result.get('evidence',{}).get('region',result['region']),pendingReason=result.get('pendingReason'),confirmationFrames=result.get('confirmationFrames',0))
 if phase=='confirmed':
  import vision_feedback
  kind='network2-'+result['label'];region=base['region']
  if vision_feedback.matches(b,p,job,context['meta']['updated'],kind,context['image'],region):return dict(base,status='reviewed-appearance',message='Modelo neuronal 2: apariencia atendida para este trabajo')
  base.update(status='anomaly',kind=kind,evidence=result['evidence'],feedbackKey=vision_feedback.remember_candidate(p,job,context['meta']['updated'],kind,context['image'],region),message='Modelo neuronal 2 y comparación visual: posible '+LABEL_ES[result['label']])
  base['capture']=optics.mark(jpeg,region,base['message'])
 else:base['message']='Modelo neuronal 2: sospecha pendiente de confirmar' if phase=='candidate' else 'Modelo neuronal 2 analizando con comparación visual activa'
 return base

def dispatch(b,p,result,job):
 if result.get('status')!='anomaly' or result.get('confirmationFrames',0)<MIN_FRAMES or result.get('modelSha256')!=model.MODEL_SHA256 or not result.get('geometryVerified') or result.get('confidence',0)<ALERT_THRESHOLD or not result.get('evidence') or not result.get('capture') or not result.get('region') or result.get('evidenceEpisode',0)<1:return False
 import vision,vision_regions,vision_feedback
 pid=p['id'];live=b.printer(pid);r=b.READINGS.get(pid,{});meta=b.gcode_info(pid)
 if not live or not enabled(live) or not vision_phase.allows(r) or vision.current_job(b,pid)!=job or result.get('job')!=job:return False
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename') or meta.get('updated')!=result.get('gcodeUpdated') or r.get('layer')!=result.get('reportedLayer'):return False
 if any(live.get(k)!=p.get(k) for k in ('ip','port','serial','protocol','camera','cameraEnabled','failureModelEnabled','layerInspectionEnabled','visionEnabled')) or vision_regions.effective(b,live,job)!=p.get('_visionZones',[]):return False
 if (live.get('layerCameraCalibration') or {}).get('id')!=result.get('calibrationId') or not 0<=time.time()-r.get('timestamp',0)/1000<=6 or not 0<=time.time()-result.get('timestamp',0)/1000<2:return False
 item=vision.INCIDENTS.get(pid)
 if item and item.job==job and item.status!='closed':return False
 event=(job,meta['updated'],result['evidenceEpisode'],result.get('kind'),tuple(round(result['region'][k],2) for k in ('x','y','w','h')))
 with LOCK:
  state=STATE.get(pid)
  if not state or state.get('lastEvent')==event:return False
  state['lastEvent']=event
 item=vision.Incident(pid,job,time.time());item.capture=result['capture'];item.captureNote=result['message'];item.captureRegion=result['region'];item.captureReason=result['kind'];item.feedbackEvidence=vision_feedback.evidence(result.get('feedbackKey'));vision.INCIDENTS[pid]=item;b.notify();return True

def shared_frame(p,r):
 """Only consume the validated existing camera hub; never create a stream.
 Reading a missing/offline camera must not occupy the neural executor for12s.
 """
 import camera
 signature=(p.get('ip'),p.get('port'),p.get('serial'),p.get('code'),p.get('camera'),r.get('cameraReported',''),p.get('cameraActivate',False))
 with camera.LOCK:
  entry=camera.HUBS.get(p['id'])
  if not entry or entry[0][:7]!=signature:return None,0
  hub=entry[1]
 with hub.condition:
  if hub.stopped.is_set() or not hub.frame:return None,0
  if not 0<=time.time()-hub.updated<=2:return None,0
  hub.used=time.monotonic()
  return hub.frame,hub.updated

async def worker(b):
 import camera,vision,vision_regions,creator_heads
 tasks={};due={};last={}
 def capture_process(p,job):
  pid=p['id'];raw=dict(b.READINGS.get(pid,{}));live=b.printer(pid)
  if not live or not enabled(live) or vision.current_job(b,pid)!=job:return None,None
  jpeg,stamp=shared_frame(live,raw)
  if not jpeg or stamp<=last.get(pid,0) or not 0<=time.time()-stamp<=2:return None,None
  last[pid]=stamp;prepared=vision_regions.prepare(b,live,job);prepared['_headZones']=[];tracked=creator_heads.STATUS.get(pid,{})
  if abs(tracked.get('timestamp',0)-stamp*1000)<300:prepared['_headZones']=tracked.get('zones',[])
  return prepared,process(b,prepared,dict(b.READINGS.get(pid,{})),jpeg,stamp,job)
 async def examine(p,job):
  pid=p['id']
  try:
   prepared,result=await asyncio.get_running_loop().run_in_executor(EXECUTOR,capture_process,p,job)
   if result is None:
    with LOCK:STATUS[pid]=dict(status='waiting-camera',neuralModel=True,job=job,message='Modelo neuronal 2: esperando una imagen reciente')
    return
   if vision.current_job(b,pid)!=job:return
   dispatch(b,prepared,result,job)
   with LOCK:STATUS[pid]={k:v for k,v in result.items() if k not in ('capture','feedbackKey')}
   b.notify()
  except Exception as error:
   with LOCK:STATUS[pid]=dict(status='unavailable',neuralModel=True,model=model.MODEL_NAME,errorType=type(error).__name__,message='Modelo neuronal 2 no disponible; el detector existente continúa',job=job,timestamp=int(time.time()*1000))
   b.notify()
 while True:
  now=time.time();fleet=b.printers();ids={p['id'] for p in fleet}
  with LOCK:
   for pid in set(STATE)|set(STATUS):
    if pid not in ids:STATE.pop(pid,None);STATUS.pop(pid,None);due.pop(pid,None);last.pop(pid,None)
  for pid,task in list(tasks.items()):
   if task.done():
    try:task.result()
    except (Exception,asyncio.CancelledError):pass
    tasks.pop(pid,None)
  for p in fleet:
   pid=p['id'];raw=b.READINGS.get(pid,{})
   if pid in tasks or now<due.get(pid,0):continue
   if not enabled(p):
    with LOCK:STATE.pop(pid,None);STATUS[pid]=dict(status='disabled',neuralModel=True,message='Modelo neuronal 2 desactivado')
    continue
   if not vision_phase.allows(raw) or not 0<=now-raw.get('timestamp',0)/1000<=6:
    with LOCK:STATE.pop(pid,None);STATUS[pid]=dict(status='waiting-print',neuralModel=True,message='Modelo neuronal 2: esperando impresión y datos recientes')
    continue
   job=vision.current_job(b,pid)
   if not job:continue
   due[pid]=now+.5;tasks[pid]=asyncio.create_task(examine(dict(p),job))
  await asyncio.sleep(.2)
