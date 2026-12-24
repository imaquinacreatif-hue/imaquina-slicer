"""Job-scoped visual false-positive memory. Never creates spatial exclusions.
A different kind, colour, texture, size, location, calibration or job is evaluated again.
"""
import base64,hashlib,json,threading,uuid
import numpy as np
from PIL import Image
LOCK=threading.RLock();CANDIDATES={};CACHE={}
def context(p,job,revision):
 return [p['id'],job,revision,(p.get('layerCameraCalibration') or {}).get('id')]
def signature(image,region):
 h,w=image.shape[:2]
 try:
  values=[float(region[k]) for k in ('x','y','w','h')]
  if not all(np.isfinite(values)) or min(values[2:])<=0:return None
  x,y,rw,rh=values;x0=max(0,int(x*w));y0=max(0,int(y*h));x1=min(w,int(np.ceil((x+rw)*w)));y1=min(h,int(np.ceil((y+rh)*h)))
  if x1-x0<3 or y1-y0<3 or (x1-x0)*(y1-y0)>16384:return None
  patch=np.asarray(Image.fromarray(image[y0:y1,x0:x1].clip(0,255).astype('uint8')).resize((24,24),Image.Resampling.BILINEAR),dtype=float)
  native=image[y0:y1,x0:x1].clip(0,255).astype('uint8')
  return dict(region=values,rgb=patch.round().astype(int).reshape(-1).tolist(),native=base64.b64encode(native.tobytes()).decode('ascii'),shape=list(native.shape))
 except (KeyError,TypeError,ValueError):return None
def same(a,b):
 try:
  ra=np.array(a['region']);rb=np.array(b['region'])
  # Narrow image correspondence, not a reusable rectangular mask.
  if not np.isfinite(ra).all() or not np.isfinite(rb).all():return False
  if np.max(np.abs(ra[:2]-rb[:2]))>.008 or np.max(np.abs(ra[2:]-rb[2:]))>.008:return False
  if np.max(np.abs(ra[2:]-rb[2:])/np.maximum(ra[2:],.005))>.12:return False
  if a.get('shape')!=b.get('shape'):return False
  na=np.frombuffer(base64.b64decode(a['native'],validate=True),dtype=np.uint8).astype(float);nb=np.frombuffer(base64.b64decode(b['native'],validate=True),dtype=np.uint8).astype(float)
  if len(na)!=len(nb) or len(na)>49152:return False
  native=np.abs(na-nb)
  if native.size==0 or np.mean(native>28)>.005 or np.max(native)>70:return False
  aa=np.asarray(a['rgb'],dtype=float).reshape(24,24,3);bb=np.asarray(b['rgb'],dtype=float).reshape(24,24,3)
  if not np.isfinite(aa).all() or not np.isfinite(bb).all():return False
  difference=np.abs(aa-bb)
  if float(difference.mean())>7 or float(np.quantile(difference,.95))>20:return False
  # New thin material must invalidate even when the patch mean hardly changes.
  if np.mean(np.max(difference,axis=2)>28)>.015:return False
  for axis in (0,1):
   if np.mean(np.abs(np.diff(aa,axis=axis)-np.diff(bb,axis=axis)))>5:return False
  return True
 except (KeyError,TypeError,ValueError):return False
def path(b,pid):return b.DATA/'vision_feedback'/(hashlib.sha256(pid.encode()).hexdigest()+'.json')
def load(b,pid):
 dest=path(b,pid);key=str(dest)
 if key not in CACHE:
  try:
   if dest.stat().st_size>4000000:raise ValueError()
   value=json.loads(dest.read_text());assert isinstance(value,dict) and isinstance(value.get('entries'),list)
   CACHE[key]=value
  except (OSError,ValueError,AssertionError):CACHE[key]=dict(context=None,entries=[])
 return CACHE[key]
def matches(b,p,job,revision,kind,image,region):
 sig=signature(image,region)
 if not sig:return False
 with LOCK:
  data=load(b,p['id'])
  return data.get('context')==context(p,job,revision) and any(e.get('kind')==kind and same(e.get('signature',{}),sig) for e in data['entries'])
def remember_candidate(p,job,revision,kind,image,region):
 sig=signature(image,region)
 if not sig:return None
 key=uuid.uuid4().hex
 with LOCK:
  CANDIDATES[key]=dict(context=context(p,job,revision),kind=kind,signature=sig)
  while len(CANDIDATES)>128:CANDIDATES.pop(next(iter(CANDIDATES)))
 return key
def evidence(key):
 with LOCK:return CANDIDATES.get(key)
def save(b,p,item,is_failure):
 if type(is_failure) is not bool:raise ValueError('Indica si es un fallo de impresión')
 job=b.vision.current_job(b,p['id']);meta=b.gcode_info(p['id']) or {}
 if item.job!=job:raise ValueError('El trabajo cambió; la revisión anterior no se aplicará')
 if getattr(item,'simulated',False):return dict(saved=False,reason='simulated')
 ev=getattr(item,'feedbackEvidence',None)
 if is_failure:return dict(saved=True,learned=False)
 if not ev or ev['context']!=context(p,job,meta.get('updated')):return dict(saved=False,learned=False,reason='no-matching-visual-evidence')
 with LOCK:
  data=load(b,p['id']);ctx=ev['context']
  entries=list(data['entries']) if data.get('context')==ctx else []
  entries.append(dict(kind=ev['kind'],signature=ev['signature']));data=dict(context=ctx,entries=entries[-12:])
  dest=path(b,p['id']);dest.parent.mkdir(exist_ok=True);tmp=dest.with_suffix('.tmp')
  try:
   tmp.write_text(json.dumps(data,separators=(',',':')));tmp.replace(dest)
  finally:
   if tmp.exists():tmp.unlink()
  CACHE[str(dest)]=data
 return dict(saved=True,learned=True,scope='current-job-and-calibration')
