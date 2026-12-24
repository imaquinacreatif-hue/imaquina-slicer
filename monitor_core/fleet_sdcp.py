"""SDCP 3 read/status connector. Resin files are not represented as FDM G-code."""
import json,re,threading,time,uuid
from fleet_transport import reading,number
LOCK=threading.RLock();SESSIONS={};INIT_LOCKS={}
STATES={0:'idle',1:'heating',2:'printing',3:'printing',4:'printing',5:'paused',6:'paused',7:'unknown',8:'cancelled',9:'complete',10:'heating'}

def normalized(d):
 s=d.get('Status')
 if not isinstance(s,dict):raise ValueError('SDCP no devolvió estado reconocible')
 job=s.get('PrintInfo') if isinstance(s.get('PrintInfo'),dict) else {};layer=number(job.get('CurrentLayer'));total=number(job.get('TotalLayer'));elapsed=number(job.get('CurrentTicks'));ticks=number(job.get('TotalTicks'))
 return reading(STATES.get(job.get('Status'),'unknown'),filename=str(job.get('Filename') or ''),layer=layer,layers=total,progress=round(layer/total*100,2) if layer is not None and total and layer<=total else None,progressSource='native-layer-ratio',elapsed=elapsed/1000 if elapsed is not None else None,remaining=max(0,(ticks-elapsed)/1000) if ticks is not None and elapsed is not None else None,nativeJobId=job.get('TaskId'),nozzle=number(s.get('TempOfNozzle')),bed=number(s.get('TempOfHotbed')),position=None,positionSource='not-reported')

class Session:
 def __init__(self,p):
  import websocket
  self.key=(p['ip'],p.get('port',3030),p.get('serial') or p.get('discoveryIdentity'));self.identity=self.key[2]
  if not isinstance(self.identity,str) or not re.fullmatch('[A-Za-z0-9_-]{8,100}',self.identity):raise ValueError('SDCP requiere el identificador anunciado por la placa')
  self.lock=threading.RLock();self.send_lock=threading.Lock();self.data={};self.last=0;self.used=time.monotonic();self.ready=threading.Event();self.closed=False
  self.ws=websocket.create_connection(f"ws://{p['ip']}:{p.get('port',3030)}/websocket",timeout=3,http_no_proxy=[p['ip']]);self.ws.settimeout(1)
  self.thread=threading.Thread(target=self.loop,daemon=True,name='imaquina-sdcp');self.thread.start();self.send(0);self.send(1)
 def send(self,command):
  if command not in (0,1,129,131):raise ValueError('Orden SDCP no permitida')
  packet=dict(Id=uuid.uuid4().hex,Data=dict(Cmd=command,Data={},RequestID=uuid.uuid4().hex,MainboardID=self.identity,TimeStamp=int(time.time()),From=0),Topic='sdcp/request/'+self.identity)
  with self.send_lock:self.ws.send(json.dumps(packet))
 def loop(self):
  import websocket
  while not self.closed and time.monotonic()-self.used<120:
   try:raw=self.ws.recv()
   except websocket.WebSocketTimeoutException:continue
   except Exception:break
   if raw=='ping':
    with self.send_lock:self.ws.send('pong')
    continue
   if not isinstance(raw,str) or len(raw)>1_000_000:continue
   try:d=json.loads(raw)
   except ValueError:continue
   if not isinstance(d,dict):continue
   if 'MainboardID' not in d and isinstance(d.get('Data'),dict):d=d['Data']
   if d.get('MainboardID')!=self.identity:continue
   with self.lock:
    if isinstance(d.get('Attributes'),dict):self.data['Attributes']=d['Attributes']
    if isinstance(d.get('Status'),dict):self.data['Status']=d['Status'];self.last=time.monotonic();self.ready.set()
  self.close()
 def read(self):
  self.used=time.monotonic()
  if self.closed:raise ValueError('La conexión SDCP se cerró')
  if not self.ready.wait(6):raise ValueError('SDCP no entregó el estado solicitado')
  with self.lock:
   if time.monotonic()-self.last>12:self.send(0);raise ValueError('El estado SDCP está vencido')
   return normalized(dict(self.data))
 def close(self):
  self.closed=True
  try:self.ws.close()
  except OSError:pass

def session(p):
 key=(p['ip'],p.get('port',3030),p.get('serial') or p.get('discoveryIdentity'))
 with LOCK:gate=INIT_LOCKS.setdefault(p['id'],threading.Lock())
 with gate:
  with LOCK:old=SESSIONS.get(p['id'])
  if old and old.key==key and not old.closed:return old
  if old:old.close()
  new=Session(p)
  with LOCK:SESSIONS[p['id']]=new
  return new

def read(p):return session(p).read()
def identity(p):
 s=session(p);s.read();attrs=s.data.get('Attributes',{})
 return dict(protocol='sdcp',identity=s.identity,brand=str(attrs.get('BrandName') or p.get('brand','')),model=str(attrs.get('MachineName') or p.get('model','')),name=str(attrs.get('Name') or p.get('name','SDCP')),capabilities=dict(telemetry=True,job=True,pause=True,resume=True,files=False,camera=False,liveXYZ=False))
def control(p,command,r):
 if command not in ('pause','resume'):raise ValueError('Orden SDCP no permitida')
 s=session(p);fresh=s.read()
 if not r.get('nativeJobId') or fresh.get('nativeJobId')!=r['nativeJobId']:raise ValueError('No se confirmó el trabajo SDCP')
 s.send(129 if command=='pause' else 131)
def fetch(b,p,job):raise ValueError('Esta versión SDCP no anuncia una descarga verificable del trabajo; no se inventó un G-code')
