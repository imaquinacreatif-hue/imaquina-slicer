"""LAN-only WebRTC Creator video. One latest frame, no frame queue or STUN servers."""
import asyncio,io,time,uuid,ipaddress,re
from fractions import Fraction
from PIL import Image
import numpy as np
import camera,creator_support,camera_binding
SESSIONS={}

def validate_offer(sdp):
 if not isinstance(sdp,str) or not 100<=len(sdp)<=100_000 or 'm=video ' not in sdp or 'm=audio ' in sdp or 'm=application ' in sdp:raise ValueError('Oferta de video no válida')
 lines=[];valid=0;filtered=False
 for line in sdp.splitlines():
  if line.startswith('a=candidate:'):
   fields=line.split()
   if len(fields)<8:raise ValueError('Candidato de red no válido')
   host=fields[4]
   if host.endswith('.local') and re.fullmatch(r'[A-Za-z0-9.-]+',host):valid+=1;lines.append(line);continue
   try:address=ipaddress.ip_address(host)
   except ValueError:raise ValueError('Dirección de video no válida')
   if not (address.is_private or address.is_loopback):
    if address.version==6:filtered=True;continue
    raise ValueError('El video WebRTC solo admite la red local')
   valid+=1
  lines.append(line)
 if filtered:
  if not valid:raise ValueError('No hay candidatos de video de red local')
  return '\r\n'.join(lines)+'\r\n'

 return sdp

async def close(pid,session):
 record=SESSIONS.get(session)
 if record and record['pid']==pid:
  SESSIONS.pop(session,None);record['track'].stop();await record['pc'].close()
 return dict(ok=True)

async def offer(b,p,sdp):
 if not p.get('cameraEnabled',True) or not (p.get('camera') or p.get('protocol')=='flashforge'):raise ValueError('Configura y habilita la cámara de este equipo')
 camera_binding.verify(p,b.READINGS,b.printers())
 sdp=validate_offer(sdp)
 try:
  from aiortc import RTCPeerConnection,RTCSessionDescription,RTCConfiguration,VideoStreamTrack
  from aiortc.mediastreams import MediaStreamError
  from av import VideoFrame
 except ImportError:raise ValueError('El motor WebRTC no está incluido; recompila el instalador completo')
 if len(SESSIONS)>=16 or sum(r['pid']==p['id'] for r in SESSIONS.values())>=6:raise ValueError('Demasiadas vistas de cámara abiertas')
 class LatestTrack(VideoStreamTrack):
  def __init__(self):super().__init__();self.last=0;self.start=time.monotonic();self.next=0
  async def recv(self):
   await asyncio.sleep(max(0,self.next-time.monotonic()));self.next=time.monotonic()+1/15
   current=b.printer(p['id'])
   if not current or not current.get('cameraEnabled',True) or any(current.get(k)!=p.get(k) for k in ('ip','camera','serial','code')):self.stop();raise MediaStreamError
   try:camera_binding.verify(current,b.READINGS,b.printers())
   except ValueError:self.stop();raise MediaStreamError
   hub=camera.hub(dict(current,cameraReported=b.READINGS.get(p['id'],{}).get('cameraReported','')));until=time.monotonic()+1.2
   while self.readyState=='live':
    hub.used=time.monotonic()
    with hub.condition:jpeg=hub.frame;stamp=hub.updated
    if jpeg and time.time()-stamp<.8 and stamp>self.last:break
    if time.monotonic()>until:self.stop();raise MediaStreamError
    await asyncio.sleep(.015)
   if self.readyState!='live':raise MediaStreamError
   self.last=stamp
   def decode():
    image=Image.open(io.BytesIO(jpeg)).convert('RGB');image.thumbnail((960,720))
    if image.width%2 or image.height%2:image=image.resize((max(2,image.width//2*2),max(2,image.height//2*2)))
    return np.asarray(image)
   pixels=await asyncio.to_thread(decode);frame=VideoFrame.from_ndarray(pixels,format='rgb24')
   # Wall-clock PTS makes a stalled encoder skip time instead of replaying a queue.
   frame.pts=int((time.monotonic()-self.start)*90000);frame.time_base=Fraction(1,90000)
   return frame
 pc=RTCPeerConnection(RTCConfiguration(iceServers=[]));track=LatestTrack();session=uuid.uuid4().hex;SESSIONS[session]=dict(pid=p['id'],pc=pc,track=track)
 @pc.on('connectionstatechange')
 async def state_changed():
  if pc.connectionState in ('failed','closed'):await close(p['id'],session)
 async def expire_unconnected():
  await asyncio.sleep(15)
  if session in SESSIONS and pc.connectionState!='connected':await close(p['id'],session)
 asyncio.create_task(expire_unconnected())
 try:
  await asyncio.wait_for(pc.setRemoteDescription(RTCSessionDescription(sdp=sdp,type='offer')),5)
  pc.addTrack(track)
  answer=await pc.createAnswer();await asyncio.wait_for(pc.setLocalDescription(answer),10)
  return dict(ok=True,sdp=pc.localDescription.sdp,type=pc.localDescription.type,session=session,transport='webrtc',maxFramesPerSecond=15)
 except Exception:
  await close(p['id'],session);raise ValueError('No se pudo establecer video WebRTC en la red local')
