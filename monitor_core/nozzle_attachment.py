"""Conservative early-layer bed-loss + nozzle co-motion evidence, not an ML claim.
No printer writes. Unknown/occluded/head-untracked observations never assert a fault.
"""
import hashlib,math,threading,time
import numpy as np
from PIL import Image,ImageDraw
import creator_optics as optics,layer_camera,layer_geometry,projection_check,vision_phase
LOCK=threading.Lock();STATE={};STATUS={}

def components(mask):
 from collections import deque
 seen=np.zeros_like(mask);h,w=mask.shape
 for y,x in zip(*np.where(mask)):
  if seen[y,x]:continue
  queue=deque([(y,x)]);seen[y,x]=True;pts=[]
  while queue:
   cy,cx=queue.popleft();pts.append((cy,cx))
   for dy,dx in ((-1,0),(1,0),(0,-1),(0,1)):
    ny,nx=cy+dy,cx+dx
    if 0<=ny<h and 0<=nx<w and mask[ny,nx] and not seen[ny,nx]:seen[ny,nx]=True;queue.append((ny,nx))
  if len(pts)>=16:
   a=np.asarray(pts);m=np.zeros_like(mask);m[a[:,0],a[:,1]]=True;yield m

def align_reference(reg,shape):
 ref=reg['reference'];h,w=shape;rh,rw=ref.shape[:2]
 a=layer_geometry.homography(reg['referenceCorners'],reg.get('bedSize',256));b=layer_geometry.homography(reg['corners'],reg.get('bedSize',256))
 yy,xx=np.mgrid[:h,:w];q=np.stack((xx/w,yy/h,np.ones((h,w))),axis=-1)@(a@np.linalg.inv(b)).T
 sx=np.clip(np.rint(q[:,:,0]/q[:,:,2]*rw).astype(int),0,rw-1);sy=np.clip(np.rint(q[:,:,1]/q[:,:,2]*rh).astype(int),0,rh-1)
 return ref[sy,sx]

def bed_point(point,reg):
 q=np.linalg.inv(layer_geometry.homography(reg['corners'],reg.get('bedSize',256)))@np.array([*point,1.]);return q[:2]/q[2]

