"""Creator hardware appearance recognition. Masks follow observed bodies, not fixed bands."""
import io,time,threading
from pathlib import Path
import numpy as np
from PIL import Image
import creator_optics as optics
LOCK=threading.Lock();STATUS={};TEMPLATES=None

def templates():
 global TEMPLATES
 if TEMPLATES is None:
  result=[]
  for p in sorted((Path(__file__).resolve().parent/'assets'/'creator-heads').glob('*.png')):
   im=Image.open(p).convert('RGB');im=im.resize((max(8,round(im.width*320/504)),max(8,round(im.height*320/504))),Image.Resampling.BILINEAR)
   result.append((p.stem,im))
  TEMPLATES=result
 return TEMPLATES

def overlap(a,b):
 x=max(a['x'],b['x']);y=max(a['y'],b['y']);x2=min(a['x']+a['w'],b['x']+b['w']);y2=min(a['y']+a['h'],b['y']+b['h'])
 inter=max(0,x2-x)*max(0,y2-y)
 return inter/max(1e-8,min(a['w']*a['h'],b['w']*b['h']))

def detect(jpeg,pid,enabled=True):
 if not enabled:
  with LOCK:STATUS[pid]=dict(status='disabled',zones=[],timestamp=int(time.time()*1000))
  return []
 try:
  frame=optics.decode(jpeg,320);H,W=frame.shape[:2];candidates=[]
  for name,original in templates():
   for scale in (.70,.85,1.,1.15,1.35):
    w=max(8,round(original.width*scale));h=max(8,round(original.height*scale))
    if w>W*.45 or h>H*.65:continue
    im=np.asarray(original.resize((w,h),Image.Resampling.BILINEAR),dtype=np.float32)
    scores=optics.ncc(frame,im)
    if scores is None:continue
    for _ in range(4):
     y,x=np.unravel_index(np.argmax(scores),scores.shape);score=float(scores[y,x])
     if score<.94:break
     candidates.append(dict(x=float(x/W),y=float(y/H),w=float(w/W),h=float(h/H),confidence=score,template=name))
     scores[max(0,y-h//2):y+h//2+1,max(0,x-w//2):x+w//2+1]=-1
  zones=[]
  for z in sorted(candidates,key=lambda z:z['confidence'],reverse=True):
   if any(overlap(z,a)>.30 for a in zones):continue
   if sum(a['w']*a['h'] for a in zones)+z['w']*z['h']>.42:continue
   zones.append(z)
   if len(zones)>=5:break
  with LOCK:STATUS[pid]=dict(status='tracking' if zones else 'searching',zones=zones,timestamp=int(time.time()*1000),method='hardware-template-NCC',message='Cuerpos de cabezal reconocidos' if zones else 'Sin reconocimiento seguro de cabezales en esta imagen')
  return [{k:z[k] for k in ('x','y','w','h')} for z in zones]
 except Exception:
  with LOCK:STATUS[pid]=dict(status='unavailable',zones=[],timestamp=int(time.time()*1000),message='Reconocimiento de cabezales no disponible; detector original activo')
  return []
