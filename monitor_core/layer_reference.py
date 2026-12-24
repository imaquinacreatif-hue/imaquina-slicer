"""Resolve native counters only from explicit counters in the exact local job.
No guessed offsets, geometry changes or relaxation of conflicting-file checks.
"""
import re,threading
from pathlib import Path
LOCK=threading.RLock();CACHE={}
MARKER=re.compile(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',re.I)

def counters(path):
 path=Path(path);stat=path.stat();key=(str(path.resolve()),stat.st_mtime_ns,stat.st_size)
 with LOCK:
  if key in CACHE:return CACHE[key]
 ordinal=0;current={};totals=set();valid=True
 with path.open(encoding='utf-8-sig') as source:
  for raw in source:
   if MARKER.match(raw):ordinal+=1
   line=raw.split(';',1)[0].strip()
   if not re.match(r'^SET_PRINT_STATS_INFO(?:\s|$)',line,re.I):continue
   total=re.search(r'\bTOTAL_LAYER\s*=\s*(\d+)(?:\s|$)',line,re.I)
   layer=re.search(r'\bCURRENT_LAYER\s*=\s*(\d+)(?:\s|$)',line,re.I)
   if total:totals.add(int(total[1]))
   if layer:
    value=int(layer[1])
    if ordinal==0 and value==0:continue
    if ordinal<1 or ordinal in current and current[ordinal]!=value:valid=False
    current[ordinal]=value
 after=path.stat()
 if (stat.st_mtime_ns,stat.st_size)!=(after.st_mtime_ns,after.st_size):raise ValueError('Cambió el G-code durante la comprobación de capas')
 # Every marker must have an explicit 1-based native counter. Missing trailing
 # layers and stale header totals are not repaired by subtracting a difference.
 result=dict(total=ordinal,ordinals=current) if valid and ordinal>0 and totals=={ordinal} and len(current)==ordinal and all(current.get(i)==i for i in range(1,ordinal+1)) else None
 with LOCK:
  if len(CACHE)>=8:CACHE.clear()
  CACHE[key]=result
 return result

def reading(b,p,r,layers,meta):
 if r.get('layers')==len(layers) or r.get('telemetryProtocol')!='moonraker':return r
 if not meta or meta.get('jobFilename')!=r.get('filename') or meta.get('jobId')!=b.vision.current_job(b,p['id']):return r
 proof=counters(b.DATA/'modelos'/(p['id']+'.gcode'))
 if not proof or proof['total']!=r.get('layers'):return r
 ordinals=[v.get('layer') for v in layers]
 if any(type(v) is not int for v in ordinals) or len(set(ordinals))!=len(ordinals) or ordinals!=sorted(ordinals) or any(v not in proof['ordinals'] for v in ordinals):return r
 native=r.get('layer')
 if type(native) not in (int,float) or not float(native).is_integer() or int(native) not in ordinals:return r
 index=ordinals.index(int(native))+1
 return dict(r,layer=index,layers=len(layers),nativeLayerReference=dict(source='exact-job-explicit-layer-counters',reportedLayer=native,reportedTotal=r['layers'],geometricLayer=index,geometricTotal=len(layers),emptyMarkedLayers=proof['total']-len(layers)))
