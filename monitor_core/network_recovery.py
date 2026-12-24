"""Read-only identity discovery; never replace a printer by name/model/IP alone.
FlashForge: UDP serial AND authenticated /detail. Other supported adapters:
previously learned local MAC AND their native read-only API. No control writes.
"""
import asyncio,ipaddress,json,os,re,socket,subprocess,time
from urllib.parse import urlsplit,urlunsplit
import printer_discovery,connection_setup
STATUS={};ATTEMPTS={};ATTEMPT_SCANS={};LEARNED={};LEARNING={};SCAN_LOCK=None;SCAN_AT=0.;SCAN_CACHE=None

def signature(p):
 return tuple(p.get(k) for k in ('id','protocol','ip','port','serial','code','apiKey','catalogId','model'))

def mac(value):
 value=str(value or '').replace('-',':').lower()
 if not re.fullmatch(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}',value):return None
 if int(value[:2],16)&1 or value=='00:00:00:00:00:00':return None
 return value

def anchor_profile(p):return [p.get(k) for k in ('protocol','catalogId','model','serial')]

def anchor(p):
 return mac(p.get('networkIdentityMac')) if p.get('networkIdentityProfile')==anchor_profile(p) else None

def windows_json(script):
 if os.name!='nt':return []
 r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],capture_output=True,text=True,timeout=8,creationflags=0x08000000)
 if r.returncode:raise OSError(r.returncode,'Windows network query failed')
 data=json.loads(r.stdout or '[]')
 return [row for row in (data if isinstance(data,list) else [data]) if isinstance(row,dict)]

def neighbors(strict=False):
 try:
  rows=windows_json("@(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {$_.State -in 'Reachable','Stale','Delay','Probe','Permanent'} | Select-Object IPAddress,LinkLayerAddress) | ConvertTo-Json -Compress")
  return [dict(ip=r['IPAddress'],mac=mac(r.get('LinkLayerAddress'))) for r in rows if isinstance(r,dict) and printer_discovery.local_ip(r.get('IPAddress','')) and mac(r.get('LinkLayerAddress'))]
 except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):
  if strict:raise
  return []

def refresh_neighbors(strict=False):
 """Bounded ARP population on directly attached private subnets; no credentials."""
 try:rows=windows_json("@(Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object IPAddress,PrefixLength) | ConvertTo-Json -Compress")
 except (OSError,ValueError,subprocess.TimeoutExpired):
  if strict:raise
  return
 targets=set()
 for row in rows:
  try:
   ip=row['IPAddress'];net=ipaddress.ip_network(ip+'/'+str(row['PrefixLength']),strict=False)
   if not printer_discovery.local_ip(ip) or net.num_addresses>256:continue
   targets.update(str(a) for a in net.hosts() if str(a)!=ip)
  except (ValueError,KeyError,TypeError):continue
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
  s.setblocking(False)
  for ip in sorted(targets)[:512]:
   try:s.sendto(b'',(ip,9))
   except OSError:pass
 # Wait off the event loop for ARP replies; this is discovery, not print timing.
 time.sleep(.4)

def diagnostic(error,stage):
 # Only fixed codes, types and numeric system codes; never raw exception text.
 kind='authorization' if getattr(error,'code',None) in (401,403) else 'timeout' if isinstance(error,(TimeoutError,subprocess.TimeoutExpired)) else 'connection' if isinstance(error,OSError) else 'unexpected'
 system=getattr(error,'winerror',None) or getattr(error,'errno',None)
 return dict(stage=stage,errorCode=kind,exceptionType=type(error).__name__,systemError=system if type(system) is int else None)

def discover():
 errors=[];found=[];rows=[]
 try:
  recent=printer_discovery.recent_scan()
  found=(recent or printer_discovery.scan()).get('printers',[])
 except Exception as error:errors.append(diagnostic(error,'flashforge-discovery'))
 try:refresh_neighbors(strict=True)
 except Exception as error:errors.append(diagnostic(error,'neighbor-refresh'))
 try:rows=neighbors(strict=True)
 except Exception as error:errors.append(diagnostic(error,'neighbor-read'))
 return dict(flashforge=found,neighbors=rows,discoveryErrors=errors)

