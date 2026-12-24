"""Shared, bounded LAN discovery. Only read-only service identification.
A catalog entry is a profile, never evidence that a device implements an API.
"""
import concurrent.futures as futures,ctypes,hashlib,http.client,ipaddress,json,math,os,re,socket,struct,threading,time,uuid
import printer_discovery as flashforge,connection_setup
LOCK=threading.RLock();SCANNING=threading.Lock();FOUND={}
PORTS=(9999,7125,80,5000,4408,4409);MAX_HOSTS=512;MAX_ROWS=100;TTL=600

def clean(value,limit=160):
 return str(value).strip()[:limit] if isinstance(value,(str,int)) and not isinstance(value,bool) and str(value).strip().isprintable() else ''
def norm(value):return re.sub('[^a-z0-9]','',str(value).casefold())
def profile_for(protocol,*names):
 # Native names may have a user-visible suffix, but the model portion must
 # match the catalog without ambiguity. Prefer the longest exact model name.
 hits=[]
 for p in connection_setup.CATALOG:
  if p['protocol']!=protocol:continue
  model=norm(p['model'])
  if len(model)<2 or any(v in p['model'].lower() for v in ('instalado','servidor','/ moonraker')):continue
  if any(norm(n)==model or norm(n)==norm(p['brand']+p['model']) or len(model)>=4 and norm(n).startswith(model) and len(norm(n))-len(model)<=12 for n in names if n):hits.append(p)
 if not hits:return None
 length=max(len(norm(p['model'])) for p in hits);hits=[p for p in hits if len(norm(p['model']))==length]
 return hits[0] if len(hits)==1 else None

