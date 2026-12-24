"""Auxiliary layer analysis never blocks the approved fleet detector."""
import asyncio,time
import layer_inspection,nozzle_attachment,visual_evidence,vision_phase,visual_motion
TASKS={}
LIVE_TASKS={}

def record_review(b,pid,result):
 """Keep bounded review outcomes after a job ends or the application restarts."""
 if not hasattr(b,'connect') or not hasattr(b,'write'):return
 import json
 keys=('status','kind','job','completedLayer','expectedZ','actualHeight','resolutionMm','message','errorType','region','confirmationFrames','visibleFraction','missingFraction','structureMissingFraction','structurePixels','reportedLayer','gcodeUpdated','geometryVerified','comparisonSources','timestamp','nativeLayerVerified','nativeReadingTimestamp','attachmentEvidence','bedLossPixels','motionSpanMm','missingRegion','nozzleAttachment','temporalMaterial','temporalMaterialEvidence','nozzleBaselineEvidence','secondaryDetector','secondaryDetectorEvidence','engine','neuralModel','observedObjects','observedFrames','anchorId','motionVerified','motionPixels')
 observation={k:result[k] for k in keys if k in result}
 with b.LOCK,b.connect() as c:
  rid='inspection-'+pid;row=c.execute('SELECT data FROM records WHERE id=? AND kind=?',(rid,'vision-inspection')).fetchone()
  record=json.loads(row[0]) if row else dict(id=rid,printer=pid,observations=[])
  observations=record['observations']
  if observations and {k:v for k,v in observations[-1].items() if k!='recordedAt'}==observation:return
  observation['recordedAt']=int(time.time()*1000);record['observations']=(observations+[observation])[-32:];b.write(c,'vision-inspection',record)

def settings(p):return (p.get('layerInspectionEnabled',True),(p.get('layerCameraCalibration') or {}).get('id'),repr(p.get('_visionZones',[])),p.get('autoHeadExclusion',True))

def review(b,p,r,jpeg,stamp,job):
 try:visual_motion.observe(b,p,r,jpeg,stamp,job)
 except Exception:pass
 attachment=nozzle_attachment.inspect(b,p,r,jpeg,stamp,job)
 if attachment.get('status')=='anomaly':return layer_inspection.publish(p['id'],attachment)
 try:temporal=visual_evidence.inspect(b,p,r,jpeg,stamp,job)
 except Exception:temporal=dict(status='unavailable')
 if temporal.get('status')=='anomaly':return layer_inspection.publish(p['id'],temporal)
 if not vision_phase.allows(r):return layer_inspection.publish(p['id'],dict(status='waiting-deposition',nozzleAttachment=attachment))
 result=layer_inspection.inspect(b,p,r,jpeg,stamp)
 result['temporalMaterial']=temporal
 result['nozzleAttachment']={k:v for k,v in attachment.items() if k!='capture'}
 return result

