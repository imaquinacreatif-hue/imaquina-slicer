"""Bambu LAN MQTT/FTPS adapter. Read requests are separate from job commands.
TLS validates the manufacturer's public CA; credentials stay on the local LAN.
"""
import copy,ftplib,json,re,socket,ssl,threading,time,uuid,urllib.parse
from pathlib import Path
from fleet_transport import number,reading,MAX_FILE,ip
LOCK=threading.RLock();SESSIONS={}
STATES={'IDLE':'idle','RUNNING':'printing','PAUSE':'paused','FINISH':'complete','FAILED':'error','PREPARE':'heating','SLICING':'heating','INIT':'idle','UNKNOWN':'unknown'}

def context():
 c=ssl.create_default_context(cafile=str(Path(__file__).resolve().parent/'assets/certs/bambu-printer.pem'));c.check_hostname=False;return c

def settings(p):
 host=ip(p['ip']);serial=str(p.get('serial','')).strip();code=p.get('code','')
 if not re.fullmatch('[A-Za-z0-9_-]{8,40}',serial) or not isinstance(code,str) or not 1<=len(code)<=200:raise ValueError('Bambu requiere su número de serie y código de acceso LAN')
 return host,serial,code

def local_file(value):
 """Keep only a storage path; never expose credentials or signed URL queries."""
 if not isinstance(value,str) or len(value)>1000:return ''
 try:u=urllib.parse.urlsplit(value)
 except ValueError:return ''
 if u.scheme and u.scheme not in ('ftp','ftps'):return ''
 path=urllib.parse.unquote(u.path) if u.scheme else value
 if any(c in path for c in '\r\n\0') or '..' in path.replace('\\','/').split('/'):return ''
 return path.replace('\\','/')

def normalized(d):
 native=d.get('print') or {};name=local_file(native.get('gcode_file')) or local_file(native.get('subtask_name'));leaf=name.split('/')[-1]
 if not leaf.lower().endswith(('.gcode','.gco','.gc','.3mf')):leaf=leaf+'.gcode' if leaf else ''
 archive=next((local_file(native[k]) for k in ('gcode_file','param','subtask_name') if local_file(native.get(k)).lower().endswith('.3mf')),None)
 path=local_file(native.get('gcode_file'))
 result=reading(STATES.get(str(native.get('gcode_state','UNKNOWN')).upper(),'unknown'),filename=leaf,progress=number(native.get('mc_percent'),100),layer=number(native.get('layer_num')),layers=number(native.get('total_layer_num')),remaining=number(native.get('mc_remaining_time'))*60 if number(native.get('mc_remaining_time')) is not None else None,nozzle=number(native.get('nozzle_temper')),bed=number(native.get('bed_temper')),nativeJobId=[str(native.get(k,'')) for k in ('project_id','profile_id','subtask_id','task_id')],nativeFilePath=path,nativeArchive=archive,nativePlatePath=path if path.startswith(('Metadata/','metadata/')) else None,position=None,positionSource='not-reported',thermals=[dict(name='Cabezal T1',actual=number(native.get('nozzle_temper')),target=number(native.get('nozzle_target_temper'))),dict(name='Cama',actual=number(native.get('bed_temper')),target=number(native.get('bed_target_temper')))],slots=[])
 ams=native.get('ams',{})
 for box in ams.get('ams',[]) if isinstance(ams,dict) else []:
  if not isinstance(box,dict):continue
  for tray in box.get('tray',[]):
   if not isinstance(tray,dict):continue
   try:slot=int(box['id'])*4+int(tray['id'])+1
   except (ValueError,KeyError,TypeError):continue
   color=str(tray.get('tray_color',''));result['slots'].append(dict(slot=slot,material=str(tray.get('tray_type','')),color='#'+color[:6] if re.fullmatch('[A-Fa-f0-9]{8}',color) else None))
 return result

