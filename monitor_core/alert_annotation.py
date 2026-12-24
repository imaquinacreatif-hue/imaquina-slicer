"""Post-alert image annotation only. Never creates incidents or printer commands.
Replay the SAME captured JPEG with the SAME model/masks; map its native box back
from full frame or approved detail crop. Existing sensitivity is a fallback.
"""
import time
import numpy as np
import creator_optics,vision_regions

def select_box(outputs,rect,zones=(),required=None,tolerance=(1e-6,1e-6)):
 boxes,values=outputs
 if values.shape!=(1,845,1) or boxes.shape!=(1,845,1,4) or not np.isfinite(values).all() or not np.isfinite(boxes).all():raise ValueError('Salida de localización no válida')
 rx,ry,rw,rh=rect
 for index in np.argsort(values.reshape(-1))[::-1][:10]:
  score=float(values.reshape(-1)[index])
  if not .08<score<=1:continue
  x1,y1,x2,y2=np.clip(boxes.reshape(-1,4)[index],0,1).astype(float)
  if x2<=x1 or y2<=y1:continue
  x,y,w,h=rx+x1*rw,ry+y1*rh,(x2-x1)*rw,(y2-y1)*rh
  if required is not None and not (x-tolerance[0]<=required[0]<=x+w+tolerance[0] and y-tolerance[1]<=required[1]<=y+h+tolerance[1]):continue
  # Do not mark a box wholly hidden by an exclusion. Masks are never modified.
  if any(z['x']<=x and z['y']<=y and z['x']+z['w']>=x+w and z['y']+z['h']>=y+h for z in zones):continue
  return dict(region=dict(x=x,y=y,w=w,h=h),confidence=score)
 return None

def native_region(jpeg,zones,detector=None):
 from native_detector import DETECTOR
 import cv2
 detector=detector or DETECTOR
 masked=vision_regions.masked(jpeg,zones)
 with detector.lock:
  detector.load();image=cv2.imdecode(np.frombuffer(masked,np.uint8),cv2.IMREAD_COLOR)
  if image is None or image.size==0:raise ValueError('Captura de alerta no válida')
  h,w=image.shape[:2];name=detector.session.get_inputs()[0].name
  def run(frame):
   resized=cv2.resize(frame,(416,416),interpolation=cv2.INTER_LINEAR)
   tensor=np.transpose(cv2.cvtColor(resized,cv2.COLOR_BGR2RGB),(2,0,1))[None].astype(np.float32)/255.
   return detector.session.run(None,{name:tensor})
  result=select_box(run(image),(0,0,1,1),zones)
  if result:return dict(result,method='native-model-box')
  # The approved decision detector also checks bounded detail proposals. Repeat
  # those proposals only for a box, without changing its decisions or settings.
  from spaghetti_detail import candidates
  started=time.monotonic();best=None
  for x,y,size,cx,cy in candidates(image):
   if time.monotonic()-started>1:break
   result=select_box(run(image[y:y+size,x:x+size]),(x/w,y/h,size/w,size/h),zones,required=(cx/w,cy/h),tolerance=(1/w,1/h))
   if result and (best is None or result['confidence']>best['confidence']):best=dict(result,method='native-model-detail-box')
  return best

def locate(jpeg,zones,score,infer,native=True):
 if native:
  try:result=native_region(jpeg,zones)
  except Exception:result=None
  if result:
   region=result['region'];return dict(result,capture=creator_optics.mark(jpeg,region,'Zona detectada por el modelo'))
 return vision_regions.locate(jpeg,zones,score,infer)
