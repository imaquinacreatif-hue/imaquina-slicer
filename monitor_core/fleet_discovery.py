"""Multi-protocol discovery. Identity, authorization and telemetry are distinct.
Uses existing FlashForge implementation unchanged. No credential guessing.
"""
import concurrent.futures as futures,http.client,json,socket,time,threading,uuid
import network_discovery as legacy,printer_discovery as flashforge
LOCK=threading.RLock();FOUND={};REPORTS={};SCANNING=threading.Lock()

def event(ip,stage,code,port=None):
 with LOCK:
  items=REPORTS.setdefault(ip,[])
  if len(items)<24:items.append(dict(stage=stage,code=code,port=port))

def identity_http(ip,port=80):
 """Vendor /info is optional; a generic router's model field is insufficient."""
 c=http.client.HTTPConnection(ip,port,timeout=1)
 try:
  c.request('GET','/info',headers={'Cache-Control':'no-store'});r=c.getresponse();raw=r.read(262145)
  if r.status!=200 or len(raw)>262144:return None
  d=json.loads(raw)
  if not isinstance(d,dict):return None
  p=legacy.profile_for('creality',d.get('model'),d.get('modelName'),d.get('name'))
  if p and (d.get('mac') or d.get('serial') or d.get('model')):
   return dict(protocol='creality',port=9999,ip=ip,name=p['brand']+' '+p['model'],model=p['model'],catalogId=p['id'],brand='Creality',identity=legacy.clean(d.get('serial') or d.get('mac')),credentialKind='none',support='supported',phase='identified',identitySource='native-http-info')
 except (OSError,ValueError,http.client.HTTPException):pass
 finally:c.close()
 return None

def creality(ip,port=9999,report=event):
 import websocket
 c=identity_http(ip) if port==9999 else None
 merged={};connected=False
 try:
  ws=websocket.create_connection(f'ws://{ip}:{port}',timeout=1.5,http_proxy_host=None,http_no_proxy=[ip]);connected=True;report(ip,'websocket','opened',port)
  try:
   ws.send(json.dumps({'method':'get','params':dict.fromkeys(('state','nozzleTemp','bedTemp','model','modelName','printerName','deviceName','hostname','serialNumber','macAddr'),1)}));ws.settimeout(.3);end=time.monotonic()+2
   while time.monotonic()<end:
    try:frame=ws.recv()
    except websocket.WebSocketTimeoutException:continue
    if not frame:break
    if not isinstance(frame,str) or len(frame)>262144:continue
    try:d=json.loads(frame)
    except ValueError:report(ip,'decode','invalid-json',port);continue
    if not isinstance(d,dict):continue
    if d.get('ModeCode')=='heart_beat':ws.send('ok');continue
    bag=d.get('params',d.get('result',d))
    if not isinstance(bag,dict):continue
    merged.update(bag)
    p=legacy.profile_for('creality',*[merged.get(k) for k in ('model','modelName','printerName','deviceName','hostname')])
    telemetry='state' in merged and any(k in merged for k in ('nozzleTemp','bedTemp','bedTemp0','printProgress'))
    if p or telemetry:
     result=dict(protocol='creality',ip=ip,port=port,brand='Creality',model=p['model'] if p else '',name=p['brand']+' '+p['model'] if p else legacy.clean(merged.get('hostname')) or 'Creality OS',credentialKind='none',support='supported',phase='identified',identitySource='native-websocket',identity=legacy.clean(merged.get('serialNumber') or merged.get('macAddr')) or (c or {}).get('identity',''))
     if p:result['catalogId']=p['id']
     return result
  finally:ws.close()
 except Exception:report(ip,'websocket','unavailable' if not connected else 'no-valid-identity',port)
 if c:report(ip,'identity','http-verified-websocket-pending',port);return c
 return None

def mdns(seconds=2):
 from zeroconf import Zeroconf,ServiceBrowser,IPVersion
 rows=[];guard=threading.Lock()
 class Listener:
  def add_service(self,zc,typ,name):
   info=zc.get_service_info(typ,name,timeout=500)
   if not info:return
   props={k.decode('utf-8','replace').lower():v.decode('utf-8','replace') if isinstance(v,bytes) else '' for k,v in info.properties.items()}
   for address in info.parsed_addresses(IPVersion.V4):
    if flashforge.local_ip(address):
     with guard:rows.append(dict(ip=address,port=info.port,service=typ,name=name[:160],properties=props))
  def update_service(self,*a):self.add_service(*a)
  def remove_service(self,*a):pass
 zc=Zeroconf(ip_version=IPVersion.V4);browser=None
 try:
  browser=ServiceBrowser(zc,['_bambu._tcp.local.','_prusalink._tcp.local.','_octoprint._tcp.local.','_moonraker._tcp.local.','_snapmaker._tcp.local.','_printer._udp.local.','_printer._tcp.local.','_http._tcp.local.'],listener=Listener());threading.Event().wait(seconds)
 finally:
  if browser:browser.cancel()
  zc.close()
 return rows[:128]

