"""Snapmaker SACP sessions from the manufacturer's SDK and Luban wire facts.
Only identity, pairing, read subscriptions and guarded pause/resume are exposed.
"""
import hashlib,socket,struct,threading,time,math
from fleet_transport import reading,ip
LOCK=threading.RLock();SESSIONS={};INIT_LOCKS={}
MODELS={0:'A150',1:'A250',2:'A350',3:'Artisan',4:'J1',5:'Ray'}
STATES={0:'idle',1:'heating',2:'printing',3:'paused',4:'paused',5:'unknown',6:'cancelled',7:'unknown',8:'complete',9:'heating',10:'heating'}
def crc8(data):
 crc=0
 for byte in data:
  crc^=byte
  for _ in range(8):crc=((crc<<1)^7)&255 if crc&128 else (crc<<1)&255
 return crc

def checksum(data):
 n=sum(data[i]*256+data[i+1] for i in range(0,len(data)-1,2))+(data[-1] if len(data)%2 else 0)
 while n>>16:n=(n&65535)+(n>>16)
 return (~n)&65535

def packet(sequence,group,command,payload=b'',peer=1,attribute=0):
 if len(payload)>65527:raise ValueError('Paquete SACP demasiado grande')
 header=bytearray(b'\xaa\x55'+struct.pack('<HBB',len(payload)+8,1,peer));header.append(crc8(header));header+=struct.pack('<BBHBB',0,attribute,sequence,group,command)
 data=bytes(header)+payload;return data+struct.pack('<H',checksum(data[7:]))

def frames(buffer):
 found=[]
 while len(buffer)>=7:
  if buffer[:2]!=b'\xaa\x55' or crc8(buffer[:6])!=buffer[6]:del buffer[0];continue
  total=struct.unpack_from('<H',buffer,2)[0]+7
  if not 15<=total<=65535:del buffer[0];continue
  if len(buffer)<total:break
  raw=bytes(buffer[:total]);del buffer[:total]
  if checksum(raw[7:-2])!=struct.unpack_from('<H',raw,total-2)[0]:continue
  found.append(dict(peer=raw[7],attribute=raw[8],sequence=struct.unpack_from('<H',raw,9)[0],group=raw[11],command=raw[12],payload=raw[13:-2]))
 return found

def string(data,start=0):
 if start+2>len(data):raise ValueError('Cadena SACP truncada')
 n=struct.unpack_from('<H',data,start)[0];end=start+2+n
 if end>len(data) or n>8192:raise ValueError('Cadena SACP no válida')
 return data[start+2:end].decode('utf-8'),end

def encoded(s):
 data=str(s).encode('utf-8');return struct.pack('<H',len(data))+data