def observe(state,image,reg,expected,heads,manual,stamp,native=None):
 """All coordinates are observed camera points; compare motion in bed coordinates."""
 h,w=image.shape[:2];base=align_reference(reg,(h,w));delta=np.linalg.norm(image-base,axis=2)
 canvas=Image.new('1',(w,h));ImageDraw.Draw(canvas).polygon([(int(x*w),int(y*h)) for x,y in reg['corners']],fill=1);bed=np.asarray(canvas,dtype=bool)
 manual_mask=optics.exclusion((h,w),manual);body=optics.exclusion((h,w),heads)
 # Reference difference alone is not enough: reject smooth illumination changes.
 material=(delta>65)&bed&~manual_mask
 from layer_appearance import material_change
 # Do not learn deposits where the moving hardware currently occludes the bed.
 occluded=optics.dilate(body,10);seen=state.setdefault('seen',np.zeros((h,w),bool));previous=state.get('deposit')
 deposit=material&expected&~occluded
 if previous is not None and 0<stamp-state.get('stamp',0)<=2:
  stable=deposit&previous
  for component in components(stable):
   if component.sum()>=45 and material_change(image,base,component)['confirmed']:seen|=component
 state['deposit']=deposit
 missing=seen&~optics.dilate(material,2)&~occluded&~manual_mask
 # Require a whole previously observed component to disappear, not just thin edges.
 lost=None
 for c in components(seen):
  area=int(c.sum());usable=c&~occluded&~manual_mask
  if area>=45 and usable.sum()>=area*.8 and (missing&c).sum()>=area*.55:lost=c if lost is None else lost|c
 candidates=[]
 for head in heads:
  # Only a protrusion BELOW a recognized hardware body is inspected. Manual
  # exclusions remain authoritative; no broad exclusion is silently removed.
  x,y,bw,bh=[head[k] for k in ('x','y','w','h')];roi=np.zeros((h,w),bool)
  left=max(0,int((x-bw*.2)*w));right=min(w,int((x+bw*1.2)*w));top=max(0,int((y+bh)*h)+2);bottom=min(h,top+max(10,int(bh*h)))
  roi[top:bottom,left:right]=True
  candidate=material&roi&~body
  if native is not None:
   cx,cy=native['center'];rad=native['radius'];patch=image[cy-rad:cy+rad+1,cx-rad:cx+rad+1];diff=np.linalg.norm(patch-native['baseline'],axis=2)>70
   changed=np.zeros((h,w),bool);changed[cy-rad:cy+rad+1,cx-rad:cx+rad+1]=diff;candidate&=changed
  for c in components(candidate):
   ys0,xs0=np.where(c)
   if xs0.min()<=left+1 or xs0.max()>=right-2 or ys0.max()>=bottom-2:continue
   if c.sum()<20 or not material_change(image,base,c)['confirmed']:continue
   ys,xs=np.where(c);point=[float(xs.mean()/w),float(ys.mean()/h)];hp=[x+bw/2,y+bh]
   candidates.append(dict(mask=c,region=optics.region(c),point=bed_point(point,reg),head=bed_point(hp,reg),area=int(c.sum()),color=np.mean(image[c],axis=0)))
 tracks=[]
 candidates=sorted(candidates,key=lambda v:v['area'],reverse=True)[:8]
 for c in candidates:
  best=None
  for old in state.get('tracks',[]):
   offset=c['point']-c['head'];oldoff=old['point']-old['head'];motion=np.linalg.norm(c['head']-old['head'])
   if .5<=c['area']/old['area']<=2 and np.linalg.norm(offset-oldoff)<=4 and np.linalg.norm(offset-old.get('originOffset',oldoff))<=4 and np.linalg.norm(c['color']-old['color'])<60 and motion<=60:
    if best is None or np.linalg.norm(offset-oldoff)<np.linalg.norm(offset-(best['point']-best['head'])):best=old
  if best and 0<stamp-state.get('stamp',0)<=2:
   c.update(count=best['count']+1,origin=best['origin'],first=best['first'],originOffset=best['originOffset'])
  else:c.update(count=1,origin=c['head'].copy(),first=stamp,originOffset=c['point']-c['head'])
  tracks.append(c)
 state.update(tracks=tracks,stamp=stamp)
 if lost is not None:
  for c in tracks:
   if c['count']>=3 and stamp-c['first']>=1 and np.linalg.norm(c['head']-c['origin'])>=8:
    return dict(status='anomaly',kind='nozzle-attached-part',region=c['region'],missingRegion=optics.region(lost),confirmationFrames=c['count'],bedLossPixels=int(lost.sum()),motionSpanMm=float(np.linalg.norm(c['head']-c['origin'])),message='Material previamente observado falta en la cama y una masa acompaña al cabezal: posible pieza desprendida adherida a la boquilla')
 # A NEW large mass can also be confirmed against an explicitly learned clean
 # nozzle patch. This path does not assume any unseen material left the bed.
 if native is not None:
  for c in tracks:
   if c['area']>=100 and c['count']>=5 and stamp-c['first']>=2 and np.linalg.norm(c['head']-c['origin'])>=12:
    return dict(status='anomaly',kind='nozzle-blob',region=c['region'],confirmationFrames=c['count'],nozzleBaselineEvidence=True,bedLossPixels=0,motionSpanMm=float(np.linalg.norm(c['head']-c['origin'])),message='Masa nueva respecto a la boquilla limpia, persistente y solidaria al movimiento del cabezal')
 return dict(status='monitoring-attachment' if heads else 'waiting-head-tracking',message='Vigilando pérdida de material y movimiento solidario con la boquilla' if heads else 'Sin localización visual fiable del cabezal; detección de pieza adherida pendiente',observedDepositPixels=int(seen.sum()),bedLossPixels=int(lost.sum()) if lost is not None else 0)