def subnets():
 nets=[]
 if os.name=='nt':
  try:
   size=ctypes.c_ulong(0);api=ctypes.windll.iphlpapi.GetIpAddrTable;api(None,ctypes.byref(size),False)
   if 4<=size.value<=1024*1024:
    buf=ctypes.create_string_buffer(size.value)
    if api(buf,ctypes.byref(size),False)==0:
     raw=buf.raw;count=struct.unpack_from('<I',raw)[0]
     for i in range(min(count,(len(raw)-4)//24)):
      row=raw[4+i*24:4+(i+1)*24];ip=socket.inet_ntoa(row[:4]);mask=socket.inet_ntoa(row[8:12])
      try:
       n=ipaddress.IPv4Network(ip+'/'+mask,strict=False)
       if flashforge.local_ip(ip):nets.append((ip,n))
      except ValueError:pass
  except (OSError,AttributeError):pass
 if not nets:
  for ip,_ in flashforge.interfaces():
   if flashforge.local_ip(ip):nets.append((ip,ipaddress.IPv4Network(ip+'/24',strict=False)))
 return list(dict.fromkeys(nets))[:16]

def targets(b,payload):
 hint=payload.get('ip') if isinstance(payload,dict) else None
 if hint and (not isinstance(hint,str) or not flashforge.local_ip(hint)):raise ValueError('La búsqueda por IP requiere una dirección privada IPv4 válida')
 if hint:return [str(ipaddress.IPv4Address(hint))],False
 addresses=[]
 for p in b.printers():
  if flashforge.local_ip(p.get('ip','')):addresses.append(p['ip'])
 nets=subnets();limited=False
 # Include learned neighbours, then fairly interleave every active subnet.
 # A large Ethernet/VPN range must not consume the whole budget before Wi-Fi.
 try:addresses.extend(r['ip'] for r in __import__('network_recovery').neighbors())
 except Exception:pass
 groups=[]
 for ip,n in nets:
  nearby=ipaddress.IPv4Network(ip+'/24',strict=False)
  local=[str(a) for a in nearby.hosts() if a in n and str(a)!=ip]
  rest=[]
  for i,a in enumerate(n.hosts()):
   if i>=MAX_HOSTS:break
   if str(a)!=ip and str(a) not in local:rest.append(str(a))
  groups.append(iter(local+rest))
 result=list(dict.fromkeys(a for a in addresses if flashforge.local_ip(a)))
 limited=any(n.num_addresses>MAX_HOSTS for _,n in nets)
 while groups and len(result)<MAX_HOSTS:
  remaining=[]
  for group in groups:
   value=next(group,None)
   if value is None:continue
   remaining.append(group)
   if value not in result:result.append(value)
   if len(result)>=MAX_HOSTS:break
  groups=remaining
 return result[:MAX_HOSTS],limited or bool(groups)


def read_http(ip,port,path,key='',timeout=.8):
 # No proxy, cookies, redirects or credential guessing; only these GET routes.
 if path not in ('/server/info','/access/info','/printer/info','/api/version','/api/printerprofiles','/printer/objects/query?configfile','/server/webcams/list','/'):raise ValueError('Ruta de identificación no permitida')
 c=http.client.HTTPConnection(ip,port,timeout=timeout)
 try:
  c.request('GET',path,headers={'X-Api-Key':key} if key else {})
  r=c.getresponse();data=r.read(262145)
  if len(data)>262144:return r.status,None
  try:value=json.loads(data)
  except (ValueError,UnicodeError):value=data.decode('utf-8','replace')
  return r.status,value
 finally:c.close()

def identify_http(ip,port,key=''):
 try:
  status,data=read_http(ip,port,'/server/info',key);moon_status=status
  info=data.get('result',{}) if isinstance(data,dict) else {}
  if status==200 and isinstance(info,dict) and isinstance(info.get('moonraker_version'),str):
   name='Klipper / Moonraker';details={}
   try:
    _,v=read_http(ip,port,'/printer/info',key);details=v.get('result',{}) if isinstance(v,dict) and isinstance(v.get('result',{}),dict) else {};name=clean(details.get('hostname')) or name
   except (OSError,ValueError,http.client.HTTPException):pass
   result=dict(protocol='moonraker',name=name,model=clean(details.get('model')),identity=clean(details.get('serial')),credentialKind='apiKeyOptional',support='supported')
   try:
    _,v=read_http(ip,port,'/printer/objects/query?configfile',key,timeout=.4)
    cfg=v.get('result',{}).get('status',{}).get('configfile',{}).get('settings',{}) if isinstance(v,dict) else {}
    dims=[float(cfg['stepper_'+axis]['position_max'])-float(cfg['stepper_'+axis].get('position_min',0)) for axis in ('x','y','z')]
    if all(math.isfinite(n) and 50<=n<=2000 for n in dims):result['buildVolume']=dims
    count=sum(bool(re.fullmatch('extruder[0-9]*',k)) for k in cfg)
    if 1<=count<=16:result['physicalHeadCount']=count
   except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):pass
   try:
    from urllib.parse import urlsplit
    _,v=read_http(ip,port,'/server/webcams/list',key,timeout=.4);cams=v.get('result',{}).get('webcams',[]) if isinstance(v,dict) else []
    urls=[c.get('stream_url') for c in cams if isinstance(c,dict) and c.get('enabled',True) is True and isinstance(c.get('stream_url'),str)]
    urls=[u for u in urls if urlsplit(u).scheme=='http' and urlsplit(u).hostname==ip and not urlsplit(u).username and not urlsplit(u).password]
    if len(set(urls))==1:result['camera']=urls[0]
   except (OSError,ValueError,KeyError,TypeError,http.client.HTTPException):pass
   return result
  if moon_status in (401,403):
   try:
    access_status,access=read_http(ip,port,'/access/info',key)
    access=access.get('result') if isinstance(access,dict) else None
    if access_status==200 and isinstance(access,dict) and isinstance(access.get('trusted'),bool) and isinstance(access.get('login_required'),bool) and isinstance(access.get('available_sources'),list):
     return dict(protocol='moonraker',name='Moonraker · autorización requerida',model='',credentialKind='apiKey',support='supported',phase='authorization-required')
   except (OSError,ValueError,http.client.HTTPException):pass
  # A protected endpoint must identify its service before we solicit a key.
  _,version=read_http(ip,port,'/api/version',key)
  if isinstance(version,dict) and 'octoprint' in str(version.get('text','')).casefold():
   return dict(protocol='octoprint',name='OctoPrint',model='',credentialKind='apiKey',support='supported')
  status,html=read_http(ip,port,'/',key)
  if status in (200,401,403) and isinstance(html,str):
   if re.search(r'<title[^>]*>[^<]*OctoPrint',html,re.I):return dict(protocol='octoprint',name='OctoPrint',model='',credentialKind='apiKey',support='supported')
   if re.search(r'<title[^>]*>[^<]*Moonraker',html,re.I) or moon_status in (401,403) and re.search(r'<title[^>]*>[^<]*(?:Fluidd|Mainsail)',html,re.I):return dict(protocol='moonraker',name='Klipper / Moonraker',model='',credentialKind='apiKey',support='supported')
   if re.search(r'<title[^>]*>[^<]*PrusaLink',html,re.I):return dict(protocol='manual',name='PrusaLink',model='',brand='Prusa',credentialKind='none',support='pending',nativeProtocol='prusalink')
 except (OSError,ValueError,http.client.HTTPException):pass
 return None

def identify_creality(ip,port=9999):
 import websocket
 ws=websocket.create_connection(f'ws://{ip}:{port}',timeout=.8,http_proxy_host=None,http_no_proxy=[ip])
 merged={}
 try:
  fields=('state','nozzleTemp','bedTemp','model','modelName','printerName','deviceName','hostname','serialNumber','macAddr','maxX','maxY','maxZ','nozzleCount')
  ws.send(json.dumps({'method':'get','params':dict.fromkeys(fields,1)}));deadline=time.monotonic()+1.6
  while time.monotonic()<deadline:
   message=ws.recv()
   if not isinstance(message,str) or len(message)>131072:break
   try:data=json.loads(message)
   except ValueError:continue
   if not isinstance(data,dict):continue
   if data.get('ModeCode')=='heart_beat':ws.send('ok');continue
   d=data.get('params',data.get('result',data))
   if not isinstance(d,dict):continue
   merged.update(d)
   if 'state' in merged and any(k in merged for k in ('nozzleTemp','bedTemp')):break
 finally:ws.close()
 # An open WebSocket, a hostname or a port alone is not a 3D printer identity.
 if 'state' not in merged or not any(isinstance(merged.get(k),(int,float)) and not isinstance(merged.get(k),bool) for k in ('nozzleTemp','bedTemp')):return None
 name=next((clean(merged.get(k)) for k in ('modelName','model','printerName','deviceName','hostname') if clean(merged.get(k))), 'Creality OS')
 profile=profile_for('creality',*[merged.get(k) for k in ('modelName','model','printerName','deviceName','hostname')])
 result=dict(protocol='creality',name=name,model=profile['model'] if profile else name if name!='Creality OS' else '',brand='Creality',credentialKind='none',support='experimental',identity=clean(merged.get('serialNumber') or merged.get('macAddr')))
 if profile:result['catalogId']=profile['id']
 count=merged.get('nozzleCount')
 if type(count) is int and 1<=count<=16:result['physicalHeadCount']=count
 dims=[merged.get(k) for k in ('maxX','maxY','maxZ')]
 if all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 10<=v<=5000 for v in dims):result['buildVolume']=dims
 return result

