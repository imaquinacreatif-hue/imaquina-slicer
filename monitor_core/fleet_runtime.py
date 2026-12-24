"""Common connector contract; never equate registration, auth and live data."""
import hashlib,io,json,time,zipfile,threading,urllib.parse
from pathlib import Path
LOCK=threading.RLock();HEALTH={};MODULES={'creality':'fleet_creality','prusalink':'fleet_prusa','bambu':'fleet_bambu','sdcp':'fleet_sdcp','snapmaker-sacp':'fleet_sacp'}

def module(protocol):
 if protocol not in MODULES:raise ValueError('No hay conector implementado para este protocolo')
 import importlib
 return importlib.import_module(MODULES[protocol])
def supports(protocol):return protocol in MODULES

def record(p,phase,**details):
 allowed={'milliseconds','errorCode','message','capabilities','lastSuccess','version'}
 row=dict(phase=phase,timestamp=int(time.time()*1000),protocol=p.get('protocol'),**{k:v for k,v in details.items() if k in allowed})
 with LOCK:
  if 'capabilities' not in row and HEALTH.get(p['id'],{}).get('capabilities'):row['capabilities']=HEALTH[p['id']]['capabilities']
  HEALTH[p['id']]=row
 return row

def verify(p):
 start=time.monotonic();record(p,'authorizing')
 try:
  ident=module(p['protocol']).identity(p);record(p,'authorized',capabilities=ident.get('capabilities',{}))
  r=module(p['protocol']).read(p)
  if not r.get('ok') or not isinstance(r.get('status'),str):raise ValueError('El conector no devolvió una lectura válida')
  record(p,'communicating-partial' if r.get('status')=='unknown' else 'communicating',capabilities=ident.get('capabilities',{}),milliseconds=round((time.monotonic()-start)*1000),lastSuccess=int(time.time()*1000));return dict(identity=ident,reading=r)
 except Exception as e:
  code='credentials' if getattr(e,'code',None) in (401,403) else 'timeout' if isinstance(e,TimeoutError) else 'protocol'
  record(p,'authorization-required' if code=='credentials' else 'connection-error',errorCode=code,message='Revisa las credenciales del equipo' if code=='credentials' else 'La lectura del servicio no pudo verificarse')
  discard_session(p['protocol'],p['id']);raise

def read(p):
 try:
  r=module(p['protocol']).read(p)
  __import__('fleet_resilience').validate_reading(r);__import__('fleet_resilience').observation(p,True)
  record(p,'communicating-partial' if r.get('status')=='unknown' else 'communicating',lastSuccess=int(time.time()*1000));return r
 except Exception as error:
  if __import__('fleet_resilience').observation(p,False,error):
   try:discard_session(p['protocol'],p['id'])
   except Exception:__import__('fleet_resilience').session_reset_failed(p)
  record(p,'connection-error',message='No se recibió una lectura reciente');raise

def require_current(b,p,job,r):
 live=b.printer(p['id']);now=b.READINGS.get(p['id'],{})
 if not live or any(live.get(k)!=p.get(k) for k in ('ip','port','protocol','serial','code','apiKey','username','authMode')) or b.vision.current_job(b,p['id'])!=job or not now.get('ok') or now.get('status') not in ('printing','paused','heating') or now.get('filename')!=r.get('filename') or not 0<=time.time()*1000-now.get('timestamp',0)<15000:raise ValueError('El trabajo o la conexión cambió durante la recuperación')

