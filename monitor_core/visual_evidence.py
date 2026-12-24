"""Temporal loss of PREVIOUSLY observed deposits; never mask unexpected material.
Uses the same calibrated G-code projection and respects manual/hardware masks.
"""
import hashlib,threading,time
import numpy as np
import creator_optics as optics,layer_geometry,layer_camera,layer_inspection,vision_phase,projection_check
from nozzle_attachment import align_reference,components
LOCK=threading.RLock();STATE={}

def inspect(b,p,r,jpeg,stamp,job):
 pid=p['id'];meta=b.gcode_info(pid);cfg=p.get('layerCameraCalibration')
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return {'status':'waiting-gcode'}
 if not vision_phase.allows(r):return {'status':'waiting-deposition'}
 if not 0<=time.time()-stamp<=2 or not 0<=time.time()-r.get('timestamp',0)/1000<=6:return {'status':'stale'}
 if projection_check.problem(cfg):return {'status':'calibration-required'}
 layer=r.get('layer')
 if type(layer) not in (int,float) or int(layer)!=layer or layer<1:return {'status':'waiting-layer'}
 image=optics.decode(jpeg);heads=p.get('_headZones',[]);zones=p.get('_visionZones',[])
 reg,message=layer_camera.registered(b,p,image,heads+zones)
 if not reg:return dict(status='registration-pending',message=message)
 key=(job,meta['updated'],cfg['id'],repr(zones));digest=hashlib.sha256(jpeg).hexdigest()
 with LOCK:
  s=STATE.get(pid)
  if not s or s['key']!=key or s.get('shape')!=image.shape or stamp-s.get('stamp',stamp)>2:
   layers=__import__('geometry_cache').plan(b.DATA/'modelos'/(pid+'.gcode'))
   if len(layers)!=r.get('layers'):return {'status':'invalid-layer-count'}
   s=dict(key=key,layers=layers,shape=image.shape);STATE[pid]=s
  if stamp<=s.get('stamp',0) or digest==s.get('digest'):return {'status':'waiting-fresh-frame'}
  corners=np.asarray(reg['corners']);previous=s.get('corners')
  if previous is not None and np.max(np.linalg.norm((corners-previous)*[image.shape[1],image.shape[0]],axis=1))>2:
   for k in ('seen','prior','missing','confirmations'):s.pop(k,None)
  if s.get('observedLayer')!=int(layer):
   if not (s.get('observedLayer') is not None and int(layer)==s['observedLayer']+1 and layer<=6):
    for field in ('seen','prior','missing','confirmations'):s.pop(field,None)
   s['observedLayer']=int(layer)
  s.update(corners=corners.copy(),stamp=stamp,digest=digest)
  layers=s['layers'];h,w=image.shape[:2]
  mask=lambda ls:layer_geometry.raster(ls,len(ls),reg['corners'],(h,w),reg['vertical'],projective=reg.get('projective'),bed=reg['bedSize'])
  active=layers[:int(layer)];expected=mask(active)
  base=align_reference(reg,(h,w));delta=np.linalg.norm(image-base,axis=2)
  blocked=optics.dilate(optics.exclusion((h,w),heads+zones),8)
  material=(delta>65)&~blocked;prior=s.get('prior');seen=s.setdefault('seen',np.zeros((h,w),bool))
  if prior is not None:
   from layer_appearance import material_change
   for c in components(material&prior&expected):
    if c.sum()>=60 and material_change(image,base,c)['confirmed']:seen|=c
  s['prior']=material&expected
  # Without a hardware mask, moving hardware could be mistaken for a deposit.
  # Still allow the existing independently confirmed foreign-object analysis.
  lost=None
  if heads:
   missing=seen&~optics.dilate(material,2)&~blocked
   for c in components(seen):
    if c.sum()>=60 and (c&~blocked).sum()>=.85*c.sum() and (c&missing).sum()>.7*c.sum():lost=c if lost is None else lost|c
  if lost is None:s['confirmations']=0;return dict(status='monitoring',observedDepositPixels=int(seen.sum()))
  prev=s.get('missing');same=prev is not None and (prev&lost).sum()/max(1,(prev|lost).sum())>.6
  s['confirmations']=s.get('confirmations',0)+1 if same else 1;s['missing']=lost
  tower=[dict(l,segments=l.get('towerSegments',np.empty((0,5)))) for l in active]
  tower_mask=mask(tower);kind='fallen-purge-tower' if (lost&tower_mask).sum()>.6*lost.sum() else 'detached-printed-part'
  result=dict(status='anomaly' if s['confirmations']>=3 else 'confirming',kind=kind,region=optics.region(lost),job=job,gcodeUpdated=meta['updated'],reportedLayer=int(layer),completedLayer=int(layer)-1,geometryVerified=True,attachmentEvidence=True,temporalMaterialEvidence=True,timestamp=int(stamp*1000),confirmationFrames=s['confirmations'],message='La torre previamente observada desapareció de su posición prevista' if kind=='fallen-purge-tower' else 'Material impreso previamente observado desapareció o se desplazó')
  if result['status']=='anomaly':result['capture']=optics.mark(jpeg,result['region'],result['message'])
  return result
