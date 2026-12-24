"""Native speed fields and explicit, non-actuating camera inference checks."""
import time,math,hashlib,base64,threading
LOCK=threading.Lock();CHECKS={}

def read_speed(p,r,detail):
 from creator_support import is_creator
 if not is_creator(p,r):return
 value=detail.get('currentPrintSpeed')
 if not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value) and value>=0:
  r['speedReported']=value;r['speedSource']='printer-currentPrintSpeed'
  # A zero from the Creator field while printing is not verified movement speed.
  r['speed']=value if value>0 or r.get('status')!='printing' else None
 value=detail.get('printSpeedAdjust')
 if not isinstance(value,bool) and isinstance(value,(int,float)) and math.isfinite(value) and 0<=value<=1000:r['speedAdjustmentPercent']=value

def check_camera(b,p):
 with LOCK:guard=CHECKS.setdefault(p['id'],threading.Lock())
 if not guard.acquire(blocking=False):raise ValueError('La comprobación de esta cámara ya está en curso')
 try:return _check_camera(b,p)
 finally:guard.release()

def _check_camera(b,p):
 import camera,vision,vision_regions,creator_inference
 reading=b.READINGS.get(p['id'],{});job=vision.current_job(b,p['id'])
 h=camera.hub(dict(p,cameraReported=reading.get('cameraReported','')))
 jpeg,stamp=camera.snapshot_with_timestamp(h)
 if time.time()-stamp>5:raise ValueError('La cámara no tiene una imagen reciente para comprobar la IA')
 prepared=vision_regions.prepare(b,p,job)
 raw=vision.infer(b,dict(prepared),jpeg)
 manual=vision.infer(b,dict(prepared),vision_regions.masked(jpeg,prepared.get('_visionZones',[])))
 effective=creator_inference.run(b,prepared,jpeg,vision.infer)
 result=dict(id='vision-check-'+p['id'],printer=p['id'],timestamp=int(time.time()*1000),inputTimestamp=int(stamp*1000),imageSHA256=hashlib.sha256(jpeg).hexdigest(),engine=vision.engine(p),threshold=vision.threshold(p),rawConfidence=raw,manualExclusionsConfidence=manual,effectiveExclusionsConfidence=effective,visionEnabled=bool(p.get('visionEnabled')),activeJob=bool(job),visionState=dict(vision.STATUS.get(p['id'],{})),manualZones=prepared.get('_visionZones',[]),automaticZones=prepared.get('_headZones',[]),actuatesPrinter=False)
 with b.LOCK,b.connect() as c:b.write(c,'vision-check',result)
 b.notify()
 return dict(result,capture='data:image/jpeg;base64,'+base64.b64encode(jpeg).decode())