CLEAN={}
def native_tip(r,reg,shape):
 pos=r.get('position')
 if isinstance(pos,dict):pos=[pos.get(k) for k in ('x','y','z')]
 if not isinstance(pos,(list,tuple)) or len(pos)<3:pos=(r.get('nativeNotices') or {}).get('detail',{}).get('coordinate')
 if not isinstance(pos,(list,tuple)) or len(pos)<3 or any(not vision_phase.number(v) for v in pos[:3]):return None
 h,w=shape;q=layer_geometry.homography(reg['corners'],reg.get('bedSize',256))@np.array([pos[0],pos[1],1.])+np.asarray(reg['projective'])*pos[2]
 point=q[:2]/q[2];cx,cy=np.rint(point*[w,h]).astype(int);rad=14
 if not rad<=cx<w-rad or not rad<=cy<h-rad:return None
 return dict(center=(int(cx),int(cy)),radius=rad,point=point)

def track_native_tip(image,clean):
 # Follow the clean upper nozzle patch visually between slow XYZ polls.
 # Do not match the lower patch, which may now contain attached material.
 rad=14;template=clean['patch'][:rad+1];scores=optics.ncc(image,template)
 if scores is None:return None
 y,x=np.unravel_index(np.argmax(scores),scores.shape);peak=float(scores[y,x])
 if peak<.92:return None
 scores[max(0,y-rad):y+rad+1,max(0,x-rad):x+rad+1]=-1
 if scores.size and peak-float(np.max(scores))<.02:return None
 cx=int(x+rad);cy=int(y+rad);h,w=image.shape[:2]
 if not rad<=cx<w-rad or not rad<=cy<h-rad:return None
 return dict(center=(cx,cy),radius=rad,baseline=clean['patch'])

def preparation_baseline(b,p,r,jpeg,stamp,job,meta,cfg):
 if projection_check.problem(cfg):return
 image=optics.decode(jpeg);reg,_=layer_camera.registered(b,p,image,p.get('_visionZones',[]))
 if not reg:return
 tip=native_tip(r,reg,image.shape[:2])
 if not tip:return
 cx,cy=tip['center'];rad=tip['radius'];patch=image[cy-rad:cy+rad+1,cx-rad:cx+rad+1].copy();key=(job,meta['updated'],cfg['id'])
 with LOCK:
  old=CLEAN.get(p['id']);same=old and old['key']==key and 0<stamp-old['stamp']<=2 and np.linalg.norm(np.array(tip['center'])-old['center'])<=1 and np.mean(np.abs(patch-old['patch']))<20
  CLEAN[p['id']]=dict(key=key,stamp=stamp,center=tip['center'],patch=patch,confirmed=bool(same))

