"""Explicit owner access using an installed FlashForge FNET3 module, never guessed cloud endpoints."""
import ctypes as C,os,threading,time,uuid
from pathlib import Path
import flashforge_cloud_abi as A
LOCK=threading.RLock()
class CloudError(ValueError):pass
def text(v):return v.decode('utf-8','replace') if v else ''
def encoded(v):
 if not isinstance(v,str) or not v or len(v)>4096 or '\0' in v:raise CloudError('Dato de autorización no válido.')
 return v.encode()
def checked(code):
 if code==0:return
 raise CloudError({2001:'La autorización FlashForge caducó o fue rechazada. Vuelve a vincular la cuenta.',2002:'FlashForge no aceptó el inicio de sesión del propietario.',2003:'FlashForge indica que el dispositivo ya está vinculado.'}.get(code,'El módulo FlashForge no completó la solicitud (código '+str(int(code))+').'))
def installed_locations():
 roots=[]
 if os.name=='nt':
  import winreg
  for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
   for key in ('SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall','SOFTWARE\\WOW6432Node\\Microsoft\\Windows\\CurrentVersion\\Uninstall'):
    try:
     with winreg.OpenKey(hive,key) as parent:
      for i in range(winreg.QueryInfoKey(parent)[0]):
       try:
        with winreg.OpenKey(parent,winreg.EnumKey(parent,i)) as app:
         name=winreg.QueryValueEx(app,'DisplayName')[0]
         if any(s in str(name).casefold() for s in ('flash studio','orca-flashforge','flashforge')):roots.append(Path(winreg.QueryValueEx(app,'InstallLocation')[0]))
       except OSError:pass
    except OSError:pass
  for variable in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA'):
   base=Path(os.environ.get(variable,'C:/invalid'))
   for pattern in ('Flash Studio*','FlashForge*','Orca-Flashforge*','Programs/Flash Studio*','Programs/Orca-Flashforge*'):roots.extend(base.glob(pattern))
 result=[]
 for root in dict.fromkeys(roots):
  for folder in (root,root/'Flash Studio',root/'Orca-Flashforge'):
   if (folder/'FlashNetwork.dll').is_file() and (folder/'resources/data/FLASHNETWORK7.DAT').is_file():result.append(str(folder.resolve()))
 return list(dict.fromkeys(result))
