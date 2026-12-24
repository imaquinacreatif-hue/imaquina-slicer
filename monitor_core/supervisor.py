"""Common capability and pipeline supervisor. No printer controls or imagined data."""
import math,re,time,threading
LOCK=threading.RLock();CLIENT={};HISTORY={};DOCUMENTS={}

def dimensions(p,r,catalog):
 d=(r.get('nativeNotices') or {}).get('detail') or {}
 raw=d.get('measure');match=re.fullmatch(r'\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*',str(raw or ''))
 if match:
  values=[float(v) for v in match.groups()]
  if all(50<=v<=2000 for v in values):return values,'native'
 values=p.get('bedSize')
 if 'bedSize' in p.get('autoSpecificationFields',[]) and p.get('technicalSpecsIdentity')!=[p.get(k) for k in ('brand','model','catalogId')]:values=None
 if isinstance(values,list) and len(values) in (2,3) and all(type(v) in (int,float) and math.isfinite(v) and 50<=v<=2000 for v in values):return values,'configured'
 return None,'unavailable'

def report_client(b,payload):
 if not isinstance(payload,dict):raise ValueError('Diagnóstico no válido')
 if payload.get('phase') not in ('fetching','queued','parsing','timing','phase-plan','ready','error','groups','junctions','lookahead-backward','lookahead-forward','packing','downloading','cached','compact-retry','segments'):raise ValueError('Etapa no válida')
 pid=payload.get('id');p=b.printer(pid)
 if not p:raise ValueError('Impresora no válida')
 meta=b.gcode_info(pid)
 if not meta or payload.get('updated')!=meta.get('updated') or payload.get('job')!=meta.get('jobId'):return {'accepted':False}
 viewer_id=payload.get('viewerId','legacy')
 if not isinstance(viewer_id,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',viewer_id):raise ValueError('Identificador de visor no válido')
 allowed=('stage','current','total','viewerId','phase','bytes','layers','moves','duration','error','attempt','syncStatus','syncSource','lastMatch','offset','headState','headLogical','headPhysical','headRevision','headVerified','nativeLayer','simulatedLayer','finalStatus')
 row={k:payload[k] for k in allowed if k in payload and (isinstance(payload[k],(str,int,float,bool)) or payload[k] is None)}
 # Never store a browser exception verbatim: it can contain file names/URLs.
 if 'error' in row:row['error']='parser-failed'
 row.update(job=meta.get('jobId'),updated=meta['updated'],timestamp=int(time.time()*1000))
 with LOCK:
  CLIENT[pid]=row;HISTORY[pid]=(HISTORY.get(pid,[])+[dict(row)])[-24:]
 __import__('recovery_engine').viewer_report(b,pid,row)
 __import__('animation_audit').record(b,pid,row)
 return {'accepted':True}

def snapshot(b,fleet,rows=None):
 import vision_phase,projection_check,layer_inspection,visual_motion
 now=time.time()*1000;out={};resilience=__import__('fleet_resilience').snapshot(fleet)
 models={d['printer']:d for _,k,d in (rows or b.records()) if k=='gcode'}
 for p in fleet:
  pid=p['id'];r=b.READINGS.get(pid,{}) or {};meta=models.get(pid);fresh=r.get('ok') is True and 0<=now-r.get('timestamp',0)<=15000
  job=b.vision.current_job(b,pid);bound=bool(meta and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename'))
  dims,source=dimensions(p,r,b.connection_setup.CATALOG)
  cfg=p.get('layerCameraCalibration') or {};camera=p.get('cameraEnabled') is not False and bool(p.get('camera') or r.get('cameraReported'))
  issue=projection_check.problem(cfg) if camera else 'camera-unavailable'
  with LOCK:client=dict(CLIENT.get(pid,{}));history=list(HISTORY.get(pid,[]))
  if not meta:phase='waiting-file'
  elif not bound:phase='unbound-file'
  elif client.get('updated')!=meta.get('updated') or client.get('job')!=job:phase='awaiting-viewer'
  elif now-client.get('timestamp',0)>30000:phase='viewer-stale'
  else:phase=client.get('phase','awaiting-viewer')
  review=layer_inspection.STATUS.get(pid,{})
  visual_status='calibration-required' if issue else 'monitoring' if review.get('status') in ('checked','anomaly','confirming') else review.get('status','waiting')
  native_vision=b.vision.STATUS.get(pid,{}) if hasattr(b.vision,'STATUS') else {}
  spaghetti='monitoring' if native_vision.get('status')=='monitoring' and 0<=now-native_vision.get('timestamp',0)<=15000 else 'waiting'
  detectors=dict(spaghetti=spaghetti,foreignObject=visual_status,purgeTower='requires-labelled-tower-and-visible-reference' if not issue else visual_status,detachedPart=visual_status,nozzleAttachment=(review.get('nozzleAttachment') or {}).get('status','requires-visible-head-and-observed-deposit') if not issue else visual_status,missingExtrusion=visual_status)

  out[pid]=dict(animationRecovery=__import__('animation_audit').snapshot(b,pid),recovery=__import__('recovery_engine').snapshot(b,pid),resilience=dict(resilience.get(pid,{}),checks=__import__('fleet_resilience').audit(p,r,meta,job,now)),currentFileRequest=__import__('current_file').STATUS.get(pid,{}),comparison=native_vision.get('comparison'),connection='fresh' if fresh else 'waiting',dimensions=dims,dimensionSource=source,filePhase=phase,fileBytes=meta.get('size') if meta else None,bound=bound,client=client,history=history,cameraAvailable=camera,calibrationSaved=bool(cfg),heightCalibrated=bool(cfg.get('metricHeight')),projectionProblem=issue,registrationStatus=review.get('status'),visualMotion=visual_motion.OBSERVED.get(pid,{}),detectors=detectors,documentation=DOCUMENTS.get(pid,{}),physicalSynchronizationVerified=False)
 return out

async def worker(b):
 import asyncio,app_preferences,technical_docs
 attempted={}
 while True:
  if app_preferences.load(b.DATA)['internetAllowed']:
   for p in b.printers():
    key=(p['id'],p.get('brand'),p.get('model'))
    if time.monotonic()-attempted.get(key,-100000)>86400:
     attempted[key]=time.monotonic()
     result=await asyncio.to_thread(technical_docs.lookup,b,p)
     result['configurationApplied']=technical_docs.apply_specs(b,p,result)
     if app_preferences.load(b.DATA)['internetAllowed']:DOCUMENTS[p['id']]=result;b.notify()
  await asyncio.sleep(10)
