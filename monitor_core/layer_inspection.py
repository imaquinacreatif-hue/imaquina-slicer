"""Creator layer image inspection, separate from the approved Obico detector.
Inspects completed layers, visible geometry only, and never invents subpixel heights.
"""
import math,time,threading
import numpy as np
from PIL import Image,ImageDraw
import creator_optics as optics,layer_camera,layer_geometry,layer_appearance
LOCK=threading.Lock();PLANS={};STATE={};STATUS={}

def foreground(image,expected,bed,zones,material_color):
 h,w=image.shape[:2];excluded=optics.exclusion((h,w),zones)
 background=bed&~optics.dilate(expected,8)&~excluded
 ys,xs=np.where(background)
 if len(xs)<300:return None,None,'No hay suficiente cama visible para distinguir el material'
 stride=max(1,len(xs)//2000);xs=xs[::stride];ys=ys[::stride];X=xs/w;Y=ys/h
 matrix=np.column_stack((np.ones(len(xs)),X,Y,X*Y,X*X,Y*Y));rgb=image[ys,xs]
 # Fit bed illumination, trimming shadows/reflections before the final fit.
 keep=np.ones(len(xs),dtype=bool)
 for _ in range(3):
  coefficients=np.linalg.lstsq(matrix[keep],rgb[keep],rcond=None)[0];residual=np.linalg.norm(rgb-matrix@coefficients,axis=1);limit=np.quantile(residual[keep],.80)+1;keep=residual<=limit
 yy,xx=np.mgrid[:h,:w];XX=xx/w;YY=yy/h;design=np.stack((np.ones((h,w)),XX,YY,XX*YY,XX*XX,YY*YY),axis=-1)
 predicted=(design@coefficients).clip(0,255);noise=float(np.median(residual[keep]));threshold=max(22.,noise*3+10)
 contrast_error=None
 if material_color and isinstance(material_color,str) and len(material_color)==7:
  try:
   color=np.array([int(material_color[i:i+2],16) for i in (1,3,5)])
   if np.linalg.norm(color-np.median(predicted[bed],axis=0))<35:contrast_error='Material con poco contraste respecto a la cama'
  except ValueError:pass
 visible=(np.linalg.norm(image-predicted,axis=2)>threshold)&bed&~excluded
 # Remove isolated sensor noise; retain thin connected toolpaths.
 neighbours=np.zeros((h,w),dtype=np.uint8);padded=np.pad(visible,1)
 for dy in range(3):
  for dx in range(3):neighbours+=padded[dy:dy+h,dx:dx+w]
 visible&=neighbours>=3
 return visible,excluded,contrast_error

def foreign_region(image,visible,bed,expected,layers,registration,zones,reject=None):
 """New connected material outside every planned footprint and bed hardware.
 Compare with the registered empty-bed reference to reject permanent markings.
 """
 reference=registration.get('reference')
 if reference is None:return None
 from collections import deque
 h,w=image.shape[:2];rh,rw=reference.shape[:2]
 original=layer_geometry.homography(registration['referenceCorners'],registration.get('bedSize',256))
 current=layer_geometry.homography(registration['corners'],registration.get('bedSize',256))
 transform=original@np.linalg.inv(current)
 yy,xx=np.mgrid[:h,:w];coords=np.stack((xx/w,yy/h,np.ones((h,w))),axis=-1)@transform.T
 sx=np.clip(coords[:,:,0]/coords[:,:,2]*rw,0,rw-1);sy=np.clip(coords[:,:,1]/coords[:,:,2]*rh,0,rh-1)
 x0=np.floor(sx).astype(int);y0=np.floor(sy).astype(int);x1=np.minimum(x0+1,rw-1);y1=np.minimum(y0+1,rh-1);fx=(sx-x0)[:,:,None];fy=(sy-y0)[:,:,None]
 aligned=reference[y0,x0]*(1-fx)*(1-fy)+reference[y0,x1]*fx*(1-fy)+reference[y1,x0]*(1-fx)*fy+reference[y1,x1]*fx*fy
 delta=np.linalg.norm(image-aligned,axis=2)
 full=layer_geometry.raster(layers,len(layers),registration['corners'],(h,w),registration['vertical'],projective=registration.get('projective'),bed=registration.get('bedSize',256))
 footprint=layer_geometry.raster(layers,len(layers),registration['corners'],(h,w),bed=registration.get('bedSize',256))
 inner=bed&~optics.dilate(~bed,4)
 candidate=visible&inner&~optics.dilate(full|footprint|expected,6)&(delta>45)&~optics.exclusion((h,w),zones)
 seen=np.zeros((h,w),dtype=bool);best=None;best_area=0
 for y,x in zip(*np.where(candidate)):
  if seen[y,x]:continue
  queue=deque([(int(y),int(x))]);seen[y,x]=True;points=[]
  while queue:
   cy,cx=queue.popleft();points.append((cy,cx))
   for dy,dx in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
    ny,nx=cy+dy,cx+dx
    if 0<=ny<h and 0<=nx<w and candidate[ny,nx] and not seen[ny,nx]:seen[ny,nx]=True;queue.append((ny,nx))
  if len(points)<max(20,int(h*w*.00015)) or len(points)<=best_area:continue
  points=np.asarray(points);low=points.min(axis=0);high=points.max(axis=0);bh,bw=high-low+1
  if min(bw,bh)<3 or len(points)/(bw*bh)<=.3:continue
  if len(points)<48 and float(np.median(delta[points[:,0],points[:,1]]))<70:continue
  mask=np.zeros((h,w),dtype=bool);mask[points[:,0],points[:,1]]=True
  appearance=layer_appearance.material_change(image,aligned,mask)
  if not appearance['confirmed']:continue
  region=optics.region(mask)
  if reject and reject(region):continue
  best=region;best_area=len(points)
 if best:return best
 return None

def compare(layers,completed,image,registration,zones,color,reviewed=None):
 h,w=image.shape[:2];corners=registration['corners'];vertical=registration['vertical'];projective=registration.get('projective')
 if projective is not None:
  data=layers[completed-1]['segments']
  if len(data):
   centre=np.mean(data[:,:2],axis=0);q=layer_geometry.homography(corners,registration.get('bedSize',256))@np.array([*centre,1.])+np.asarray(projective)*layers[completed-1]['z']
   derivative=(np.asarray(projective[:2])*q[2]-q[:2]*projective[2])/q[2]**2
   resolution=(2.5 if registration.get('observedCorners',4)==4 else 4.)/max(1e-9,np.linalg.norm(derivative*[w,h]));registration=dict(registration,resolutionMm=float(resolution))
 expected=layer_geometry.raster(layers,completed,corners,(h,w),vertical,projective=projective,bed=registration.get('bedSize',256))
 bed_image=Image.new('1',(w,h));ImageDraw.Draw(bed_image).polygon([(int(x*w),int(y*h)) for x,y in corners],fill=1);bed=np.asarray(bed_image,dtype=bool)
 expected&=bed
 visible,excluded,error=foreground(image,expected,bed,zones,color)
 if visible is None:return dict(status='unobservable',message=error)
 foreign=foreign_region(image,visible,bed,expected,layers,registration,zones,(lambda region:reviewed('foreign-object',region)) if reviewed else None)
 if foreign:return dict(status='anomaly',kind='foreign-object',region=foreign,completedLayer=completed,expectedZ=layers[completed-1]['z'],message='Objeto o material nuevo fuera de las trayectorias previstas en la cama')
 # Include the entire active layer to avoid mistaking its new paths for a
 # fault. Future layers are not yet deposited and cannot excuse new material.
 # This also catches a shifted support protruding beyond today's envelope,
 # even when its new location lies inside the final model's footprint.
 active_layers=layers[:min(len(layers),completed+1)]
 active_expected=layer_geometry.raster(active_layers,len(active_layers),corners,(h,w),vertical,projective=projective,bed=registration.get('bedSize',256))&bed
 unexpected=foreign_region(image,visible,bed,active_expected,active_layers,registration,zones,(lambda region:reviewed('unexpected-structure',region)) if reviewed else None)
 if unexpected:return dict(status='anomaly',kind='unexpected-structure',region=unexpected,completedLayer=completed,expectedZ=layers[completed-1]['z'],message='Material desplazado o protuberancia fuera del volumen previsto hasta la capa actual; revisa la zona marcada')
 # Supports remain separately identifiable even beside a much larger part.
 support_layers=[dict(layer,segments=layer.get('supportSegments',np.empty((0,5)))) for layer in layers[:completed]]
 if not error and any(len(layer['segments']) for layer in support_layers):
  supports=layer_geometry.raster(support_layers,len(support_layers),corners,(h,w),vertical,projective=projective,bed=registration.get('bedSize',256))&bed
  # Only inspect support pixels separated from non-support material: a
  # hidden support behind/under the object is not evidence of detachment.
  other_layers=[dict(layer,segments=layer.get('otherSegments',layer['segments'])) for layer in active_layers]
  other=layer_geometry.raster(other_layers,len(other_layers),corners,(h,w),vertical,projective=projective,bed=registration.get('bedSize',256))
  support_missing=missing_structure(supports&~optics.dilate(other,3),visible,excluded)
  if support_missing:return dict(status='anomaly',kind='displaced-support',region=support_missing['region'],completedLayer=completed,expectedZ=layers[completed-1]['z'],structureMissingFraction=support_missing['missingFraction'],structurePixels=support_missing['pixels'],message='Falta un soporte visible previsto en su posición del G-code; puede haberse desprendido o desplazado')
 if error:return dict(status='unobservable',message=error)
 if expected.sum()<100:return dict(status='unobservable',message='Pieza demasiado pequeña o fuera del área visible')
 usable=expected&~excluded
 coverage=float(usable.sum()/max(1,expected.sum()))
 if coverage<.8:
  component=missing_structure(expected,visible,excluded)
  if component:return dict(status='anomaly',kind='missing-structure',completedLayer=completed,expectedZ=layers[completed-1]['z'],visibleFraction=coverage,region=component['region'],structureMissingFraction=component['missingFraction'],structurePixels=component['pixels'],message='Falta una estructura visible prevista en el G-code; revisa la zona marcada')
  return dict(status='occluded',visibleFraction=coverage,message='Esperando que los cabezales dejen visible la pieza')
 missing=usable&~optics.dilate(visible,2)
 ratio=float(missing.sum()/max(1,usable.sum()));base=dict(completedLayer=completed,expectedZ=layers[completed-1]['z'],visibleFraction=coverage,missingFraction=ratio,actualHeight=None,resolutionMm=registration.get('resolutionMm'),method='G-code-projected-geometry-and-image',heightMethod='calibrated-visual-estimate' if registration['metricHeight'] else None)
 if registration['metricHeight'] and layers[completed-1]['z']>=registration['resolutionMm']*2:
  expected_height=layers[completed-1]['z'];tolerance=max(registration['resolutionMm'],layers[completed-1]['height']*2)
  # Height estimate needs an identifiable silhouette; low fits never cause a pause.
  span=max(3.,tolerance*2,min(20.,expected_height*.6))
  offsets=np.unique(np.append(np.linspace(-min(expected_height*.85,span),span,9),0.))
  masks=[layer_geometry.raster(layers,completed,corners,(h,w),vertical,max(.1,(expected_height+d)/expected_height),projective=projective,bed=registration.get('bedSize',256))&bed&~excluded for d in offsets]
  roi=optics.dilate(np.logical_or.reduce(masks),3);observed=visible&roi
  fits=[float((m&observed).sum()/max(1,(m|observed).sum())) for m in masks];best=int(np.argmax(fits));nominal=float((usable&observed).sum()/max(1,(usable|observed).sum()))
  if fits[best]>.55 and fits[best]-nominal>.14:
   actual=expected_height+float(offsets[best]);base.update(actualHeight=actual,heightToleranceMm=tolerance,heightFit=fits[best])
   if abs(actual-expected_height)>tolerance:
    diff=(masks[best]^usable)&~excluded
    return dict(base,status='anomaly',kind='height-mismatch',region=optics.region(diff),message='Altura visual estimada '+str(round(actual,2))+' mm; prevista '+str(round(expected_height,2))+' mm')
 if missing.sum()>=45 and ratio>.35:
  return dict(base,status='anomaly',kind='missing-extrusion',region=optics.region(missing),message='Falta de material visible respecto a la capa terminada '+str(completed))
 # Check isolated planned structures too. A missing small tower or part must
 # not disappear into the total area of larger, correctly printed objects.
 component=missing_structure(expected,visible,excluded)
 if component:
  return dict(base,status='anomaly',kind='missing-structure',region=component['region'],structureMissingFraction=component['missingFraction'],structurePixels=component['pixels'],message='Falta una estructura prevista en el G-code de la capa terminada '+str(completed)+'; revisa la zona marcada')
 return dict(base,status='checked',message='Capa terminada comparada: sin anomalía visual suficiente')

def missing_structure(expected,visible,excluded):
 from collections import deque
 h,w=expected.shape;connected=optics.dilate(expected,2);seen=np.zeros_like(expected);best=None;near_visible=optics.dilate(visible,2)
 for y,x in zip(*np.where(connected)):
  if seen[y,x]:continue
  queue=deque([(int(y),int(x))]);seen[y,x]=True;points=[]
  while queue:
   cy,cx=queue.popleft()
   if expected[cy,cx]:points.append((cy,cx))
   for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)):
    ny,nx=cy+dy,cx+dx
    if 0<=ny<h and 0<=nx<w and connected[ny,nx] and not seen[ny,nx]:seen[ny,nx]=True;queue.append((ny,nx))
  if len(points)<60:continue
  ys,xs=np.asarray(points).T;usable=~excluded[ys,xs]
  if usable.mean()<.8:continue
  ys,xs=ys[usable],xs[usable];observed=near_visible[ys,xs];missing=~observed
  ratio=float(missing.mean())
  if missing.sum()<45 or ratio<.55:continue
  mask=np.zeros_like(expected);mask[ys[missing],xs[missing]]=True
  if best is None or int(missing.sum())>best['pixels']:best=dict(region=optics.region(mask),missingFraction=ratio,pixels=int(missing.sum()))
 return best

