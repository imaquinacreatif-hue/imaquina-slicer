"""Shared native deposition evidence; independent of G-code/model/calibration."""
import math,threading
LOCK=threading.RLock();OBSERVATIONS={}

def number(v):return type(v) in (int,float) and math.isfinite(v)

def allows(r):
 if not r.get('ok') or r.get('status')!='printing':return False
 layer=r.get('layer');progress=r.get('progress');elapsed=r.get('elapsed')
 if number(layer) and layer<=0:return False
 if number(progress) and progress<0:return False
 if number(elapsed) and elapsed<=0:return False
 if progress==0:
  # Some firmwares round progress to zero for minutes. Require two DISTINCT
  # current native polls with a growing timer and real XY/material evidence.
  d=(r.get('nativeNotices') or {}).get('detail') or {};identity=d.get('ipAddr') or r.get('printerId')
  pos=d.get('coordinate') or r.get('position');stamp=r.get('timestamp');key=(identity,r.get('filename'))
  if not identity or not key[1] or not number(stamp) or not number(layer) or layer<1 or not number(elapsed):return False
  valid=isinstance(pos,(list,tuple)) and len(pos)==3 and all(number(v) and abs(v)<2000 for v in pos)
  with LOCK:
   previous=OBSERVATIONS.get(key)
   if previous and previous['stamp']==stamp:return previous['allowed']
   if len(OBSERVATIONS)>256:OBSERVATIONS.clear()
   allowed=False
   if previous and 0<stamp-previous['stamp']<=15000 and elapsed>previous['elapsed'] and layer>=previous['layer'] and layer<=previous['layer']+1:
    moving=valid and previous['pos'] is not None and math.hypot(pos[0]-previous['pos'][0],pos[1]-previous['pos'][1])>=.5
    growth=number(r.get('cumulativeMeters')) and number(previous['material']) and r['cumulativeMeters']>previous['material']
    allowed=bool(moving or growth or previous['allowed'])
   OBSERVATIONS[key]=dict(stamp=stamp,elapsed=elapsed,layer=layer,pos=list(pos) if valid else None,material=r.get('cumulativeMeters'),allowed=allowed)
   return allowed
 return bool(number(progress) and progress>0 or number(layer) and layer>=1 and number(elapsed) and elapsed>0)