class Session:
 def __init__(self,p):
  import paho.mqtt.client as mqtt
  host,serial,code=settings(p);self.key=(host,serial,code);self.lock=threading.RLock();self.data={};self.last=0;self.used=time.monotonic();self.error=None;self.ready=threading.Event()
  self.client=mqtt.Client(mqtt.CallbackAPIVersion.VERSION2,client_id='imaquina-'+uuid.uuid4().hex[:16],protocol=mqtt.MQTTv311)
  self.client.username_pw_set('bblp',code);self.client.tls_set_context(context());self.client.reconnect_delay_set(2,30)
  def connected(client,userdata,flags,reason,properties):
   if reason.is_failure:self.error='La impresora rechazó el acceso LAN o requiere autorizar el modo de integración';self.ready.set();return
   client.subscribe('device/'+serial+'/report',qos=0)
   client.publish('device/'+serial+'/request',json.dumps({'pushing':{'command':'pushall','sequence_id':'0'}}),qos=0)
   client.publish('device/'+serial+'/request',json.dumps({'info':{'command':'get_version','sequence_id':'0'}}),qos=0)
  def received(client,userdata,message):
   if len(message.payload)>1_000_000 or message.topic!='device/'+serial+'/report':return
   try:d=json.loads(message.payload)
   except ValueError:return
   if not isinstance(d,dict):return
   with self.lock:
    for key,value in d.items():
     if not isinstance(value,dict):continue
     before=self.data.setdefault(key,{})
     if key=='print' and any(k in value and value[k]!=before.get(k) for k in ('task_id','subtask_id','project_id','profile_id','subtask_name','gcode_file')):
      for k in ('mc_percent','layer_num','total_layer_num','mc_remaining_time','gcode_state','gcode_file','subtask_name','task_id','subtask_id','project_id','profile_id'):before.pop(k,None)
     before.update(value)
    if isinstance(d.get('print'),dict) and any(k in d['print'] for k in ('gcode_state','mc_percent','nozzle_temper')):self.last=time.monotonic();self.ready.set()
  self.client.on_connect=connected;self.client.on_message=received;self.client.connect_async(host,int(p.get('port',8883)),keepalive=30);self.client.loop_start()
 def read(self):
  self.used=time.monotonic();self.ready.wait(8)
  if self.error:raise ValueError(self.error)
  with self.lock:
   if time.monotonic()-self.last>12:raise ValueError('Bambu no entregó telemetría reciente; verifica serie, acceso LAN y permisos del firmware')
   r=normalized(copy.deepcopy(self.data));r['telemetryAgeSeconds']=round(time.monotonic()-self.last,3);return r
 def close(self):self.client.disconnect();self.client.loop_stop()

def session(p):
 key=settings(p)
 with LOCK:
  for pid,s in list(SESSIONS.items()):
   if time.monotonic()-s.used>120 or pid==p['id'] and s.key!=key:s.close();SESSIONS.pop(pid)
  if p['id'] not in SESSIONS:SESSIONS[p['id']]=Session(p)
  return SESSIONS[p['id']]
def read(p):return session(p).read()
def identity(p):
 r=read(p)
 return dict(protocol='bambu',identity=p['serial'],name=p.get('name') or 'Bambu Lab',brand='Bambu Lab',model=p.get('model',''),capabilities=dict(telemetry=True,job=True,files=True,pause=True,resume=True,camera=False,liveXYZ=False))
def control(p,command,r):
 if command not in ('pause','resume'):raise ValueError('Orden Bambu no permitida')
 s=session(p);fresh=s.read()
 if fresh['nativeJobId']!=r.get('nativeJobId') or fresh.get('filename')!=r.get('filename'):raise ValueError('El trabajo Bambu cambió')
 s.client.publish('device/'+p['serial']+'/request',json.dumps({'print':{'command':command,'sequence_id':str(int(time.time()*1000))}}),qos=0)

class ImplicitTLS(ftplib.FTP_TLS):
 def connect(self,host='',port=990,timeout=8,source_address=None):
  self.host=host;self.port=port;self.timeout=timeout;self.sock=socket.create_connection((host,port),timeout,source_address);self.af=self.sock.family;self.sock=self.context.wrap_socket(self.sock,server_hostname=host);self.file=self.sock.makefile('r',encoding=self.encoding);self.welcome=self.getresp();return self.welcome
 def ntransfercmd(self,cmd,rest=None):
  conn,size=ftplib.FTP.ntransfercmd(self,cmd,rest)
  if self._prot_p:conn=self.context.wrap_socket(conn,server_hostname=self.host,session=self.sock.session)
  return conn,size

def fetch(b,p,job):
 import fleet_runtime
 host,serial,code=settings(p);r=dict(b.READINGS.get(p['id'],{}));fleet_runtime.require_current(b,p,job,r)
 path=r.get('nativeArchive') or r.get('nativeFilePath')
 if not isinstance(path,str) or not path or any(c in path for c in '\r\n\0'):raise ValueError('Bambu no anunció el archivo del trabajo actual')
 u=urllib.parse.urlsplit(path)
 if u.scheme:
  if u.scheme not in ('ftp','ftps') or u.hostname!=host:raise ValueError('El archivo Bambu anunciado no está en su almacenamiento LAN')
  path=urllib.parse.unquote(u.path)
 if '..' in path.replace('\\','/').split('/'):raise ValueError('Ruta de trabajo Bambu no válida')
 chunks=[];size=0
 def collect(chunk):
  nonlocal size
  size+=len(chunk)
  if size>MAX_FILE:raise ValueError('El archivo Bambu supera 512 MB')
  chunks.append(chunk)
 ftp=ImplicitTLS(context=context())
 try:
  ftp.connect(host,990,timeout=10);ftp.login('bblp',code);ftp.prot_p();ftp.retrbinary('RETR '+path,collect,blocksize=65536)
 finally:
  try:ftp.close()
  except OSError:pass
 fresh=read(p)
 if fresh.get('nativeJobId')!=r.get('nativeJobId') or fresh.get('nativeFilePath')!=r.get('nativeFilePath'):raise ValueError('El trabajo Bambu cambió durante la descarga')
 fleet_runtime.save_download(b,p,job,r,b''.join(chunks))
