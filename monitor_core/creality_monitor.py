"""Stock Creality LAN read adapter; no control, upload or firmware commands.
Wire facts: CrealityOfficial/CrealityPrint resources/web/deviceMgr/assets/BZCDzYbb.js.
Progress remains a native percentage, never physical XYZ or executed-line proof.
"""
import io,json,math,time,re,urllib.parse,urllib.request,zipfile
LIMIT=__import__('gcode_limits').MAX_GCODE_BYTES
FIELDS=('state','nozzleTemp','bedTemp','bedTemp0','printProgress','printFileName','printLeftTime','printJobTime','printStartTime','layer','TotalLayer','curPosition','realTimeSpeed','targetNozzleTemp','targetBedTemp0','maxNozzleTemp','maxBedTemp','model','hostname')
STATES={0:'idle',1:'printing',2:'complete',3:'error',4:'cancelled',5:'paused',6:'paused',7:'unknown',8:'printing'}
def number(v):
 if isinstance(v,bool):return None
 try:n=float(v);return n if math.isfinite(n) and n>=0 else None
 except (ValueError,TypeError):return None
def filename(v):
 if not isinstance(v,str) or len(v)>2048 or any(ord(c)<32 for c in v):return ''
 v=v.replace('\\','/')
 if '..' in v.split('/'):return ''
 return v.split('/')[-1]
def native_position(value):
 if not isinstance(value,str) or len(value)>160:return None
 n=r'([-+]?(?:\d+(?:\.\d*)?|\.\d+))'
 m=re.fullmatch(r'\s*X:\s*'+n+r'\s+Y:\s*'+n+r'\s+Z:\s*'+n+r'\s*',value,re.I)
 if not m:return None
 values=[float(v) for v in m.groups()]
 return values if all(math.isfinite(v) and abs(v)<2000 for v in values) else None

def normalize(raw):
 state=raw.get('state');n=number(state)
 status=STATES.get(int(n),'unknown') if n is not None and n.is_integer() else {'printing':'printing','paused':'paused','idle':'idle','standby':'idle','complete':'complete','error':'error','cancelled':'cancelled'}.get(str(state).lower(),'unknown')
 progress=number(raw.get('printProgress'));progress=progress if progress is not None and progress<=100 else None
 layer=number(raw.get('layer'));layers=number(raw.get('TotalLayer'))
 if layer is not None and not layer.is_integer():layer=None
 if layers is not None and not layers.is_integer():layers=None
 path=raw.get('printFileName','');name=filename(path)
 return dict(ok=True,status=status,progress=progress,nozzle=number(raw.get('nozzleTemp')),bed=number(raw.get('bedTemp',raw.get('bedTemp0'))),filename=name,remaining=number(raw.get('printLeftTime')),elapsed=number(raw.get('printJobTime')),layer=int(layer) if layer is not None else None,layers=int(layers) if layers is not None else None,rawState=state,nativeJobStart=raw.get('printStartTime') if isinstance(raw.get('printStartTime'),(str,int,float)) and not isinstance(raw.get('printStartTime'),bool) else None,nativeFilePath=path if name else '',progressSource='creality.printProgress' if progress is not None else 'not-reported',experimental=True,position=native_position(raw.get('curPosition')),positionSource='creality.curPosition',speed=number(raw.get('realTimeSpeed')),speedReported=number(raw.get('realTimeSpeed')),speedSource='creality.realTimeSpeed',speedUnit='mm/s',nativeMachineModel=raw.get('model'),nativeHostname=raw.get('hostname'),thermalLimits=dict(nozzle=number(raw.get('maxNozzleTemp')),bed=number(raw.get('maxBedTemp'))),thermals=[dict(name='Cabezal T0',actual=number(raw.get('nozzleTemp')),target=number(raw.get('targetNozzleTemp'))),dict(name='Cama',actual=number(raw.get('bedTemp0',raw.get('bedTemp'))),target=number(raw.get('targetBedTemp0')))])
