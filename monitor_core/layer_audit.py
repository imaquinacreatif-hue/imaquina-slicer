"""G-code layer context; never substitutes a predicted Z for a measured height."""
import math,re,threading
LOCK=threading.Lock();CACHE={};STATUS={}

def describe(text):
 layers=[];current=None
 for raw in (__import__('large_gcode').lines(text) if len(text)>100_000_000 else text.splitlines()):
  line=raw.strip()
  if line==';LAYER_CHANGE':
   current={'layer':len(layers)+1,'z':None,'height':None};layers.append(current)
  elif current:
   match=re.fullmatch(r';(Z|HEIGHT):\s*([0-9]+(?:\.[0-9]+)?)',line)
   if match:current['z' if match[1]=='Z' else 'height']=float(match[2])
 if not layers or any(l['z'] is None or l['height'] is None for l in layers):raise ValueError('El G-code no contiene alturas de capa verificables')
 if any(l['height']<=0 or not math.isfinite(l['z']) for l in layers):raise ValueError('Alturas no válidas')
 model=re.search(r'^; printer_model = (.+)$',text,re.M)
 return dict(layers=layers,count=len(layers),maxZ=max(l['z'] for l in layers),printerModel=model[1] if model else '')

def context(b,p,r):
 meta=b.gcode_info(p['id']);job=b.vision.current_job(b,p['id'])
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r.get('filename'):return dict(status='waiting-gcode',message='Esperando G-code vinculado al trabajo actual')
 key=(p['id'],meta['updated'],meta.get('jobId'))
 with LOCK:plan=CACHE.get(key)
 if plan is None:
  text=(b.DATA/'modelos'/(p['id']+'.gcode')).read_text(encoding='utf-8-sig');plan=describe(text)
  with LOCK:CACHE.clear() if len(CACHE)>32 else None;CACHE[key]=plan
 layer=r.get('layer')
 if isinstance(layer,(int,float)) and not isinstance(layer,bool) and float(layer).is_integer() and 1<=layer<=plan['count']:
  info=plan['layers'][int(layer)-1];source='printer'
 else:
  return dict(status='waiting-layer',count=plan['count'],message='Esperando capa actual verificable')
 return dict(status='context-only',**info,count=plan['count'],source=source,actualHeight=None,geometryVerified=False,message='Altura prevista por G-code; el resultado visual se muestra en Revisión por capas')

def record(b,p,r,confidence,stamp):
 try:info=context(b,p,r)
 except Exception:info=dict(status='unavailable',message='No se pudo preparar el contexto de capas')
 info.update(timestamp=int(stamp*1000),confidence=confidence)
 with LOCK:STATUS[p['id']]=info
 return info
