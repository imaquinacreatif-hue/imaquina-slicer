"""Observed moving-hardware feature for relative motion correlation, not XYZ.
The cropped hardware templates have no calibrated nozzle anchor. Unknown camera
source delay therefore never becomes an exact physical synchronization claim.
"""
import time,threading
import numpy as np
import creator_heads,layer_camera,layer_geometry,projection_check
LOCK=threading.RLock();OBSERVED={}

def observe(b,p,r,jpeg,stamp,job):
 pid=p['id'];cfg=p.get('layerCameraCalibration');base=dict(status='unavailable',job=job,timestamp=int(stamp*1000),physicalSynchronizationVerified=False)
 if projection_check.problem(cfg):base['status']='calibration-required'
 else:
  tracked=creator_heads.STATUS.get(pid,{})
  heads=[v for v in tracked.get('zones',[]) if v.get('template','').startswith('moving-') and v.get('confidence',0)>=.97]
  if len(heads)!=1 or abs(tracked.get('timestamp',0)-stamp*1000)>2000:base['status']='head-unverified'
  else:
   import creator_optics as optics
   image=optics.decode(jpeg);reg,message=layer_camera.registered(b,p,image,p.get('_visionZones',[])+p.get('_headZones',[]))
   if not reg:base.update(status='registration-pending')
   else:
    head=heads[0];point=[head['x']+head['w']/2,head['y']+head['h']/2]
    base.update(status='observed-body-feature',point=point,bedHomography=layer_geometry.homography(reg['corners'],reg['bedSize']).tolist(),calibrationId=cfg['id'],confidence=head['confidence'],sourceClock='camera-reception',sourceDelayKnown=False)
    # Only explicitly validated latency is usable for a live cursor correction.
    delay=p.get('cameraSourceDelayMs')
    if p.get('cameraSourceDelayVerified') is True and type(delay) in (int,float) and np.isfinite(delay) and 0<=delay<=10000:base.update(sourceDelayKnown=True,sourceDelayMs=delay)
 with LOCK:OBSERVED[pid]=base
 return base