def probe(ip):
 rows=[]
 for port in PORTS:
  try:
   with socket.create_connection((ip,port),timeout=.22):pass
  except OSError:continue
  try:result=identify_creality(ip,port) if port==9999 else identify_http(ip,port)
  except Exception:result=None
  if result:rows.append(dict(result,ip=ip,port=port))
 return rows

def announcements(seconds=2):
 """SSDP printer announcements identify unsupported families as pending only."""
 result=[];s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
 try:
  s.settimeout(.2)
  message=b'M-SEARCH * HTTP/1.1\r\nHOST:239.255.255.250:1900\r\nMAN:"ssdp:discover"\r\nMX:1\r\nST:ssdp:all\r\n\r\n'
  for port in (1900,2021):
   try:s.sendto(message,('239.255.255.250',port))
   except OSError:pass
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   try:data,addr=s.recvfrom(8192)
   except socket.timeout:continue
   except OSError:break
   if not flashforge.local_ip(addr[0]):continue
   text=data.decode('utf-8','replace');headers={k.strip().casefold():v.strip() for line in text.splitlines() if ':' in line for k,v in [line.split(':',1)]}
   service=(headers.get('st','')+' '+headers.get('nt','')+' '+headers.get('usn','')).casefold()
   if not any(word in service for word in ('3dprinter','bambulab','prusalink')):continue
   brand='Bambu Lab' if 'bambu' in service else 'Prusa' if 'prusa' in service else ''
   name=clean(headers.get('devname.bambu.com') or headers.get('friendlyname') or brand+' 3D')
   model=clean(headers.get('devmodel.bambu.com') or headers.get('modelname'))
   result.append(dict(protocol='manual',nativeProtocol='ssdp-announcement',name=name,model=model,brand=brand,ip=addr[0],port=80,identity=clean(headers.get('usn')),credentialKind='none',support='pending'))
 finally:s.close()
 return result

