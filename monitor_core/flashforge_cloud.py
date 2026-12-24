"""Owner session shared by existing/future FlashForge records; never stores passwords.
Local transport remains approved. Each cloud device requires exact serial/owner proof.
"""
import asyncio,contextvars,ctypes as C,hashlib,ipaddress,json,os,threading,time,uuid
from pathlib import Path
from types import SimpleNamespace as NS
from flashforge_cloud_native import Native,CloudError,installed_locations
LOCK=threading.RLock();MANAGERS={};ROUTES={};MODE=contextvars.ContextVar('imaquina_ff_cloud',default=False)
def crypt(data,unprotect=False):
 if os.name!='nt':raise CloudError('El almacenamiento protegido de la cuenta FlashForge requiere Windows.')
 class Blob(C.Structure):_fields_=[('size',C.c_uint32),('data',C.c_void_p)]
 buffer=C.create_string_buffer(data);source=Blob(len(data),C.cast(buffer,C.c_void_p));target=Blob();api=C.WinDLL('crypt32',use_last_error=True);free=C.WinDLL('kernel32').LocalFree;free.argtypes=[C.c_void_p];free.restype=C.c_void_p
 function=api.CryptUnprotectData if unprotect else api.CryptProtectData;function.argtypes=[C.POINTER(Blob),C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p,C.c_uint32,C.POINTER(Blob)];function.restype=C.c_int
 if not function(C.byref(source),None,None,None,None,1,C.byref(target)):raise CloudError('Windows no pudo proteger o abrir la sesión del propietario.')
 try:return C.string_at(target.data,target.size)
 finally:free(target.data)
class Vault:
 def __init__(self,data):self.root=Path(data);self.path=self.root/'flashforge-owner.dpapi'
 def read(self):
  if not self.path.is_file():return None
  try:return json.loads(crypt(self.path.read_bytes(),True))
  except (OSError,ValueError):raise CloudError('No se pudo abrir la sesión protegida. Vuelve a vincular la cuenta FlashForge.') from None
 def write(self,value):
  data=crypt(json.dumps(value,separators=(',',':')).encode());self.root.mkdir(parents=True,exist_ok=True);temp=self.path.with_name('.owner-'+uuid.uuid4().hex)
  try:
   with temp.open('xb') as f:f.write(data)
   temp.replace(self.path)
  finally:temp.unlink(missing_ok=True)
 def clear(self):self.path.unlink(missing_ok=True)
