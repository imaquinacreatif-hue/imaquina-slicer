"""Read-only visual material colours from this printer's bound G-code file.
No printer/network commands, model changes, calibration or database writes."""
from collections import OrderedDict
from pathlib import Path
import re,threading

_CACHE=OrderedDict();_LOCK=threading.Lock();MAX_CACHE=16
_DECLARATION=re.compile(r'^\s*;\s*(?:filament_colou?r|extruder_colou?r)\s*=\s*(.*?)\s*$')
_TAG=re.compile(r'<filament\b([^>]*)>')
_ATTR=re.compile(r'([a-z_]+)\s*=\s*["\']([^"\']*)["\']')
_HEX=re.compile(r'^#[0-9a-fA-F]{6}$')

def extract(path):
 declarations=[];tags={};conflict=False
 with Path(path).open('r',encoding='utf-8',errors='replace') as source:
  # Keep memory bounded even for malformed long lines. Metadata is a comment,
  # never executable G-code and never a source of physical head assignment.
  continuation=False
  while True:
   line=source.readline(8193)
   if not line:break
   too_long=len(line)>8192 and not line.endswith('\n')
   if continuation or too_long:
    continuation=not line.endswith('\n');continue
   match=_DECLARATION.match(line)
   if match:
    raw=match.group(1).split(';')
    if len(raw)<=16:declarations.append(tuple(v.strip().upper() if _HEX.fullmatch(v.strip()) else None for v in raw))
   if line.lstrip().startswith(';'):
    for tag in _TAG.finditer(line):
     attrs=dict(_ATTR.findall(tag.group(1)));number=attrs.get('id','');color=attrs.get('color','')
     if number.isdigit() and 1<=int(number)<=16 and _HEX.fullmatch(color):
      tool=int(number)-1;color=color.upper()
      if tool in tags and tags[tool]!=color:conflict=True
      tags[tool]=color
 unique=set(declarations)
 if len(unique)>1:return dict(colors=[],source='gcode-ambiguous',ambiguous=True)
 if unique:return dict(colors=list(next(iter(unique))),source='gcode-filament-colour',ambiguous=False)
 if tags and not conflict:return dict(colors=[tags.get(i) for i in range(max(tags)+1)],source='gcode-filament-tags',ambiguous=False)
 return dict(colors=[],source='gcode-ambiguous' if conflict else 'gcode-no-colour',ambiguous=conflict)

def _read(bridge,pid,expected_version):
 config=bridge.printer(pid);meta=bridge.gcode_info(pid);path=bridge.DATA/'modelos'/((config['id'] if config else 'missing')+'.gcode')
 if not config or not meta or not path.is_file():return dict(available=False,colors=[],reason='file-missing')
 if str(meta.get('updated'))!=str(expected_version):return dict(available=False,colors=[],reason='file-changed')
 stat=path.stat();stamp=(stat.st_ino,stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)
 if meta.get('size') not in (None,stat.st_size):return dict(available=False,colors=[],reason='file-changing')
 key=(pid,str(expected_version),stamp)
 with _LOCK:
  result=_CACHE.get(key)
  if result is not None:_CACHE.move_to_end(key)
 if result is None:
  result=extract(path);after=path.stat();now=bridge.gcode_info(pid)
  if stamp!=(after.st_ino,after.st_size,after.st_mtime_ns,after.st_ctime_ns) or not now or str(now.get('updated'))!=str(expected_version):return dict(available=False,colors=[],reason='file-changed')
  with _LOCK:
   _CACHE[key]=result
   while len(_CACHE)>MAX_CACHE:_CACHE.popitem(last=False)
 return dict(available=True,version=meta.get('updated'),jobId=meta.get('jobId'),**result)

def read(bridge,pid,expected_version):
 try:return _read(bridge,pid,expected_version)
 except (OSError,ValueError):return dict(available=False,colors=[],reason="file-changing")
