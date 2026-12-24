"""Bounded recovery for known connection changes. Never sends printer controls.

MAC anchors are learned only after a successful configured native reading.
Without that anchor, a protocol change requires an in-app identity confirmation.
The original record, its optical calibration and its history remain the owners.
"""
import asyncio,time,copy
import network_discovery as discovery,network_recovery as recovery
import moonraker_transport as transport

STATUS={};ATTEMPTS={}

def recent(r):
 return r.get('ok') is True and -1000<=time.time()*1000-r.get('timestamp',0)<=15000

def transferred(p,fleet):
 target=next((v for v in fleet if v['id']==p.get('connectionTransferredTo')),None)
 return target if p.get('protocol')=='manual' and not p.get('ip') and target and target.get('connectionTransferredFrom')==p['id'] and target.get('ip') else None

def snapshot(fleet,readings):
 result={}
 for p in fleet:
  pid=p['id'];target=transferred(p,fleet)
  if target:
   result[pid]=dict(status='transferred',activeId=target['id'],message='Este registro conserva su historial. La conexión está en la ficha activa.');continue
  owners=[v for v in fleet if v['id']!=pid and p.get('ip') and v.get('ip')==p['ip']]
  if owners:
   result[pid]=dict(status='duplicate-address',message='Dos registros tienen la misma IP. Confirma en Configurar cuál es el registro original; la cámara está bloqueada hasta resolverlo.',relatedIds=[v['id'] for v in owners]);continue
  r=readings.get(pid,{})
  if recent(r):
   result[pid]=dict(status='connected',message='Comunicación reciente recibida. Cámara y materiales se verifican por separado.')
   if p.get('protocol')=='moonraker':
    result[pid]['camera']='disabled' if p.get('cameraEnabled') is False else 'source-found' if p.get('camera') or r.get('cameraReported') else 'source-unavailable'
    result[pid]['materials']=r.get('materialStatus','not-reported')
  elif pid in STATUS:result[pid]=dict(STATUS[pid])
 return result

def probe(p):
 """No credentials in discovery; saved Moonraker port plus standard candidates."""
 if not discovery.flashforge.local_ip(p.get('ip','')):return None
 route=p.get('connectionRoutes',{}).get('moonraker',{})
 ports=list(dict.fromkeys([route.get('port'),7125,80,4408]))
 for port in ports:
  if type(port) is not int or not 1<=port<=65535:continue
  found=discovery.identify_http(p['ip'],port)
  if found and found.get('protocol')=='moonraker':return dict(found,port=port,ip=p['ip'])
 return None


def probe_moon(b,p):
 """A saved protected API is retried only after fresh local identity proof."""
 route=p.get('connectionRoutes',{}).get('moonraker',{});port=route.get('port')
 if route.get('apiKey') and type(port) is int and 1<=port<=65535 and discovery.flashforge.local_ip(p.get('ip','')) and identity_matches(p,b.printers()) and b.printer(p['id'])==p:
  try:
   raw=b.http_json('http://'+p['ip']+':'+str(port)+'/server/info',route['apiKey'],timeout=3)
   if isinstance(raw.get('result',{}).get('moonraker_version'),str):return dict(protocol='moonraker',ip=p['ip'],port=port,credentialKind='apiKey')
  except (OSError,ValueError,KeyError,TypeError):pass
 return probe(p)


def stock_candidate(p):
 """Restore only the saved transport; never replace hardware/optical ownership."""
 route=p.get('connectionRoutes',{}).get('flashforge',{})
 serial=route.get('serial') or p.get('serial');code=route.get('code') or p.get('code')
 if route.get('serial') and p.get('serial') and route['serial']!=p['serial']:raise ValueError('La serie guardada de FlashForge no coincide. Revisa Configurar.')
 if not isinstance(serial,str) or not serial.strip() or not isinstance(code,str) or not code.strip():raise ValueError('FlashForge requiere la serie y el código LAN. Complétalos en Configurar; se conserva el registro.')
 port=route.get('port') or 8898
 if type(port) is not int or not 1<=port<=65535:raise ValueError('El puerto guardado de FlashForge no es válido. Revisa Configurar.')
 return transport.preserve_connection(p,dict(p,protocol='flashforge',port=port,serial=serial,code=code,apiKey='',autoPort=route.get('autoPort',False),camera=recovery.camera_address(route.get('camera',''),route.get('ip'),p['ip'])))


