"""Recover a slicer keep-alive only after a complete authenticated native detail."""
import collections,json,time,uuid,gzip,io
from lan_stream import Engine,Stream
import lan_protocol
from lan_camera import SlicerPorts
class RecoveringEngine(Engine):
 def __init__(self,emit,owned=None):super().__init__(emit);self.owned=owned or SlicerPorts()
 def feed(self,item,targets,now=None):
  now=time.time() if now is None else now
  if not item:return
  (source,sport,target,dport),seq,flags,payload=item
  matches=[p for p in targets if p.get('ip')==target and int(p.get('port',8898))==dport];key=(source,sport,target,dport)
  if key not in self.flows and len(matches)==1 and payload.startswith(b'POST /detail HTTP/1.') and self.owned(sport):
   p=matches[0]
   try:
    if not p.get('serial') or len(payload)>8192:raise ValueError()
    messages=lan_protocol.messages(payload)
    if len(messages)!=1:raise ValueError()
    request=messages[0];body=json.loads(request['body'])
    if request['first'].split()[1]!='/detail' or body.get('serialNumber')!=p['serial'] or not isinstance(body.get('checkCode'),str) or not body['checkCode']:raise ValueError()
    if len(self.flows)>=64:self.fail(min(self.flows,key=lambda k:self.flows[k]['last']),'Límite de conexiones')
    self.flows[key]=dict(id=uuid.uuid4().hex,origin=seq,target=dict(p),streams=[Stream(seq),None],requests=collections.deque(),last=now,uploadSeen=False,started=now*1000,resyncPending=True)
    self.stats['resyncAttempts']+=1
   except (ValueError,KeyError,TypeError,IndexError,UnicodeError):pass
  reverse=(target,dport,source,sport);f=self.flows.get(reverse)
  if f and f.get('resyncPending') and f['streams'][1] is None and payload.startswith(b'HTTP/1.'):f['streams'][1]=Stream(seq)
  super().feed(item,targets,now)
 def pair(self,flow,request,response,now):
  if flow.get('resyncPending'):
   raw=response['body']
   if response['headers'].get('content-encoding','identity').lower()=='gzip':
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:raw=gz.read(6_000_001)
   if len(raw)>6_000_000:raise ValueError('Respuesta demasiado grande')
   value=json.loads(raw)
   if request['path']!='/detail' or not 200<=int(response['first'].split()[1])<300 or type(value.get('code')) is not int or value['code']!=0 or not isinstance(value.get('detail'),dict) or value['detail'].get('ipAddr')!=flow['target']['ip']:raise ValueError('Se requiere respuesta nativa autenticada')
   flow['resyncPending']=False;self.stats['resynchronizedConnections']+=1
  super().pair(flow,request,response,now)
