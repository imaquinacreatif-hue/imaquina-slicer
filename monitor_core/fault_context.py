"""Corroborate image-model candidates against current-job geometry and camera.
Raw ONNX confidence is retained; an unavailable comparison is never called clear.
"""
import time,hashlib
import numpy as np
import creator_optics as optics,projection_check,layer_camera,layer_geometry,geometry_cache
STATE={}
def freshness(r,stamp,now=None):
 now=time.time() if now is None else now
 frame_age=(now-stamp)*1000;reading_age=now*1000-r.get('timestamp',0)
 sources=[]
 if not 0<=frame_age<=2000:sources.append('camera-frame')
 if not r.get('ok') or r.get('status')!='printing' or not 0<=reading_age<=6000:sources.append('printer-reading')
 return dict(frameAgeMs=round(frame_age,2),readingAgeMs=round(reading_age,2),staleSources=sources)

def expire(context,r,stamp):
 info=freshness(r,stamp)
 result=dict(context,**info)
 if context.get('ready') and info['staleSources']:
  return dict(result,ready=False,status='stale',geometryVerified=False,message='Comparación pendiente: '+('imagen de cámara caducada' if info['staleSources']==['camera-frame'] else 'telemetría de impresora caducada' if info['staleSources']==['printer-reading'] else 'imagen y telemetría caducadas'))
 return result

def volume_evidence(p,r,jpeg,stamp,points):
 return dict(key=(p['id'],stamp,r.get('timestamp'),repr(p.get('layerCameraCalibration')),repr(p.get('_visionZones',[])),hashlib.sha256(jpeg).digest()),points=points)

def prepare(b,p,r,jpeg,stamp,job,work_volume_evidence=None):
 pid=p['id'];meta=b.gcode_info(pid)
 base=dict(ready=False,status='waiting-gcode',message='Comparación pendiente: falta el G-code del trabajo actual',geometryVerified=False,job=job,reportedLayer=r.get('layer'))
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return base
 base['gcodeUpdated']=meta.get('updated')
 issue=projection_check.problem(p.get('layerCameraCalibration'))
 if issue:return dict(base,status='calibration-required',message='Comparación pendiente: valida cama, altura y proyección de esta cámara')
 layer=r.get('layer')
 info=freshness(r,stamp);base.update(info)
 if info['staleSources']:return expire(dict(base,ready=True),r,stamp)
 if type(layer) not in (int,float) or not float(layer).is_integer() or layer<1:return dict(base,status='waiting-layer',message='Comparación pendiente: capa nativa no confirmada')
 if layer<2:return dict(base,status='waiting-first-layer',message='La primera capa debe terminar antes de comparar')
 layers=geometry_cache.plan(b.DATA/'modelos'/(pid+'.gcode'))
 r=__import__('layer_reference').reading(b,p,r,layers,meta);layer=r.get('layer')
 if r.get('nativeLayerReference'):base['layerReference']=r['nativeLayerReference']
 if layer<2:return dict(base,status='waiting-first-layer',message='La primera capa debe terminar antes de comparar')
 if r.get('layers')!=len(layers) or layer>len(layers):return dict(base,status='layer-conflict',message='Comparación pendiente: las capas del archivo y de la máquina no coinciden')
 import layer_inspection
 issue=layer_inspection.native_layer_problem(pid,(pid,meta.get('updated'),job),r,len(layers))
 if issue:return dict(base,status='waiting-layer-confirmation',message=issue)
 image=optics.decode(jpeg);reg,message=layer_camera.registered(b,p,image,p.get('_visionZones',[])+p.get('_headZones',[]))
 if not reg or reg.get('projective') is None:return dict(base,status='registration-pending',message=message)
 expected=layer_geometry.raster(layers,int(layer),reg['corners'],image.shape[:2],reg['vertical'],projective=reg['projective'],bed=reg['bedSize'])
 import bed_context
 reused=bool(work_volume_evidence and work_volume_evidence.get('points') is not None and work_volume_evidence.get('key')==volume_evidence(p,r,jpeg,stamp,None)['key'])
 points=work_volume_evidence['points'] if reused else bed_context.context(b,p,jpeg,r)
 if not points:return dict(base,status='registration-pending',message='Comparación pendiente: volumen de trabajo no verificado')
 return expire(dict(base,workVolumeReused=reused,exclusions=optics.exclusion(image.shape[:2],p.get('_visionZones',[])+p.get('_headZones',[])),ready=True,status='ready',message='Archivo, capa, cámara y proyección XY/Z disponibles',geometryVerified=True,image=image,expected=expected,workVolume=points,settings=(meta.get('updated'),(p.get('layerCameraCalibration') or {}).get('id'),repr(p.get('_visionZones',[]))),frameStamp=stamp),r,stamp)
def public(context):return {k:v for k,v in context.items() if k not in ('image','expected','workVolume','settings','exclusions')}
def corroborate(pid,context,confidence,threshold,layer_result):
 if not context.get('ready'):STATE.pop(pid,None);return False,'comparison-unavailable'
 if layer_result and layer_result.get('status')=='anomaly' and layer_result.get('geometryVerified') is True:return True,'confirmed-geometric-anomaly'
 image=context['image'];key=(context['job'],context['reportedLayer'],context['settings']);state=STATE.get(pid);stamp=context['frameStamp']
 if not state or state['key']!=key:state=STATE[pid]=dict(key=key,reference=None,stamp=0,confirmations=0,last=0)
 if confidence<threshold:
  state.update(reference=image.copy(),stamp=stamp,confirmations=0,last=0);return False,'no-model-candidate'
 if state['reference'] is None or state['reference'].shape!=image.shape or stamp-state['stamp']>10:return False,'candidate-without-observed-reference'
 # Test unexpected visible material outside the CURRENT deposited envelope.
 # Inside it, separate temporal/geometry detectors handle loss, tower and blob.
 h,w=image.shape[:2]
 from PIL import Image,ImageDraw
 roi=Image.new('1',(w,h));ImageDraw.Draw(roi).polygon([(int(x*w),int(y*h)) for x,y in context['workVolume']],fill=1)
 allowed=np.asarray(roi,dtype=bool)&~optics.dilate(context['expected'],5)&~context['exclusions']
 difference=image-state['reference'];offset=np.median(difference[allowed],axis=0) if allowed.any() else np.zeros(3)
 novel=(np.linalg.norm(difference-offset,axis=2)>45)&allowed
 high=int(novel.sum())>=max(45,int(h*w*.0005))
 if stamp>state['last']:
  state['confirmations']=state['confirmations']+1 if high and 0<stamp-state['last']<=3 else 1 if high else 0;state['last']=stamp
 if high:context['corroboratedRegion']=optics.region(novel)
 return state['confirmations']>=2,'new-material-outside-current-envelope' if high else 'model-candidate-not-corroborated-by-geometry'