def stock_identity(p,fleet):
 candidate=stock_candidate(p);serial=candidate['serial']
 # Confirmed archived aliases retain history of this same physical machine.
 linked={v['id'] for v in fleet if transferred(v,fleet) and transferred(v,fleet)['id']==p['id']}
 # Every other record claiming the same serial remains ambiguous.
 if any(v['id']!=p['id'] and v['id'] not in linked and serial in (v.get('serial'),v.get('connectionRoutes',{}).get('flashforge',{}).get('serial')) for v in fleet):return None
 if identity_matches(p,fleet):return 'previously-learned-local-mac'
 # Fresh UDP identity is public. No LAN secret is sent before this proof.
 rows=discovery.flashforge.scan().get('printers',[])
 ips={v.get('ip') for v in rows if v.get('serial')==serial}
 serials={v.get('serial') for v in rows if v.get('ip')==p.get('ip')}
 return 'native-udp-serial' if ips=={p.get('ip')} and serials=={serial} else None


def probe_stock(b,p):
 if not discovery.flashforge.local_ip(p.get('ip','')):return None
 candidate=stock_candidate(p)
 proof=stock_identity(p,b.printers())
 return dict(protocol='flashforge',port=candidate['port'],identitySource=proof) if proof else None


def identity_matches(p,fleet):
 anchor=recovery.anchor(p)
 if not anchor or sum(recovery.anchor(v)==anchor for v in fleet)!=1:return False
 rows=recovery.neighbors()
 return {v['ip'] for v in rows if v['mac']==anchor}=={p.get('ip')} and {v['mac'] for v in rows if v['ip']==p.get('ip')}=={anchor}

async def apply(b,p,found,confirmed=False):
 """Symmetric transition: failed current route, identity proof, native read, commit."""
 p=copy.deepcopy(p);source=p.get('protocol');target='moonraker' if source=='flashforge' else 'flashforge' if source=='moonraker' else None
 if not target or found.get('protocol',target)!=target:raise ValueError('La ruta original ya cambió; actualiza el diagnóstico.')
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  live=b.printer(p['id']);fleet=b.printers()
  if live!=p or recent(b.READINGS.get(p['id'],{})):raise ValueError('La configuración cambió o la conexión original volvió a responder.')
  if any(v['id']!=p['id'] and v.get('ip')==p.get('ip') for v in fleet):raise ValueError('Resuelve primero los registros con la misma IP en Configurar.')
  if target=='moonraker':
   if not confirmed and not await asyncio.to_thread(identity_matches,p,fleet):raise ValueError('Falta confirmar que es la misma impresora.')
   route=p.get('connectionRoutes',{}).get('moonraker',{})
   if found.get('credentialKind')=='apiKey' and not route.get('apiKey'):raise ValueError('Moonraker requiere autorización. Introduce la clave API en Configurar.')
   candidate=transport.preserve_connection(p,dict(p,protocol='moonraker',port=found['port'],apiKey=route.get('apiKey',''),autoPort=route.get('autoPort',False),camera=recovery.camera_address(route.get('camera',''),route.get('ip'),p['ip'])))
   reading=await asyncio.to_thread(transport.read,b,candidate)
   if not reading.get('ok') or reading.get('telemetryProtocol')!='moonraker' or reading.get('status') not in ('idle','printing','paused','completed','cancelled','error','heating'):raise ValueError('Moonraker no devolvió telemetría válida; se conserva la conexión anterior.')
   if not confirmed and not await asyncio.to_thread(identity_matches,p,b.printers()):raise ValueError('La identidad de red cambió durante la comprobación.')
   proof='user-confirmed' if confirmed else 'previously-learned-local-mac'
  else:
   # Human confirmation never overrides a conflicting native serial.
   proof=await asyncio.to_thread(stock_identity,p,fleet)
   if not proof:raise ValueError('No se verificó la identidad FlashForge. Revisa Configurar; se conserva la conexión actual.')
   candidate=stock_candidate(p)
   if candidate['port']!=found.get('port'):raise ValueError('El servicio cambió; vuelve a comprobar la conexión.')
   if not await asyncio.to_thread(recovery.verify,b,candidate,p['ip']):raise ValueError('FlashForge no confirmó identidad, modelo y acceso LAN. Revisa Configurar; se conserva la conexión actual.')
   # Fresh proof again immediately before commit; no cached discovery token.
   if not await asyncio.to_thread(stock_identity,p,b.printers()):raise ValueError('La identidad de red cambió durante la comprobación.')
  with b.LOCK,b.connect() as c:
   live=b.printer(p['id'])
   if live!=p or recent(b.READINGS.get(p['id'],{})) or any(v['id']!=p['id'] and v.get('ip')==p['ip'] for v in b.printers()):raise ValueError('La configuración cambió durante la comprobación.')
   if recovery.anchor(p):candidate['networkIdentityProfile']=recovery.anchor_profile(candidate)
   candidate['connectionRecovery']=dict(kind=target+'-route',identity=proof,timestamp=int(time.time()*1000))
   b.write(c,'printer',candidate)
  client=b.CLIENTS.pop(p['id'],None)
  if client:
   try:await client.dispose()
   except Exception:pass
  b.camera.stop(p['id']);b.READINGS.pop(p['id'],None)
  if hasattr(b,'READ_FAILURES'):b.READ_FAILURES[p['id']]=0
 message='Ruta FlashForge verificada en el registro original. Historial, perfiles y calibración conservados.' if target=='flashforge' else 'Ruta Moonraker verificada en el registro original. Historial, perfiles y calibración conservados.'
 STATUS[p['id']]=dict(status='recovered',message=message,targetProtocol=target)
 b.notify();return dict(ok=True,id=p['id'],message=message)

