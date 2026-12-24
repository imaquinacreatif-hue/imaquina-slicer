"""Fresh same-PC slicer camera frames. Native printer identity is checked upstream."""
import hashlib,time,io
from PIL import Image
from lan_camera import stem
LAST={}
def latest(p):
 try:
  import lan_reception,lan_files
  folder=lan_reception.folder()
  if not folder:return None
  meta=lan_files.read_json(folder/(stem(p['id'])+'.json'))
  if meta.get('printer')!=p['id'] or meta.get('ip')!=p.get('ip') or meta.get('source')!='local-slicer' or not 0<=time.time()-meta['timestamp']<=2:return None
  data=lan_files.read_bytes(folder/(stem(p['id'])+'.jpg'),2_000_000)
  if len(data)!=meta['bytes'] or hashlib.sha256(data).hexdigest()!=meta['sha256']:return None
  key=(str(folder),p['id'],p.get('ip'),meta['sha256'])
  if LAST.get(p['id'])!=key:
   with Image.open(io.BytesIO(data)) as im:
    if im.format!='JPEG' or im.width*im.height>4_000_000:return None
    im.verify()
   LAST[p['id']]=key
  return data,meta['timestamp']
 except (OSError,ValueError,TypeError,KeyError):return None
def adopt(h):
 value=latest(h.p)
 if value:
  with h.condition:h.frame,h.updated=value;h.message='Video compartido desde Flash Studio en esta PC';h.condition.notify_all()
 return value
