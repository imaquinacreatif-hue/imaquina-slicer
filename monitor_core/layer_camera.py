"""Printer-owned camera geometry with frame registration and explicit resolution."""
import base64,io,math,time,uuid,threading,itertools
from pathlib import Path
import numpy as np
from PIL import Image
import creator_optics as optics
import creator_support,layer_geometry
CACHE={}
REGISTRATION_LOCK=threading.RLock()

def points(values):
 if not isinstance(values,list) or len(values)!=4:raise ValueError('Selecciona las cuatro esquinas de la cama')
 result=[]
 for pair in values:
  if not isinstance(pair,list) or len(pair)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not .015<=v<=.985 for v in pair):raise ValueError('Esquinas no válidas o fuera de la imagen')
  result.append([float(v) for v in pair])
 a=np.asarray(result);v=np.roll(a,-1,axis=0)-a;cross=v[:,0]*np.roll(v[:,1],-1)-v[:,1]*np.roll(v[:,0],-1)
 if not (np.all(cross>1e-5) or np.all(cross<-1e-5)) or abs(np.dot(a[:,0],np.roll(a[:,1],-1))-np.dot(a[:,1],np.roll(a[:,0],-1)))<.03:raise ValueError('Las esquinas deben formar una cama completa sin cruces')
 return result

def prepare(p,payload):
 bed=payload.get('bedSize',[256,256])
 if not isinstance(bed,list) or len(bed)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 50<=v<=2000 for v in bed):raise ValueError('Dimensiones de cama no válidas')
 corners=points(payload.get('corners'));encoded=payload.get('image','')
 if not isinstance(encoded,str) or not encoded.startswith('data:image/jpeg;base64,') or len(encoded)>5_600_000:raise ValueError('Imagen de calibración no válida')
 try:jpeg=base64.b64decode(encoded.split(',',1)[1],validate=True);image=optics.decode(jpeg)
 except Exception:raise ValueError('No se pudo leer la imagen de calibración')
 if len(jpeg)>4_000_000:raise ValueError('Imagen demasiado grande')
 vertical=payload.get('vertical');metric=False;vector=[0.,0.];projective=None
 if vertical is not None:
  if not isinstance(vertical,dict):raise ValueError('Referencia vertical no válida')
  bottom,top=vertical.get('bottom'),vertical.get('top');mm=vertical.get('millimeters')
  if isinstance(mm,bool) or not isinstance(mm,(int,float)) or not math.isfinite(mm) or not 5<=mm<=200:raise ValueError('La referencia vertical debe medir de 5 a 200 mm')
  for pair in (bottom,top):
   if not isinstance(pair,list) or len(pair)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in pair):raise ValueError('Puntos verticales no válidos')
  vector=[(top[i]-bottom[i])/mm for i in range(2)]
  if math.hypot(vector[0]*image.shape[1],vector[1]*image.shape[0])*mm<12:raise ValueError('La referencia vertical es demasiado pequeña en la imagen')
  middle=vertical.get('middle');middle_mm=vertical.get('middleMillimeters')
  if not isinstance(middle,list) or len(middle)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not 0<=v<=1 for v in middle):raise ValueError('Selecciona la marca intermedia de la referencia')
  if isinstance(middle_mm,bool) or not isinstance(middle_mm,(int,float)) or not math.isfinite(middle_mm) or not 0<middle_mm<mm:raise ValueError('La altura intermedia debe ser menor que la superior')
  if top[1]>=middle[1] or middle[1]>=bottom[1]:raise ValueError('Selecciona base, marca intermedia y marca superior en ese orden')
  projective=layer_geometry.calibrate_vertical(corners,bottom,middle,top,middle_mm,mm,bed=bed)
  metric=True
 profile=dict(id=uuid.uuid4().hex,bedSize=bed,cameraSignature=[p.get('serial'),p.get('camera'),p.get('catalogId')],corners=corners,vertical=vector,metricHeight=metric,aspect=image.shape[1]/image.shape[0],updated=int(time.time()*1000),projective=projective,method='projective-camera-two-vertical-heights',heightReferenceMm=vertical['millimeters'] if metric else None)
 return profile,jpeg

def save(b,p,payload):
 profile,jpeg=prepare(p,payload)
 import projection_check
 verification=projection_check.consume(b,p,payload)
 profile.update(verification)
 folder=b.DATA/'camera_profiles';folder.mkdir(exist_ok=True);dest=folder/(p['id']+'.jpg');tmp=dest.with_suffix('.tmp');tmp.write_bytes(jpeg);tmp.replace(dest)
 with b.LOCK,b.connect() as c:
  latest=b.printer(p['id'])
  if not latest:raise ValueError('Impresora eliminada')
  latest['layerCameraCalibration']=profile;latest['layerInspectionEnabled']=True;b.write(c,'printer',latest)
 # Read a new SQLite connection after commit, before reporting a successful save.
 with b.LOCK:
  saved=b.printer(p['id'])
  if not saved or saved.get('layerCameraCalibration')!=profile:raise ValueError('No se pudo comprobar el guardado de la calibración para esta impresora')
  if dest.read_bytes()!=jpeg:raise ValueError('No se pudo comprobar la imagen de calibración guardada')
 CACHE.pop(p['id'],None);b.notify();return profile