class Manager:
 def __init__(self,data,vault=None,factory=Native):
  self.data=Path(data);self.vault=vault or Vault(data);self.factory=factory;self.native=None;self.commands=None;self.session=None;self.loaded=False;self.devices=[];self.devices_at=0;self.last={};self.lock=threading.RLock()
 def load(self):
  if not self.loaded:self.session=self.vault.read();self.loaded=True
  return self.session
 def sdk(self,folder=None):
  if self.native:
   if folder and str(Path(folder).resolve())!=self.native.folder:raise CloudError('Reinicia el monitor para cambiar la instalación del módulo FlashForge.')
   return self.native
  if not folder:
   settings=self.data/'flashforge-module.json'
   if settings.exists():folder=json.loads(settings.read_text()).get('folder')
  if not folder:
   locations=installed_locations()
   if len(locations)!=1:raise CloudError('Selecciona la carpeta de Flash Studio que contiene FlashNetwork.dll y su archivo de configuración.')
   folder=locations[0]
  try:self.native=self.factory(folder,self.data/'flashforge-module-log')
  except CloudError:raise
  except Exception:raise CloudError('No se pudo cargar el módulo oficial FlashForge3.0.0 instalado; no se inició una conexión de nube.') from None
  return self.native
 def login(self,username,password,folder=None):
  with self.lock:
   native=self.sdk(folder);token=native.token(username,password);owner=native.owner(token);session=dict(token,owner=owner);devices=native.devices(session)
   self.vault.write(session);self.session=session;self.loaded=True;self.devices=devices;self.devices_at=time.monotonic();self.last.clear()
   if self.commands:self.commands.close();self.commands=None
   (self.data/'flashforge-module.json').write_text(json.dumps({'folder':native.folder})+'\n');return self.public()
 def token(self):
  s=self.load()
  if not s:raise CloudError('Vincula tu cuenta FlashForge para conectar sin código LAN.')
  native=self.sdk()
  if time.time()>=s['expiresAt']-30:
   update=native.token(refresh=s['refreshToken'])
   if native.owner(update)!=s['owner']:raise CloudError('La identidad de la cuenta cambió al renovar la sesión; vuelve a vincularla.')
   s=dict(update,owner=s['owner']);self.vault.write(s);self.session=s
  return s
 def list(self,force=False):
  with self.lock:
   token=self.token()
   if force or time.monotonic()-self.devices_at>=15:self.devices=self.sdk().devices(token);self.devices_at=time.monotonic()
   return [dict(d) for d in self.devices]
 def prove(self,serial):
  if not isinstance(serial,str) or not serial or len(serial)>128:raise CloudError('Falta una serie válida para verificar el propietario.')
  rows=[d for d in self.list() if d.get('serialNumber')==serial]
  if len(rows)!=1:raise CloudError('La cuenta no acredita una única impresora con esta serie. Vincúlala mediante el procedimiento del fabricante; no se creó otro registro.')
  if rows[0].get('status','').lower() in ('offline','disconnected'):raise CloudError('FlashForge informa que la impresora está desconectada de la nube.')
  return rows[0]
 def detail(self,p):
  with self.lock:
   device=self.prove(p.get('serial'));raw=self.sdk().detail(self.token(),device)
   expected={'flashforge-ad5x':38,'flashforge-adventurer-5m':35,'flashforge-adventurer-5m-pro':36,'flashforge-creator-5-pro':41}.get(p.get('catalogId'))
   if expected is not None and raw['detail'].get('pid')!=expected:raise CloudError('El modelo de la nube no coincide con el registro existente.')
   self.last[p['serial']]=dict(job=raw['detail'].get('jobId'),filename=raw['detail'].get('printFileName'),when=time.monotonic());return raw
 def files(self,p):
  with self.lock:return self.sdk().files(self.token(),self.prove(p.get('serial')))
 def control(self,p,action):
  deadline=time.monotonic()+6
  with self.lock:
   previous=self.last.get(p.get('serial'),{})
   if time.monotonic()-previous.get('when',-1000)>15:raise CloudError('No hay una lectura reciente del trabajo; no se envió la orden.')
   device=self.prove(p.get('serial'));raw=self.sdk().detail(self.token(),device)['detail']
   if raw.get('jobId')!=previous.get('job') or raw.get('printFileName')!=previous.get('filename'):raise CloudError('El trabajo cambió; no se envió la orden de nube.')
   required=('printing',) if action=='pause' else ('pause','paused') if action=='continue' else ('printing','pause','paused','heating')
   if raw.get('status') not in required or not raw.get('jobId'):raise CloudError('El trabajo no está en el estado requerido; no se envió la orden.')
   if self.commands is None:
    from flashforge_cloud_commands import Commands
    self.commands=Commands(self.sdk())
   return self.commands.send_job(self.token(),device,raw['jobId'],action,deadline=deadline)
 def public(self):
  s=self.load();return dict(linked=bool(s),ownerReference=hashlib.sha256(s['owner'].encode()).hexdigest()[:12] if s else None,printers=[{k:d.get(k,'') for k in ('serialNumber','name','model','status')} for d in self.devices],passwordStored=False,tokenProtection='Windows DPAPI',moduleReady=self.native is not None)
 def logout(self):
  with self.lock:
   if self.commands:self.commands.close();self.commands=None
   self.vault.clear();self.session=None;self.loaded=True;self.devices=[];self.devices_at=0;self.last.clear()
def manager(b):
 key=str(Path(b.DATA).resolve())
 with LOCK:
  if key not in MANAGERS:MANAGERS[key]=Manager(b.DATA)
  return MANAGERS[key]
def linked(b):
 if not getattr(b,'DATA',None):return False
 try:return bool(manager(b).load())
 except CloudError:return False
def signature(p):return tuple(p.get(k) for k in ('id','serial','protocol','ip','port','catalogId','code'))
def active(p):
 route=ROUTES.get(p.get('id'),{});return MODE.get() or route.get('route')=='owner-cloud' and route.get('signature')==signature(p)
def detail(b,p):return manager(b).detail(p)
def status(b):
 try:
  owner=manager(b)
  if owner.load():owner.list(force=True)
  result=owner.public()
 except CloudError as e:result=dict(linked=False,message=str(e))
 result['installedFolders']=installed_locations();result['routes']={k:{a:b for a,b in v.items() if a!='signature'} for k,v in ROUTES.items()};return result
