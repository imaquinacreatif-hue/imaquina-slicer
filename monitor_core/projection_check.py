"""Explicit XYZ calibration and immutable preview confirmation, auxiliary IA only.
Does not fit geometry to the printed object or change the approved simulator.
"""
import base64,hashlib,io,json,threading,time,uuid
import numpy as np
from PIL import Image
import layer_camera,layer_geometry
LOCK=threading.Lock();PREVIEWS={}

def problem(cfg):
 if not cfg or not cfg.get('metricHeight') or cfg.get('projective') is None:return 'Falta calibrar la altura con base y dos marcas medidas. La confianza del modelo sigue disponible; alertas sin comparación bloqueadas.'
 if cfg.get('projectionValidation')!='manual-overlay-xyz-v1':return 'Falta confirmar la orientación XY y la altura en la vista previa del G-code. Alertas sin comparación bloqueadas.'
 return None

def signature(payload):
 return hashlib.sha256(json.dumps({k:payload.get(k) for k in ('id','corners','bedSize','vertical','image')},sort_keys=True,separators=(',',':')).encode()).hexdigest()

def model(b,p):
 path=b.DATA/'modelos'/(p['id']+'.gcode')
 if not path.is_file():raise ValueError('Primero carga un G-code de referencia para revisar su posición XY. No se modificará el simulador')
 raw=path.read_bytes()
 if len(raw)>__import__('gcode_limits').MAX_GCODE_BYTES:raise ValueError('El G-code supera el límite de la vista previa geométrica')
 return raw,hashlib.sha256(raw).hexdigest()

def preview(b,p,payload):
 cfg,jpeg=layer_camera.prepare(p,payload)
 if not cfg['metricHeight']:raise ValueError('Selecciona la base y dos marcas verticales medidas para calibrar XYZ')
 raw,digest=model(b,p);layers=__import__('geometry_cache').plan(b.DATA/'modelos'/(p['id']+'.gcode'))
 image=Image.open(io.BytesIO(jpeg)).convert('RGB');image.thumbnail((960,720));w,h=image.size
 # Show the complete occupied volume, plus the XY bed footprint in blue.
 mask=layer_geometry.raster(layers,len(layers),cfg['corners'],(h,w),cfg['vertical'],projective=cfg['projective'],bed=cfg['bedSize'])
 footprint=layer_geometry.raster(layers,len(layers),cfg['corners'],(h,w),bed=cfg['bedSize'])
 a=np.asarray(image).copy();a[footprint]=(40,150,255);a[mask]=(30,255,100)
 out=io.BytesIO();Image.fromarray(a).save(out,'PNG')
 token=uuid.uuid4().hex;now=time.monotonic()
 with LOCK:
  for key in list(PREVIEWS):
   if PREVIEWS[key]['expires']<now:PREVIEWS.pop(key,None)
  if len(PREVIEWS)>64:PREVIEWS.pop(next(iter(PREVIEWS)))
  PREVIEWS[token]=dict(pid=p['id'],signature=signature(payload),gcode=digest,expires=now+900)
 return dict(token=token,image='data:image/png;base64,'+base64.b64encode(out.getvalue()).decode(),layers=len(layers),height=layers[-1]['z'],message='Azul: huella XY. Verde: volumen previsto hasta la última capa. Comprueba lado de la torre, posición, tamaño y altura; esta vista previa no certifica por sí sola la calibración.')

def consume(b,p,payload):
 token=payload.get('previewToken')
 if payload.get('alignmentConfirmed') is not True or not isinstance(token,str):raise ValueError('Revisa la vista previa XYZ y confirma que coincide antes de guardar')
 with LOCK:item=PREVIEWS.get(token)
 if not item or item['expires']<time.monotonic() or item['pid']!=p['id'] or item['signature']!=signature(payload):raise ValueError('La calibración cambió o caducó. Genera de nuevo la vista previa')
 _,digest=model(b,p)
 if digest!=item['gcode']:raise ValueError('Cambió el G-code de referencia. Vuelve a revisar la vista previa')
 with LOCK:PREVIEWS.pop(token,None)
 return dict(projectionValidation='manual-overlay-xyz-v1',projectionConfirmedAt=int(time.time()*1000),previewGcodeSha256=digest)
