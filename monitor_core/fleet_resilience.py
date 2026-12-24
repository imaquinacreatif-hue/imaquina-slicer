"""Deterministic recovery policy shared by connectors; never sends machine controls.

Only known local session resets and existing, identity-checked file acquisition
are allowed. No generated endpoints, credentials, toolpaths or firmware edits.
"""
import asyncio,copy,hashlib,json,math,threading,time,unicodedata,re
from concurrent.futures import ThreadPoolExecutor

LOCK=threading.RLock();HEALTH={};FILES={}
PROTOCOLS=('flashforge','creality','bambu','prusalink','moonraker','octoprint','snapmaker-sacp','sdcp')
SESSION_PROTOCOLS={'bambu','snapmaker-sacp','sdcp'}

def signature(p):
 fields=('brand','manufacturer','protocol','ip','port','serial','code','apiKey','username','authMode','gcodeFolder','connectorCapabilities')
 return hashlib.sha256(json.dumps([p.get(k) for k in fields],sort_keys=True,default=str).encode()).hexdigest()

def validate_reading(r):
 if not isinstance(r,dict) or r.get('ok') is not True or not isinstance(r.get('status'),str):
  raise ValueError('El conector no devolvió un estado verificable')
 age=r.get('telemetryAgeSeconds')
 if age is not None and (type(age) not in (int,float) or not math.isfinite(age) or not 0<=age<=12):
  raise ValueError('El conector devolvió telemetría vencida')

def observation(p,success,error=None,now=None):
 """Return a reset decision; backoff survives successful reads to avoid storms."""
 now=time.monotonic() if now is None else now;sig=signature(p)
 with LOCK:
  row=HEALTH.get(p['id'])
  if not row or row['_signature']!=sig:
   row=dict(_signature=sig,failures=0,resets=0,nextReset=0,lastSuccess=None,phase='waiting')
   HEALTH[p['id']]=row
  if success:
   row.update(failures=0,phase='healthy',lastSuccess=int(time.time()*1000));return False
  row['failures']+=1
  credential=getattr(error,'code',None) in (401,403)
  row['phase']='authorization-required' if credential else 'waiting-retry'
  if credential or p.get('protocol') not in SESSION_PROTOCOLS or row['failures']<2 or now<row['nextReset']:return False
  row['resets']+=1;row['nextReset']=now+min(300,15*2**min(row['resets']-1,5));row['phase']='resetting-session'
  return True

def session_reset_failed(p):
 with LOCK:
  if p['id'] in HEALTH:HEALTH[p['id']]['phase']='waiting-retry'

def snapshot(fleet):
 ids={p['id'] for p in fleet}
 with LOCK:
  for table in (HEALTH,FILES):
   for pid in list(table):
    if pid not in ids:table.pop(pid)
  return {p['id']:dict(protocol=p.get('protocol'),connectorImplemented=p.get('protocol') in PROTOCOLS,
   connection={k:v for k,v in HEALTH.get(p['id'],{}).items() if not k.startswith('_') and k!='nextReset'},
   file=copy.deepcopy(FILES.get(p['id'],{}))) for p in fleet}

