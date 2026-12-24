"""Shared immutable auxiliary G-code plans, bounded across the fleet."""
from pathlib import Path
from collections import OrderedDict
import threading
import layer_geometry
LOCK=threading.RLock();CACHE=OrderedDict();BUILD_LOCKS={};MAX_BYTES=256*1024*1024

def plan(path):
 path=Path(path);stat=path.stat();key=(str(path.resolve()),stat.st_mtime_ns,stat.st_size)
 if stat.st_size>__import__('gcode_limits').MAX_GCODE_BYTES:raise ValueError('El G-code supera 512 MB de análisis geométrico')
 with LOCK:
  if key in CACHE:CACHE.move_to_end(key);return CACHE[key][0]
  build=BUILD_LOCKS.setdefault(key,threading.Lock())
 with build:
  with LOCK:
   if key in CACHE:CACHE.move_to_end(key);return CACHE[key][0]
  if stat.st_size>100_000_000:layers=layer_geometry.plan_stream(path)
  else:
   text=path.read_text(encoding='utf-8-sig')
   layers=layer_geometry.plan(text,max_segments=2_000_000) if stat.st_size>32_000_000 else layer_geometry.plan(text)
  after=path.stat()
  if after.st_mtime_ns!=stat.st_mtime_ns or after.st_size!=stat.st_size:raise ValueError('Cambió el G-code durante su lectura')
  for layer in layers:
   for value in layer.values():
    if hasattr(value,'flags'):value.flags.writeable=False
  size=sum(value.nbytes for layer in layers for value in layer.values() if hasattr(value,'nbytes'))
  with LOCK:
   for old in list(CACHE):
    if old[0]==key[0]:CACHE.pop(old)
   CACHE[key]=(layers,size)
   while len(CACHE)>1 and (len(CACHE)>8 or sum(v[1] for v in CACHE.values())>MAX_BYTES):CACHE.popitem(last=False)
   BUILD_LOCKS.pop(key,None)
  return layers
