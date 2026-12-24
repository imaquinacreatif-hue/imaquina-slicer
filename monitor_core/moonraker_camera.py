"""Moonraker MJPEG with verified JPEG fallback; stock camera readers are untouched."""
import time,urllib.parse,urllib.request
from collections import deque
from creator_camera import CreatorCameraHub,newest_jpeg
class MoonrakerCameraHub(CreatorCameraHub):
 def run(self):
  if __import__("snapmaker_u1").matches(self.p) and not self.p.get("camera") and urllib.parse.urlsplit(self.p.get("cameraReported","")).path=="/server/files/camera/monitor.jpg":return __import__("snapmaker_u1_camera").run(self)
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args):return None
  p=self.p;opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
  self.frameTimes=deque(maxlen=180);self.framesReceived=0;self.distinctFrames=0;self.lastDistinct=0;self.reconnections=0;self.sourceKind=None
  streams=[];snapshots=[]
  for url in (p.get('camera'),p.get('cameraReported')):
   if not url:continue
   u=urllib.parse.urlsplit(url)
   if u.scheme!='http' or u.hostname!=p.get('ip') or u.username or u.password:continue
   query=urllib.parse.parse_qsl(u.query,keep_blank_values=True)
   if any(k=='action' and v in ('stream','snapshot') for k,v in query):
    for mode,dest in [('stream',streams),('snapshot',snapshots)]:
     candidate=urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode([(k,mode if k=='action' else v) for k,v in query])))
     if candidate not in dest:dest.append(candidate)
   elif url not in streams:streams.append(url)
  def receive(frame,kind,url):
   with self.condition:
    if frame!=self.frame:self.distinctFrames+=1;self.lastDistinct=time.time()
    self.frame=frame;self.updated=time.time();self.framesReceived+=1;self.frameTimes.append(time.monotonic());self.sourceKind=kind;self.activeSourcePath=urllib.parse.urlsplit(url).path;self.message='Flujo de cámara recibido' if kind=='multipart' else 'Imágenes JPEG periódicas; flujo continuo no disponible';self.condition.notify_all()
  def request(url):
   headers={'Cache-Control':'no-cache','Accept':'multipart/x-mixed-replace,image/jpeg'}
   if p.get('apiKey') and (urllib.parse.urlsplit(url).port or 80)==p.get('port'):headers['X-Api-Key']=p['apiKey']
   return urllib.request.Request(url,headers=headers)
  retry_stream=0
  while not self.stopped.is_set() and time.monotonic()-self.used<35:
   if time.monotonic()>=retry_stream:
    for url in streams:
     if self.stopped.is_set():return
     try:
      with opener.open(request(url),timeout=2) as response:
       self.response=response;self.reconnections+=1;buffer=b'';last=time.monotonic();kind='multipart' if 'multipart' in response.headers.get('Content-Type','').lower() else 'single-jpeg'
       while not self.stopped.is_set() and time.monotonic()-self.used<35:
        chunk=response.read1(16384)
        if not chunk:break
        buffer+=chunk;frame,buffer=newest_jpeg(buffer)
        if frame:receive(frame,kind,url);last=time.monotonic()
        if len(buffer)>4000000 or time.monotonic()-last>3:break
     except Exception:self.message='No se confirmó el flujo continuo; comprobando imágenes JPEG'
     finally:self.response=None
    retry_stream=time.monotonic()+30
   got=False
   for url in snapshots:
    if self.stopped.is_set():return
    try:
     with opener.open(request(url),timeout=2) as response:
      body=response.read(4000001)
      if len(body)>4000000 or not body.startswith(b'\xff\xd8') or not body.endswith(b'\xff\xd9'):raise ValueError('not JPEG')
     receive(body,'snapshot-fallback',url);got=True;break
    except Exception:pass
   if not got:self.message='Sin imagen reciente; reintento de cámara en curso. La lectura de datos continúa.'
   self.stopped.wait(1 if got else 3)

 def diagnostics(self):
  d=super().diagnostics()
  if self.sourceKind=='snapshot-fallback':d.update(transport='periodic-jpeg-fallback',continuousStreamVerified=False)
  else:d['continuousStreamVerified']=bool(d.get('ok') and self.sourceKind=='multipart')
  return d
