"""Imaquina Print: panel local, datos SQLite y adaptadores LAN. Python 3.11+."""
import math
import asyncio, concurrent.futures, sys, re, hmac, ipaddress, json, os, secrets, socket, sqlite3, threading, time, urllib.request, urllib.parse, urllib.error, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
import fresh_start
BASE=Path(__file__).resolve().parent
DATA=Path(os.environ.get('IMAQUINA_DATA_DIR') or (str(Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'ImaquinaPrint'/'datos') if os.name=='nt' else str(BASE/'datos'))); DATA.mkdir(parents=True,exist_ok=True)
fresh_start.initialize(DATA)
DB=DATA/'taller.sqlite3'
LOCK=threading.RLock()
DEFAULTS=[]
STATES={'queued','printing','paused','completed','failed'}
RAW_TELEMETRY={}; READINGS={}; CLIENTS={}; POLL_LOCKS={}; FILE_META={}; FILE_TASKS={}; READ_FAILURES={}
CONTROL_SENT={};EVENT=threading.Condition(); REVISION=0
def notify():
 global REVISION
 with EVENT:
  REVISION+=1;EVENT.notify_all()
import connection_setup, fresh_start
import creator_support,vision_regions
import monitoring, camera, calibration, vision, ff_materials, auto_gcode, slicer_capture, slicer_cache
TOKEN=secrets.token_urlsafe(32)
LOOP=asyncio.new_event_loop()
def connect():
 c=sqlite3.connect(DB);c.execute('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT NOT NULL,data TEXT NOT NULL)');return c
with connect(): pass
def records():
 with LOCK,connect() as c:return [(a,b,json.loads(d)) for a,b,d in c.execute('SELECT id,kind,data FROM records')]
def printers():
 with LOCK,connect() as c:saved={i:json.loads(d) for i,d in c.execute("SELECT id,data FROM records WHERE kind='printer'")}
 return [dict(p,**saved.get(p['id'],{})) for p in DEFAULTS]+[d for i,d in saved.items() if i not in {p['id'] for p in DEFAULTS}]
def printer(pid):
 return next((p for p in printers() if p['id']==pid),None)
def write(c,kind,p):
 c.execute('INSERT INTO records(id,kind,data) VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data',(p['id'],kind,json.dumps(p)))
def validate_job(p):
 if not isinstance(p,dict) or p.get('printer') not in {x['id'] for x in printers()} or p.get('status') not in STATES or not isinstance(p.get('name'),str) or not p['name'].strip() or len(p['name'])>160:raise ValueError('Revisa nombre, impresora y estado')
 import math
 for k in ['grams','hours','priceKg','rateHour','progress']:
  if not isinstance(p.get(k),(int,float)) or isinstance(p[k],bool) or not math.isfinite(p[k]) or not 0<=p[k]<=100000:raise ValueError('Revisa los valores numéricos')
 if p['progress']>100:raise ValueError('El progreso debe estar entre 0 y 100')
 import re
 if not isinstance(p.get('id'),str) or not re.fullmatch(r'[-a-zA-Z0-9]{1,100}',p['id']) or p['id'] in {x['id'] for x in printers()}:raise ValueError('Identificador no válido')
 from datetime import datetime
 for k in ['created','started','finished']:
  if p.get(k):
   try:datetime.fromisoformat(p[k].replace('Z','+00:00'))
   except Exception:raise ValueError('Fecha no válida')
 p=dict(p);p['material']=str(p.get('material',''))[:80];p['notes']=str(p.get('notes',''))[:1000];p['created']=str(p.get('created') or time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()));return p
def check_active(jobs):
 seen=set()
 for j in jobs:
  if j['status'] in ('printing','paused'):
   if j['printer'] in seen:raise ValueError('Ya hay un trabajo activo en esa impresora')
   seen.add(j['printer'])
def valid_ip(value):
 try:a=ipaddress.ip_address(value)
 except ValueError:raise ValueError('Introduce una dirección IPv4 de tu red local')
 if a.version!=4 or not (a.is_loopback or any(a in n for n in [ipaddress.ip_network('10.0.0.0/8'),ipaddress.ip_network('172.16.0.0/12'),ipaddress.ip_network('192.168.0.0/16')])):raise ValueError('Solo se permiten direcciones de la red local')
 return str(a)
def state_payload():
 with LOCK,connect() as conn:
  rows=records()
  for _,kind,run in rows:
   if kind=='run':
    before=json.dumps(run,sort_keys=True);ff_materials.quarantine(run)
    if json.dumps(run,sort_keys=True)!=before:write(conn,'run',run)
   if kind=='run' and not run.get('creatorAccountingVersion') and run.get('unassignedMeters',0)>0 and len(monitoring.used_slots(run))==1:
    monitoring.resolve_unassigned(run);write(conn,'run',run)
  profiles=calibration.profiles(__import__(__name__),conn)
  saved={i:d for i,k,d in rows if k=='printer'}
  fleet=[dict(p,**saved.get(p['id'],{})) for p in DEFAULTS]+[d for i,d in saved.items() if i not in {p['id'] for p in DEFAULTS}]
  import fleet_protocol
  protocol_reports=fleet_protocol.audit(__import__(__name__),fleet,conn)
  protocol_assets=fleet_protocol.integrity(BASE)
  return dict(machineProfiles=__import__('machine_registry').snapshot(fleet,READINGS),connectorHealth=__import__('fleet_runtime').snapshot(fleet),release=__import__('release_info').runtime(),preferences=__import__('app_preferences').load(DATA),supervisor=__import__('supervisor').snapshot(__import__(__name__),fleet,rows),networkRecovery=__import__('network_recovery').snapshot(fleet),connectionAssistant=__import__('connection_assistant').snapshot(fleet,READINGS),fanControls={p['id']:__import__('fan_control').capabilities(p,READINGS.get(p['id'],{})) for p in fleet},thermalControls={p['id']:__import__('temperature_control').capabilities(p,READINGS.get(p['id'],{})) for p in fleet},fleetProtocols=protocol_reports,fleetProtocolAssets=protocol_assets,lanReception=__import__('lan_reception').status(__import__(__name__)),flashStudioTransfers={p['id']:__import__('flashstudio_relay').status(__import__(__name__),p) for p in fleet if p.get('protocol')=='flashforge'},creatorCapture=__import__('creator_gcode').snapshot(),machineNotices=creator_support.view_records(rows),visionZones={p['id']:vision_regions.settings(__import__(__name__),p,vision.current_job(__import__(__name__),p['id'])) for p in fleet if p.get('camera') or p.get('protocol')=='flashforge'},printerCatalog=connection_setup.CATALOG,mode='local',liveTransport='events',serverTime=int(time.time()*1000),printers=[{k:v for k,v in p.items() if k not in ('code','apiKey','detectorToken','connectionRoutes')} for p in fleet],jobs=[d for i,k,d in rows if k=='job'],readings=__import__('live_speed').decorate(READINGS,fleet),runs=[calibration.decorate(d,profiles) for i,k,d in rows if k=='run'],calibrationProfiles=profiles,readOnly=False,allowedControls=['pause','resume','set-temperature','set-fan'],vision=vision.snapshot(),modelImport=dict(auto_gcode.STATUS),slicerCapture=slicer_capture.snapshot(),slicerCache=dict(slicer_cache.STATS,matches=dict(slicer_cache.MATCH_REPORT),readerVersion='2.1.9'),models={d['printer']:dict(d,activeBinding=(d.get('jobId')==vision.current_job(__import__(__name__),d['printer']) and d.get('jobFilename')==READINGS.get(d['printer'],{}).get('filename'))) for i,k,d in rows if k=='gcode'})
def phone_info(port):
 addresses=[]
 targets=[p['ip'] for p in printers() if p.get('ip')]+['192.168.1.1']
 for target in targets:
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.connect((target,80));address=sock.getsockname()[0]
   if valid_ip(address) and not address.startswith('127.') and address not in addresses:addresses.append(address)
  except (OSError,ValueError):pass
 if not addresses:
  try:
   for entry in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
    address=entry[4][0]
    try:valid_ip(address)
    except ValueError:continue
    if not address.startswith('127.') and address not in addresses:addresses.append(address)
  except OSError:pass
 return dict(urls=[f'http://{address}:{port}/?access={TOKEN}' for address in addresses],available=bool(addresses))
