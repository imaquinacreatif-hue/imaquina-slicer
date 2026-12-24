"""Native U1 camera snapshots; one existing shared hub and one camera keepalive.
No firmware edits, G-code, LED commands, uploads or external services.
"""
import io,json,time,threading,urllib.parse,urllib.request
from collections import deque
from PIL import Image

class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def snapshot_url(p):return f"http://{p['ip']}:{p['port']}/server/files/camera/monitor.jpg"

def jpeg(body):
 if not 4<len(body)<=4000000 or not body.startswith(b'\xff\xd8') or not body.endswith(b'\xff\xd9'):raise ValueError('JPEG no válido')
 with Image.open(io.BytesIO(body)) as im:
  if im.format!='JPEG' or im.width*im.height>20000000:raise ValueError('JPEG no válido')
  im.verify()
 return body

def open_monitor(p,opener):
 # Use a short-lived token on the already authorized local API. Never fetch,
 # save or display the server's long-lived master API key.
 import websocket
 headers={'X-Api-Key':p['apiKey']} if p.get('apiKey') else {}
 base=f"http://{p['ip']}:{p['port']}";token=None
 try:
  with opener.open(urllib.request.Request(base+'/access/oneshot_token',headers=headers),timeout=1.5) as r:
   token=json.loads(r.read(8193)).get('result')
 except Exception:pass
 url=f"ws://{p['ip']}:{p['port']}/websocket"
 if isinstance(token,str) and 0<len(token)<=1024:url+='?token='+urllib.parse.quote(token,safe='')
 return websocket.create_connection(url,timeout=1.5,header=[k+': '+v for k,v in headers.items()],http_no_proxy=[p['ip']],suppress_origin=True,redirect_limit=0)

def start_monitor(ws):
 ws.send(json.dumps(dict(jsonrpc='2.0',method='camera.start_monitor',params=dict(domain='lan',interval=0),id=1909)))
 # Acknowledge this request, ignoring bounded unrelated Moonraker events.
 for _ in range(8):
  raw=ws.recv()
  if len(raw)>65536:raise ValueError('Camera response too large')
  reply=json.loads(raw)
  if reply.get('id')==1909:
   if 'error' in reply:raise ValueError('Camera method not available')
   return
 raise ValueError('Camera acknowledgement unavailable')

def monitor_loop(hub,opener,stop):
 # Camera RPC acknowledgements and reconnects must never block JPEG receipt.
 import websocket
 ws=None;next_start=0
 try:
  while not stop.is_set() and not hub.stopped.is_set() and time.monotonic()-hub.used<35:
   try:
    if ws is None:ws=open_monitor(hub.p,opener);hub.reconnections+=1;next_start=0
    if time.monotonic()>=next_start:
     ws.settimeout(.5);start_monitor(ws);next_start=time.monotonic()+20;hub.u1MonitorState='active'
    ws.settimeout(.2)
    try:
     data=ws.recv()
     if not data:raise ValueError('Camera socket closed')
     if len(data)>65536:raise ValueError('Camera notification too large')
    except websocket.WebSocketTimeoutException:pass
   except Exception:
    hub.u1MonitorState='retrying'
    if ws:
     try:ws.close(timeout=.2)
     except Exception:pass
    ws=None;stop.wait(2)
 finally:
  if ws:
   try:ws.close(timeout=.2)
   except Exception:pass

def poll_delay(new_capture,unchanged=0):
 # Up to5 checks/s when the source is updating, back off for a static file.
 # This is a request budget, never a promise of native camera capture FPS.
 return .2 if new_capture else min(.8,.2+.1*max(0,unchanged))

def run(hub):
 p=hub.p
 opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
 hub.frameTimes=deque(maxlen=180);hub.framesReceived=0;hub.distinctFrames=0;hub.lastDistinct=0;hub.reconnections=0;hub.sourceKind='snapshot-fallback'
 url=snapshot_url(p);hub.activeSourcePath='/server/files/camera/monitor.jpg';hub.u1MonitorState='starting'
 headers={'Accept':'image/jpeg','Cache-Control':'no-cache, no-store','Pragma':'no-cache'}
 if p.get('apiKey'):headers['X-Api-Key']=p['apiKey']
 pulse_stop=threading.Event();worker=threading.Thread(target=monitor_loop,args=(hub,opener,pulse_stop),daemon=True);worker.start();unchanged=0
 try:
  while not hub.stopped.is_set() and time.monotonic()-hub.used<35:
   fresh=False;delay=.8
   try:
    req=urllib.request.Request(url+'?timestamp='+str(time.time_ns()),headers=headers)
    with opener.open(req,timeout=1.5) as r:hub.response=r;body=jpeg(r.read(4000001));modified=r.headers.get('Last-Modified')
    marker=(modified,body)
    fresh=marker!=getattr(hub,'u1FrameMarker',None)
    if fresh:
     with hub.condition:
      if body!=hub.frame:hub.distinctFrames+=1;hub.lastDistinct=time.time()
      hub.u1FrameMarker=marker;hub.frame=body;hub.updated=time.time();hub.framesReceived+=1;hub.frameTimes.append(time.monotonic());hub.message='U1: imágenes JPEG periódicas recibidas';hub.condition.notify_all()
    elif time.time()-hub.updated>=5:hub.message='U1: esperando una captura nueva de la cámara'
    unchanged=0 if fresh else unchanged+1;delay=poll_delay(fresh,unchanged)
   except Exception:hub.message='U1: esperando cámara nativa; reintento automático'
   finally:hub.response=None
   hub.stopped.wait(delay)
 finally:pulse_stop.set()