def save_download(b,p,job,r,data):
 from fleet_transport import MAX_FILE
 if not data or len(data)>MAX_FILE:raise ValueError('Archivo vacío o demasiado grande')
 name=str(r.get('filename') or '').replace('\\','/').split('/')[-1]
 if data.startswith(b'PK'):
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   members=[i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(('.gcode','.gco','.gc','.bgcode'))]
   selected=r.get('nativePlatePath')
   if selected:members=[i for i in members if i.filename==selected]
   if len(members)!=1 or not 0<members[0].file_size<=MAX_FILE:raise ValueError('No hay una placa única verificable en el 3MF')
   name=Path(members[0].filename).name;data=z.read(members[0])
 if data.startswith(b'GCDE'):
  from fleet_bgcode import decode
  text=decode(data);name=Path(name).stem+'.gcode'
 else:text=data.decode('utf-8-sig')
 b.valid_gcode(text,limit=MAX_FILE);require_current(b,p,job,r);b.save_gcode(p['id'],name,text,expected_job=job)

async def control(b,p,command,expected_job=None,automatic=False):
 import asyncio
 if command not in ('pause','resume'):raise ValueError('Orden no permitida para el conector')
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  live=b.printer(p['id']);r=dict(b.READINGS.get(p['id'],{}))
  if not live or any(live.get(k)!=p.get(k) for k in ('ip','port','protocol','serial','code','apiKey','username','authMode')):raise ValueError('La conexión cambió; no se envió la orden')
  if not live.get('allowControl') or automatic and not live.get('visionEnabled'):raise ValueError('El control no está autorizado en este equipo')
  if not r.get('ok') or not 0<=time.time()*1000-r.get('timestamp',0)<15000:raise ValueError('No hay lectura reciente; no se envió la orden')
  if expected_job and b.vision.current_job(b,p['id'])!=expected_job:raise ValueError('El trabajo cambió; no se envió la orden')
  if r.get('status')!=('printing' if command=='pause' else 'paused'):raise ValueError('El estado no permite esta orden')
  if not live.get('connectorCapabilities',{}).get(command):raise ValueError('El conector no confirmó esta capacidad')
  if time.monotonic()-b.CONTROL_SENT.get(p['id'],0)<5:raise ValueError('Hay una solicitud reciente; espera confirmación')
  await asyncio.to_thread(module(p['protocol']).control,p,command,r);b.CONTROL_SENT[p['id']]=time.monotonic()
 b.notify();return dict(ok=True,message='Solicitud enviada; esperando confirmación del estado de la impresora')

def adopt_session(protocol,probe_id,printer_id):
 m=module(protocol)
 with LOCK:
  if probe_id in HEALTH:HEALTH[printer_id]=HEALTH.pop(probe_id)
 if not hasattr(m,'SESSIONS'):return
 with m.LOCK:
  probe=m.SESSIONS.pop(probe_id,None);old=m.SESSIONS.get(printer_id)
  if probe is not None and (old is None or old.key!=probe.key):m.SESSIONS[printer_id]=probe
 if probe is not None and old is not None:
  if old.key==probe.key:probe.close()
  else:old.close()

def snapshot(fleet):
 ids={p['id'] for p in fleet}
 with LOCK:return {pid:dict(row,capabilities=dict(row.get('capabilities',{}))) for pid,row in HEALTH.items() if pid in ids}

def discard_session(protocol,printer_id):
 m=module(protocol)
 if not hasattr(m,'SESSIONS'):return
 with m.LOCK:s=m.SESSIONS.pop(printer_id,None)
 if s is not None:s.close()

def cleanup(fleet):
 import sys
 ids={p['id'] for p in fleet}
 for name in MODULES.values():
  m=sys.modules.get(name)
  if not m or not hasattr(m,'SESSIONS'):continue
  with m.LOCK:
   removed=[m.SESSIONS.pop(pid) for pid in list(m.SESSIONS) if pid not in ids and (not pid.startswith(('probe-','connection-check-')) or time.monotonic()-m.SESSIONS[pid].used>60)]
  for s in removed:s.close()
 with LOCK:
  for pid in list(HEALTH):
   if pid not in ids:HEALTH.pop(pid)

def pause_capable(p):
 return p.get('protocol') in ('flashforge','moonraker','octoprint') or supports(p.get('protocol')) and bool(p.get('connectorCapabilities',{}).get('pause'))
