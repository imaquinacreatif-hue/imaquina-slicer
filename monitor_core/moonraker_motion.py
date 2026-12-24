"""Read-only low-volume Moonraker position subscription for the head drawing.
Never writes READINGS, clocks, G-code, detector evidence or printer configuration.
"""
import hashlib,json,math,re,threading,time,uuid
LOCK=threading.RLock();SESSIONS={}
OBJECTS={'motion_report':['live_position','live_velocity'],'toolhead':['extruder'],'print_stats':['filename','state']}

def signature(p):return hashlib.sha256(json.dumps([p.get(k) for k in ('id','protocol','ip','port','apiKey')]).encode()).hexdigest()
def finite(v):return type(v) in (int,float) and math.isfinite(v)

class Session:
 def __init__(self,p):
  self.profile=dict(p);self.signature=signature(p);self.stop=threading.Event();self.lock=threading.RLock();self.socket=None;self.row=None;self.objects={};self.eventtime=None;self.sequence=0;self.identity=uuid.uuid4().hex;self.phase="connecting";self.error_type=None;self.error_status=None;self.last_message_ms=None
 def close(self):
  self.stop.set()
  with self.lock:self.row=None;sock=self.socket
  if sock:
   try:sock.close()
   except Exception:pass
 def update(self,status,eventtime,now=None):
  if not isinstance(status,dict) or not finite(eventtime):return False
  with self.lock:
   if self.eventtime is not None and eventtime<=self.eventtime:return False
   self.eventtime=eventtime
   before=[self.objects.get('toolhead',{}).get('extruder'),self.objects.get('print_stats',{}).get('filename'),self.objects.get('print_stats',{}).get('state')]
   for name in OBJECTS:
    value=status.get(name)
    if isinstance(value,dict):self.objects.setdefault(name,{}).update({k:v for k,v in value.items() if k in OBJECTS[name]})
   after=[self.objects.get('toolhead',{}).get('extruder'),self.objects.get('print_stats',{}).get('filename'),self.objects.get('print_stats',{}).get('state')]
   motion=status.get('motion_report',{});xyz=motion.get('live_position') if isinstance(motion,dict) else None
   if before!=after:self.row=None
   if not isinstance(xyz,(list,tuple)) or len(xyz)<3 or not all(finite(v) for v in xyz[:3]):return False
   toolname,filename,state=after
   if not isinstance(toolname,str) or not re.fullmatch(r'extruder\d*',toolname) or not isinstance(filename,str) or not filename or state not in ('printing','paused'):self.row=None;return False
   tool=0 if toolname=='extruder' else int(toolname[8:]);self.sequence+=1
   self.phase='streaming';self.last_message_ms=int((time.time() if now is None else now)*1000)
   self.row=dict(position=list(xyz[:3]),activeTool=tool,filename=filename,status=state,timestamp=int((time.time() if now is None else now)*1000),eventtime=eventtime,sequence=self.sequence,session=self.identity,source='motion_report.live_position',ip=self.profile['ip'],port=self.profile['port'])
   return True
 def run(self,b):
  delay=1
  while not self.stop.is_set():
   sock=None
   try:
    import websocket
    current=b.printer(self.profile['id'])
    if not current or signature(current)!=self.signature:return
    with self.lock:self.phase='connecting';self.error_type=None;self.error_status=None
    ip=b.valid_ip(self.profile['ip']);port=int(self.profile['port'])
    if not 1<=port<=65535:return
    headers=['X-Api-Key: '+self.profile['apiKey']] if self.profile.get('apiKey') else []
    sock=websocket.create_connection(f'ws://{ip}:{port}/websocket',timeout=2,header=headers,suppress_origin=True,http_no_proxy=[ip],redirect_limit=0)
    with self.lock:self.socket=sock;self.objects={};self.row=None;self.eventtime=None;self.sequence=0;self.identity=uuid.uuid4().hex
    sock.send(json.dumps(dict(jsonrpc='2.0',method='printer.objects.subscribe',params={'objects':OBJECTS},id=4217)))
    subscribed=False;last_message=time.monotonic()
    while not self.stop.is_set():
     try:raw=sock.recv()
     except websocket.WebSocketTimeoutException:
      if time.monotonic()-last_message>8:raise TimeoutError('motion stream timeout')
      continue
     if not raw:break
     if len(raw)>65536:raise ValueError('motion response too large')
     message=json.loads(raw);last_message=time.monotonic()
     if not isinstance(message,dict):continue
     if message.get('id')==4217:
      result=message.get('result')
      if not isinstance(result,dict) or 'error' in message:raise ValueError('motion subscription unavailable')
      with self.lock:self.phase='subscribed'
      subscribed=True;self.update(result.get('status'),result.get('eventtime'));delay=1
     elif subscribed and message.get('method')=='notify_status_update':
      params=message.get('params',[])
      if isinstance(params,list) and len(params)==2:self.update(params[0],params[1])
     elif message.get('method') in ('notify_klippy_shutdown','notify_klippy_disconnected'):
      with self.lock:self.row=None
      break
   except Exception as error:
    with self.lock:
     self.phase='reconnecting';self.error_type=type(error).__name__;code=getattr(error,'status_code',None);self.error_status=code if type(code) is int and 400<=code<=599 else None
   finally:
    with self.lock:self.row=None;self.socket=None
    if sock:
     try:sock.close()
     except Exception:pass
   if self.stop.wait(delay):return
   delay=min(15,delay*2)

def snapshot(b,now=None):
 now=time.time() if now is None else now;profiles={p['id']:p for p in b.printers() if p.get('protocol')=='moonraker'};out={}
 diagnostics={}
 with LOCK:
  for pid,session in list(SESSIONS.items()):
   if pid not in profiles or signature(profiles[pid])!=session.signature:session.close();SESSIONS.pop(pid,None)
  for pid,p in profiles.items():
   r=b.READINGS.get(pid,{})
   if pid not in SESSIONS and r.get('ok') and r.get('telemetryProtocol')=='moonraker' and 0<=now*1000-r.get('timestamp',0)<=15000:
    session=Session(p);SESSIONS[pid]=session;threading.Thread(target=session.run,args=(b,),name='imaquina-moon-motion',daemon=True).start()
   session=SESSIONS.get(pid)
   if session:
    with session.lock:row=dict(session.row) if session.row else None
    if row and 0<=now*1000-row['timestamp']<=1250:out[pid]=row
    if __import__('snapmaker_u1').matches(p):
     with session.lock:diagnostics[pid]=dict(phase=session.phase,errorType=session.error_type,httpStatus=session.error_status,lastMessageMs=session.last_message_ms,sequence=session.sequence)
 return dict(serverTime=int(now*1000),printers=out,**({"diagnostics":diagnostics} if diagnostics else {}))

def serve(handler,b):
 handler.send_response(200);handler.send_header('Content-Type','text/event-stream');handler.send_header('Cache-Control','no-store');handler.send_header('Connection','keep-alive');handler.end_headers()
 try:
  while True:
   handler.wfile.write(('event: motion\ndata: '+json.dumps(snapshot(b))+'\n\n').encode());handler.wfile.flush();time.sleep(.25)
 except (BrokenPipeError,ConnectionResetError,TimeoutError,OSError):pass