def desktop_token():
 path=DATA/'acceso-local.key'
 try:
  value=path.read_text().strip()
  if len(value)>=40 and all(c.isalnum() or c in '-_' for c in value):return value
 except FileNotFoundError:pass
 value=secrets.token_urlsafe(32)
 # File is private to this Windows user; never exported in job backups.
 with path.open('w') as file:file.write(value)
 try:path.chmod(0o600)
 except OSError:pass
 return value
def http_json(url,key='',method='GET',payload=None,timeout=7):
 headers={'X-Api-Key':key} if key else {}
 if payload is not None:headers['Content-Type']='application/json'
 req=urllib.request.Request(url,data=json.dumps(payload).encode() if payload is not None else None,headers=headers,method=method)
 with local_opener().open(req,timeout=timeout) as r:
  body=r.read(2000000);return json.loads(body) if body else {}
def local_opener():
 class NoRedirect(urllib.request.HTTPRedirectHandler):
  def redirect_request(self,*args):return None
 return urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
def moon_sync(p):
 return __import__('moonraker_transport').read(__import__(__name__),p)
def octo_sync(p):
 base=f"http://{p['ip']}:{p['port']}";key=p.get('apiKey','')
 info=http_json(base+'/api/printer',key);job=http_json(base+'/api/job',key);flags=info.get('state',{}).get('flags',{});temps=info.get('temperature',{});pr=job.get('progress',{}) or {};file=job.get('job',{}).get('file',{}) or {}
 status='printing' if flags.get('printing') else 'paused' if flags.get('paused') else 'error' if flags.get('error') else 'idle' if flags.get('operational') else 'offline'
 creator_support.capture_notices(__import__(__name__),p,dict(status=status,state=info.get('state',{}),messages=job.get('messages',[]),error=job.get('error','')))
 return dict(thermals=[dict(name='Cabezal T'+k[4:],actual=v.get('actual'),target=v.get('target'),power=None) for k,v in temps.items() if re.fullmatch(r'tool[0-9]+',k)]+[dict(name='Cama',actual=temps.get('bed',{}).get('actual'),target=temps.get('bed',{}).get('target'),power=None)],ok=True,status=status,progress=pr.get('completion'),nozzle=temps.get('tool0',{}).get('actual'),bed=temps.get('bed',{}).get('actual'),filename=file.get('path') or file.get('name',''),remaining=pr.get('printTimeLeft'),elapsed=pr.get('printTime'),fileOrigin=file.get('origin'))
def normalized_color(value):
 value=str(value or '').strip().lstrip('#')
 if value.lower().startswith('0x'):value=value[2:]
 if len(value)==8:value=value[-6:]
 return '#'+value.upper() if re.fullmatch('[A-Fa-f0-9]{6}',value) else None
def remember_slots(p,d):
 slots=[]
 for raw in d.get('slots',[]):
  item=dict(raw);item['color']=normalized_color(item.get('color'))
  if item['color'] or item.get('material'):slots.append(item)
 d['slots']=slots
 if not slots:return
 # Persist confirmed machine palette independently from manually assigned spool weights.
 with LOCK,connect() as c:
  updated=dict(printer(p['id']));old=updated.get('observedSlots',[])
  merged={v['slot']:v for v in old};merged.update({v['slot']:v for v in slots});palette=list(merged.values())
  if palette!=old or time.time()*1000-updated.get('slotsConfirmedAt',0)>60000:
   updated['observedSlots']=palette;updated['slotsConfirmedAt']=d['timestamp'];write(c,'printer',updated)
def gcode_info(pid):
 return next((d for _,k,d in records() if k=='gcode' and d.get('printer')==pid),None)