def _inspect(b,p,r,jpeg,stamp,job):
 pid=p['id'];result=dict(status='waiting',message='Esperando contexto visual para pieza adherida')
 try:
  now=time.time();meta=b.gcode_info(pid);cfg=p.get('layerCameraCalibration')
  if p.get('layerInspectionEnabled',True) is False:return dict(status='disabled',message='Revisión geométrica desactivada')
  if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return dict(status='waiting-gcode',message='Esperando G-code del trabajo actual para revisar pieza adherida')
  if not r.get('ok') or r.get('status')!='printing' or not 0<=now-r.get('timestamp',0)/1000<=6 or not 0<=now-stamp<=2:return dict(status='stale',message='Esperando cámara y telemetría recientes')
  if not vision_phase.allows(r):
   with LOCK:STATE.pop(pid,None)
   if (vision_phase.number(r.get('progress')) and r['progress']==0) or r.get('layer')==0:preparation_baseline(b,p,r,jpeg,stamp,job,meta,cfg)
   return dict(status='waiting-deposition',message='Preparación: sin evidencia nativa de primera deposición')
  if type(r.get('layer')) not in (int,float) or not 1<=r['layer']<=r.get('layers',0):
   with LOCK:STATE.pop(pid,None);CLEAN.pop(pid,None)
   return dict(status='invalid-layer',message='Esperando una capa nativa válida para revisar material adherido')
  if projection_check.problem(cfg):return dict(status='calibration-required',message='Pieza adherida: requiere cama/cámara/altura y proyección confirmadas')
  image=optics.decode(jpeg);zones=p.get('_visionZones',[]);heads=p.get('_headZones',[])
  reg,message=layer_camera.registered(b,p,image,zones+heads)
  if not reg:return dict(status='registration-pending',message=message)
  key=(job,meta['updated'],cfg.get('id'),repr(zones),p.get('serial'),p.get('camera'))
  native=None
  if not heads:
   tip=native_tip(r,reg,image.shape[:2]);clean=CLEAN.get(pid)
   if tip and clean and clean['key']==(job,meta['updated'],cfg['id']) and clean['confirmed']:
    native=track_native_tip(image,clean)
    if native:
     cx,cy=native['center'];h,w=image.shape[:2];heads=[dict(x=(cx-14)/w,y=(cy-50)/h,w=28/w,h=50/h)]
  with LOCK:
   s=STATE.get(pid)
   if not s or s['key']!=key or image.shape!=s.get('shape') or stamp-s.get('stamp',stamp)>2:
    s=dict(key=key,shape=image.shape);STATE[pid]=s
   digest=hashlib.sha256(jpeg).hexdigest()
   if stamp<=s.get('stamp',0) or digest==s.get('digest'):return dict(status='waiting-fresh-frame',message='Esperando imagen distinta para confirmar movimiento')
   s['digest']=digest
   corners=np.asarray(reg['corners']);previous=s.get('corners')
   if previous is not None and np.max(np.linalg.norm((corners-previous)*[image.shape[1],image.shape[0]],axis=1))>2:
    s.pop('seen',None);s.pop('deposit',None);s['tracks']=[]
   s['corners']=corners.copy()
   if 'layers' not in s:
    layers=__import__('geometry_cache').plan(b.DATA/'modelos'/(pid+'.gcode'))
    if len(layers)!=r.get('layers'):return dict(status='invalid-layer-count',message='El número de capas no coincide con el G-code')
    s['layers']=layers
   if s.get('observedLayer')!=r['layer']:
    if not (s.get('observedLayer') is not None and r['layer']==s['observedLayer']+1 and r['layer']<=6):
     for field in ('seen','deposit','tracks'):s.pop(field,None)
    s['observedLayer']=r['layer']
   h,w=image.shape[:2];expected=layer_geometry.raster(s['layers'],int(r['layer']),reg['corners'],(h,w),reg['vertical'],projective=reg.get('projective'),bed=reg.get('bedSize',256))
   result=observe(s,image,reg,expected,heads,zones,stamp,native)
  result.update(job=job,gcodeUpdated=meta['updated'],reportedLayer=r['layer'],completedLayer=r['layer']-1,timestamp=int(stamp*1000),geometryVerified=True,attachmentEvidence=result['status']=='anomaly',comparisonSources=['bound-job-gcode','native-early-layer','registered-camera','previously-observed-deposit','head-and-material-co-motion'])
  if result['status']=='anomaly':result['capture']=optics.mark(jpeg,result['region'],result['message'])
  return result
 except Exception as e:return dict(status='unavailable',message='Revisión de pieza adherida no disponible; detector de espagueti independiente',errorType=type(e).__name__)

def inspect(b,p,r,jpeg,stamp,job):
 result=_inspect(b,p,r,jpeg,stamp,job)
 with LOCK:STATUS[p['id']]={k:v for k,v in result.items() if k!='capture'}
 return result

def prune(eligible):
 with LOCK:
  for mapping in (STATE,CLEAN,STATUS):
   for pid in list(mapping):
    if pid not in eligible:mapping.pop(pid,None)