def scan(b,payload=None):
 if not SCANNING.acquire(False):raise ValueError('La búsqueda ya está en curso')
 pool=futures.ThreadPoolExecutor(max_workers=40)
 try:
  hosts,limited=targets(b,payload or {});ff=pool.submit(flashforge.scan);ssdp=pool.submit(announcements);jobs={pool.submit(probe,ip) for ip in hosts}
  rows=[];end=time.monotonic()+25
  while jobs and time.monotonic()<end:
   done,jobs=futures.wait(jobs,timeout=.2,return_when=futures.FIRST_COMPLETED)
   for job in done:
    try:rows.extend(job.result())
    except Exception:pass
  ffrows=[];errors=0
  try:
   result=ff.result(timeout=max(0,end-time.monotonic()));ffrows=result.get('printers',[]);errors=result.get('probeErrors',0)
  except Exception:errors+=1
  try:rows.extend(ssdp.result(timeout=max(0,end-time.monotonic())))
  except Exception:errors+=1
  # Prefer an actual API over a pending announcement for the same device.
  capable={r['ip'] for r in rows if r['protocol']!='manual'}|{r['ip'] for r in ffrows}
  rows=[r for r in rows if r['protocol']!='manual' or r['ip'] not in capable]
  unique={(r['ip'],r['port'],r['protocol']):r for r in rows};public=[];now=time.monotonic()
  with LOCK:
   for token in list(FOUND):
    if FOUND[token]['expires']<now:FOUND.pop(token,None)
   for r in list(unique.values())[:MAX_ROWS]:
    token='net-'+uuid.uuid4().hex
    if len(FOUND)>=512:FOUND.pop(next(iter(FOUND)))
    FOUND[token]=dict(r,expires=now+TTL)
    public.append(dict(r,token=token))
  public.extend(dict(r,protocol='flashforge',credentialKind='lanCode',support='supported') for r in ffrows)
  return dict(printers=sorted(public,key=lambda r:(r.get('brand',''),r['name'],r['ip'])),probeErrors=errors,hostsChecked=len(hosts),limited=limited or bool(jobs),message='Selecciona un equipo. Se solicitarán solo las credenciales de su protocolo.'+(' Búsqueda acotada: puedes comprobar una IP concreta.' if limited or jobs else '') if public else 'No se identificaron servicios de impresoras compatibles. Puedes comprobar una IP concreta o usar el catálogo para el alta manual.')
 finally:
  pool.shutdown(wait=False,cancel_futures=True);SCANNING.release()