def valid_gcode(text,limit=15000000):
 if isinstance(text,str) and len(text)>100000000:return __import__('large_gcode').validate_text(text,limit)
 if not isinstance(text,str) or not 0<len(text.encode('utf-8'))<=limit or '\x00' in text:raise ValueError('Usa G-code de texto de hasta '+str(limit//1000000)+' MB')
 if re.search(r'^\s*(G0?[0123]|M82|M83|G90|G91)\b',text,re.M|re.I) is None:raise ValueError('No se reconoció G-code de texto')
def save_gcode(pid,name,text,expected_job=None):
 if isinstance(text,str) and len(text)>100000000:return __import__('large_gcode').save_text(__import__(__name__),pid,name,text,expected_job)
 if expected_job and vision.current_job(__import__(__name__),pid)!=expected_job:raise ValueError('El trabajo cambió; no se vinculó el archivo')
 valid_gcode(text,100000000);name=str(name).replace('\\','/').split('/')[-1][:200]
 if not name.lower().endswith(('.gcode','.gco','.gc')):raise ValueError('Selecciona un archivo .gcode, .gco o .gc de texto')
 folder=DATA/'modelos';folder.mkdir(exist_ok=True);path=folder/(pid+'.gcode');temp=path.with_suffix('.tmp');temp.write_text(text,encoding='utf-8');temp.replace(path)
 with LOCK,connect() as c:write(c,'gcode',dict(id='gcode-'+pid,printer=pid,name=name,size=path.stat().st_size,updated=int(time.time()*1000),jobId=expected_job or vision.current_job(__import__(__name__),pid),jobFilename=(READINGS.get(pid,{}).get('filename','') if READINGS.get(pid,{}).get('ok') and READINGS.get(pid,{}).get('status') in ('printing','paused','heating') and time.time()*1000-READINGS.get(pid,{}).get('timestamp',0)<15000 else '')))
 notify()
def fetch_job_gcode(p,expected_job=None):
 if p.get('protocol')!='creality' and __import__('fleet_runtime').supports(p.get('protocol')):
  return __import__('fleet_runtime').module(p['protocol']).fetch(__import__(__name__),p,expected_job)
 if p.get('protocol')=='creality':
  from creality_monitor import fetch
  return fetch(__import__(__name__),p,expected_job)
 r=READINGS.get(p['id'],{});name=r.get('filename')
 if not r.get('ok') or not name:raise ValueError('La impresora no reporta el nombre del trabajo')
 if not name.lower().endswith(('.gcode','.gco','.gc')):raise ValueError('Este archivo no es G-code de texto. Carga el G-code exportado por tu laminador')
 if '..' in name.split('/') or name.startswith('/'):raise ValueError('Ruta de archivo no válida')
 base=f"http://{p['ip']}:{p['port']}"
 if p['protocol']=='moonraker':url=base+'/server/files/gcodes/'+urllib.parse.quote(name,safe='/')
 elif p['protocol']=='octoprint' and r.get('fileOrigin')=='local':url=base+'/downloads/files/local/'+urllib.parse.quote(name,safe='/')
 else:raise ValueError('Descarga directa disponible para Moonraker y OctoPrint local. Carga el G-code desde el laminador para este equipo')
 req=urllib.request.Request(url,headers={'X-Api-Key':p.get('apiKey','')})
 with local_opener().open(req,timeout=15) as response:data=response.read(__import__('gcode_limits').MAX_GCODE_BYTES+1)
 if len(data)>__import__('gcode_limits').MAX_GCODE_BYTES:raise ValueError('El archivo supera 512 MB')
 try:text=data.decode('utf-8-sig')
 except UnicodeDecodeError:raise ValueError('El archivo es binario; exporta G-code de texto')
 save_gcode(p['id'],name,text,expected_job=expected_job)
def creality_sync(p):
 from creality_monitor import read
 result,raw=read(p)
 if result.get('status')=='complete':result=dict(result,status='completed')
 notices=dict(raw,status=result['status'])
 err=raw.get('err')
 if type(err) in (int,str) and str(err).strip() not in ('','0'):notices.setdefault('errorCode',err)
 creator_support.capture_notices(__import__(__name__),p,notices)
 return result
async def ff_client(p):
 if __import__('flashforge_cloud').active(p):return __import__('flashforge_cloud').CloudClient(__import__(__name__),p)
 from flashforge import FlashForgeClient, FiveMClientConnectionOptions
 if not p.get('serial') or not p.get('code'):raise ValueError('Falta número de serie o código de acceso LAN')
 if p['id'] not in CLIENTS:
  cl=FlashForgeClient(p['ip'],p['serial'],p['code'],options=FiveMClientConnectionOptions(http_port=p['port'],http_only=True));CLIENTS[p['id']]=cl
  # /detail both authenticates and reads state. initialize() would request it
  # once, then ff_read() again, discarding the first answer if the second stalls.
 return CLIENTS[p['id']]
async def ff_read(p):
 cl=await ff_client(p);raw=None;raw_payload=None
 if hasattr(cl,'info'):
  from flashforge.api.controls.info import MachineInfoParser, DetailResponse
  from flashforge.api.network.utils import NetworkUtils
  # Use one fresh, direct LAN request. Windows proxies and a retained SDK
  # HTTP session must not route or stall printer state reads.
  if __import__('flashforge_cloud').active(p):raw_payload=await asyncio.to_thread(__import__('flashforge_cloud').detail,__import__(__name__),p)
  else:raw_payload=await asyncio.to_thread(http_json,f"http://{p['ip']}:{p['port']}/detail",'', 'POST',dict(serialNumber=p['serial'],checkCode=p['code']))
  if isinstance(raw_payload,dict):
   RAW_TELEMETRY[p['id']]=dict(timestamp=int(time.time()*1000),payload=creator_support.diagnostic_fields(raw_payload,p))
   if raw_payload.get('code')!=0:creator_support.capture_notices(__import__(__name__),p,raw_payload)
  if isinstance(raw_payload,dict) and raw_payload.get('code') not in (0,'0',None):
   raise ValueError(__import__('network_access').flashforge_response(raw_payload))
  try:response=DetailResponse(**raw_payload) if isinstance(raw_payload,dict) else None
  except Exception:
   if isinstance(raw_payload,dict):creator_support.capture_notices(__import__(__name__),p,raw_payload)
   raise ValueError('La respuesta /detail no se pudo interpretar; consulta el diagnóstico sin claves de acceso')
  if not response:raise ValueError('El servicio /detail no devolvió datos; revisa conexión LAN y acceso')
  if not NetworkUtils.is_ok(response):raise ValueError('La impresora rechazó /detail; revisa serie y código LAN')
  raw=response.detail
  try:s=MachineInfoParser.from_detail(raw)
  except Exception:
   creator_support.capture_notices(__import__(__name__),p,raw_payload);raise ValueError('No se pudo interpretar la telemetría nativa; sus campos están disponibles en el diagnóstico')
  if s and hasattr(cl,'cache_details'):cl.cache_details(s)
 else:s=await cl.get_printer_status()
 if not s:raise ValueError('FlashForge no devolvió estado')
 status=getattr(s.machine_state,'value',str(s.machine_state)).lower();status={'ready':'idle','finished':'completed','pausing':'paused','pause':'paused','busy':'unknown'}.get(status,status)
 if isinstance(raw_payload,dict):creator_support.capture_notices(__import__(__name__),p,dict(raw_payload,status=status))
 elif isinstance(raw,dict):creator_support.capture_notices(__import__(__name__),p,dict(raw,status=status))
 station=getattr(s,'matl_station_info',None)
 palette=[dict(slot=t.slot_id,color=ff_materials.color(t.material_color),material=t.material_name,present=t.has_filament) for t in getattr(station,'slot_infos',[]) if 1<=t.slot_id<=4]
 extras={}
 for field,value in (getattr(raw,'model_extra',None) or {}).items():
  if re.search(r'(active|current|selected).*(nozzle|head|extruder|tool)|(nozzle|head|extruder|tool).*(active|current|selected)',field,re.I) and not re.search(r'code|serial|token|auth|password',field,re.I) and len(field)<=80:
   if isinstance(value,(int,float)) and monitoring.number(value) is not None:extras[field]=value
 planned=[];tool_count=None;filename=s.print_file_name
 if filename and status in ('printing','paused','heating','completed') and hasattr(cl,'files'):
  key=(p['id'],filename);cache=FILE_META.get(key)
  planned=cache[1] if cache else [];tool_count=cache[2] if cache and len(cache)>2 else None
  if (not cache or time.time()-cache[0]>60) and (p['id'] not in FILE_TASKS or FILE_TASKS[p['id']].done()):
   FILE_TASKS[p['id']]=asyncio.create_task(ff_metadata(p,filename))
 reading=dict(thermals=[dict(name='Cabezal T'+str(i),actual=t.current,target=getattr(t,'set',None),power=None) for i,t in enumerate(s.tool_temps)]+[dict(name='Cama',actual=s.print_bed.current,target=getattr(s.print_bed,'set',None),power=None)]+([dict(name='Cámara térmica',actual=getattr(raw,'chamber_temp',None),target=getattr(raw,'chamber_target_temp',None),power=None)] if getattr(raw,'chamber_temp',None) is not None else []),nozzleCount=getattr(s,'nozzle_count',None),speed=getattr(raw,'current_print_speed',None),ok=True,status=status,progress=s.print_progress_int,nozzle=s.extruder.current,bed=s.print_bed.current,tools=[t.current for t in s.tool_temps],filename=filename,remaining=float(s.estimated_time) if s.estimated_time else None,layer=getattr(raw,'print_layer',None),layers=getattr(raw,'target_print_layer',None),elapsed=getattr(raw,'print_duration',None),cumulativeMeters=getattr(raw,'cumulative_filament',None),slots=palette,reportedSlot=getattr(station,'current_slot',0) or None,activeSlot=None,activeSlotSource='unverified-configured-selector',nativeMaterialState=ff_materials.evidence(raw_payload.get('detail',{}) if isinstance(raw_payload,dict) else raw,station),cameraReported=getattr(s,'camera_stream_url',''),planned=planned,plannedToolCount=tool_count,machineModel=getattr(s,'model','') or p.get('brand',''),activeTool=0 if getattr(s,'nozzle_count',None)==1 and status in ('printing','paused','heating') else None,activeToolSource='single-nozzle-model' if getattr(s,'nozzle_count',None)==1 else 'not-reported',perSlotConsumptionReported=False,extraTelemetry=extras)
 reading.update(ff_materials.reported_selection(raw_payload.get('detail',{}) if isinstance(raw_payload,dict) else {},palette,status))
 creator_support.read_progress(p,reading,raw_payload.get('detail',{}) if isinstance(raw_payload,dict) else {})
 __import__('creator_checks').read_speed(p,reading,raw_payload.get('detail',{}) if isinstance(raw_payload,dict) else {})
 creator_support.consumption_evidence(p,reading)
 reading['nativeNotices']=creator_support.diagnostic_fields(raw_payload if isinstance(raw_payload,dict) else {},p)
 ff_materials.capture(p['id'],reading);return reading
async def ff_metadata(p,filename):
 # Optional file metadata never blocks delivery of live /detail, colors or slots.
 # Serialize on the same printer lock; limit it to one small query per minute.
 async with POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  latest=printer(p['id'])
  if not latest or latest.get('ip')!=p.get('ip'):return
  key=(p['id'],filename);old=FILE_META.get(key)
  try:
   cl=await ff_client(p);entries=await asyncio.wait_for(cl.files.get_recent_file_list(),2)
   meta=next((m for m in entries if m.gcode_file_name.replace('\\','/').split('/')[-1]==filename.replace('\\','/').split('/')[-1]),None)
   planned=[dict(slot=t.slot_id,tool=t.tool_id,grams=t.filament_weight,color=t.material_color,material=t.material_name) for t in (getattr(meta,'gcode_tool_datas',None) or [])]
   FILE_META[key]=(time.time(),planned,getattr(meta,'gcode_tool_cnt',None))
  except Exception:FILE_META[key]=(time.time(),old[1] if old else [],old[2] if old and len(old)>2 else None)

async def read_one(p):
 if not p.get('ip') and not (p.get('protocol')=='flashforge' and __import__('flashforge_cloud').linked(__import__(__name__))):return None
 lock=POLL_LOCKS.setdefault(p['id'],asyncio.Lock())
 async with lock:
  try:
   if p['protocol']=='flashforge':d=await asyncio.wait_for(__import__('flashforge_cloud').read(__import__(__name__),p,ff_read),45 if __import__('flashforge_cloud').linked(__import__(__name__)) else 12)
   elif p['protocol']=='moonraker':d=await asyncio.to_thread(moon_sync,p)
   elif p['protocol']=='octoprint':d=await asyncio.to_thread(octo_sync,p)
   elif p['protocol']=='manual':return None
   elif p['protocol']!='creality' and __import__('fleet_runtime').supports(p['protocol']):d=await asyncio.to_thread(__import__('fleet_runtime').read,p)
   else:d=await asyncio.to_thread(creality_sync,p)
   READ_FAILURES[p['id']]=0;d['timestamp']=int(time.time()*1000)
   if not printer(p['id']):return None
   remember_slots(p,d);READINGS[p['id']]=d
   if __import__('fleet_runtime').supports(p.get('protocol')):__import__('fleet_runtime').record(p,'communicating' if d.get('status')!='unknown' else 'communicating-partial',lastSuccess=d['timestamp'],capabilities=p.get('connectorCapabilities',{}))
   monitoring.track(__import__(__name__),p,d);notify()
   return d
  except Exception as e:
   # Never expose raw exception strings that may contain credentials or request headers.
   category='timeout' if isinstance(e,(TimeoutError,asyncio.TimeoutError)) else 'connection' if isinstance(e,(ConnectionError,OSError)) else 'invalid-state' if isinstance(e,(AttributeError,TypeError)) else 'adapter'
   err=str(e) if isinstance(e,ValueError) else {'timeout':'La consulta de datos superó el tiempo de espera.','connection':'No se pudo comunicar con el servicio de datos.','invalid-state':'La respuesta de la impresora no pudo interpretarse.'}.get(category,'Falló la lectura del adaptador de datos.')
   previous=READINGS.get(p['id'],{});last_success=previous.get('timestamp') if previous.get('ok') else previous.get('lastSuccess')
   d=dict(ok=False,error=err,timestamp=int(time.time()*1000),lastSuccess=last_success,errorCode=category,operation='detail' if p.get('protocol')=='flashforge' else 'state');READINGS[p['id']]=d;notify()
   READ_FAILURES[p['id']]=READ_FAILURES.get(p['id'],0)+1
   cl=CLIENTS.pop(p['id'],None) if category!='timeout' or READ_FAILURES[p['id']]>=3 else None
   if cl:
    try:await cl.dispose()
    except Exception:pass
   return d
async def poll_printer(pid):
 failures=0
 while True:
  p=printer(pid)
  if not p:return
  if p.get('ip') and p.get('protocol')!='manual':
   await read_one(p)
   ok=READINGS.get(pid,{}).get('ok');failures=0 if ok else min(failures+1,4)
   import network_recovery
   if ok:await network_recovery.observe(__import__(__name__),p)
   elif await network_recovery.recover(__import__(__name__),p,failures):continue
   delay=max(3 if p['protocol']=='flashforge' else 1,float(p.get('refreshSeconds',3))) if ok else min(30,5*2**(failures-1))
  else:delay=2
  await asyncio.sleep(delay)
async def poll():
 tasks={}
 while True:
  __import__('fleet_runtime').cleanup(printers())
  for p in printers():
   if p['id'] not in tasks or tasks[p['id']].done():tasks[p['id']]=asyncio.create_task(poll_printer(p['id']))
  await asyncio.sleep(1)
async def control(p,command,expected_job=None,automatic=False):
 if p.get('protocol')!='creality' and __import__('fleet_runtime').supports(p.get('protocol')):
  return await __import__('fleet_runtime').control(__import__(__name__),p,command,expected_job,automatic)
 if command not in ('pause','resume'):raise ValueError('Solo se permite pausar o reanudar; nunca cancelar')
 if p.get('protocol') not in ('flashforge','moonraker','octoprint'):raise ValueError('Este adaptador todavía no admite pausa y reanudación verificadas')
 async with POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  if automatic:
   latest=printer(p['id'])
   if command!='pause' or not latest or not latest.get('visionEnabled') or latest.get('ip')!=p.get('ip'):raise ValueError('La detección se deshabilitó o la conexión cambió; no se envió la orden')
  reading=READINGS.get(p['id'],{})
  if not reading.get('ok') or time.time()-reading.get('timestamp',0)/1000>15:raise ValueError('No hay datos recientes: no se envió la orden')
  if expected_job and vision.current_job(__import__(__name__),p['id'])!=expected_job:raise ValueError('El trabajo cambió: no se envió la orden')
  if time.monotonic()-CONTROL_SENT.get(p['id'],0)<5:raise ValueError('Hay una solicitud reciente; espera la lectura de estado')
  required='printing' if command=='pause' else 'paused'
  if reading.get('status')!=required:raise ValueError('La impresora no está imprimiendo' if command=='pause' else 'La impresora no está pausada')
  if p['protocol']=='flashforge':
   cl=await ff_client(p)
   accepted=await asyncio.wait_for(cl.job_control.pause_print_job() if command=='pause' else cl.job_control.resume_print_job(),8)
   if not accepted:raise ValueError('La impresora no aceptó la solicitud')
  elif p['protocol']=='moonraker':await asyncio.to_thread(http_json,f"http://{p['ip']}:{p['port']}/printer/print/{command}",p.get('apiKey',''),'POST')
  else:await asyncio.to_thread(http_json,f"http://{p['ip']}:{p['port']}/api/job",p.get('apiKey',''),'POST',{'command':'pause','action':command})
  CONTROL_SENT[p['id']]=time.monotonic()
 notify()
 return {'ok':True,'message':'Solicitud enviada; esperando confirmación de estado de la impresora'}

async def cancel_print_job(p,expected_job,confirmed=False):
 if p.get('protocol')=='moonraker':return await __import__('moonraker_transport').cancel(__import__(__name__),p,expected_job,confirmed)
 # Separate manual operation: approved automatic pause path remains unchanged.
 if confirmed is not True or not expected_job:raise ValueError('Confirma la cancelación del trabajo activo')
 if p.get('protocol')!='flashforge':raise ValueError('Cancelación disponible para FlashForge')
 async with POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  latest=printer(p['id']);reading=READINGS.get(p['id'],{})
  if not latest or any(latest.get(k)!=p.get(k) for k in ('ip','port','serial','code','protocol')):raise ValueError('La conexión cambió; no se envió la orden')
  if not reading.get('ok') or time.time()-reading.get('timestamp',0)/1000>15:raise ValueError('No hay datos recientes; no se envió la orden')
  if vision.current_job(__import__(__name__),p['id'])!=expected_job:raise ValueError('El trabajo cambió; no se envió la orden')
  if reading.get('status') not in ('printing','paused'):raise ValueError('No hay un trabajo imprimiendo o pausado')
  if time.monotonic()-CONTROL_SENT.get(p['id'],0)<5:raise ValueError('Hay una solicitud reciente; espera la lectura de estado')
  cl=await ff_client(latest)
  if not await asyncio.wait_for(cl.job_control.cancel_print_job(),8):raise ValueError('La impresora no aceptó la cancelación')
  CONTROL_SENT[p['id']]=time.monotonic()
 notify()
 return {'ok':True,'message':'Cancelación solicitada; esperando confirmación de la impresora'}

async def delete_printer(pid):
 task=FILE_TASKS.pop(pid,None)
 if task and not task.done():task.cancel()
 async with POLL_LOCKS.setdefault(pid,asyncio.Lock()):
  with LOCK,connect() as c:
   for rid,kind,data in records():
    if (rid==pid and kind=='printer') or rid=='monitor-'+pid or data.get('printer')==pid:c.execute('DELETE FROM records WHERE id=?',(rid,))
   calibration.rebuild(__import__(__name__),c)
  cl=CLIENTS.pop(pid,None)
  if cl:
   try:await cl.dispose()
   except Exception:pass
  READINGS.pop(pid,None);READ_FAILURES.pop(pid,None);CONTROL_SENT.pop(pid,None)
  vision.STATUS.pop(pid,None);vision.INCIDENTS.pop(pid,None);auto_gcode.STATUS.pop(pid,None)
  for key in list(FILE_META):
   if isinstance(key,tuple) and key[0] in (pid,'objects') and pid in key:FILE_META.pop(key,None)
  ff_materials.HISTORY.pop(pid,None);camera.stop(pid)
 notify();return {'ok':True,'message':'Impresora y sus registros eliminados. No se envió ninguna orden al equipo.'}

async def reset_client(pid):
 task=FILE_TASKS.pop(pid,None)
 if task and not task.done():task.cancel()
 async with POLL_LOCKS.setdefault(pid,asyncio.Lock()):
  cl=CLIENTS.pop(pid,None)
  if cl:await cl.dispose()
  READINGS.pop(pid,None)
def loop_thread():
 asyncio.set_event_loop(LOOP);LOOP.create_task(__import__('connection_assistant').worker(__import__(__name__)));LOOP.create_task(__import__('lan_reception').worker(__import__(__name__)));LOOP.create_task(__import__('flashstudio_relay').worker(__import__(__name__)));LOOP.create_task(poll());LOOP.create_task(__import__('supervisor').worker(__import__(__name__)));LOOP.create_task(slicer_cache.worker(__import__(__name__)));LOOP.create_task(auto_gcode.worker(__import__(__name__)));LOOP.create_task(vision.worker(__import__(__name__)));LOOP.create_task(__import__('layer_runner').worker(__import__(__name__)));LOOP.create_task(__import__('part_motion').worker(__import__(__name__)));LOOP.create_task(__import__('failure_watch').worker(__import__(__name__)));LOOP.create_task(__import__('video_recording').worker(__import__(__name__)));LOOP.run_forever()
def run_async(coro):return asyncio.run_coroutine_threadsafe(coro,LOOP).result(timeout=35)
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send_json(self,p,status=200):
  b=json.dumps(p).encode();self.send_response(status);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def authorized(self):
  from http.cookies import SimpleCookie
  try:c=SimpleCookie(self.headers.get('Cookie',''));value=c.get('imaquina_access');return value is not None and hmac.compare_digest(value.value,TOKEN)
  except Exception:return False
 def do_GET(self):
  u=urllib.parse.urlsplit(self.path);q=urllib.parse.parse_qs(u.query)
  if u.path=='/api/vision-frame':
   frame=vision.frame(q.get('token',[''])[0])
   if frame is None:self.send_json({'error':'Imagen caducada'},404);return
   self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(frame)));self.end_headers();self.wfile.write(frame);return
  if u.path=='/' and hmac.compare_digest(q.get('access',[''])[0],TOKEN):
   self.send_response(303);self.send_header('Location','/');self.send_header('Set-Cookie',f'imaquina_access={TOKEN}; HttpOnly; SameSite=Strict; Path=/');self.send_header('Referrer-Policy','no-referrer');self.send_header('Cache-Control','no-store');self.end_headers();return
  if not self.authorized():
   b='<html lang="es"><meta charset="utf-8"><title>Imaquina</title><body style="background:#101419;color:white;font:18px system-ui;padding:40px"><h1>Imaquina Print</h1><p>Abre el enlace completo que aparece en la ventana de Windows para entrar a tu taller.</p></body></html>'.encode();self.send_response(401);self.send_header('Content-Type','text/html; charset=utf-8');self.end_headers();self.wfile.write(b);return
  if u.path in ('/api/videos','/api/video-download','/api/video-folders'):
   try:__import__('video_recording').get(__import__(__name__),self,u,q)
   except (ValueError,OSError):self.send_json({'error':'Video no disponible'},400)
   return
  if u.path=='/api/alert-capture':
   import base64
   pid=q.get('id',[''])[0];iid=q.get('incident',[''])[0]
   entry=vision.snapshot().get(pid,{})
   alert=entry.get('incident') or {}
   capture=alert.get('capture')
   if alert.get('id')!=iid or not isinstance(capture,str) or not capture.startswith('data:image/jpeg;base64,'):
    self.send_json({'error':'La captura ya no está disponible'},404);return
   try:data=base64.b64decode(capture.split(',',1)[1],validate=True)
   except ValueError:self.send_json({'error':'Captura no válida'},404);return
   filename='captura-alerta-'+re.sub(r'[^a-zA-Z0-9_-]','',iid)[:80]+'.jpg'
   self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('Content-Disposition','attachment; filename="'+filename+'"');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);return
  if u.path=='/api/motion-live':
   __import__('moonraker_motion').serve(self,__import__(__name__));return
  if u.path=='/api/events':
   self.send_response(200);self.send_header('Content-Type','text/event-stream');self.send_header('Cache-Control','no-cache');self.send_header('Connection','keep-alive');self.end_headers();last=-1
   try:
    while True:
     with EVENT:
      if last==REVISION:EVENT.wait(timeout=5)
      changed=last!=REVISION;last=REVISION
     if changed:
      data=state_payload();data['phoneAccess']=self.client_address[0]=='127.0.0.1' and self.server.server_address[0]=='0.0.0.0'
      self.wfile.write(('event: state\ndata: '+json.dumps(data)+'\n\n').encode())
     else:self.wfile.write(b'event: heartbeat\ndata: {}\n\n')
     self.wfile.flush();time.sleep(.75)
   except (BrokenPipeError,ConnectionResetError,TimeoutError):pass
   return
  if u.path=='/api/material-observations':
   pid=q.get('id',[''])[0]
   if not printer(pid):self.send_json({'error':'Impresora no válida'},404);return
   self.send_json({'observations':ff_materials.history(pid)});return
  if u.path=='/api/version':
   self.send_json(__import__('release_info').runtime());return
  if u.path=='/api/camera-notices-diagnostic':
   p=printer(q.get('id',[''])[0])
   if not p:self.send_json({'error':'Impresora no válida'},404);return
   h=camera.hub(dict(p,cameraReported=READINGS.get(p['id'],{}).get('cameraReported','')))
   import layer_inspection
   try:surface=creator_support.diagnostic_fields(json.loads(q.get('surface',['{}'])[0]),p)
   except (ValueError,TypeError):surface={}
   content=json.dumps(dict(version=__import__('release_info').VERSION,runtime=__import__('release_info').runtime(),printerId=p['id'],model=p.get('model'),rawTelemetry=RAW_TELEMETRY.get(p['id'],{}),visionCheck=next((d for _,k,d in records() if k=='vision-check' and d.get('printer')==p['id']),{}),visionState=creator_support.diagnostic_fields(vision.STATUS.get(p['id'],{}),p),currentFileRequest=__import__('current_file').STATUS.get(p['id'],{}),fileRecovery=__import__('creator_gcode').snapshot().get(p['id'],{}),lanReception=__import__('lan_reception').status(__import__(__name__)),inspectionHistory=next((d for _,k,d in records() if k=='vision-inspection' and d.get('printer')==p['id']),{}),surface=surface,detectorInferenceMs=__import__('native_detector').DETECTOR.last_ms,camera=camera.diagnostics(h),reading=creator_support.diagnostic_fields(READINGS.get(p['id'],{}),p),notices=creator_support.view_records(records()).get(p['id'],{}),inspection={k:v for k,v in layer_inspection.STATUS.get(p['id'],{}).items() if k not in ('capture','reference')}),ensure_ascii=False,indent=2).encode()
   self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Disposition','attachment; filename="diagnostico-camara-avisos.json"');self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(content);return
  if u.path=='/api/slicer-capture':
   current_previews=__import__('creator_thumbnails').diagnostics(__import__(__name__)) if q.get('preview',['0'])[0]=='1' else {}
   self.send_json(dict(slicer_capture.snapshot(),lanReception=__import__('lan_reception').status(__import__(__name__)),speedReadings=__import__('live_speed').decorate(READINGS,printers()),flashStudioTransfers={p['id']:__import__('flashstudio_relay').status(__import__(__name__),p) for p in printers() if p.get('protocol')=='flashforge'},version=__import__('release_info').VERSION,runtime=__import__('release_info').runtime(),creatorCapture=__import__('creator_gcode').snapshot(),currentJobPreviews=current_previews,automaticCapture=dict(slicer_cache.STATS,matches=dict(slicer_cache.MATCH_REPORT),readerVersion='2.1.9'),modelImport=dict(auto_gcode.STATUS),readings=dict(READINGS),machineNotices=creator_support.view_records(records())));return
  if u.path=='/api/u1-file-materials':
   self.send_json(__import__('u1_file_materials').read(__import__(__name__),q.get('id',[''])[0],q.get('version',[''])[0]));return
  if u.path=='/api/gcode-file-colors':
   self.send_json(__import__('gcode_file_colors').read(__import__(__name__),q.get('id',[''])[0],q.get('version',[''])[0]));return
  if u.path=='/api/gcode':
   p=printer(q.get('id',[''])[0]);path=DATA/'modelos'/((p['id'] if p else 'missing')+'.gcode')
   if not p or not path.is_file():self.send_json({'error':'Carga el G-code de esta impresora'},404);return
   __import__('large_gcode').send(self,path);return
  if u.path=='/api/fleet-compatibility':self.send_json(__import__('local_network').compatibility(__import__(__name__)));return
  if u.path=='/api/taller':
   data=state_payload();data['phoneAccess']=self.client_address[0]=='127.0.0.1' and self.server.server_address[0]=='0.0.0.0';self.send_json(data);return
  if u.path in ('/api/phone','/api/phone-qr'):
   if self.client_address[0]!='127.0.0.1' or self.server.server_address[0]!='0.0.0.0':self.send_json({'error':'El enlace del iPhone se consulta desde la aplicación de esta PC'},403);return
   data=phone_info(self.server.server_port)
   if u.path=='/api/phone':self.send_json(data);return
   if not data['urls']:self.send_json({'error':'Conecta esta PC a tu red local'},503);return
   try:
    import qrcode,qrcode.image.svg
    image=qrcode.make(data['urls'][0],image_factory=qrcode.image.svg.SvgPathFillImage);content=image.to_string()
    self.send_response(200);self.send_header('Content-Type','image/svg+xml');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
   except ImportError:self.send_json({'error':'Actualiza la instalación para generar el código QR'},503)
   return
  if u.path=='/api/calibration-profile':
   with LOCK,connect() as c:profiles=calibration.profiles(__import__(__name__),c)
   self.send_json({'schema':calibration.SCHEMA,'profiles':{k:v for k,v in profiles.items() if v.get('ready')}});return
  if u.path in ('/api/camera','/api/camera-check','/api/camera-frame','/api/camera-live'):
   p=printer(q.get('id',[''])[0])
   if not p or not p.get('ip'):self.send_json({'error':'Configura la IP de la impresora para ver la cámara'},400);return
   if p.get('cameraEnabled') is False:self.send_json({'error':'Cámara pausada en Imaquina Print; los datos siguen activos'},409);return
   import camera_binding
   try:camera_binding.verify(p,READINGS,printers())
   except ValueError as e:
    camera.stop(p['id']);self.send_json({'error':str(e)},409);return
   p=dict(p,cameraReported=READINGS.get(p['id'],{}).get('cameraReported',''))
   try:
    h=camera.hub(p)
    if u.path=='/api/camera-check':self.send_json(camera.diagnostics(h));return
    if u.path=='/api/camera-live':
     frame=h.snapshot();self.send_response(200);self.send_header('Content-Type','multipart/x-mixed-replace; boundary=imaquina');self.send_header('Cache-Control','no-store');self.send_header('Connection','close');self.send_header('X-Camera-Printer',p['id']);self.send_header('X-Accel-Buffering','no');self.end_headers();self.connection.settimeout(2)
     from camera_relay import latest_frames
     try:
      self.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
      for frame,stamp in latest_frames(h,lambda:camera_binding.verify(p,READINGS,printers())):
       self.wfile.write(b'--imaquina\r\nContent-Type: image/jpeg\r\nContent-Length: '+str(len(frame)).encode()+b'\r\nX-Camera-Timestamp: '+str(int(stamp*1000)).encode()+b'\r\n\r\n'+frame+b'\r\n');self.wfile.flush()
     except (OSError,ValueError):pass
     self.close_connection=True;return
    frame,stamp=camera.snapshot_with_timestamp(h)
    if q.get('fresh')==['1'] and time.time()-stamp>1:raise ValueError('Esperando imagen de video reciente')
    self.send_response(200);self.send_header('Content-Type','image/jpeg');self.send_header('X-Camera-Timestamp',str(int(stamp*1000)));self.send_header('X-Camera-Printer',p['id']);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(frame)));self.end_headers();self.wfile.write(frame)
   except ValueError as e:self.send_json({'error':str(e)},502)
   except (BrokenPipeError,ConnectionResetError):pass
   return
  allowed={'/u1_file_materials.js':'u1_file_materials.js','/u1_motion_smoothing.js':'u1_motion_smoothing.js','/cartesian_scene_alfa.js':'cartesian_scene_alfa.js','/machine_activity_panel.js':'machine_activity_panel.js','/live_view_surfaces.js':'live_view_surfaces.js','/snapmaker_u1_live.js':'snapmaker_u1_live.js','/flashforge_account_ui.js':'flashforge_account_ui.js','/responsive_runtime.js':'responsive_runtime.js','/fleet_network_ui.js':'fleet_network_ui.js','/machine_phase.js':'machine_phase.js','/machine_screen.js':'machine_screen.js','/ad5x_material_recovery.js':'ad5x_material_recovery.js','/machine_registry_ui.js':'machine_registry_ui.js','/machine_scenes.js':'machine_scenes.js','/gcode_file_colors.js':'gcode_file_colors.js','/catalog_visuals.js':'catalog_visuals.js','/printer_visuals.js':'printer_visuals.js','/surface_raster.js':'surface_raster.js','/surface_raster_worker.js':'surface_raster_worker.js','/surface_path_cache.js':'surface_path_cache.js','/parsed_cache420.js':'parsed_cache420.js','/recording_ui.js':'recording_ui.js','/glass_ui.js':'glass_ui.js','/onboarding.js':'onboarding.js','/packed_model.js':'packed_model.js','/visual_motion.js':'visual_motion.js','/motion_supervisor.js':'motion_supervisor.js','/pipeline.js':'pipeline.js','/recovery_ui.js':'recovery_ui.js','/supervisor_ui.js':'supervisor_ui.js','/i18n.js':'i18n.js','/translations.json':'translations.json','/fan_controls.js':'fan_controls.js','/temperature_controls.js':'temperature_controls.js','/gcode_timing.js':'gcode_timing.js','/dashboard.js':'dashboard.js','/dashboard.css':'dashboard.css','/layer_playback_clock.js':'layer_playback_clock.js','/printer_discovery.js':'printer_discovery.js','/':'panel.html','/panel.html':'panel.html','/panel.css':'panel.css','/panel.js':'panel.js','/lan_reception.js':'lan_reception.js','/flashstudio_relay.js':'flashstudio_relay.js','/creator_ui.js':'creator_ui.js','/creator_live.js':'creator_live.js','/version_badge.js':'version_badge.js','/creator_checks.js':'creator_checks.js','/tool_changes.js':'tool_changes.js','/camera_stream_worker.js':'camera_stream_worker.js','/creator_inspection.js':'creator_inspection.js','/models.js':'models.js','/parse_worker.js':'parse_worker.js','/favicon.svg':'favicon.svg','/Imaquina_Print_Windows_v1.zip':'Imaquina_Print_Windows_v1.zip'}
  if re.fullmatch(r'/assets/printers/[a-z0-9-]+\.(webp|svg|png)',u.path):allowed[u.path]=u.path.lstrip('/')
  fn=allowed.get(u.path)
  if fn:
   import fleet_protocol
   fleet_protocol.integrity(BASE)
  if not fn or not (BASE/fn).is_file():self.send_json({'error':'No encontrado'},404);return
  b=(BASE/fn).read_bytes();self.send_response(200);self.send_header('Content-Type',{'html':'text/html; charset=utf-8','css':'text/css','js':'text/javascript','json':'application/json; charset=utf-8','svg':'image/svg+xml','zip':'application/zip','webp':'image/webp','png':'image/png'}[fn.split('.')[-1]]);self.send_header('Content-Length',str(len(b)));self.send_header('Referrer-Policy','no-referrer');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
 def do_POST(self):
  if not self.authorized():self.send_json({'error':'Acceso no autorizado'},401);return
  origin=self.headers.get('Origin');host=self.headers.get('Host')
  if origin and origin!=f'http://{host}':self.send_json({'error':'Origen no permitido'},403);return
  if urllib.parse.urlsplit(self.path).path=='/api/gcode-upload':
   self.close_connection=True
   try:self.send_json(__import__('large_gcode').upload(__import__(__name__),self))
   except (ValueError,UnicodeError,OSError) as error:self.send_json({'error':str(error)},400)
   return
  if 'application/json' not in self.headers.get('Content-Type',''):self.send_json({'error':'Formato no permitido'},415);return
  try:
   n=int(self.headers.get('Content-Length',0))
   if not 0<n<=120000000:raise ValueError('Tamaño de solicitud no permitido')
   d=json.loads(self.rfile.read(n));a=d.get('action');p=d.get('payload')
   if n>17000000 and (a!='gcode' or not isinstance(p,dict) or not printer(p.get('id'))):raise ValueError('Tamaño de solicitud no permitido')
   if a=='video-recording':
    self.send_json(__import__('video_recording').action(__import__(__name__),p));return
   if a=='preferences':
    self.send_json(__import__('app_preferences').save(DATA,p));notify();return
   if a=='supervisor-report':
    self.send_json(__import__('supervisor').report_client(__import__(__name__),p));return
   if a=='technical-docs':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    import technical_docs
    result=technical_docs.lookup(__import__(__name__),config);result['configurationApplied']=technical_docs.apply_specs(__import__(__name__),config,result);self.send_json(result);return
   if a in ('spool','assign-run-slot','job','import','piece-weight'):
    self.send_json({'error':'Esta fase es de monitoreo: no se permiten controles, cambios ni asignaciones manuales'},403);return
   if a in ('creator-video-offer','creator-video-close'):
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    import creator_live
    self.send_json(run_async(creator_live.offer(__import__(__name__),config,p.get('sdp'))) if a=='creator-video-offer' else run_async(creator_live.close(config['id'],p.get('session'))));return
   if a in ('flashforge-owner-status','flashforge-owner-login','flashforge-owner-logout','flashforge-owner-register'):
    cloud=__import__('flashforge_cloud');owner=cloud.manager(__import__(__name__))
    if a=='flashforge-owner-status':result=cloud.status(__import__(__name__))
    elif a=='flashforge-owner-login':result=owner.login(p.get('username'),p.get('password'),p.get('folder') or None)
    elif a=='flashforge-owner-register':result=cloud.register_owned(__import__(__name__),p.get('serial'))
    else:owner.logout();result=dict(ok=True,linked=False)
    self.send_json(result);return
   if a in ('discover-printers','pair-discovered-printer'):
    import fleet_discovery
    self.send_json(fleet_discovery.scan(__import__(__name__),p) if a=='discover-printers' else fleet_discovery.pair(__import__(__name__),p));return
   if a=='layer-projection-preview':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    import projection_check
    self.send_json(projection_check.preview(__import__(__name__),config,p));return
   if a=='layer-camera-calibration':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    import layer_camera
    profile=layer_camera.save(__import__(__name__),config,p)
    self.send_json({'ok':True,'profile':profile});return
   if a=='tool-change-simulation':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    config['toolChangeSimulation']=__import__('tool_changes').validate(p)
    with LOCK,connect() as c:write(c,'printer',config)
    notify();self.send_json({'ok':True});return
   if a=='failure-model-options':
    self.send_json(__import__('failure_watch').config(__import__(__name__),p));return
   if a=='creator-inspection-options':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    for key in ('autoHeadExclusion','layerInspectionEnabled'):
     if not isinstance(p.get(key),bool):raise ValueError('Opciones no válidas')
     config[key]=p[key]
    with LOCK,connect() as c:write(c,'printer',config)
    notify();self.send_json({'ok':True});return
   if a=='vision-zones':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    vision_regions.save(__import__(__name__),config,p.get('zones'),p.get('scope'),p.get('job'),p.get('dock'))
    self.send_json({'ok':True});return
   if a=='check-live-vision':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    async def check():return await asyncio.to_thread(__import__('creator_checks').check_camera,__import__(__name__),config)
    self.send_json(run_async(check()));return
   if a=='attend-machine-notice':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    creator_support.attend(__import__(__name__),p['id'],p.get('incident'));self.send_json({'ok':True});return
   if a=='lan-reception':
    self.send_json(__import__('lan_reception').configure(__import__(__name__),p.get('enabled')));return
   if a=='flashstudio-relay':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    self.send_json(__import__('flashstudio_relay').configure(__import__(__name__),config,p.get('enabled')));return
   if a=='start-slicer-capture':
    self.send_json(slicer_capture.start(__import__(__name__)));return
   if a=='cancel-print-job':
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    self.send_json(run_async(cancel_print_job(config,p.get('job'),p.get('confirmed'))));return
   if a=='set-fan':
    if not isinstance(p,dict):raise ValueError('Solicitud de ventilación no válida')
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    self.send_json(run_async(__import__('fan_control').set_percent(__import__(__name__),config,p)));return
   if a=='set-temperature':
    if not isinstance(p,dict):raise ValueError('Solicitud de temperatura no válida')
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    self.send_json(run_async(__import__('temperature_control').set_target(__import__(__name__),config,p)));return
   if a=='control':
    if p.get('command') not in ('pause','resume'):raise ValueError('Solo se permite pausar o reanudar; nunca cancelar')
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    self.send_json(run_async(control(config,p.get('command'),p.get('job'))));return
   if a=='test-detector-image':
    self.send_json(run_async(vision.test_detector_image(__import__(__name__),p.get('id'),p.get('image'))));return
   if a=='test-visual-alert':
    async def test_alert():return vision.start_supervised_test(__import__(__name__),p.get('id'),p.get('job'),p.get('confirmed'))
    self.send_json(run_async(test_alert()));return
   if a=='review-visual-alert':
    async def review():return vision.review_alert(__import__(__name__),p.get('id'),p.get('incident'),p.get('isFailure'))
    self.send_json(run_async(review()));return
   if a=='acknowledge-alert':
    async def ack():vision.acknowledge(__import__(__name__),p.get('id'),p.get('incident'))
    run_async(ack());self.send_json({'ok':True});return
   if a in ('gcode','fetch-gcode'):
    config=printer(p.get('id'))
    if not config:raise ValueError('Impresora no válida')
    if a=='gcode':save_gcode(config['id'],p.get('name',''),p.get('text'))
    else:
     if config.get('protocol')=='flashforge':
      job=vision.current_job(__import__(__name__),config['id']);filename=READINGS.get(config['id'],{}).get('filename')
      if not job or not filename:raise ValueError('Esperando una impresión activa para obtener el G-code')
      auto_gcode.acquire(__import__(__name__),config,job,filename)
      if auto_gcode.STATUS.get(config['id'],{}).get('job')!=job or not auto_gcode.STATUS.get(config['id'],{}).get('ok'):raise ValueError(auto_gcode.STATUS.get(config['id'],{}).get('message','Esperando archivo automático'))
     else:fetch_job_gcode(config)
    self.send_json({'ok':True});return
   if a=='delete-printer':
    if not isinstance(p,dict) or not printer(p.get('id')):raise ValueError('Impresora no válida')
    self.send_json(run_async(delete_printer(p['id'])));return
   if a=='moonraker-camera-enabled':
    self.send_json(run_async(__import__('moonraker_transport').enable_camera(__import__(__name__),p)));return
   if a=='confirm-moonraker-recovery':
    self.send_json(run_async(__import__('connection_assistant').confirm(__import__(__name__),p)));return
   if a=='adopt-moonraker-route':
    self.send_json(run_async(__import__('moonraker_transport').adopt_route(__import__(__name__),p)));return
   if a=='probe-printer':
    config=connection_setup.prepare(__import__(__name__),p,printer(p.get('id')))
    self.send_json(connection_setup.check(__import__(__name__),config));return
   if a=='test':
    config=printer(p.get('id'))
    if not config or not config.get('ip'):raise ValueError('Configura primero la dirección IP')
    if a=='test':
     r=run_async(read_one(config))
     if not r.get('ok'):raise ValueError(r.get('error','No se pudo conectar'))
     self.send_json({'ok':True,'message':'La impresora respondió. Revisa las lecturas del panel.'})
    return
   if a=='machine-profile':
    self.send_json(__import__('machine_registry').set_override(__import__(__name__),p));return
   if a=='calibration-weights':
    values={}
    for field in ('piece','purge','tower','other'):
     raw=p.get(field);value=monitoring.number(raw)
     if isinstance(raw,bool) or value is None or value>100000:raise ValueError('Captura pieza, purgas, torre y otros residuos; usa 0 si no hubo')
     values[field]=value
    if sum(values.values())<=0:raise ValueError('El peso total debe ser mayor que cero')
    with LOCK,connect() as c:
     record=c.execute("SELECT data FROM records WHERE id=? AND kind='run'",(p.get('id'),)).fetchone();run=json.loads(record[0]) if record else None
     if not run or not run.get('finished'):raise ValueError('Selecciona un trabajo finalizado')
     run['calibrationWeights']=values;run['pieceWeightGrams']=values['piece'];run['calibrationRecordedAt']=int(time.time()*1000);write(c,'run',run)
     calibration.rebuild(__import__(__name__),c)
    notify();self.send_json({'ok':True});return
   native_verification=None
   if a=='printer' and __import__('fleet_runtime').supports(p.get('protocol')):
    native_before=printer(p.get('id'))
    native_cfg=connection_setup.prepare(__import__(__name__),p,native_before)
    native_verification=__import__('fleet_runtime').verify(native_cfg)
   with LOCK,connect() as c:
    if a=='job':
     p=validate_job(p);existing={i:v for i,k,v in records() if k=='job'};existing[p['id']]=p;check_active(existing.values());write(c,'job',p)
    elif a=='printer':
     old=printer(p.get('id'))
     if native_verification and old!=native_before:
      __import__('fleet_runtime').discard_session(p['protocol'],native_cfg['id']);raise ValueError('La configuración cambió durante la comprobación; no se guardaron cambios')
     if not old:
      if not re.fullmatch(r'printer-[a-f0-9]{32}',str(p.get('id',''))):raise ValueError('Identificador de impresora no válido')
      old=dict(id=p['id'],name='Nueva impresora',brand='OTRA',color='#53B9FA',protocol='manual',ip='',port=80,serial='',camera='',slotCount=1)
     if any(k=='job' and i==p['id'] for i,k,_ in records()):raise ValueError('Identificador duplicado')
     updated=dict(old);updated['name']=str(p.get('name') or old['name'])[:100]
     updated['ip']=valid_ip(str(p['ip']).strip()) if p.get('ip') else '';updated['port']=int(p['port'])
     if not 1<=updated['port']<=65535:raise ValueError('Puerto no válido')
     if p.get('protocol') not in ('flashforge','moonraker','creality','octoprint','manual','prusalink','bambu','sdcp','snapmaker-sacp'):raise ValueError('Protocolo no válido')
     updated['brand']=str(p.get('brand') or old.get('brand','OTRA'))[:60];updated['slotCount']=int(p.get('slotCount') or old.get('slotCount',1 if p['id']=='ender' else 4));updated['refreshSeconds']=float(p.get('refreshSeconds') or 3);updated['visualMode']=p.get('visualMode','auto')
     if not 1<=updated['slotCount']<=32 or not 1<=updated['refreshSeconds']<=30 or updated['visualMode'] not in ('auto','camera','model'):raise ValueError('Revisa slots, intervalo y vista')
     folder=str(p.get('gcodeFolder',old.get('gcodeFolder',''))).strip()
     if folder and (len(folder)>1000 or not Path(folder).is_absolute() or not Path(folder).is_dir() or Path(folder).parent==Path(folder)):raise ValueError('Selecciona una carpeta local existente, no la raíz del disco')
     if 'bedSize' in p:
      dims=p['bedSize']
      if dims is not None and (not isinstance(dims,list) or len(dims)!=3 or any(type(v) not in (int,float) or not math.isfinite(v) or not 50<=v<=2000 for v in dims)):raise ValueError('Dimensiones no válidas')
      if dims is not None:updated['bedSize']=dims
     updated['username']=str(p.get('username') or old.get('username') or 'maker')[:100]
     updated['authMode']=p.get('authMode') or old.get('authMode') or 'digest'
     if updated['authMode'] not in ('digest','apiKey'):raise ValueError('Método de autorización no válido')
     updated['gcodeFolder']=folder
     updated['cameraEnabled']=p.get('cameraEnabled',True) is not False;updated['cameraActivate']=False
     updated['protocol']=p['protocol'];updated['serial']=str(p.get('serial','')).strip()[:100];updated['allowControl']=True
     if native_verification:
      if old.get('discoveryIdentity') and native_verification['identity'].get('identity') and old['discoveryIdentity']!=native_verification['identity']['identity']:raise ValueError('La identidad no coincide con el equipo registrado')
      updated['connectorCapabilities']=native_verification['identity'].get('capabilities',{})
     updated['visionEngine']=p.get('visionEngine','native')
     if updated['visionEngine'] not in ('native','external'):raise ValueError('Motor de IA no válido')
     updated['visionEnabled']=p.get('visionEnabled') is True
     updated['detectorUrl']=vision.endpoint(__import__(__name__),str(p.get('detectorUrl'))) if updated['visionEngine']=='external' and p.get('detectorUrl') else ''
     updated['detectorCallback']=valid_ip(p['detectorCallback']) if updated['visionEngine']=='external' and p.get('detectorCallback') else ''
     if p.get('detectorToken'):updated['detectorToken']=str(p['detectorToken'])[:200]
     missing=vision.setup_issues(updated) if updated['visionEnabled'] else []
     updated['visionSetupPending']=bool(missing)
     updated['visionSetupMessage']='Conexión guardada. IA pendiente: configura '+', '.join(missing)+'.' if missing else ''
     if missing:updated['visionEnabled']=False
     route=old.get('connectionRoutes',{}).get(updated['protocol'],{})
     for key in ('code','apiKey'):
      if not p.get(key) and updated['ip']==route.get('ip') and updated['protocol']!=old.get('protocol'):p[key]=route.get(key,'')
     endpoint_same=updated['ip']==old.get('ip') and updated['protocol']==old.get('protocol') and (updated['protocol'] not in ('flashforge','bambu') or updated['serial']==old.get('serial'))
     for key in ('code','apiKey'):
      updated[key]=str(p.get(key) or (old.get(key,'') if endpoint_same else ''))[:200]
     catalog_id=str(p.get('catalogId',''))
     profile=next((x for x in connection_setup.CATALOG if x['id']==catalog_id),None)
     if catalog_id and (not profile or not __import__('moonraker_transport').profile_compatible(profile,updated['protocol'])):raise ValueError('Modelo y protocolo no coinciden')
     updated['catalogId']=catalog_id;updated['model']=profile['model'] if profile else str(p.get('model',''))[:80];updated['autoPort']=p.get('autoPort') is True
     updated['camera']=str(p.get('camera',''))[:500]
     if updated['camera']:
      u=urllib.parse.urlsplit(updated['camera'])
      if u.scheme!='http' or u.hostname!=updated['ip'] or u.username or u.password:raise ValueError('La cámara debe usar HTTP y la misma IP que la impresora')
     if updated['ip'] and any(x['id']!=updated['id'] and x.get('ip')==updated['ip'] for x in printers()):raise ValueError('Esa IP ya está registrada en otro equipo. Cada impresora debe tener su propia IP.')
     import fleet_protocol
     count=p.get('physicalHeadCount')
     if count not in (None,''):
      try:count=int(count)
      except (ValueError,TypeError):raise ValueError('Número de cabezales físicos no válido')
      if not 1<=count<=16:raise ValueError('El número de cabezales físicos debe estar entre1 y16')
      updated['physicalHeadCount']=count
     else:updated.pop('physicalHeadCount',None)
     if native_verification:
      updated['connectorCapabilities']=native_verification['identity'].get('capabilities',{})
      updated['discoveryIdentity']=native_verification['identity'].get('identity','')
      updated['connectionPhase']='communicating-partial' if native_verification['reading'].get('status')=='unknown' else 'communicating'
      __import__('fleet_runtime').adopt_session(updated['protocol'],native_cfg['id'],updated['id'])
     updated=__import__('moonraker_transport').preserve_connection(old,updated)
     updated=fleet_protocol.registration(updated,READINGS.get(updated['id'],{}),connection_setup.CATALOG)
     write(c,'printer',updated)
    elif a=='import':
     if p.get('format')!='imaquina-print-v1' or not isinstance(p.get('jobs'),list) or len(p['jobs'])>1000:raise ValueError('Respaldo no válido')
     jobs=[validate_job(j) for j in p['jobs']];existing={i:v for i,k,v in records() if k=='job'};existing.update({j['id']:j for j in jobs});check_active(existing.values())
     for j in jobs:write(c,'job',j)
    else:raise ValueError('Acción no permitida')
   if a=='printer':
    camera.stop(p['id']);run_async(reset_client(p['id']))
   notify();self.send_json(dict(ok=True,warning=updated.get('visionSetupMessage','')) if a=='printer' else {'ok':True})
  except ValueError as e:self.send_json({'error':str(e)},400)
  except Exception:self.send_json({'error':'No se pudo completar la operación. Revisa la conexión e intenta de nuevo.'},503)
