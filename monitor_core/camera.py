"""One LAN camera connection shared by all snapshot requests."""
import threading,time,urllib.request,urllib.parse,json
HUBS={};LOCK=threading.Lock()
class CameraHub:
 def __init__(self,p):
  self.response=None;self.stopped=threading.Event();self.lastActivation=0;self.p=dict(p);self.frame=None;self.updated=0;self.used=time.monotonic();self.message='Conectando con la cámara…';self.condition=threading.Condition()
  threading.Thread(target=self.run,daemon=True).start()
 def run(self):
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args):return None
  self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
  p=self.p;urls=[]
  for url in [p.get('camera'),p.get('cameraReported'),f"http://{p.get('ip')}:8080/?action=stream"]:
   if not url:continue
   u=urllib.parse.urlsplit(url)
   if u.scheme=='http' and u.hostname==p.get('ip') and not u.username and not u.password and url not in urls:urls.append(url)
  while not self.stopped.is_set() and time.monotonic()-self.used<35:
   from camera_shared import adopt
   if adopt(self):self.stopped.wait(.05);continue
   got=False
   for url in urls:
    if self.stopped.is_set() or time.monotonic()-self.used>=35:return
    try:
     self.message='Esperando imagen de cámara…'
     with self.opener.open(url,timeout=6) as r:
      self.response=r
      buffer=b'';last=time.monotonic()
      while not self.stopped.is_set() and time.monotonic()-self.used<35:
       if adopt(self):break
       chunk=r.read1(65536)
       if not chunk:break
       buffer+=chunk
       while True:
        start=buffer.find(b'\xff\xd8');end=buffer.find(b'\xff\xd9',start+2) if start>=0 else -1
        if end<0:break
        frame=buffer[start:end+2];buffer=buffer[end+2:]
        with self.condition:self.frame=frame;self.updated=time.time();self.message='Video en vivo';self.condition.notify_all()
        got=True;last=time.monotonic()
       if len(buffer)>8000000:raise ValueError('frame too large')
       if time.monotonic()-last>8:raise ValueError('no JPEG frames')
    except Exception:self.message='Sin imagen reciente. La lectura de datos continúa por separado.'
    finally:self.response=None
    if got:break
   if not got:
    self.message='Cámara sin respuesta; reintento en 15 segundos. No se enviaron órdenes para reiniciar el video.'
   self.stopped.wait(5 if got else 15)
 def stop(self):
  self.stopped.set();self.used=0
  if self.response:
   try:self.response.close()
   except Exception:pass
  with self.condition:self.condition.notify_all()
 def snapshot(self):
  self.used=time.monotonic()
  from camera_shared import adopt
  shared=adopt(self)
  if shared:return shared[0]
  self.used=time.monotonic()
  with self.condition:
   if not self.frame or time.time()-self.updated>15:self.condition.wait_for(lambda:self.stopped.is_set() or (self.frame and time.time()-self.updated<15),timeout=12)
   if not self.stopped.is_set() and self.frame and time.time()-self.updated<15:return self.frame
  raise ValueError(self.message)
def hub(p):
 # Credentials never appear in keys, diagnostics or responses.
 from creator_support import is_creator
 from creator_camera import CreatorCameraHub
 reader=CreatorCameraHub if is_creator(p) else CameraHub
 if p.get('protocol')=='moonraker':
  from moonraker_camera import MoonrakerCameraHub
  reader=MoonrakerCameraHub
 signature=(p.get('ip'),p.get('port'),p.get('serial'),p.get('code'),p.get('camera'),p.get('cameraReported'),p.get('cameraActivate',False),reader)
 with LOCK:
  current=HUBS.get(p['id'])
  if not current or current[0]!=signature or time.monotonic()-current[1].used>=35:
   if current:current[1].stop()
   current=(signature,reader(p));HUBS[p['id']]=current
  return current[1]

def stop(pid):
 with LOCK:
  current=HUBS.pop(pid,None)
  if current:current[1].stop()

def snapshot_with_timestamp(h):
 # Original AD5X hub has snapshot(). Read its matching stamp under the same lock.
 if hasattr(h,'snapshot_with_timestamp'):return h.snapshot_with_timestamp()
 with h.condition:return h.snapshot(),h.updated

def diagnostics(h):
 from camera_shared import adopt
 shared=adopt(h)
 if shared:return dict(ok=True,message=h.message,reader='shared-local-slicer',ageSeconds=round(time.time()-shared[1],2),framesPerSecond=None,captureLatencyMs=None)
 if hasattr(h,'diagnostics'):return dict(h.diagnostics(),reader='creator-latest-frame')
 h.used=time.monotonic()
 with h.condition:
  age=max(0,time.time()-h.updated) if h.updated else None
  return dict(ok=bool(h.frame and age is not None and age<5),message=h.message,reader='original',ageSeconds=round(age,2) if age is not None else None,framesPerSecond=None,captureLatencyMs=None)
