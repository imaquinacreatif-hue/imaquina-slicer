"""Creator masks are per printer or current job; originals stay intact."""
import base64, io, json, math
from creator_support import is_creator
DEFAULT_DOCK=dict(x=.41,y=0,w=.51,h=.32)

def validate(zones):
 if not isinstance(zones,list) or len(zones)>8:raise ValueError('Selecciona hasta ocho zonas')
 result=[]
 for zone in zones:
  if not isinstance(zone,dict):raise ValueError('Zona no válida')
  values=[zone.get(k) for k in ('x','y','w','h')]
  if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in values):raise ValueError('Coordenadas no válidas')
  x,y,w,h=values
  if min(x,y)<0 or min(w,h)<.005 or x+w>1.000001 or y+h>1.000001:raise ValueError('La zona debe estar dentro de la imagen')
  result.append(dict(zip(('x','y','w','h'),values)))
 if sum(z['w']*z['h'] for z in result)>.70:raise ValueError('Las zonas no pueden cubrir más del 70% de la imagen')
 return result

def effective(b,p,job):
 cfg=settings(b,p,job)
 return ([DEFAULT_DOCK] if cfg['dock'] and is_creator(p,b.READINGS.get(p['id'],{})) else [])+(cfg['temporary'] if cfg['hasTemporary'] else cfg['permanent'])

def save(b,p,zones,scope,job,dock):
 if dock and not is_creator(p,b.READINGS.get(p['id'],{})):raise ValueError('La zona de cabezales Creator no corresponde a este modelo; dibuja una zona manual')
 zones=validate(zones)
 if scope not in ('permanent','job'):raise ValueError('Elige permanente o solo esta impresión')
 if not isinstance(dock,bool):raise ValueError('Revisa la exclusión de cabezales')
 if sum(z['w']*z['h'] for z in zones)+(DEFAULT_DOCK['w']*DEFAULT_DOCK['h'] if dock else 0)>.70:raise ValueError('Deja al menos el 30% de la imagen bajo vigilancia')
 import vision
 with b.LOCK,b.connect() as c:
  current=b.printer(p['id'])
  if not current:raise ValueError('Impresora no válida')
  if scope=='job':
   if not job or vision.current_job(b,p['id'])!=job:raise ValueError('La impresión cambió; vuelve a seleccionar la zona')
   b.write(c,'vision-zones',dict(id='zones-'+p['id'],printer=p['id'],job=job,zones=zones,dock=dock))
  else:
   current['visionZones']=zones;current['visionDockExcluded']=dock;b.write(c,'printer',current)
   c.execute('DELETE FROM records WHERE id=? AND kind=?',('zones-'+p['id'],'vision-zones'))
 b.notify()

def settings(b,p,job):
 if not hasattr(b,'connect'):return dict(permanent=p.get('visionZones',[]),temporary=[],hasTemporary=False,dock=False,job=job)
 with b.LOCK,b.connect() as c:
  row=c.execute('SELECT data FROM records WHERE id=? AND kind=?',('zones-'+p['id'],'vision-zones')).fetchone()
  saved=json.loads(row[0]) if row else {}
 temp=saved if job and saved.get('job')==job else {}
 return dict(permanent=p.get('visionZones',[]),temporary=temp.get('zones',[]),hasTemporary=bool(temp),dock=temp.get('dock',p.get('visionDockExcluded',False)),job=job)

def prepare(b,p,job):
 p=dict(p)
 p['_visionZones']=effective(b,p,job)
 return p

def masked(jpeg,zones):
 if not zones:return jpeg
 from PIL import Image,ImageDraw
 image=Image.open(io.BytesIO(jpeg)).convert('RGB');w,h=image.size
 if w*h>16000000:raise ValueError('La imagen supera 16 megapíxeles')
 draw=ImageDraw.Draw(image)
 for z in zones:draw.rectangle((int(z['x']*w),int(z['y']*h),min(w-1,int((z['x']+z['w'])*w)),min(h-1,int((z['y']+z['h'])*h))),fill=(114,114,114))
 out=io.BytesIO();image.save(out,'JPEG',quality=92);return out.getvalue()

def locate(jpeg,zones,score,infer):
 """Model sensitivity, not an invented detector box. Run only after an alert."""
 from PIL import Image,ImageDraw
 image=Image.open(io.BytesIO(jpeg)).convert('RGB');w,h=image.size;best=None;impact=0
 for row in range(3):
  for col in range(4):
   rect=dict(x=col/4,y=row/3,w=1/4,h=1/3)
   cx=rect['x']+rect['w']/2;cy=rect['y']+rect['h']/2
   if any(z['x']<=cx<=z['x']+z['w'] and z['y']<=cy<=z['y']+z['h'] for z in zones):continue
   delta=score-infer(masked(jpeg,zones+[rect]))
   if delta>impact:best=rect;impact=delta
 if best is None or impact<.01:return None
 draw=ImageDraw.Draw(image);cx=int((best['x']+best['w']/2)*w);cy=int((best['y']+best['h']/2)*h);rx=int(w/8);ry=int(h/6)
 draw.ellipse((cx-rx,cy-ry,cx+rx,cy+ry),outline=(255,70,50),width=max(3,w//150))
 draw.text((8,h-22),'Zona probable de la alerta',fill=(255,70,50),stroke_width=1)
 out=io.BytesIO();image.save(out,'JPEG',quality=92)
 return dict(capture='data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode(),region=best,method='model-occlusion-sensitivity')