def main():
 import argparse
 parser=argparse.ArgumentParser();parser.add_argument('--lan',action='store_true');parser.add_argument('--no-browser',action='store_true');parser.add_argument('--port',type=int,default=8765);args=parser.parse_args();vision.PORT=args.port
 threading.Thread(target=loop_thread,daemon=True).start();server=ThreadingHTTPServer(('0.0.0.0' if args.lan else '127.0.0.1',args.port),Handler)
 url=f'http://127.0.0.1:{args.port}/?access={TOKEN}'
 print('\nIMAQUINA PRINT · Panel local\n\nAbre este enlace en la PC:\n'+url+'\n',flush=True)
 if args.lan:
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:s.connect(('192.168.1.1',80));address=s.getsockname()[0]
   print(f'En tu teléfono (misma red Wi-Fi):\nhttp://{address}:{args.port}/?access={TOKEN}\n',flush=True)
  except OSError:print('Usa la IP de esta PC y el mismo código de acceso del enlace anterior.',flush=True)
 print('Mantén esta ventana abierta. Ctrl+C para cerrar.\nLos datos se guardan en la carpeta datos.',flush=True)
 if not args.no_browser:webbrowser.open(url)
 try:server.serve_forever()
 except KeyboardInterrupt:pass
 finally:server.server_close();LOOP.call_soon_threadsafe(LOOP.stop)
if __name__=='__main__':main()
