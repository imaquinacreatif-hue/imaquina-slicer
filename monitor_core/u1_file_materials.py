"""Metadata of the exact currently bound U1 file; read-only, independent of telemetry."""
from pathlib import Path
from collections import OrderedDict
import math,re,threading
CACHE=OrderedDict();LOCK=threading.RLock();MAX_CACHE=16
FIELD=re.compile(r'^\s*;\s*(filament_colou?r|filament_type|filament used \[g\]|total filament used \[g\])\s*=\s*(.*?)\s*$')
HEX=re.compile(r'^#[0-9a-fA-F]{6}$')
def extract(path):
 rows={};continuation=False
 with Path(path).open('r',encoding='utf-8',errors='replace') as source:
  while True:
   line=source.readline(8193)
   if not line:break
   long=len(line)>8192 and not line.endswith('\n')
   if continuation or long:continuation=not line.endswith('\n');continue
   match=FIELD.match(line)
   if match:rows.setdefault(match[1].replace('filament_color','filament_colour'),set()).add(match[2].strip())
 def single(name):
  values=rows.get(name,set());return next(iter(values)) if len(values)==1 else None
 colors=single('filament_colour');materials=single('filament_type');grams=single('filament used [g]');total=single('total filament used [g]')
 colors=colors.split(';') if colors is not None else []
 materials=materials.split(';') if materials is not None else []
 grams=grams.split(',') if grams is not None else []
 def number(s):
  try:value=float(s)
  except (ValueError,TypeError):return None
  return value if math.isfinite(value) and 0<=value<=1000000 else None
 length=max(len(colors),len(materials),len(grams));result=[]
 if length>16:return dict(materials=[],totalGrams=None,ambiguous=True)
 for tool in range(length):
  color=colors[tool].strip().upper() if tool<len(colors) else None
  material=materials[tool].strip().strip('"')[:80] if tool<len(materials) else None
  result.append(dict(tool=tool,color=color if color and HEX.fullmatch(color) else None,material=material or None,grams=number(grams[tool]) if tool<len(grams) else None,source='bound-gcode-file'))
 return dict(materials=result,totalGrams=number(total),ambiguous=any(len(v)>1 for v in rows.values()))
def _identity(b,pid,version):
 p=b.printer(pid);meta=b.gcode_info(pid);raw=b.READINGS.get(pid,{})
 if not p or not __import__('snapmaker_u1').matches(p) or not meta or str(meta.get('updated'))!=str(version):return None
 if not meta.get('jobId') or meta.get('jobId')!=b.vision.current_job(b,pid) or meta.get('jobFilename')!=raw.get('filename') or raw.get('status') not in ('printing','paused','heating'):return None
 return meta

def read(b,pid,version):
 try:
  meta=_identity(b,pid,version)
  if not meta:return dict(available=False,reason='binding-unavailable',materials=[])
  path=b.DATA/'modelos'/(pid+'.gcode');st=path.stat();stamp=(st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
  if meta.get('size')!=st.st_size:return dict(available=False,reason='file-changing',materials=[])
  key=(str(path),str(version),meta['jobId'],stamp)
  with LOCK:result=CACHE.get(key)
  if result is None:result=extract(path)
  after=path.stat();latest=_identity(b,pid,version)
  if stamp!=(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) or not latest or latest.get('jobId')!=meta['jobId'] or latest.get('jobFilename')!=meta.get('jobFilename'):return dict(available=False,reason='file-changed',materials=[])
  with LOCK:
   CACHE[key]=result;CACHE.move_to_end(key)
   while len(CACHE)>MAX_CACHE:CACHE.popitem(last=False)
  return dict(available=True,version=meta['updated'],jobId=meta['jobId'],filename=meta['jobFilename'],source='bound-gcode-file',**result)
 except (OSError,ValueError,TypeError):return dict(available=False,reason='file-unavailable',materials=[])