async def confirm(b,payload):
 p=b.printer(payload.get('id'));status=STATUS.get(payload.get('id'),{})
 if not p or payload.get('confirmed') is not True or status.get('status')!='identity-required' or p.get('protocol')!='flashforge':raise ValueError('Actualiza el diagnóstico antes de confirmar la impresora.')
 found=await asyncio.to_thread(probe,p)
 if not found or found.get('port')!=status.get('port'):raise ValueError('El servicio cambió; vuelve a comprobar la conexión.')
 return await apply(b,p,found,confirmed=True)

async def tick(b):
 fleet=b.printers();ids={p['id'] for p in fleet}
 for mapping in (STATUS,ATTEMPTS):
  for pid in list(mapping):
   if pid not in ids:mapping.pop(pid,None)
 for p in fleet:
  pid=p['id'];r=b.READINGS.get(pid,{})
  # Both routes are passive candidates. Healthy current sessions always win.
  if p.get('protocol') not in ('flashforge','moonraker') or not p.get('ip') or not r or recent(r) or r.get('ok') is not False or getattr(b,'READ_FAILURES',{}).get(pid,0)<2:continue
  if any(v['id']!=pid and v.get('ip')==p['ip'] for v in fleet):continue
  if time.monotonic()-ATTEMPTS.get(pid,-1000)<60:continue
  ATTEMPTS[pid]=time.monotonic();reverse=p['protocol']=='moonraker'
  STATUS[pid]=dict(status='searching',message='Comprobando si existe una ruta FlashForge en esta impresora…' if reverse else 'Comprobando si existe una ruta Moonraker en esta impresora…');b.notify()
  try:
   found=await asyncio.to_thread(probe_stock,b,p) if reverse else await asyncio.to_thread(probe_moon,b,p)
   if not found:
    STATUS[pid]=dict(status='unavailable',message='No se encontró una ruta FlashForge con identidad verificable. Revisa alimentación, red y datos LAN en Configurar.' if reverse else 'No se encontró una ruta Moonraker accesible. Revisa alimentación, red y autorización en Configurar.');continue
   if reverse or await asyncio.to_thread(identity_matches,p,b.printers()):await apply(b,p,found)
   else:STATUS[pid]=dict(status='identity-required',port=found['port'],targetProtocol='moonraker',message='Moonraker detectado en la IP configurada. Confirma que cambiaste el firmware de esta misma impresora para conservar su registro original.')
  except Exception as e:STATUS[pid]=dict(status='error',message=str(e)[:240] if isinstance(e,ValueError) else 'No se pudo verificar la ruta alternativa. Revisa la red y el diagnóstico; la configuración se conserva.')
 b.notify()

async def worker(b):
 while True:
  try:await tick(b)
  except Exception:pass
  await asyncio.sleep(10)