class Native:
 def bind(self,n,result,args):f=getattr(self.lib,n);f.restype=result;f.argtypes=args
 def __init__(self,folder,logdir,library=None):
  folder=Path(folder).resolve();self.folder=str(folder);self.client='pc_'+uuid.uuid4().hex;data=folder/'resources/data/FLASHNETWORK7.DAT'
  if library is None:
   if os.name!='nt':raise CloudError('El módulo instalado de FlashForge requiere Windows en esta entrega.')
   dll=folder/'FlashNetwork.dll'
   if not dll.is_file() or not data.is_file():raise CloudError('Selecciona la carpeta de Flash Studio que contiene FlashNetwork.dll y resources/data/FLASHNETWORK7.DAT.')
   self.directory=os.add_dll_directory(str(folder));library=C.CDLL(str(dll),winmode=0x1100)
  self.lib=library;self.bind('fnet_getVersion',C.c_char_p,[])
  if self.lib.fnet_getVersion()!=b'3.0.0':raise CloudError('El módulo FlashForge no tiene la interfaz3.0.0 verificada; no se inició la conexión.')
  P=C.POINTER;S=C.c_char_p;I=C.c_int
  specs={
   'fnet_initlize':(I,[S,P(A.fnet_log_settings)]),'fnet_setUserAgent':(None,[S]),
   'fnet_getTokenByPassword':(I,[S,S,S,P(P(A.fnet_token_data)),P(S),I]),'fnet_refreshToken':(I,[S,S,P(P(A.fnet_token_data)),P(S),I]),'fnet_freeToken':(None,[P(A.fnet_token_data)]),'fnet_freeString':(None,[C.c_void_p]),
   'fnet_getUserProfile':(I,[S,P(P(A.fnet_user_profile)),I]),'fnet_freeUserProfile':(None,[P(A.fnet_user_profile)]),
   'fnet_getWanDevList':(I,[S,S,C.c_longlong,C.c_longlong,P(P(A.fnet_wan_dev_info)),P(I),I]),'fnet_freeWanDevList':(None,[P(A.fnet_wan_dev_info),I]),
   'fnet_getWanDevProductDetail':(I,[S,S,S,P(P(A.fnet_dev_product)),P(P(A.fnet_dev_detail)),I]),'fnet_freeDevDetail':(None,[P(A.fnet_dev_detail)]),'fnet_freeDevProduct':(None,[P(A.fnet_dev_product)]),
   'fnet_getWanDevGcodeList':(I,[S,S,S,P(P(A.fnet_gcode_data)),P(I),I]),'fnet_freeGcodeList':(None,[P(A.fnet_gcode_data),I])}
  for n,(result,args) in specs.items():self.bind(n,result,args)
  Path(logdir).mkdir(parents=True,exist_ok=True);self.logdir=str(logdir).encode();settings=A.fnet_log_settings(self.logdir,1,0)
  checked(self.lib.fnet_initlize(str(data).encode(),C.byref(settings)));self.lib.fnet_setUserAgent(b'ImaquinaPrint/0.1.0-alpha.13')
 def token(self,username=None,password=None,refresh=None):
  p=C.POINTER(A.fnet_token_data)();msg=C.c_char_p()
  with LOCK:
   try:
    code=self.lib.fnet_refreshToken(encoded(refresh),b'es',C.byref(p),C.byref(msg),8000) if refresh else self.lib.fnet_getTokenByPassword(encoded(username),encoded(password),b'es',C.byref(p),C.byref(msg),8000);checked(code)
    if not p or not p.contents.accessToken or not p.contents.refreshToken:raise CloudError('FlashForge no devolvió una sesión válida.')
    return dict(accessToken=text(p.contents.accessToken),refreshToken=text(p.contents.refreshToken),expiresAt=time.time()+max(30,p.contents.expiresIn))
   finally:
    if p:self.lib.fnet_freeToken(p)
    if msg:self.lib.fnet_freeString(C.cast(msg,C.c_void_p))
 def owner(self,token):
  p=C.POINTER(A.fnet_user_profile)()
  with LOCK:
   try:
    checked(self.lib.fnet_getUserProfile(encoded(token['accessToken']),C.byref(p),8000))
    if not p or not p.contents.uid:raise CloudError('No se pudo comprobar la identidad del propietario.')
    return text(p.contents.uid)
   finally:
    if p:self.lib.fnet_freeUserProfile(p)
 def devices(self,token):
  p=C.POINTER(A.fnet_wan_dev_info)();n=C.c_int()
  with LOCK:
   try:
    checked(self.lib.fnet_getWanDevList(self.client.encode(),encoded(token['accessToken']),31,14,C.byref(p),C.byref(n),8000))
    if not 0<=n.value<=1000 or n.value and not p:raise CloudError('Lista de impresoras FlashForge inválida.')
    return [{k:text(getattr(p[i],k)) for k in ('devId','serialNumber','name','model','status','devTopic')} for i in range(n.value)]
   finally:
    if p:self.lib.fnet_freeWanDevList(p,n.value)
 def detail(self,token,device):
  product=C.POINTER(A.fnet_dev_product)();p=C.POINTER(A.fnet_dev_detail)()
  with LOCK:
   try:
    checked(self.lib.fnet_getWanDevProductDetail(self.client.encode(),encoded(token['accessToken']),encoded(device['devId']),C.byref(product),C.byref(p),8000))
    if not p or text(p.contents.devId)!=device['devId']:raise CloudError('La identidad devuelta no coincide con la impresora vinculada.')
    d=p.contents;n=d.nozzleCnt
    if not 1<=n<=16:raise CloudError('Cantidad de cabezales no válida.')
    strings={'measure','nozzleModel','firmwareVersion','macAddr','ipAddr','name','location','status','jobId','printFileName','printFileThumbUrl','rightFilamentType','leftFilamentType','internalFanStatus','externalFanStatus','clearFanStatus','doorStatus','lightStatus','autoShutdown','cameraStreamUrl','errorCode'}
    integers={'pid','nozzleCnt','nozzleStyle','lidar','camera','moveCtrl','extrudeCtrl','printLayer','targetPrintLayer','hasRightFilament','hasLeftFilament','hasMatlStation'};raw={}
    for name,typ in d._fields_:
     if name in strings:raw[name]=text(getattr(d,name))
     elif name in integers or typ is C.c_double:raw[name]=getattr(d,name)
    raw['coordinate']=list(d.coordinate);raw['serialNumber']=device['serialNumber']
    for name in ('nozzleTemps','nozzleTargetTemps'):
     value=getattr(d,name)
     if value:raw[name]=[value[i] for i in range(n)]
    station=d.matlStationInfo
    if not 0<=station.slotCnt<=16 or station.slotCnt and not station.slotInfos:raise CloudError('Estado de materiales no válido.')
    raw['matlStationInfo']={k:getattr(station,k) for k in ('slotCnt','currentSlot','currentLoadSlot','stateAction','stateStep')}
    raw['matlStationInfo']['slotInfos']=[dict(slotId=station.slotInfos[i].slotId,hasFilament=station.slotInfos[i].hasFilament,materialName=text(station.slotInfos[i].materialName),materialColor=text(station.slotInfos[i].materialColor)) for i in range(station.slotCnt)]
    return dict(code=0,detail=raw)
   finally:
    if p:self.lib.fnet_freeDevDetail(p)
    if product:self.lib.fnet_freeDevProduct(product)
 def files(self,token,device):
  p=C.POINTER(A.fnet_gcode_data)();n=C.c_int()
  with LOCK:
   try:
    checked(self.lib.fnet_getWanDevGcodeList(self.client.encode(),encoded(token['accessToken']),encoded(device['devId']),C.byref(p),C.byref(n),2000))
    if not 0<=n.value<=1000 or n.value and not p:raise CloudError('Lista de archivos no válida.')
    rows=[]
    for i in range(n.value):
     d=p[i];count=d.gcodeToolCnt
     if not 0<=count<=16 or count and not d.gcodeToolDatas:continue
     rows.append(dict(gcode_file_name=text(d.fileName),gcode_tool_cnt=count,gcode_tool_datas=[dict(tool_id=d.gcodeToolDatas[j].toolId,slot_id=d.gcodeToolDatas[j].slotId,material_name=text(d.gcodeToolDatas[j].materialName),material_color=text(d.gcodeToolDatas[j].materialColor),filament_weight=d.gcodeToolDatas[j].filemanetWeight) for j in range(count)]))
    return rows
   finally:
    if p:self.lib.fnet_freeGcodeList(p,n.value)