def read(p):
 import websocket
 ws=websocket.create_connection(f"ws://{p['ip']}:{p['port']}",timeout=2,http_proxy_host=None,http_no_proxy=[p['ip']])
 merged={};deadline=time.monotonic()+4;complete_at=None;frames=0;observed={}
 try:
  ws.send(json.dumps({'method':'get','params':dict.fromkeys(FIELDS,1)}));ws.settimeout(.25)
  while time.monotonic()<deadline and frames<128:
   try:message=ws.recv()
   except websocket.WebSocketTimeoutException:
    if complete_at is not None:break
    continue
   if not message:break
   frames+=1
   if not isinstance(message,str) or len(message)>262144:continue
   try:d=json.loads(message)
   except ValueError:continue
   if not isinstance(d,dict):continue
   if d.get('ModeCode')=='heart_beat':ws.send('ok');continue
   bag=d.get('params',d.get('result',d))
   if not isinstance(bag,dict):continue
   merged.update(bag)
   for key in ('curPosition','realTimeSpeed'):
    if key in bag:observed[key]=int(time.time()*1000)
   if all(k in merged for k in ('state','printProgress','printFileName')):complete_at=time.monotonic()
   if complete_at is not None and time.monotonic()-complete_at>.25:break
 finally:ws.close()
 if not any(k in merged for k in ('state','nozzleTemp','bedTemp','bedTemp0','printProgress')):raise ValueError('Creality no devolvió datos de estado reconocibles')
 result=normalize(merged);now=int(time.time()*1000)
 for key,field in (('curPosition','position'),('realTimeSpeed','speed')):
  stamp=observed.get(key);age=now-stamp if stamp else None
  result[field+'ObservedAt']=stamp;result[field+'AgeMs']=age
  if age is None or not 0<=age<=1000:
   result[field]=None
   if field=='speed':result['speedReported']=None
 return result,merged
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None

def download_name(r):
 path=r.get('nativeFilePath') or r.get('filename','')
 if not isinstance(path,str) or not filename(path):raise ValueError('Creality no reporta el nombre del archivo actual')
 # The vendor downloads the outer 3MF when the native path names an inner plate.
 if '.3mf/' in path.lower():
  end=path.lower().index('.3mf/')+4;path=path[:end]
 name=filename(path)
 if not name.lower().endswith(('.gcode','.gco','.gc','.3mf')):raise ValueError('El archivo activo no es G-code ni 3MF compatible')
 return name

def decode(data,r):
 if not data or len(data)>LIMIT:raise ValueError('El archivo de Creality está vacío o supera 512 MB')
 if data.startswith(b'PK'):
  with zipfile.ZipFile(io.BytesIO(data)) as z:
   members=[v for v in z.infolist() if not v.is_dir() and v.filename.lower().endswith(('.gcode','.gco','.gc'))]
   native=str(r.get('nativeFilePath','')).replace('\\','/');inner=native.lower().find('.3mf/')
   if inner>=0:
    expected=native[inner+5:];members=[v for v in members if v.filename.replace('\\','/')==expected]
   if len(members)!=1 or not 0<members[0].file_size<=LIMIT:raise ValueError('No se pudo identificar una única placa del trabajo activo')
   data=z.read(members[0]);name=filename(members[0].filename)
 else:name=download_name(r)
 text=data.decode('utf-8-sig')
 if not name.lower().endswith(('.gcode','.gco','.gc')):raise ValueError('El archivo descargado no contiene G-code de texto')
 return name,text

def fetch(b,p,expected_job=None):
 pid=p['id'];r=dict(b.READINGS.get(pid,{}));job=expected_job or b.vision.current_job(b,pid)
 def current():
  live=b.printer(pid);now=b.READINGS.get(pid,{})
  return bool(live and all(live.get(k)==p.get(k) for k in ('ip','port','protocol')) and now.get('ok') and now.get('status') in ('printing','paused','heating') and now.get('filename')==r.get('filename') and 0<=time.time()*1000-now.get('timestamp',0)<15000 and b.vision.current_job(b,pid)==job)
 if not job or not current():raise ValueError('El trabajo Creality cambió o su lectura ya no es reciente')
 name=download_name(r)
 # Native HTTP download lives on :80, not the :9999 WebSocket port.
 url='http://'+p['ip']+'/downloads/gcode/'+urllib.parse.quote(name,safe='')
 with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(urllib.request.Request(url,headers={'Cache-Control':'no-store'}),timeout=12) as response:data=response.read(LIMIT+1)
 export,text=decode(data,r);b.valid_gcode(text,limit=LIMIT)
 fresh,_=read(p)
 if fresh.get('status') not in ('printing','paused','heating') or fresh.get('filename')!=r.get('filename'):raise ValueError('La impresora cambió de trabajo durante la descarga')
 if r.get('nativeFilePath') and fresh.get('nativeFilePath')!=r['nativeFilePath']:raise ValueError('La ruta activa cambió durante la descarga')
 for k in ('nativeJobStart',):
  if r.get(k) not in (None,0,'') and fresh.get(k)!=r[k]:raise ValueError('Se inició otro trabajo durante la descarga')
 if r.get('elapsed') is not None and fresh.get('elapsed') is not None and fresh['elapsed']+1<r['elapsed']:raise ValueError('El trabajo se reinició durante la descarga')
 if not current():raise ValueError('El trabajo local cambió durante la descarga')
 b.save_gcode(pid,export,text,expected_job=job)