# Per-printer/job telemetry consensus, independent of image frame rate.
NATIVE_LAYERS={}
def native_layer_problem(pid,key,r,count):
 with LOCK:return _native_layer_problem(pid,key,r,count)

def _native_layer_problem(pid,key,r,count):
 import math
 stamp=r.get('timestamp');layer=r.get('layer');progress=r.get('progress')
 state=NATIVE_LAYERS.get(pid)
 if not state or state['key']!=key:
  state=dict(key=key,stamp=0,candidate=None,samples=0,accepted=None);NATIVE_LAYERS[pid]=state
 def reject(message):
  state.update(candidate=None,samples=0,accepted=None)
  return message
 if not isinstance(stamp,(int,float)) or isinstance(stamp,bool) or not math.isfinite(stamp):return reject('Esperando una lectura nativa fechada')
 if stamp<state['stamp']:return reject('Lectura de capa fuera de orden; esperando datos recientes')
 detail=(r.get('nativeNotices') or {}).get('detail',{})
 if isinstance(detail,dict) and 'printLayer' in detail and detail['printLayer']!=layer:return reject('La capa normalizada no coincide con la lectura nativa')
 if isinstance(layer,bool) or not isinstance(layer,(int,float)) or not math.isfinite(layer) or not float(layer).is_integer() or not 2<=layer<=count:return reject('Esperando el final de la primera capa y un contador válido')
 total=r.get('layers')
 if total is not None and total!=count:return reject('El total de capas nativo no coincide con el G-code')
 # A final-layer counter at the beginning is contradictory evidence, not proof
 # that all geometry was deposited. Never assume layer/percent are proportional.
 if isinstance(progress,(int,float)) and not isinstance(progress,bool) and math.isfinite(progress):
  if progress<=0 or (layer==count and progress<90):return reject('Contador de capa incompatible con el avance del trabajo; comparación pendiente')
 if stamp>state['stamp']:
  gap=stamp-state['stamp'];state['stamp']=stamp
  if gap>15000:state.update(candidate=None,samples=0,accepted=None)
  if state['candidate']==layer:state['samples']+=1
  else:state.update(candidate=layer,samples=1)
  if state['samples']>=3:state['accepted']=layer
 if state['accepted']!=layer:return 'Esperando tres lecturas nativas distintas y coherentes de la capa'
 return None