async def candidates():
 global SCAN_LOCK,SCAN_AT,SCAN_CACHE
 if SCAN_LOCK is None:SCAN_LOCK=asyncio.Lock()
 async with SCAN_LOCK:
  fresh=printer_discovery.recent_scan()
  refresh=bool(fresh and fresh['completed']>SCAN_AT)
  empty=SCAN_CACHE is not None and not (SCAN_CACHE.get('flashforge') or SCAN_CACHE.get('neighbors'))
  if SCAN_CACHE is None or refresh or time.monotonic()-SCAN_AT>=(10 if empty else 60):
   SCAN_CACHE=await asyncio.to_thread(discover);SCAN_AT=time.monotonic()
  recent=printer_discovery.recent_scan()
  return dict(SCAN_CACHE,flashforge=recent['printers']) if recent else SCAN_CACHE

def choose(p,found):
 if p.get('protocol')=='flashforge':
  if not p.get('serial') or not p.get('code'):return []
  return sorted({r['ip'] for r in found.get('flashforge',[]) if r.get('serial')==p['serial'] and printer_discovery.local_ip(r.get('ip','')) and r['ip']!=p.get('ip')})
 identity=anchor(p)
 if not identity:return []
 return sorted({r['ip'] for r in found.get('neighbors',[]) if mac(r.get('mac'))==identity and printer_discovery.local_ip(r.get('ip','')) and r['ip']!=p.get('ip')})

def verify(b,p,ip):
 candidate=dict(p,ip=ip)
 if p.get('protocol')=='flashforge':
  raw=b.http_json('http://'+ip+':'+str(p.get('port',8898))+'/detail','','POST',dict(serialNumber=p['serial'],checkCode=p['code']),timeout=4)
  if not isinstance(raw,dict) or raw.get('code')!=0:return False
  d=raw.get('detail')
  if not isinstance(d,dict) or not any(k in d for k in ('status','rightTemp','nozzleTemps','printProgress','platTemp')):return False
  serial=d.get('serialNumber') or d.get('serial')
  if serial and str(serial)!=p['serial']:return False
  profile=next((r for r in connection_setup.CATALOG if r['id']==p.get('catalogId')),None)
  if profile:
   try:model=printer_discovery.PID_MODELS.get(int(d.get('pid')))
   except (ValueError,TypeError):return False
   if model!=profile['id']:return False
  return True
 if p.get('protocol') not in ('moonraker','octoprint','creality') and not __import__('fleet_runtime').supports(p.get('protocol')):return False
 # Recheck the live neighbor identity immediately before sending any API key.
 if not anchor(p) or not any(r['ip']==ip and r['mac']==anchor(p) for r in neighbors()):return False
 result=connection_setup.check(b,dict(candidate,autoPort=False))
 return result.get('ok') is True and result.get('connected') is True

def camera_address(value,old,new):
 if not isinstance(value,str) or not value:return value
 try:
  u=urlsplit(value)
  if u.hostname!=old or u.username or u.password:return value
  return urlunsplit((u.scheme,new+(':'+str(u.port) if u.port else ''),u.path,u.query,u.fragment))
 except ValueError:return value

def commit(b,p,ip):
 with b.LOCK,b.connect() as c:
  live=b.printer(p['id'])
  if not live or signature(live)!=signature(p):return False
  fleet=b.printers()
  if any(x['id']!=p['id'] and (x.get('ip')==ip or p.get('serial') and x.get('protocol')==p.get('protocol') and x.get('serial')==p['serial']) for x in fleet):return False
  updated=dict(live,ip=ip)
  if 'camera' in updated:
   updated['camera']=camera_address(updated['camera'],p['ip'],ip)
   cfg=updated.get('layerCameraCalibration')
   if isinstance(cfg,dict) and cfg.get('cameraSignature')==[p.get('serial'),p.get('camera'),p.get('catalogId')]:
    updated['layerCameraCalibration']=dict(cfg,cameraSignature=[p.get('serial'),updated['camera'],p.get('catalogId')])
  b.write(c,'printer',updated)
 return True

def learn(b,p):
 """Learn only at a successful configured endpoint; never bootstrap from a failure."""
 if p.get('protocol') not in ('flashforge','moonraker','octoprint','creality') and not __import__('fleet_runtime').supports(p.get('protocol')):return False
 if anchor(p):return True
 hits={r['mac'] for r in neighbors() if r['ip']==p.get('ip')}
 if len(hits)!=1:return False
 with b.LOCK,b.connect() as c:
  live=b.printer(p['id'])
  if live and signature(live)==signature(p) and not anchor(live):
   b.write(c,'printer',dict(live,networkIdentityMac=hits.pop(),networkIdentityProfile=anchor_profile(live)));return True
 return False

