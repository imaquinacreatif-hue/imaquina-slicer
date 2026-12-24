"""Bounded, read-only FlashForge UDP discovery and LAN-code pairing.
Wire format independently implemented from the documented ff-api discovery protocol.
Discovery never sends print/control requests. UDP identifiers are hints, not auth.
"""
import ctypes,ipaddress,os,select,socket,struct,threading,time,uuid
LOCK=threading.Lock();SCANNING=threading.Lock();FOUND={};LAST_SCAN=None
PID_MODELS={35:'flashforge-adventurer-5m',36:'flashforge-adventurer-5m-pro',38:'flashforge-ad5x',41:'flashforge-creator-5-pro'}

def local_ip(ip):
 try:
  a=ipaddress.IPv4Address(ip)
  return any(a in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))
 except ValueError:return False

def _interfaces():
 result=[]
 if os.name=='nt':
  size=ctypes.c_ulong(0);api=ctypes.windll.iphlpapi.GetIpAddrTable
  api(None,ctypes.byref(size),False)
  if 4<=size.value<=1024*1024:
   buf=ctypes.create_string_buffer(size.value)
   if api(buf,ctypes.byref(size),False)==0:
    raw=buf.raw;count=struct.unpack_from('<I',raw)[0]
    for i in range(min(count,(len(raw)-4)//24)):
     row=raw[4+i*24:4+(i+1)*24];ip=socket.inet_ntoa(row[:4]);mask=socket.inet_ntoa(row[8:12])
     if local_ip(ip):result.append((ip,str(ipaddress.IPv4Network(ip+'/'+mask,strict=False).broadcast_address)))
 if not result:
  try:result=[(ip,'255.255.255.255') for ip in socket.gethostbyname_ex(socket.gethostname())[2] if local_ip(ip)]
  except OSError:pass
 return list(dict.fromkeys(result)) or [('0.0.0.0','255.255.255.255')]

def interfaces():
 try:return _interfaces()
 except (OSError,AttributeError,ValueError,struct.error):
  try:rows=[(ip,'255.255.255.255') for ip in socket.gethostbyname_ex(socket.gethostname())[2] if local_ip(ip)]
  except OSError:rows=[]
  return list(dict.fromkeys(rows)) or [('0.0.0.0','255.255.255.255')]

def recent_scan(max_age=30):
 """Reuse completed public discovery, never tokens/credentials as proof of access."""
 with LOCK:
  if not LAST_SCAN or not 0<=time.monotonic()-LAST_SCAN['completed']<=max_age:return None
  return dict(printers=[dict(p) for p in LAST_SCAN['printers']],completed=LAST_SCAN['completed'])

def parse(packet,ip):
 if not local_ip(ip) or len(packet)<276:return None
 try:
  name=packet[:132].split(b'\0',1)[0].decode('utf-8').strip()
  serial=packet[146:274].split(b'\0',1)[0].decode('utf-8').strip()
 except UnicodeError:return None
 if not name or not serial or len(serial)>100 or not serial.isprintable() or not name.isprintable():return None
 command,vendor,product,status,kind,event=struct.unpack_from('>6H',packet,132)
 if not command:return None
 return dict(ip=ip,name=name[:132],serial=serial,commandPort=command,vendor=vendor,product=product,productType=kind,port=event or 8898)

def scan():
 global LAST_SCAN
 if not SCANNING.acquire(False):raise ValueError('La búsqueda ya está en curso')
 sockets=[];errors=0;results={}
 try:
  for ip,broadcast in interfaces():
   s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
   try:
    s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);s.bind((ip,0));s.setblocking(False)
    if ip!='0.0.0.0':s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(ip))
    try:s.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('225.0.0.9')+socket.inet_aton(ip))
    except OSError:pass
    sockets.append((s,broadcast))
   except OSError:s.close();errors+=1
  if not sockets:raise ValueError('No se pudo abrir la búsqueda UDP en la red local')
  end=time.monotonic()+8;next_probe=0
  while time.monotonic()<end:
   if time.monotonic()>=next_probe:
    for s,broadcast in sockets:
     for target in [(broadcast,p) for p in (8899,19000,48899)]+[('225.0.0.9',p) for p in (8899,19000)]:
      try:s.sendto(b'',target)
      except OSError:errors+=1
    next_probe=time.monotonic()+2
   ready,_,_=select.select([s for s,_ in sockets],[],[],.2)
   for s in ready:
    try:packet,address=s.recvfrom(4096)
    except OSError:continue
    p=parse(packet,address[0])
    if p:results[(p['serial'],p['ip'])]=p
  now=time.monotonic();public=[]
  with LOCK:
   for token in list(FOUND):
    if FOUND[token]['expires']<now:FOUND.pop(token,None)
   for p in list(results.values())[:100]:
    if len(FOUND)>=512:FOUND.pop(next(iter(FOUND)))
    token=uuid.uuid4().hex;FOUND[token]=dict(p,expires=now+600)
    public.append(dict(token=token,name=p['name'],ip=p['ip'],serial=p['serial'],port=p['port']))
  with LOCK:LAST_SCAN=dict(printers=[dict(p) for p in public],completed=time.monotonic())
  return dict(printers=public,message='Selecciona la máquina para comprobar su acceso local en el modo actual.' if public else 'No se recibieron anuncios FlashForge. Esto no comprueba la disponibilidad de su API ni el modo seleccionado; puedes comprobar su IP.',probeErrors=errors)
 finally:
  for s,_ in sockets:s.close()
  SCANNING.release()