class Session:
 def __init__(self,p):
  self.key=(ip(p['ip']),int(p.get('port',8888)),p.get('apiKey',''));self.used=time.monotonic();self.closed=False;self.lock=threading.RLock();self.send_lock=threading.Lock();self.pending={};self.seq=0;self.data={};self.info={};self.last=0;self.ready=threading.Event()
  self.sock=socket.create_connection(self.key[:2],timeout=3);self.sock.settimeout(1);self.thread=threading.Thread(target=self.loop,daemon=True,name='imaquina-sacp');self.thread.start()
  try:
   # Initiates the vendor's on-screen authorization flow; never enables motion.
   self.request(1,5,encoded(socket.gethostname()[:80])+encoded('Imaquina Print')+encoded(self.key[2]),peer=2,timeout=30)
   data=self.request(1,0x21)
   if len(data)<6 or data[0] not in MODELS:raise ValueError('Identidad Snapmaker no reconocida')
   firmware,offset=string(data,6);self.info=dict(model=MODELS[data[0]],identity=str(struct.unpack_from('<I',data,2)[0]),firmware=firmware)
   if offset<len(data):self.info['identity']=string(data,offset)[0] or self.info['identity']
   for group,cmd in ((1,0xa0),(0xac,0xa0),(0xac,0xa5)):
    self.request(1,0,bytes([group,cmd])+struct.pack('<H',1000))
  except Exception:self.close();raise
 def request(self,group,cmd,data=b'',peer=1,timeout=5):
  if (group,cmd) not in ((1,5),(1,0x21),(1,0),(0xac,0x1a),(0xac,4),(0xac,5),(0xb0,0x0b)):raise ValueError('Orden SACP fuera del conector autorizado')
  with self.lock:
   self.seq=(self.seq+1)%65535 or 1;seq=self.seq;done=threading.Event();pending=dict(event=done,response=None,group=group,command=cmd);self.pending[seq]=pending
  try:
   with self.send_lock:self.sock.sendall(packet(seq,group,cmd,data,peer))
   if not done.wait(timeout):raise ValueError('Snapmaker no confirmó la solicitud; revisa la autorización en su pantalla')
   result=pending['response']
   if not result or result[0]!=0:raise ValueError('Snapmaker rechazó la solicitud o requiere autorización')
   return result[1:]
  finally:
   with self.lock:self.pending.pop(seq,None)
 def loop(self):
  buf=bytearray();last_heartbeat=time.monotonic()
  try:
   while not self.closed and time.monotonic()-self.used<120:
    try:data=self.sock.recv(65536)
    except socket.timeout:data=None
    if data==b'':break
    if data:buf.extend(data)
    if len(buf)>131072:break
    for f in frames(buf):
     payload=f['payload']
     with self.lock:
      pending=self.pending.get(f['sequence'])
      if f['attribute']==1 and pending and f['group']==pending['group'] and f['command']==pending['command']:pending['response']=payload;pending['event'].set();continue
     key=(f['group'],f['command'])
     if key not in ((1,0xa0),(0xac,0xa0),(0xac,0xa5)) or not payload or payload[0]!=0:continue
     body=payload[1:]
     if f['attribute']==0:
      with self.send_lock:self.sock.sendall(packet(f['sequence'],f['group'],f['command'],b'\0',peer=f['peer'],attribute=1))
     with self.lock:
      if key==(1,0xa0) and body:self.data['status']=STATES.get(body[0],'unknown');self.last=time.monotonic();self.ready.set()
      elif key==(0xac,0xa0) and len(body)>=4:self.data['nativeLine']=struct.unpack_from('<I',body)[0]
      elif key==(0xac,0xa5) and len(body)>=4:self.data['elapsed']=struct.unpack_from('<I',body)[0]
    if time.monotonic()-last_heartbeat>=2:
     with self.send_lock:self.sock.sendall(packet(0,0xb0,0x0b,peer=2))
     last_heartbeat=time.monotonic()
  except OSError:pass
  finally:
   self.close()
   with self.lock:
    for p in self.pending.values():p['event'].set()
 def read(self):
  self.used=time.monotonic()
  if self.closed or not self.ready.wait(6) or time.monotonic()-self.last>12:raise ValueError('No hay estado Snapmaker reciente')
  with self.lock:d=dict(self.data)
  name='';lines=None
  if d.get('status') in ('printing','paused','heating'):
   raw=self.request(0xac,0x1a,b'\0',peer=2);name,end=string(raw)
   if len(raw)>=end+4:lines=struct.unpack_from('<I',raw,end)[0]
  current=d.get('nativeLine')
  return reading(d.get('status','unknown'),filename=name,progress=min(100,current/lines*100) if current is not None and lines else None,progressSource='native-line-ratio',elapsed=d.get('elapsed'),nativeLine=current,nativeTotalLines=lines,nozzle=None,bed=None,position=None,positionSource='not-verified',nativeJobId=None)
 def close(self):
  self.closed=True
  try:self.sock.close()
  except OSError:pass

def session(p):
 key=(p['ip'],int(p.get('port',8888)),p.get('apiKey',''))
 with LOCK:gate=INIT_LOCKS.setdefault(p['id'],threading.Lock())
 with gate:
  with LOCK:old=SESSIONS.get(p['id'])
  if old and old.key==key and not old.closed:return old
  if old:old.close()
  new=Session(p)
  with LOCK:SESSIONS[p['id']]=new
  return new

def identity(p):
 s=session(p)
 return dict(protocol='snapmaker-sacp',brand='Snapmaker',name='Snapmaker '+s.info['model'],model=s.info['model'],identity=s.info['identity'],capabilities=dict(telemetry=True,job=True,files=False,pause=True,resume=True,camera=False,liveXYZ=False))
def read(p):return session(p).read()
def control(p,command,r):
 if command not in ('pause','resume'):raise ValueError('Orden Snapmaker no permitida')
 s=session(p);fresh=s.read()
 if not r.get('filename') or fresh.get('filename')!=r['filename']:raise ValueError('El trabajo Snapmaker cambió')
 s.request(0xac,4 if command=='pause' else 5)
def fetch(b,p,job):raise ValueError('SACP no ofrece aquí una descarga documentada del archivo actual; no se cargó otra pieza por semejanza de nombre')