async def observe(b,p):
 pid=p['id'];__import__('local_network').ROUTES[pid]=__import__('local_network').signature();previous=STATUS.get(pid,{})
 STATUS[pid]=dict(status='connected',message=('Conexión restablecida automáticamente en '+p['ip']+'.' if previous.get('previousIp') else 'Conexión activa; recuperación de IP disponible según identidad.'),timestamp=int(time.time()*1000))
 if previous.get('previousIp'):STATUS[pid].update(previousIp=previous['previousIp'],ip=p['ip'])
 if time.monotonic()-LEARNED.get(pid,-1000)>=(600 if anchor(p) else 10) and (pid not in LEARNING or LEARNING[pid].done()):
  LEARNED[pid]=time.monotonic()
  async def capture():
   try:await asyncio.to_thread(learn,b,p)
   except Exception:pass
  LEARNING[pid]=asyncio.create_task(capture())

async def recover(b,p,failures):
 pid=p['id'];protocol=p.get('protocol')
 if failures<2 or protocol=='manual':return False
 if __import__('local_network').changed(pid):
  # Refresh transport ownership at the SAME configured endpoint. No IP/name
  # matching, no new credentials and no new printer record.
  global SCAN_CACHE,SCAN_AT
  SCAN_CACHE=None;SCAN_AT=0;ATTEMPTS.pop(pid,None)
  async with b.POLL_LOCKS.setdefault(pid,asyncio.Lock()):
   live=b.printer(pid)
   if not live or signature(live)!=signature(p) or b.READINGS.get(pid,{}).get('ok'):return False
   cl=b.CLIENTS.pop(pid,None)
   if cl:
    try:await cl.dispose()
    except Exception:pass
   if __import__('fleet_runtime').supports(protocol):__import__('fleet_runtime').discard_session(protocol,pid)
   b.camera.stop(pid)
   STATUS[pid]=dict(status='reconnecting',message='Cambió la conexión local; reconectando la misma impresora por su dirección guardada.',timestamp=int(time.time()*1000))
  b.notify();return True
 if protocol!='flashforge' and not anchor(p):
  STATUS[pid]=dict(status='identity-required',message='No hay identidad de red previamente confirmada; revisa la IP en Inicio.',timestamp=int(time.time()*1000));return False
 now=time.monotonic()
 fresh=printer_discovery.recent_scan()
 new_scan=bool(fresh and fresh['completed']>ATTEMPT_SCANS.get(pid,-1))
 interval=10 if not b.READINGS.get(pid,{}).get('lastSuccess') else 60
 if now-ATTEMPTS.get(pid,-1000)<interval and not new_scan:return False
 ATTEMPTS[pid]=now
 if fresh:ATTEMPT_SCANS[pid]=fresh['completed']
 STATUS[pid]=dict(status='searching',message='Buscando la misma impresora en la red local…',timestamp=int(time.time()*1000));b.notify()
 stage='discovery'
 try:
  found=await candidates();ips=choose(p,found)
  if len(ips)!=1:
   STATUS[pid]=dict(status='ambiguous' if ips else 'not-found',message='Identidad ambigua; se conserva la dirección.' if ips else 'No se encontró la misma impresora; se volverá a buscar.',timestamp=int(time.time()*1000),discoveryErrors=found.get('discoveryErrors',[]));return False
  ip=ips[0];stage='identity-and-access'
  if not await asyncio.to_thread(verify,b,p,ip):
   STATUS[pid]=dict(status='unverified',message='La dirección encontrada no superó la comprobación de identidad y acceso.',timestamp=int(time.time()*1000));return False
  if any(v['id']!=pid and v.get('ip')==ip for v in b.printers()):
   if await relocate_verified_chain(b,p,found):return True
   STATUS[pid]=dict(status='identity-conflict',message='La dirección pertenece a otro registro y no se pudo verificar el conjunto; se conservan equipos y credenciales.',timestamp=int(time.time()*1000));return False
  # Serialize final commit with read/control. A newer configuration or a fresh
  # successful poll aborts recovery instead of replacing that live connection.
  stage='commit'
  async with b.POLL_LOCKS.setdefault(pid,asyncio.Lock()):
   if b.READINGS.get(pid,{}).get('ok') or not commit(b,p,ip):return False
   cl=b.CLIENTS.pop(pid,None)
   if cl:
    try:await cl.dispose()
    except Exception:pass
   b.camera.stop(pid)
   b.READINGS.pop(pid,None)
   STATUS[pid]=dict(status='recovered',previousIp=p['ip'],ip=ip,message='IP recuperada automáticamente; se conservaron registro y calibración.',timestamp=int(time.time()*1000))
  b.notify();return True
 except Exception as error:
  STATUS[pid]=dict(status='unavailable',message='No se pudo completar la recuperación; se conservaron los datos y se reintentará automáticamente.',timestamp=int(time.time()*1000),**diagnostic(error,stage));return False