def pair(b,payload):
 token=payload.get('token');code=payload.get('code','');saved_access=None
 if not isinstance(code,str) or len(code.strip())>200:raise ValueError('Código local no válido')
 with LOCK:found=dict(FOUND.get(token,{}) if isinstance(token,str) else {})
 if not found or found['expires']<time.monotonic():raise ValueError('La búsqueda caducó. Vuelve a buscar la impresora')
 if not code.strip():
  registered=[p for p in b.printers() if p.get('protocol')=='flashforge' and p.get('serial')==found['serial']]
  if len(registered)>1:raise ValueError('Hay registros duplicados de esta serie; se conserva la configuración.')
  if registered and registered[0].get('code'):
   owner=registered[0];code=owner['code'];saved_access=tuple(owner.get(k) for k in ('id','protocol','serial','code','ip','port'))
 port=found.get('port') or 8898
 raw=None;via_cloud=False
 if code.strip():
  try:raw=__import__('network_access').flashforge_detail(b,found['ip'],port,found['serial'],code.strip())
  except ValueError:
   if not __import__('flashforge_cloud').linked(b):raise
 if raw is None:
  raw=__import__('flashforge_cloud').detail(b,dict(id='owner-pair',serial=found['serial'],protocol='flashforge'));via_cloud=True
 detail=raw['detail']
 serial=detail.get('serialNumber') or detail.get('serial')
 if serial and str(serial)!=found['serial']:raise ValueError('La identidad de la impresora cambió; vuelve a buscar')
 try:model=PID_MODELS.get(int(detail.get('pid')))
 except (ValueError,TypeError):model=None
 if not model:raise ValueError('Modelo sin registro automático verificado. Usa Agregar impresora para elegir su modelo')
 import connection_setup
 profile=next(x for x in connection_setup.CATALOG if x['id']==model)
 with b.LOCK,b.connect() as c:
  machines=b.printers();matches=[p for p in machines if p.get('protocol')=='flashforge' and p.get('serial')==found['serial']]
  if len(matches)>1:raise ValueError('Hay registros duplicados de esta serie; revisa los registros existentes')
  old=matches[0] if matches else {}
  if saved_access and tuple(old.get(k) for k in ('id','protocol','serial','code','ip','port'))!=saved_access:raise ValueError('La configuración cambió durante la comprobación; no se sobrescribieron los datos.')
  if any(p.get('ip')==found['ip'] and p.get('id')!=old.get('id') for p in machines):raise ValueError('Esta IP ya está asignada a otra máquina; revisa el registro existente')
  if old and old.get('catalogId') and old['catalogId']!=model:raise ValueError('El modelo informado no coincide con el registro existente')
  updated=dict(old) if old else dict(id='printer-'+uuid.uuid4().hex,name=found['name'],color='#53B9FA',visionEnabled=True,cameraEnabled=True,camera='',cameraActivate=False,allowControl=True,visionEngine='native',gcodeFolder='',refreshSeconds=3,visualMode='auto',autoHeadExclusion=True,layerInspectionEnabled=True)
  changed=bool(old and old.get('ip')!=found['ip'])
  if changed and updated.get('camera'):
   from urllib.parse import urlsplit,urlunsplit
   u=urlsplit(updated['camera'])
   if u.hostname==old.get('ip'):updated['camera']=urlunsplit((u.scheme,found['ip']+(':'+str(u.port) if u.port else ''),u.path,u.query,u.fragment))
  calibration=updated.get('layerCameraCalibration')
  if changed and isinstance(calibration,dict) and calibration.get('cameraSignature')==[old.get('serial'),old.get('camera'),old.get('catalogId')]:
   updated['layerCameraCalibration']=dict(calibration,cameraSignature=[old.get('serial'),updated.get('camera'),old.get('catalogId')])
  updated.update(ip=found['ip'],serial=found['serial'],code=(old.get('code','') if via_cloud and old else code.strip()),port=port,protocol='flashforge',catalogId=model,model=profile['model'],brand=profile['brand'],slotCount=profile['slots'])
  import fleet_protocol
  updated=fleet_protocol.registration(updated,b.READINGS.get(updated['id'],{}),connection_setup.CATALOG)
  b.write(c,'printer',updated)
 if old and (changed or old.get('code')!=updated.get('code')):
  b.camera.stop(updated['id']);b.run_async(b.reset_client(updated['id']))
 b.notify();return dict(ok=True,id=updated['id'],existing=bool(old),route='owner-cloud' if via_cloud else 'local-api',message='Conexión actualizada; se conservaron sus ajustes.' if old else ('Impresora agregada; propietario y acceso por nube comprobados.' if via_cloud else 'Impresora agregada y acceso local comprobado.'))