def audit(p,r,meta,job,now=None):
 """Read-only health checks for *all* protocols, including newly registered IDs."""
 now=time.time()*1000 if now is None else now
 stamp=r.get('timestamp');fresh=r.get('ok') is True and type(stamp) in (int,float) and 0<=now-stamp<=15000
 age=r.get('telemetryAgeSeconds')
 if age is not None:fresh=fresh and type(age) in (int,float) and math.isfinite(age) and 0<=age<=12
 active=fresh and r.get('status') in ('printing','paused','heating')
 bound=bool(meta and job and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename'))
 return dict(connection='fresh' if fresh else 'unverified',activeJob=bool(active),fileBound=bound,
  file='bound' if bound else 'missing' if active and r.get('filename') else 'waiting-job',
  liveXYZAvailable=p.get('connectorCapabilities',{}).get('liveXYZ') is True or fresh and r.get('telemetryProtocol')=='moonraker' and r.get('nativeCapabilities',{}).get('liveXYZ') is True,
  positionReported=isinstance(r.get('position'),(list,tuple)),
  cameraAvailable=p.get('cameraEnabled') is not False and bool(p.get('camera') or r.get('cameraReported')),
  fileDownloadDeclared=p.get('connectorCapabilities',{}).get('files'),physicalSynchronizationVerified=False)

def brand_key(p):
 """Open-ended manufacturer buckets, independent of a fixed catalog."""
 brand=p.get('brand') or p.get('manufacturer') or ''
 def clean(value):return re.sub(r'[^a-z0-9]','',unicodedata.normalize('NFKD',str(value)).encode('ascii','ignore').decode().casefold())[:100]
 key=clean(brand)
 aliases={'bambu':'bambulab','bambulabs':'bambulab','prusaresearch':'prusa','flashforge3d':'flashforge'}
 if key and key not in ('generic','unknown','other'):return aliases.get(key,key)
 return {'flashforge':'flashforge','creality':'creality','bambu':'bambulab','prusalink':'prusa','snapmaker-sacp':'snapmaker'}.get(p.get('protocol'),'unknown-'+clean(p.get('protocol') or 'manual'))

def file_diagnosis(b,p):
 import creator_gcode,current_file
 reading=b.READINGS.get(p['id'],{});trace=creator_gcode.snapshot().get(p['id'],{}).get('matching',{})
 if trace.get('filename')!=reading.get('filename') or trace.get('job')!=b.vision.current_job(b,p['id']):trace={}
 download=current_file.STATUS.get(p['id'],{})
 if download.get('job')!=b.vision.current_job(b,p['id']):download={}
 reason=trace.get('reason') or ('no-advertised-download' if download.get('state')=='no-advertised-download' else 'file-unavailable')
 return dict(reason=reason,sources=trace.get('sources'),compatible=trace.get('compatible'),identityRejected=trace.get('identityRejected'),parseRejected=trace.get('parseRejected'),nativePreviews=trace.get('thumbnailResponses'),exactFilePreviews=trace.get('exactFileThumbnails',0),downloadState=download.get('state'),recovered=False,checkedSources=trace.get('checkedSources'),cachedSources=trace.get('cachedSources'),remainingSources=trace.get('remainingSources'),scanTotalSources=trace.get('scanTotalSources'),progressPreserved=trace.get('progressPreserved',False))

class FileQueue:
 """Fair bounded queue. One task per printer, no cancellation of live I/O threads.

 Three slots per dynamically registered brand; no global three-job cap.
 A blocked brand cannot monopolize another brand’s executor. Each fetch keeps the
 existing adapter/job guards; a prior successful status never substitutes a
 currently bound file. Failed retries back off, job/config changes reset them.
 """
 def __init__(self,acquire,status,slots=3):
  if not 1<=slots<=8:raise ValueError('Invalid worker limit')
  self.acquire=acquire;self.status=status;self.slots=slots;self.tasks={};self.attempts={};self.task_brands={};self.executors={}
 def publish(self,pid,**row):
  with LOCK:FILES[pid]=dict(row,timestamp=int(time.time()*1000))
 def eligible(self,b,p):
  live=b.printer(p['id'])
  if not live or signature(live)!=signature(p):return None
  r=b.READINGS.get(p['id'],{});job=b.vision.current_job(b,p['id']);name=r.get('filename')
  if not job or not name:return None
  if not audit(p,r,b.gcode_info(p['id']),job)['activeJob']:return None
  if audit(p,r,b.gcode_info(p['id']),job)['fileBound'] and not __import__('recovery_engine').file_problem(b,p):return None
  return job,name,signature(p)
 async def fetch(self,b,p,key):
  pid=p['id'];job,name,_=key;started=time.monotonic()
  self.publish(pid,phase='recovering',job=job,attempts=self.attempts[pid]['count'])
  try:
   brand=self.task_brands[pid]
   if brand not in self.executors:self.executors[brand]=ThreadPoolExecutor(max_workers=self.slots,thread_name_prefix='gcode-'+brand[:20])
   executor=self.executors[brand]
   if hasattr(b,'DATA'):await asyncio.get_running_loop().run_in_executor(executor,__import__('recovery_engine').run,b,p,job,name,self.acquire,self.status)
   else:await asyncio.get_running_loop().run_in_executor(executor,self.acquire,b,p,job,name)
  except Exception:
   # Do not expose exception text, which may include credentials or signed URLs.
   if self.eligible(b,p)==key:
    self.status[pid]=dict(job=job,message='Error de vinculación. Se volverá a intentar automáticamente.',ok=False);b.notify()
  finally:
   if self.attempts.get(pid,{}).get('key')==key:
    self.attempts[pid]['next']=time.monotonic()+min(60,10*2**min(self.attempts[pid]['count']-1,3))
    live=b.printer(pid);checks=audit(p,b.READINGS.get(pid,{}),b.gcode_info(pid),b.vision.current_job(b,pid))
    bound=bool(live and signature(live)==signature(p) and checks['activeJob'] and checks['fileBound'] and (not hasattr(b,'DATA') or __import__('recovery_engine').verify_file(b,p,job,name)['verified']))
    diagnosis=(self.status.get(pid,{}).get('diagnosis') or {})
    phase='bound' if bound else 'evidence-required' if self.attempts[pid]['count']>=3 and diagnosis.get('reason') in ('thumbnail-mismatch','ambiguous-toolpaths','native-preview-unavailable','no-candidates','no-compatible-candidate') else 'retry-scheduled'
    self.publish(pid,phase=phase,attempts=self.attempts[pid]['count'],durationSeconds=round(time.monotonic()-started,3),diagnosis=copy.deepcopy(diagnosis),recovered=bool(bound),job=job,nextRetryAt=None if bound else int(time.time()*1000+max(0,self.attempts[pid]['next']-time.monotonic())*1000))
 async def tick(self,b):
  for pid,task in list(self.tasks.items()):
   if task.done():
    try:task.result()
    except asyncio.CancelledError:pass
    except Exception:self.publish(pid,phase='retry-scheduled',attempts=self.attempts.get(pid,{}).get('count',0))
    self.tasks.pop(pid);self.task_brands.pop(pid,None)
  fleet=b.printers();ids={p['id'] for p in fleet};ready=[];now=time.monotonic()
  for pid in list(self.attempts):
   if pid not in ids and pid not in self.tasks:self.attempts.pop(pid)
  for p in fleet:
   pid=p['id'];key=self.eligible(b,p)
   if key is None:
    if pid not in self.tasks:
     self.attempts.pop(pid,None);self.publish(pid,phase='bound' if audit(p,b.READINGS.get(pid,{}),b.gcode_info(pid),b.vision.current_job(b,pid))['fileBound'] else 'waiting-job')
    continue
   if pid in self.tasks:continue
   old=self.attempts.get(pid)
   if not old or old['key']!=key:
    old=dict(key=key,count=0,last=-1,next=0);self.attempts[pid]=old
   if p.get('protocol') in ('snapmaker-sacp','sdcp') and p.get('connectorCapabilities',{}).get('files') is False:
    self.publish(pid,phase='download-unavailable',attempts=old['count']);continue
   if now>=old['next']:ready.append((old['last'],pid,p,key))
  counts={}
  for brand in self.task_brands.values():counts[brand]=counts.get(brand,0)+1
  for _,pid,p,key in sorted(ready,key=lambda item:(item[0],item[1])):
   brand=brand_key(p)
   if counts.get(brand,0)>=self.slots:continue
   row=self.attempts[pid];row.update(count=row['count']+1,last=now)
   self.task_brands[pid]=brand;counts[brand]=counts.get(brand,0)+1
   self.tasks[pid]=asyncio.create_task(self.fetch(b,copy.deepcopy(p),key))
  live_brands={brand_key(p) for p in fleet}|set(self.task_brands.values())
  for brand in list(self.executors):
   if brand not in live_brands:self.executors.pop(brand).shutdown(wait=False)
  # Queued state is diagnostic only; no fabricated success/progress percentage.
  for _,pid,_,queued_key in ready:
   if pid not in self.tasks:self.publish(pid,phase='queued',job=queued_key[0],attempts=self.attempts[pid]['count'])
 async def run(self,b):
  try:
   while True:await self.tick(b);await asyncio.sleep(1)
  finally:
   # Await in-flight I/O rather than detach a thread and start duplicate fetches.
   if self.tasks:await asyncio.gather(*self.tasks.values(),return_exceptions=True)
   for executor in self.executors.values():executor.shutdown(wait=False)
   self.executors.clear()