def sdcp_announcements(seconds=1.5):
 rows=[];s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
 try:
  s.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);s.settimeout(.2)
  for _,bcast in flashforge.interfaces():
   try:s.sendto(b'M99999',(bcast,3000))
   except OSError:pass
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   try:packet,addr=s.recvfrom(65536)
   except socket.timeout:continue
   if not flashforge.local_ip(addr[0]):continue
   try:d=json.loads(packet);d=d.get('Data',{})
   except (ValueError,AttributeError):continue
   if not isinstance(d,dict) or not d.get('MainboardID') or not str(d.get('ProtocolVersion','')).startswith('V3'):continue
   rows.append(dict(protocol='sdcp',ip=addr[0],port=3030,name=legacy.clean(d.get('Name') or d.get('MachineName')) or 'SDCP',model=legacy.clean(d.get('MachineName')),brand=legacy.clean(d.get('BrandName')),identity=legacy.clean(d['MainboardID']),credentialKind='none',support='supported',phase='identified',identitySource='sdcp-discovery'))
 finally:s.close()
 return rows

def snapmaker_announcements(seconds=1.5):
 rows=[];sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
 try:
  sock.setsockopt(socket.SOL_SOCKET,socket.SO_BROADCAST,1);sock.settimeout(.2)
  for _,address in flashforge.interfaces():
   try:sock.sendto(b'discover',(address,20054))
   except OSError:pass
  end=time.monotonic()+seconds
  while time.monotonic()<end:
   try:raw,source=sock.recvfrom(8192)
   except socket.timeout:continue
   if not flashforge.local_ip(source[0]):continue
   text=raw.decode('utf-8','replace');parts=text.split('|')
   if not parts or '@' not in parts[0]:continue
   name,address=parts[0].rsplit('@',1)
   attrs=dict(part.split(':',1) for part in parts[1:] if ':' in part)
   if address!=source[0] or 'SACP' not in attrs:continue
   rows.append(dict(protocol='snapmaker-sacp',ip=source[0],port=8888,name=legacy.clean(name) or 'Snapmaker',model=legacy.clean(attrs.get('model')),brand='Snapmaker',identity='',credentialKind='snapmaker',support='supported',phase='authorization-required',identitySource='snapmaker-udp'))
 finally:sock.close()
 return rows

def http_probe(ip,port,report=event):
 row=legacy.identify_http(ip,port)
 if row and row.get('nativeProtocol')=='prusalink':row.update(protocol='prusalink',credentialKind='digest',support='supported',phase='authorization-required')
 if not row:
  c=http.client.HTTPConnection(ip,port,timeout=.8)
  try:
   c.request('GET','/api/version');r=c.getresponse();data=r.read(262145)
   if len(data)<=262144:
    try:d=json.loads(data)
    except ValueError:d={}
    if isinstance(d,dict) and ('prusalink' in str(d.get('text','')).lower() or all(k in d for k in ('api','printer','firmware'))):row=dict(protocol='prusalink',name='PrusaLink',model='',brand='Prusa',credentialKind='digest',support='supported',phase='authorization-required')
    elif r.status==401 and 'digest' in str(r.getheader('WWW-Authenticate','')).lower():report(ip,'authorization','digest-required',port)
  except (OSError,ValueError,http.client.HTTPException):pass
  finally:c.close()
 return dict(row,ip=ip,port=port) if row else None

def probe(ip,extra_ports=()):
 rows=[];ports=list(dict.fromkeys((9999,80,8080,7125,5000,4408,4409,*extra_ports)))
 for port in ports:
  if not 1<=port<=65535:continue
  try:
   with socket.create_connection((ip,port),timeout=.2):pass
  except OSError:continue
  event(ip,'tcp','open',port)
  try:r=creality(ip,port) if port==9999 else http_probe(ip,port)
  except Exception:r=None;event(ip,'identify','unrecognized-response',port)
  if r:rows.append(r)
 return rows