async def read(b,p,original):
 if p.get('protocol')!='flashforge':return await original(p)
 sig=signature(p);route=ROUTES.get(p['id'],{});cloud=route.get('signature')==sig and route.get('route')=='owner-cloud'
 if cloud and not linked(b):ROUTES.pop(p['id'],None);cloud=False
 if p.get('code') and (not cloud or time.monotonic()-route.get('localChecked',0)>=60):
  token=MODE.set(False);saved=ROUTES.pop(p['id'],None)
  try:
   result=await asyncio.wait_for(original(p),12);ROUTES[p['id']]=dict(route='local-api',signature=sig,localChecked=time.monotonic());return result
  except (OSError,ValueError,TimeoutError):
   if not linked(b):raise
   route=dict(saved or {},localChecked=time.monotonic())
  finally:MODE.reset(token)
 if not linked(b):raise CloudError('Esta impresora necesita código para su API local o vincular la cuenta FlashForge para acceso por nube. El modo de red no se modificó.')
 token=MODE.set(True)
 try:
  result=await original(p)
  if hasattr(b,'printer'):
   current=b.printer(p['id'])
   if not current or signature(current)!=sig:raise CloudError('La configuración cambió durante la lectura; se descartó la respuesta de nube.')
  ROUTES[p['id']]=dict(route='owner-cloud',signature=sig,localChecked=route.get('localChecked',time.monotonic()),physicalAcceptance='pending')
  result.update(connectionRoute='flashforge-owner-cloud',connectionAuthorization='owner-account-serial-verified',nativeObservationTimePublished=False,cloudLatencyVerified=False);return result
 finally:MODE.reset(token)
class CloudClient:
 info=True
 def __init__(self,b,p):self.b=b;self.p=dict(p);self.files=NS(get_recent_file_list=self.files_list);self.job_control=NS(pause_print_job=self.pause,resume_print_job=self.resume,cancel_print_job=self.cancel)
 def cache_details(self,s):pass
 async def dispose(self):pass
 async def files_list(self):
  rows=await asyncio.to_thread(manager(self.b).files,self.p);return [NS(**dict(r,gcode_tool_datas=[NS(**v) for v in r['gcode_tool_datas']])) for r in rows]
 async def pause(self):return await asyncio.to_thread(manager(self.b).control,self.p,'pause')
 async def resume(self):return await asyncio.to_thread(manager(self.b).control,self.p,'continue')
 async def cancel(self):return await asyncio.to_thread(manager(self.b).control,self.p,'cancel')
def register_owned(b,serial):
 owner=manager(b);proof=owner.prove(serial);raw=owner.detail(dict(serial=serial))['detail'];machines=b.printers();same=[p for p in machines if p.get('serial')==serial or p.get('connectionRoutes',{}).get('flashforge',{}).get('serial')==serial]
 if any(p.get('protocol')!='flashforge' for p in same):raise CloudError('Esta serie ya pertenece a otro conector. Se conserva su identidad; usa la configuración de ese registro para cambiar de vía.')
 ip=same[0].get('ip','') if len(same)==1 else raw.get('ipAddr','')
 try:
  address=ipaddress.ip_address(ip)
  if address.version!=4 or not address.is_private or address.is_loopback:ip=''
 except ValueError:ip=''
 import printer_discovery as discovery
 token='owner-'+uuid.uuid4().hex
 with discovery.LOCK:discovery.FOUND[token]=dict(ip=ip,port=8898,serial=serial,name=proof.get('name') or proof.get('model') or 'FlashForge',expires=time.monotonic()+60,identitySource='owner-account')
 try:return discovery.pair(b,dict(token=token,code=''))
 finally:
  with discovery.LOCK:discovery.FOUND.pop(token,None)


def shutdown():
 # Keep callbacks pinned until native producers have stopped.
 seen=set()
 for owner in list(MANAGERS.values()):
  try:
   if owner.commands:owner.commands.close()
   native=owner.native
   if native and native.lib._handle not in seen and hasattr(native.lib,'fnet_uninitlize'):
    seen.add(native.lib._handle);native.bind('fnet_uninitlize',None,[]);native.lib.fnet_uninitlize()
  except Exception:pass
__import__('atexit').register(shutdown)
