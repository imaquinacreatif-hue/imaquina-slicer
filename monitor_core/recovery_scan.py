"""Resume identity-checked candidate scans without retaining giant G-code strings.
Cache only metadata/decisions. Reload original bytes and verify SHA before return.
No printer commands, activation, network endpoints, clocks or AI settings.
"""
import hashlib,json,threading,zipfile
from collections import OrderedDict
from pathlib import Path
from gcode_limits import MAX_GCODE_BYTES,BLOCK_BYTES
LOCK=threading.RLock();SESSIONS=OrderedDict();MAX_SESSIONS=128

def fingerprint(path):
 path=Path(path)
 if path.is_symlink():raise ValueError('Symbolic candidate not allowed')
 s=path.stat();return (s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
def signature(path):
 alias=Path(path).with_suffix('.origin.json')
 try:a=fingerprint(alias)
 except OSError:a=None
 return (fingerprint(path),a)
def text_sha(text):
 h=hashlib.sha256()
 for i in range(0,len(text),BLOCK_BYTES):h.update(text[i:i+BLOCK_BYTES].encode())
 return h.hexdigest()

def image_key(data):
 # Lossless PNG metadata/compression changes do not erase scan progress; every
 # visible pixel, alpha channel, dimension and format still belongs to context.
 try:
  from PIL import Image
  import io
  with Image.open(io.BytesIO(data)) as im:
   if im.width*im.height>4_000_000:raise ValueError('preview-size')
   h=hashlib.sha256(str((im.format,im.size)).encode());h.update(im.convert('RGBA').tobytes());return h.hexdigest()
 except (OSError,ValueError):return hashlib.sha256(data).hexdigest()

class Memo:
 def __init__(self,b,p,r,images,required,algorithm=None):
  pid=p['id'];job=b.vision.current_job(b,pid) if hasattr(b,'vision') else None
  identity=[algorithm,str(b.DATA),pid,[(k,p.get(k)) for k in ('protocol','ip','port','serial','code','model')],job,r.get('filename'),r.get('layers'),r.get('machineModel'),r.get('planned'),required,[image_key(v) for v in images]]
  context=hashlib.sha256(json.dumps(identity,sort_keys=True,default=str).encode()).hexdigest()
  with LOCK:
   row=SESSIONS.get(pid)
   if not row or row['context']!=context:row=dict(context=context,entries={},contents={});SESSIONS[pid]=row
   SESSIONS.move_to_end(pid)
   while len(SESSIONS)>MAX_SESSIONS:SESSIONS.popitem(last=False)
  self.row=row
 def retain(self,paths):
  active={str(p) for p in paths}
  with LOCK:
   for path in list(self.row['entries']):
    if path not in active:self.row['entries'].pop(path,None)
 def get(self,path,version):
  with LOCK:entry=self.row['entries'].get(str(path))
  return entry if entry and entry['version']==version else None
 def remember(self,path,version,matches,delta):
  import slicer_cache
  descriptors=[]
  for name,text,member in matches:
   descriptors.append(dict(name=name,source=str(path),member=member,commands=slicer_cache.command_hash(text),textSha256=text_sha(text),textLength=len(text),version=version))
  if signature(path)!=version:raise ValueError('candidate-changed')
  entry=dict(version=version,matches=descriptors,delta=delta)
  with LOCK:self.row['entries'][str(path)]=entry
  return entry
 def load(self,descriptor):
  path=Path(descriptor['source'])
  if signature(path)!=descriptor['version']:raise ValueError('candidate-changed')
  member=descriptor['member']
  if member is None:text=path.read_text(encoding='utf-8-sig')
  else:
   with zipfile.ZipFile(path) as z:
    info=z.getinfo(member)
    if info.file_size>MAX_GCODE_BYTES:raise ValueError('file-size-limit')
    text=z.read(member).decode('utf-8-sig')
  if len(text)!=descriptor['textLength'] or text_sha(text)!=descriptor['textSha256'] or signature(path)!=descriptor['version']:raise ValueError('candidate-changed')
  return descriptor['name'],text

# Reuse a parsed identity decision only after reading the current candidate's
# complete SHA256. This avoids parsing duplicate large slicer copies again.
def content_key(path,version,raw):
 if signature(path)!=version:raise ValueError('candidate-changed')
 with Path(path).open('rb') as source:digest=hashlib.file_digest(source,'sha256').hexdigest()
 if signature(path)!=version:raise ValueError('candidate-changed')
 return ('raw:' if raw else 'archive:')+digest

def content_entry(memo,key,path,version):
 import copy
 with LOCK:entry=memo.row.setdefault('contents',{}).get(key)
 if entry is None:return None
 result=copy.deepcopy(entry);result['version']=version
 for value in result['matches']:value.update(source=str(path),version=version)
 with LOCK:memo.row['entries'][str(path)]=result
 return result

def remember_content(memo,key,entry):
 if key is None:return
 with LOCK:
  contents=memo.row.setdefault('contents',{})
  if len(contents)>=256:contents.pop(next(iter(contents)))
  contents[key]=entry