def pair(b,payload):
 token=payload.get('token','')
 if not isinstance(token,str):raise ValueError('Selección no válida')
 if not token.startswith('net-'):return flashforge.pair(b,payload)
 with LOCK:found=dict(FOUND.get(token,{}))
 if not found or found['expires']<time.monotonic():raise ValueError('La búsqueda caducó; vuelve a buscar el equipo')
 protocol=found['protocol'];key=payload.get('apiKey','')
 if not isinstance(key,str) or len(key)>200:raise ValueError('Clave API no válida')
 if protocol=='creality':verified=identify_creality(found['ip'],found['port'])
 elif protocol in ('moonraker','octoprint'):verified=identify_http(found['ip'],found['port'],key)
 else:verified=found if found.get('support')=='pending' else None
 if not verified or verified['protocol']!=protocol or verified.get('credentialKind')=='apiKey' and protocol=='moonraker':raise ValueError('No se verificó el servicio seleccionado. Revisa su clave API o vuelve a buscar')
 if found.get('identity') and verified.get('identity') and found['identity']!=verified['identity']:raise ValueError('La identidad cambió; vuelve a buscar el equipo')
 # OctoPrint's public title/version identifies it, but doesn't authenticate API.
 if protocol=='octoprint':
  status,profiles=read_http(found['ip'],found['port'],'/api/printerprofiles',key)
  if status!=200 or not isinstance(profiles,dict) or not isinstance(profiles.get('profiles'),dict):raise ValueError('OctoPrint requiere una clave API válida con permiso de lectura')
  active=[v for v in profiles['profiles'].values() if isinstance(v,dict) and v.get('current')]
  if len(active)==1:
   p=active[0];verified['model']=clean(p.get('model') or p.get('name'));verified['buildVolume']=[p.get('volume',{}).get(k) for k in ('width','depth','height')];verified['physicalHeadCount']=p.get('extruder',{}).get('count')
 profile=next((p for p in connection_setup.CATALOG if p['id']==verified.get('catalogId')),None) or profile_for(protocol,verified.get('model'),verified.get('name'))
 if not profile and payload.get('catalogId'):
  profile=next((p for p in connection_setup.CATALOG if p['id']==payload['catalogId'] and p['protocol']==protocol),None)
  if not profile:raise ValueError('El modelo y el protocolo no coinciden')
 identity=verified.get('identity') or ''
 with b.LOCK,b.connect() as c:
  machines=b.printers();matches=__import__('network_access').owner_matches(machines,protocol,found['ip'],found['port'],identity)
  if len(matches)>1:raise ValueError('Hay registros duplicados; revisa los equipos existentes')
  old=matches[0] if matches else {}
  if any(p.get('id')!=old.get('id') and p.get('ip')==found['ip'] for p in machines):raise ValueError('Esta IP ya pertenece a otro registro. Abre Configurar en la impresora original para comprobar o cambiar su vía de comunicación; no necesitas agregar otra impresora.')
  if old.get('discoveryIdentity') and identity and old['discoveryIdentity']!=identity:raise ValueError('La identidad no coincide con el registro existente')
  if old and profile and old.get('catalogId') and old['catalogId']!=profile['id']:raise ValueError('El modelo no coincide con el registro existente')
  p=__import__('network_access').relocated(old,found['ip']) if old else dict(id='printer-'+uuid.uuid4().hex,name=verified.get('name') or 'Impresora',color='#53B9FA',visionEnabled=protocol in ('moonraker','octoprint'),cameraEnabled=protocol=='moonraker',camera='',cameraActivate=False,allowControl=protocol in ('moonraker','octoprint'),visionEngine='native',gcodeFolder='',refreshSeconds=3,visualMode='auto',autoHeadExclusion=True,layerInspectionEnabled=True)
  p.update(ip=found['ip'],port=found['port'],protocol=protocol,discoveryIdentity=identity,discoverySupport=found['support'])
  if protocol in ('moonraker','octoprint') and key:p['apiKey']=key
  if profile:
   p.update(catalogId=profile['id'],model=profile['model'],brand=profile['brand'],slotCount=profile.get('slots',1))
   if not p.get('bedSize') and profile.get('bedSize'):p['bedSize']=list(profile['bedSize'])
   if not p.get('physicalHeadCount') and profile.get('physicalHeadCount'):p['physicalHeadCount']=profile['physicalHeadCount']
  elif not old:p.update(model=verified.get('model',''),brand=verified.get('brand',''),slotCount=1)
  count=verified.get('physicalHeadCount')
  if not old and type(count) is int and 1<=count<=16:p['physicalHeadCount']=count
  dims=verified.get('buildVolume')
  if not old and isinstance(dims,list) and len(dims)==3 and all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 10<=v<=5000 for v in dims):p['bedSize']=dims
  if not old and verified.get('camera'):p.update(camera=verified['camera'],cameraEnabled=True)
  import fleet_protocol
  p=fleet_protocol.registration(p,b.READINGS.get(p['id'],{}),connection_setup.CATALOG);b.write(c,'printer',p)
 b.notify()
 return dict(ok=True,id=p['id'],existing=bool(old),message='Equipo identificado y registrado; adaptador de monitoreo pendiente.' if protocol=='manual' else 'Conexión verificada y equipo registrado.'+(' Creality original: monitoreo experimental, sin pausa automática por IA.' if protocol=='creality' else ''))
