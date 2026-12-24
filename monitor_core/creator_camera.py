"""Shared latest-frame LAN stream. Rates measure receipt, not capture latency."""
import threading,time,urllib.request,urllib.parse
from collections import deque
from camera import CameraHub

def newest_jpeg(buffer):
 latest=None
 while True:
  start=buffer.find(b'\xff\xd8');end=buffer.find(b'\xff\xd9',start+2) if start>=0 else -1
  if end<0:
   return latest,buffer[start:] if start>=0 else buffer[-1:]
  latest=buffer[start:end+2];buffer=buffer[end+2:]

class CreatorCameraHub(CameraHub):
 def run(self):
  class NoRedirect(urllib.request.HTTPRedirectHandler):
   def redirect_request(self,*args):return None
  self.frameTimes=deque(maxlen=180);self.framesReceived=0;self.distinctFrames=0;self.lastDistinct=0;self.reconnections=0;self.sourceKind=None
  self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
  p=self.p;urls=[]
  for url in (p.get('camera'),p.get('cameraReported'),f"http://{p.get('ip')}:8080/?action=stream"):
   if not url:continue
   u=urllib.parse.urlsplit(url)
   query=urllib.parse.parse_qsl(u.query,keep_blank_values=True)
   if any(k=='action' and v=='snapshot' for k,v in query):
    url=urllib.parse.urlunsplit(u._replace(query=urllib.parse.urlencode([(k,'stream' if k=='action' and v=='snapshot' else v) for k,v in query])));u=urllib.parse.urlsplit(url)
   if u.scheme=='http' and u.hostname==p.get('ip') and not u.username and not u.password and url not in urls:urls.append(url)
  while not self.stopped.is_set() and time.monotonic()-self.used<35:
   from camera_shared import adopt
   if adopt(self):self.stopped.wait(.05);continue
   for url in urls:
    if self.stopped.is_set():return
    try:
     request=urllib.request.Request(url,headers={'Cache-Control':'no-cache, no-store','Pragma':'no-cache','Accept':'multipart/x-mixed-replace, image/jpeg'})
     with self.opener.open(request,timeout=5) as response:
      self.activeSourcePath=urllib.parse.urlsplit(url).path or '/';self.reconnections+=1;self.sourceKind='multipart' if 'multipart' in response.headers.get('Content-Type','').lower() else 'jpeg-or-stream'
      self.response=response;buffer=b'';last=time.monotonic()
      while not self.stopped.is_set() and time.monotonic()-self.used<35:
       if adopt(self):break
       chunk=response.read1(16384)
       if not chunk:break
       buffer+=chunk;latest,buffer=newest_jpeg(buffer)
       if latest:
        with self.condition:
         if latest!=self.frame:self.distinctFrames+=1;self.lastDistinct=time.time()
         self.frame=latest;self.updated=time.time();self.framesReceived+=1;self.frameTimes.append(time.monotonic());self.message='Flujo de cámara recibido';self.condition.notify_all()
        last=time.monotonic()
       if len(buffer)>4000000 or time.monotonic()-last>4:break
    except Exception:self.message='Reconectando cámara'
    finally:self.response=None
   self.stopped.wait(.25)

 def snapshot_with_timestamp(self):
  self.used=time.monotonic()
  from camera_shared import adopt
  shared=adopt(self)
  if shared:return shared
  self.used=time.monotonic()
  with self.condition:
   self.condition.wait_for(lambda:self.stopped.is_set() or self.frame and time.time()-self.updated<5,timeout=2)
   if not self.stopped.is_set() and self.frame and time.time()-self.updated<5:return self.frame,self.updated
  raise ValueError('Esperando una imagen nueva de la cámara')

 def snapshot(self):return self.snapshot_with_timestamp()[0]

 def diagnostics(self):
  self.used=time.monotonic()
  with self.condition:
   recent=[v for v in getattr(self,'frameTimes',[]) if time.monotonic()-v<10]
   fps=(len(recent)-1)/(recent[-1]-recent[0]) if len(recent)>1 and recent[-1]>recent[0] else 0.
   age=max(0,time.time()-self.updated) if self.updated else None
   return dict(ok=bool(self.frame and age is not None and age<5),message=self.message,framesReceived=getattr(self,'framesReceived',0),framesPerSecond=round(fps,2),ageSeconds=round(age,2) if age is not None else None,reconnections=getattr(self,'reconnections',0),sourceKind=getattr(self,'sourceKind',None),sourcePath=getattr(self,'activeSourcePath',None),distinctFrames=getattr(self,'distinctFrames',0),secondsSinceDistinctFrame=round(time.time()-self.lastDistinct,2) if getattr(self,'lastDistinct',0) else None,transport='native-multipart-jpeg',lowSourceRate=len(recent)>=3 and fps<5,captureLatencyMs=None,latencyMeasurement='ageSeconds mide tiempo desde recepción en la PC, no antigüedad de captura en la impresora')