def scan(b,payload=None):
 if not SCANNING.acquire(False):raise ValueError('La búsqueda ya está en curso')
 pool=futures.ThreadPoolExecutor(max_workers=32)
 try:
  with LOCK:REPORTS.clear()
  hosts,limited=legacy.targets(b,payload or {});end=time.monotonic()+35
  ff=pool.submit(flashforge.scan);ann=pool.submit(legacy.announcements);dns=pool.submit(mdns);sdcp=pool.submit(sdcp_announcements);snap=pool.submit(snapmaker_announcements)
  hints=[]
  try:hints=dns.result(timeout=3)
  except Exception:pass
  announced={}
  for h in hints:
   announced.setdefault(h['ip'],[]).append(h['port'])
  for job in (ann,sdcp,snap):
   if job.done():
    try:
     for row in job.result():announced.setdefault(row['ip'],[]).append(row['port'])
    except Exception:pass
  ordered=list(dict.fromkeys([*announced,*hosts]))[:512]
  import discovery_coverage
  def identify(address,port,report):
   if port in (8898,8883,3030,8888):return None # Native announcements, never infer protocol from TCP.
   return creality(address,port,report) if port==9999 else http_probe(address,port,report)
  coverage=discovery_coverage.scan(ordered,announced,end,identify)
  rows=coverage['rows']
  errors=[]
  for label,job in (('ssdp',ann),('sdcp',sdcp),('snapmaker',snap)):
   try:rows.extend(job.result(timeout=max(0,end-time.monotonic())))
   except Exception:errors.append(label)
  for h in hints:
   if h['service']=='_prusalink._tcp.local.' and not any(r['ip']==h['ip'] for r in rows):
    rows.append(dict(protocol='prusalink',ip=h['ip'],port=h['port'],name=legacy.clean(h['name']),model=legacy.clean(h['properties'].get('model')),brand='Prusa',identity='',credentialKind='digest',support='supported',phase='authorization-required',identitySource='mdns-prusalink'))
   if h['service']=='_bambu._tcp.local.' and not any(r['ip']==h['ip'] for r in rows):
    rows.append(dict(protocol='bambu',ip=h['ip'],port=8883,name=legacy.clean(h['name']),model=legacy.clean(h['properties'].get('model')),brand='Bambu Lab',identity='',credentialKind='bambu',support='supported',phase='authorization-required',identitySource='mdns-bambu'))
  for r in rows:
   if r.get('brand')=='Bambu Lab' and r.get('support')=='pending':r.update(protocol='bambu',port=8883,credentialKind='bambu',support='supported',phase='authorization-required')
  hint=(payload or {}).get('ip')
  if hint:
   rows=[r for r in rows if r['ip']==hint]
   # Each selected address has explicit checked/pending TCP coverage below.
  capable={r['ip'] for r in rows if r.get('protocol')!='manual'};rows=[r for r in rows if r.get('protocol')!='manual' or r['ip'] not in capable]
  unique={(r['ip'],r['port'],r['protocol']):r for r in rows};public=[]
  with LOCK:
   for token in list(FOUND):
    if FOUND[token]['expires']<time.monotonic():FOUND.pop(token)
   for row in list(unique.values())[:100]:
    token='fleet-'+uuid.uuid4().hex;FOUND[token]=dict(row,expires=time.monotonic()+600);public.append(dict(row,token=token))
   while len(FOUND)>512:FOUND.pop(next(iter(FOUND)))
  try:public.extend(dict(r,protocol='flashforge',credentialKind='lanCode',support='supported') for r in ff.result(timeout=max(0,end-time.monotonic())).get('printers',[]) if not hint or r['ip']==hint)
  except Exception:errors.append('flashforge')
  diagnostics=coverage['diagnostics']
  with LOCK:
   REPORTS.clear();REPORTS.update({d['ip']:list(d['events']) for d in diagnostics})
  return dict(printers=public,diagnostics=diagnostics,hostsPlanned=coverage['hostsPlanned'],hostsCompleted=coverage['hostsCompleted'],budgetSeconds=35,limited=limited or coverage['limited'],probeErrors=len(errors),discoveryErrors=errors,message='Selecciona el equipo para verificar su comunicación.' if public else 'No se identificó una impresora. El diagnóstico indica qué servicios respondieron.')
 finally:pool.shutdown(wait=False,cancel_futures=True);SCANNING.release()