def snapshot(fleet):
 ids={p['id'] for p in fleet}
 for mapping in (STATUS,ATTEMPTS,ATTEMPT_SCANS,LEARNED,LEARNING):
  for pid in list(mapping):
   if pid not in ids:mapping.pop(pid,None)
 return {pid:dict(r) for pid,r in dict(STATUS).items() if pid in ids}

async def relocate_verified_chain(b,p,found):
 """Reconcile occupied addresses only as a complete authenticated permutation.
 All printer IDs, serials, credentials, jobs and calibration data remain owned
 by their original records. No device is adopted by model/name/IP alone.
 """
 from contextlib import AsyncExitStack
 fleet=b.printers();by_id={v['id']:v for v in fleet};pending=[p];moves={};targets=set()
 while pending:
  cfg=pending.pop()
  if cfg['id'] in moves:continue
  if len(moves)>=32 or cfg.get('protocol')!='flashforge' or not cfg.get('serial') or not cfg.get('code'):return False
  if sum(v.get('protocol')=='flashforge' and v.get('serial')==cfg['serial'] for v in fleet)!=1:return False
  ips=choose(cfg,found)
  if len(ips)!=1 or ips[0] in targets:return False
  target=ips[0];targets.add(target);moves[cfg['id']]=(cfg,target)
  owners=[v for v in fleet if v['id']!=cfg['id'] and v.get('ip')==target]
  if len(owners)>1:return False
  for owner in owners:
   if owner['id'] not in moves:pending.append(owner)
 if len(moves)<2:return False
 # Reject devices which have recovered successfully while discovery was running.
 if any(b.READINGS.get(pid,{}).get('ok') for pid in moves):return False
 for cfg,target in moves.values():
  if not await asyncio.to_thread(verify,b,cfg,target):return False
 async with AsyncExitStack() as stack:
  for pid in sorted(moves):await stack.enter_async_context(b.POLL_LOCKS.setdefault(pid,asyncio.Lock()))
  with b.LOCK,b.connect() as conn:
   current=b.printers();live={v['id']:v for v in current}
   if any(pid not in live or signature(live[pid])!=signature(cfg) or b.READINGS.get(pid,{}).get('ok') for pid,(cfg,_) in moves.items()):return False
   if any(v['id'] not in moves and v.get('ip') in targets for v in current):return False
   updates=[]
   for pid,(cfg,target) in moves.items():
    updated=dict(live[pid],ip=target)
    if 'camera' in updated:
     updated['camera']=camera_address(updated['camera'],cfg['ip'],target)
     calibration=updated.get('layerCameraCalibration')
     if isinstance(calibration,dict) and calibration.get('cameraSignature')==[cfg.get('serial'),cfg.get('camera'),cfg.get('catalogId')]:updated['layerCameraCalibration']=dict(calibration,cameraSignature=[cfg.get('serial'),updated['camera'],cfg.get('catalogId')])
    updates.append(updated)
   # SQLite commits this entire set on leaving the connection context, or rolls it back.
   for updated in updates:b.write(conn,'printer',updated)
  for pid,(cfg,target) in moves.items():
   client=b.CLIENTS.pop(pid,None)
   if client:
    try:await client.dispose()
    except Exception:pass
   b.camera.stop(pid);b.READINGS.pop(pid,None)
   STATUS[pid]=dict(status='recovered',previousIp=cfg['ip'],ip=target,message='Dirección recuperada mediante identidad y acceso verificados; registro y calibración conservados.',timestamp=int(time.time()*1000))
 b.notify();return True