def select_registration(candidates,corners,shape):
 """Choose observed matches jointly; retain the existing three-corner projection."""
 visible=[i for i,rows in enumerate(candidates) if rows]
 if len(visible)<3:return None
 original=np.asarray(corners);H,W=shape
 signed=lambda a:float(np.dot(a[:,0],np.roll(a[:,1],-1))-np.dot(a[:,1],np.roll(a[:,0],-1)))
 area=signed(original);best=None;best_key=None
 for combination in itertools.product(*(candidates[i] for i in visible)):
  if any(not math.isfinite(score) or score<.78 for _,score in combination):continue
  detected=[None]*4;scores=[0.]*4
  for i,(point,score) in zip(visible,combination):detected[i]=point;scores[i]=score
  if len(visible)==3:
   source=np.column_stack((original[visible],np.ones(3)));target=np.asarray([detected[i] for i in visible])
   try:detected=(np.column_stack((original,np.ones(4)))@np.linalg.solve(source,target)).tolist()
   except np.linalg.LinAlgError:continue
  try:points(detected)
  except ValueError:continue
  current=np.asarray(detected);ratio=signed(current)/area
  if not .6<ratio<1.5:continue
  # Equal correlations favour the original calibrated neighbourhood.
  distance=float(np.linalg.norm((current-original)*[W,H],axis=1).sum())
  key=(min(scores[i] for i in visible),sum(scores),-distance)
  if best_key is None or key>best_key:best_key=key;best=(detected,scores,visible)
 return best

def registered(b,p,image,zones):
 # Several auxiliary workers can register the same camera concurrently.
 with REGISTRATION_LOCK:return _registered(b,p,image,zones)

def _registered(b,p,image,zones):
 cfg=p.get('layerCameraCalibration')
 if not cfg:return None,'Calibra la cámara una vez para comparar la pieza con el G-code'
 if cfg.get('cameraSignature') is not None and cfg['cameraSignature']!=[p.get('serial'),p.get('camera'),p.get('catalogId')]:return None,'Cambió la cámara o la máquina; revisa su calibración'
 H,W=image.shape[:2]
 if abs(W/H-cfg['aspect'])>.03:return None,'Cambió el formato de cámara; vuelve a calibrarla'
 cached=CACHE.get(p['id'])
 if not cached or cached['id']!=cfg['id']:
  reference=optics.decode((b.DATA/'camera_profiles'/(p['id']+'.jpg')).read_bytes());cached=dict(id=cfg['id'],image=reference,centres=np.array(cfg['corners']));CACHE[p['id']]=cached
 reference=cached['image'];RH,RW=reference.shape[:2];candidates=[];excluded=optics.exclusion((H,W),zones)
 for corner,last in zip(cfg['corners'],cached['centres']):
  x,y=np.rint(np.array(corner)*[RW,RH]).astype(int);radius=8
  x0=max(0,x-radius);y0=max(0,y-radius);x1=min(RW,x+radius+1);y1=min(RH,y+radius+1);patch=reference[y0:y1,x0:x1]
  centre=np.array(last)*[W,H];sx0=max(0,int(centre[0]-W*.10));sy0=max(0,int(centre[1]-H*.15));sx1=min(W,int(centre[0]+W*.10)+1);sy1=min(H,int(centre[1]+H*.15)+1)
  candidate=optics.ncc(image[sy0:sy1,sx0:sx1],patch)
  matches=[];candidates.append(matches)
  if candidate is None:continue
  candidate=candidate.copy()
  for _ in range(4):
   cy,cx=np.unravel_index(np.argmax(candidate),candidate.shape);score=float(candidate[cy,cx])
   if score<.78:break
   dx=sx0+cx+(x-x0);dy=sy0+cy+(y-y0)
   candidate[max(0,cy-radius):cy+radius+1,max(0,cx-radius):cx+radius+1]=-1
   if excluded[max(0,dy-radius):min(H,dy+radius+1),max(0,dx-radius):min(W,dx+radius+1)].mean()>.2:continue
   matches.append(([dx/W,dy/H],score))
 selected=select_registration(candidates,cfg['corners'],(H,W))
 if selected is None:
  cached['centres']=np.array(cfg['corners'])
  return None,('Cama parcialmente oculta: se necesitan al menos tres esquinas observables' if sum(bool(v) for v in candidates)<3 else 'Las esquinas observadas no forman una cama válida')
 detected,scores,visible=selected;current=np.array(detected)
 cached['centres']=current
 projective=cfg.get('projective')
 if projective is not None:
  originalH=layer_geometry.homography(cfg['corners'],cfg.get('bedSize',256));currentH=layer_geometry.homography(detected,cfg.get('bedSize',256))
  scale=float((currentH[:,:2]*originalH[:,:2]).sum()/(originalH[:,:2]**2).sum());projective=(np.asarray(projective)*scale).tolist()
 return dict(corners=detected,bedSize=cfg.get('bedSize',256),reference=reference,referenceCorners=cfg['corners'],projective=projective,vertical=cfg['vertical'],metricHeight=cfg['metricHeight'],registration=min(scores[i] for i in visible),observedCorners=len(visible),resolutionMm=(2.5 if len(visible)==4 else 4.)/max(1e-9,math.hypot(cfg['vertical'][0]*W,cfg['vertical'][1]*H)) if cfg['metricHeight'] else None),'Cama registrada'