def inspect(b,p,r,jpeg,stamp):
 pid=p['id'];result=dict(status='waiting',message='Esperando datos de capa')
 try:
  if p.get('layerInspectionEnabled',True) is False:return publish(pid,dict(status='disabled',message='Comparación de capas desactivada'))
  job=b.vision.current_job(b,pid);meta=b.gcode_info(pid);layer=r.get('layer');now=time.time()
  if not job or not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return publish(pid,dict(status='waiting-gcode',message='Esperando G-code del trabajo actual'))
  if not r.get('ok') or r.get('status')!='printing' or now-r.get('timestamp',0)/1000>6 or now-stamp>2:return publish(pid,dict(status='stale',message='Esperando imagen y capa recientes'))
  if isinstance(layer,bool) or not isinstance(layer,(int,float)) or not float(layer).is_integer() or layer<2:
   NATIVE_LAYERS.pop(pid,None);STATE.pop(pid,None)
   return publish(pid,dict(status='waiting-first-layer',message='La primera capa debe terminar antes de comparar'))
  if not p.get('layerCameraCalibration'):return publish(pid,dict(status='calibration-required',completedLayer=int(layer)-1,message='Calibra la cámara una vez para comparar las capas'))
  import projection_check
  problem=projection_check.problem(p.get('layerCameraCalibration'))
  if problem:
   STATE.pop(pid,None)
   return publish(pid,dict(status='projection-calibration-required',completedLayer=int(layer)-1,geometryVerified=False,message=problem))
  key=(pid,meta['updated'],job);layers=PLANS.get(key)
  if layers is None:
   layers=__import__('geometry_cache').plan(b.DATA/'modelos'/(pid+'.gcode'))
   if len(PLANS)>8:PLANS.clear()
   PLANS[key]=layers
  r=__import__('layer_reference').reading(b,p,r,layers,meta);layer=r.get('layer')
  if layer<2:return publish(pid,dict(status='waiting-first-layer',message='La primera capa debe terminar antes de comparar'))
  problem=native_layer_problem(pid,key,r,len(layers))
  if problem:
   STATE.pop(pid,None)
   return publish(pid,dict(status='waiting-layer-confirmation',job=job,reportedLayer=layer,geometryVerified=False,message=problem))
  completed=int(layer)-1;state=STATE.get(pid)
  sample_settings=((p.get('layerCameraCalibration') or {}).get('id'),repr(p.get('_visionZones',[])),p.get('autoHeadExclusion',True))
  if not state or state['key']!=key or state.get('sampleSettings')!=sample_settings:
   state=dict(key=key,completed=completed,samples=0,lastStamp=0,kind=None,region=None,confirmed=None,sampleSettings=sample_settings,highestCompleted=completed);STATE[pid]=state
  elif state['completed']!=completed:
   state['highestCompleted']=completed

   # Every review must belong to one completed native layer. Reconfirm objects
   # too: never carry an old geometry result into a different reported layer.
   state.update(samples=0,lastStamp=0,kind=None,region=None,confirmed=None)

   state['completed']=completed
  image=optics.decode(jpeg);zones=p.get('_visionZones',[])+p.get('_headZones',[])
  registration,message=layer_camera.registered(b,p,image,zones)
  if not registration:
   state.update(samples=0,lastStamp=0,kind=None,region=None,confirmed=None,registrationCorners=None,registrationStamp=0)
   return publish(pid,dict(status='calibration-required' if not p.get('layerCameraCalibration') else 'registration-pending',completedLayer=completed,message=message))
  corners=registration.get('corners');previous_corners=state.get('registrationCorners');previous_stamp=state.get('registrationStamp',0)
  if stamp==previous_stamp and previous_corners is not None:return publish(pid,dict(status='waiting-fresh-frame',completedLayer=completed,message='Esperando una imagen distinta para confirmar la revisión'))
  if corners is not None:
   current=np.asarray(corners,dtype=float);previous=np.asarray(previous_corners,dtype=float) if previous_corners is not None else None
   stable=previous is not None and previous.shape==current.shape and 0<stamp-previous_stamp<=2 and float(np.max(np.linalg.norm((current-previous)*[image.shape[1],image.shape[0]],axis=1)))<=4
   if stamp>previous_stamp:state.update(registrationCorners=current.tolist(),registrationStamp=stamp)
   if not stable:
    state.update(samples=0,lastStamp=0,kind=None,region=None,confirmed=None)
    return publish(pid,dict(status='registration-pending',completedLayer=completed,message='Esperando dos imágenes con una referencia estable de cama'))
  if state.get('lastStamp') and stamp-state['lastStamp']>2:state.update(samples=0,lastStamp=0,kind=None,region=None,confirmed=None)
  selected=r.get('displaySlot') or r.get('reportedSlot');slot=next((s for s in r.get('slots',[]) if s.get('slot')==selected),{})
  import vision_feedback
  reviewed=lambda kind,region:vision_feedback.matches(b,p,job,meta['updated'],kind,image,region)
  result=compare(layers,completed,image,registration,zones,slot.get('color'),reviewed);
  if result.get('status')=='anomaly' and reviewed(result['kind'],result.get('region')):result=dict(status='reviewed-detection',message='Coincidencia visual revisada por el usuario para este trabajo; se siguen evaluando cambios')
  if result.get('status')=='anomaly':result['feedbackKey']=vision_feedback.remember_candidate(p,job,meta['updated'],result['kind'],image,result.get('region'))
  result.update(timestamp=int(stamp*1000),job=job,registration=registration['registration'],reportedLayer=int(layer),gcodeUpdated=meta['updated'],geometryVerified=True,comparisonSources=['bound-job-gcode','native-layer','registered-camera-frame','confirmed-xy-and-calibrated-z'],projectionValidation='user-confirmed-overlay-and-measured-height',nativeLayerVerified=True,nativeReadingTimestamp=r['timestamp'])
  if result['status']=='anomaly':
   if stamp-state['lastStamp']>=.8:
    previous=state.get('region');current=result.get('region');same=True
    if result['kind'] in ('foreign-object','missing-structure','unexpected-structure','displaced-support'):
     same=bool(previous and current and abs(previous['x']-current['x'])<.04 and abs(previous['y']-current['y'])<.04)
    state['samples']=state['samples']+1 if state['kind']==result['kind'] and same else 1;state['kind']=result['kind'];state['region']=current;state['lastStamp']=stamp
   result['confirmationFrames']=state['samples']
   if state['samples']<2:result.update(status='confirming',message='Verificando en una segunda imagen: '+result['message'])
   else:
    state['confirmed']=result;result['capture']=optics.mark(jpeg,result['region'],result['message'])
  else:state.update(samples=0,lastStamp=0,kind=None,region=None,confirmed=None)
  return publish(pid,result)
 except Exception as error:return publish(pid,dict(status='unavailable',message='Comparación de capas no disponible; revisa el estado del análisis',errorType=type(error).__name__))

def publish(pid,result):
 with LOCK:STATUS[pid]=result
 return result