def schedule(b,p,r,jpeg,stamp,job):
 pid=p['id'];signature=settings(p)
 if time.time()-stamp<=2 and pid not in LIVE_TASKS and (pid not in TASKS or TASKS[pid].done()):
  async def analyze():
   result=await asyncio.to_thread(review,b,dict(p),dict(r),jpeg,stamp,job)
   live=b.printer(pid)
   from vision import current_job
   if not live or current_job(b,pid)!=job or result.get('job') not in (None,job):
    layer_inspection.STATUS.pop(pid,None);return
   result['settingsSignature']=signature;record_review(b,pid,result);b.notify()
  TASKS[pid]=asyncio.create_task(analyze())
 result=layer_inspection.STATUS.get(pid,{})
 meta=b.gcode_info(pid);key=(pid,meta.get('updated'),job) if meta else None
 if result.get('temporalMaterialEvidence') is True:
  if (result.get('status')=='anomaly' and result.get('confirmationFrames',0)>=3 and result.get('job')==job and result.get('settingsSignature')==signature and meta and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename') and result.get('gcodeUpdated')==meta.get('updated') and result.get('reportedLayer')==r.get('layer') and vision_phase.allows(r) and 0<=time.time()-r.get('timestamp',0)/1000<=6 and 0<=time.time()-result.get('timestamp',0)/1000<2):return result
  return None
 if result.get('kind') in ('nozzle-attached-part','nozzle-blob'):
  if (result.get('attachmentEvidence') is True and result.get('geometryVerified') is True and result.get('status')=='anomaly' and result.get('job')==job and result.get('settingsSignature')==signature and meta and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename') and result.get('gcodeUpdated')==meta.get('updated') and result.get('reportedLayer')==r.get('layer') and vision_phase.allows(r) and type(r.get('layer')) in (int,float) and 1<=r['layer']<=r.get('layers',0) and 0<=time.time()-r.get('timestamp',0)/1000<=6 and 0<=time.time()-result.get('timestamp',0)/1000<2):return result
  return None
 layers=layer_inspection.PLANS.get(key)
 if not layers or not r.get('ok') or r.get('status')!='printing' or not 0<=time.time()-r.get('timestamp',0)/1000<=6:return None
 if layer_inspection.native_layer_problem(pid,key,r,len(layers)):return None
 layer=r.get('layer')
 if isinstance(layer,bool) or not isinstance(layer,(int,float)):return None
 if result.get('nativeLayerVerified') is True and result.get('status')=='anomaly' and result.get('job')==job and result.get('completedLayer')==layer-1 and result.get('settingsSignature')==signature and time.time()-result.get('timestamp',0)/1000<6:
  # Reject an otherwise fresh result if the G-code was replaced in this job.
  meta=b.gcode_info(pid)
  if (r.get('nativeNotices') or {}).get('detail',{}).get('printLayer',layer)!=layer:return None
  if meta and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename') and result.get('gcodeUpdated')==meta.get('updated') and result.get('geometryVerified') is True:return result
 return None

async def worker(b):
 """Fresh auxiliary images do not wait for the spaghetti inference to finish.
 One task per printer; snapshots, head recognition and comparison run in threads.
 The existing vision worker remains responsible for the approved incident clock.
 """
 import camera,creator_support,creator_heads,creator_optics,vision_regions,vision
 last={};next_due={}
 async def analyze(p,job):
  pid=p['id']
  try:
   hub=camera.hub(dict(p,cameraReported=b.READINGS.get(pid,{}).get('cameraReported','')))
   jpeg,stamp=await asyncio.to_thread(camera.snapshot_with_timestamp,hub)
   if stamp<=last.get(pid,0) or time.time()-stamp>2:return
   last[pid]=stamp;r=dict(b.READINGS.get(pid,{}));live=b.printer(pid)
   if not live or vision.current_job(b,pid)!=job or not live.get('visionEnabled'):return
   p=vision_regions.prepare(b,live,job);p['_headZones']=[]
   if creator_support.is_creator(p,r):
    zones=await asyncio.to_thread(creator_heads.detect,jpeg,pid,p.get('autoHeadExclusion',True))
    for zone in zones:
     if creator_optics.exclusion((100,100),p.get('_visionZones',[])+p['_headZones']+[zone]).mean()<=.70:p['_headZones'].append(zone)
   result=await asyncio.to_thread(review,b,p,r,jpeg,stamp,job)
   live=b.printer(pid)
   if not live or vision.current_job(b,pid)!=job or settings(p)!=settings(vision_regions.prepare(b,live,job)):
    layer_inspection.STATUS.pop(pid,None);return
   result['settingsSignature']=settings(p);record_review(b,pid,result);b.notify()
  except Exception as error:
   layer_inspection.publish(pid,dict(status='unavailable',message='Revisión de objetos esperando cámara o configuración',errorType=type(error).__name__));b.notify()
 while True:
  now=time.time();fleet=b.printers()
  eligible={p['id'] for p in fleet if p.get('visionEnabled') and p.get('cameraEnabled',True) and p.get('layerInspectionEnabled',True)}
  nozzle_attachment.prune(eligible)
  for pid,task in list(LIVE_TASKS.items()):
   if task.done():LIVE_TASKS.pop(pid,None)
   elif pid not in eligible:task.cancel();LIVE_TASKS.pop(pid,None)
  for p in fleet:
   pid=p['id'];r=b.READINGS.get(pid,{})
   if pid not in eligible or pid in LIVE_TASKS or now<next_due.get(pid,0):continue
   if not r.get('ok') or r.get('status')!='printing' or now-r.get('timestamp',0)/1000>6:continue
   job=vision.current_job(b,pid)
   if not job:continue
   next_due[pid]=now+.2;LIVE_TASKS[pid]=asyncio.create_task(analyze(dict(p),job))
  await asyncio.sleep(.2)