def pair(b,payload):
 import fleet_runtime,connection_setup,fleet_protocol
 token=payload.get('token','')
 if not isinstance(token,str):raise ValueError('Selección no válida')
 if not token.startswith('fleet-'):return legacy.pair(b,payload)
 with LOCK:found=dict(FOUND.get(token,{}))
 if not found or found['expires']<time.monotonic():raise ValueError('La búsqueda caducó; vuelve a buscar')
 protocol=found['protocol']
 if not fleet_runtime.supports(protocol):
  if protocol=='creality':
   # Discovery can prove identity without requiring a coincident temp/state packet.
   checked=creality(found['ip'],found['port'])
   if not checked:raise ValueError('No se pudo revalidar la identidad Creality')
  proxy='net-'+uuid.uuid4().hex
  with legacy.LOCK:legacy.FOUND[proxy]=dict(found)
  return legacy.pair(b,dict(payload,token=proxy))
 cfg=dict(id='probe-'+uuid.uuid4().hex,ip=found['ip'],port=found['port'],protocol=protocol,name=found.get('name'),brand=found.get('brand'),model=found.get('model'),discoveryIdentity=found.get('identity',''))
 for key in ('serial','code','apiKey','username','authMode'):
  value=payload.get(key,'')
  if not isinstance(value,str) or len(value)>200:raise ValueError('Dato de acceso no válido')
  cfg[key]=value
 if protocol=='prusalink':cfg['authMode']=payload.get('authMode') or 'digest';cfg['username']=payload.get('username') or 'maker'
 if protocol=='sdcp':cfg['serial']=found.get('identity') or cfg['serial']
 result=fleet_runtime.verify(cfg);ident=result['identity'];native_identity=ident.get('identity') or ''
 if protocol!='bambu' and found.get('identity') and native_identity and found['identity']!=native_identity:raise ValueError('La identidad del equipo cambió durante el alta')
 profile=legacy.profile_for(protocol,ident.get('model'),found.get('model'),found.get('name'))
 if not profile and payload.get('catalogId'):
  profile=next((x for x in connection_setup.CATALOG if x['id']==payload['catalogId'] and x['protocol']==protocol),None)
  if not profile:raise ValueError('El perfil no corresponde al protocolo verificado')
 with b.LOCK,b.connect() as c:
  machines=b.printers();matches=__import__('network_access').owner_matches(machines,protocol,cfg['ip'],cfg['port'],native_identity)
  if len(matches)>1:raise ValueError('Hay registros duplicados para esta identidad')
  old=matches[0] if matches else {}
  if any(p.get('id')!=old.get('id') and p.get('ip')==cfg['ip'] and p.get('port')==cfg['port'] for p in machines):raise ValueError('Este servicio ya está registrado con otro conector')
  if old.get('discoveryIdentity') and native_identity and old['discoveryIdentity']!=native_identity:raise ValueError('La identidad difiere del equipo registrado')
  p=__import__('network_access').relocated(old,cfg['ip']) if old else dict(id='printer-'+uuid.uuid4().hex,name=ident.get('name') or found['name'],brand=ident.get('brand') or found.get('brand',''),model=ident.get('model') or found.get('model',''),color='#53B9FA',slotCount=1,refreshSeconds=3,visionEnabled=False,cameraEnabled=False,camera='',cameraActivate=False,allowControl=True,visionEngine='native',gcodeFolder='',visualMode='auto',autoHeadExclusion=True,layerInspectionEnabled=True)
  p.update({k:v for k,v in cfg.items() if k in ('ip','port','protocol','serial','code','apiKey','username','authMode')});p.update(discoveryIdentity=native_identity,connectorCapabilities=ident.get('capabilities',{}),discoverySupport='supported',connectionPhase='communicating-partial' if result['reading'].get('status')=='unknown' else 'communicating')
  if profile:
   p.update(catalogId=profile['id'],brand=profile['brand'],model=profile['model'],slotCount=profile.get('slots',1))
   if not old:
    for k in ('physicalHeadCount','bedSize'):
     if profile.get(k):p[k]=profile[k]
  p=fleet_protocol.registration(p,result['reading'],connection_setup.CATALOG);b.write(c,'printer',p)
 fleet_runtime.adopt_session(protocol,cfg['id'],p['id'])
 b.notify();return dict(ok=True,id=p['id'],existing=bool(old),message='Identidad, autorización y lectura verificadas. Las funciones disponibles se muestran por separado.')
