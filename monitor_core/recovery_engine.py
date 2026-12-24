"""Evidence -> bounded repair plan -> postcondition -> durable local audit.

Only existing identity-checked acquisition, published native downloads and local
slicer capture are executable actions. No machine controls, arbitrary commands,
generated code, endpoint guessing or calibration/credential changes.
"""
import copy,hashlib,json,threading,time,uuid,math
from contextlib import nullcontext
from pathlib import Path
LOCK=threading.RLock();GATES={};REPORTS={};VIEWERS={}
MAX_BYTES=__import__('gcode_limits').MAX_GCODE_BYTES

class GuardedBackend:
 """Validate a proposed file *before* the original backend activates it."""
 def __init__(self,b,p,job,name,trusted):self.backend=b;self.p=p;self.job=job;self.name=name;self.trusted=trusted
 def __getattr__(self,name):return getattr(self.backend,name)
 def save_gcode(self,pid,name,text,expected_job=None):
  if pid!=self.p['id'] or expected_job not in (None,self.job):raise ValueError('Recovery context changed')
  self.backend.valid_gcode(text,limit=MAX_BYTES)
  commands=__import__('slicer_cache').command_hash(text)
  if self.trusted.get('commandSha256') not in (None,commands):raise ValueError('Recovered commands differ from the verified active job')
  with getattr(self.backend,'LOCK',nullcontext()):
   if not current(self.backend,self.p,self.job,self.name):raise ValueError('Recovery context changed')
   return self.backend.save_gcode(pid,name,text,expected_job=self.job)
 def fetch_job_gcode(self,p,expected_job=None):
  import fleet_runtime
  if not current(self.backend,self.p,self.job,self.name):raise ValueError('Recovery context changed')
  if fleet_runtime.supports(p.get('protocol')):
   return fleet_runtime.module(p['protocol']).fetch(self,p,expected_job)
  # Same native Moonraker/OctoPrint routes already implemented by bridge;
  # use the bounded same-origin transport and this guarded save callback.
  import urllib.parse
  from fleet_transport import request
  r=self.READINGS.get(p['id'],{});name=r.get('filename','')
  if not name.lower().endswith(('.gcode','.gco','.gc')) or '..' in name.split('/') or name.startswith('/'):raise ValueError('Unverified job filename')
  if p.get('protocol')=='moonraker':path='/server/files/gcodes/'+urllib.parse.quote(name,safe='/')
  elif p.get('protocol')=='octoprint' and r.get('fileOrigin')=='local':path='/downloads/files/local/'+urllib.parse.quote(name,safe='/')
  else:raise ValueError('No verified native file transport')
  data=request(p,path,limit=MAX_BYTES);self.save_gcode(p['id'],name,data.decode('utf-8-sig'),expected_job=self.job)

def context(b,p,job,name):
 from fleet_resilience import signature
 return hashlib.sha256(json.dumps([p['id'],signature(p),job,name],ensure_ascii=False).encode()).hexdigest()

def current(b,p,job,name):
 from fleet_resilience import signature
 live=b.printer(p['id']);r=b.READINGS.get(p['id'],{})
 return bool(live and signature(live)==signature(p) and b.vision.current_job(b,p['id'])==job and r.get('ok') is True and r.get('filename')==name and r.get('status') in ('printing','paused','heating') and 0<=time.time()*1000-r.get('timestamp',0)<=15000)

def file_problem(b,p):
 """Cheap eligibility check; do not hash or parse healthy files every second."""
 if not hasattr(b,'DATA'):return False
 path=Path(b.DATA)/'modelos'/(p['id']+'.gcode')
 try:
  meta=b.gcode_info(p['id']) or {};stat=path.stat();size=stat.st_size
  with LOCK:trusted=(REPORTS.get(p['id'],{}).get('trustedFile') or {})
  return path.is_symlink() or not 0<size<=MAX_BYTES or meta.get('size') not in (None,size) or trusted.get('updated')==meta.get('updated') and trusted.get('mtimeNs') not in (None,stat.st_mtime_ns)
 except OSError:return True

def verify_file(b,p,job,name):
 if not current(b,p,job,name):return dict(verified=False,reason='context-changed')
 meta=copy.deepcopy(b.gcode_info(p['id']))
 if not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=name:return dict(verified=False,reason='unbound-file')
 if not hasattr(b,'DATA'):return dict(verified=False,reason='file-bytes-unavailable')
 path=Path(b.DATA)/'modelos'/(p['id']+'.gcode')
 try:
  if path.is_symlink():return dict(verified=False,reason='invalid-file')
  before=path.stat()
  if not 0<before.st_size<=MAX_BYTES or meta.get('size') not in (None,before.st_size):return dict(verified=False,reason='invalid-file')
  data=path.read_bytes();text=data.decode('utf-8-sig');b.valid_gcode(text,limit=MAX_BYTES);after=path.stat()
  if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size) or len(data)!=before.st_size:return dict(verified=False,reason='file-changed')
  if not current(b,p,job,name) or b.gcode_info(p['id'])!=meta:return dict(verified=False,reason='context-changed')
  digest=hashlib.sha256(data).hexdigest();commands=__import__('slicer_cache').command_hash(text)
  with LOCK:trusted=(REPORTS.get(p['id'],{}).get('trustedFile') or {})
  if trusted.get('commandSha256') not in (None,commands):return dict(verified=False,reason='file-content-changed')
  if trusted.get('updated')==meta.get('updated') and trusted.get('sha256') not in (None,digest):return dict(verified=False,reason='file-content-changed')
  return dict(verified=True,scope='bound-file-and-valid-gcode',sha256=digest,commandSha256=commands,bytes=len(data),updated=meta.get('updated'),mtimeNs=after.st_mtime_ns,physicalSynchronizationVerified=False)
 except (OSError,UnicodeError,ValueError,TypeError):return dict(verified=False,reason='invalid-or-missing-file')

def location(b,pid):
 if not hasattr(b,'DATA'):return None
 return Path(b.DATA)/'recovery_audit'/(hashlib.sha256(pid.encode()).hexdigest()+'.json')

def load(b,pid,key):
 path=location(b,pid)
 try:
  if path and not path.is_symlink() and path.stat().st_size<=64000:
   row=json.loads(path.read_text())
   if isinstance(row,dict) and row.get('context')==key and row.get('schema')==1 and isinstance(row.get('events'),list) and type(row.get('cycles',0)) is int and 0<=row.get('cycles',0)<=1000000 and isinstance(row.get('trustedFile',{}),dict) and type(row.get('nextInvestigationAt',0)) in (int,float) and math.isfinite(row.get('nextInvestigationAt',0)):return row
 except (OSError,ValueError,TypeError):pass
 return dict(schema=1,context=key,events=[],cycles=0,recovered=False)

def publish(b,pid,row):
 # Allowlisted event content only. No exception text, credentials or file bytes.
 row['timestamp']=int(time.time()*1000);row['events']=row.get('events',[])[-24:]
 with LOCK:REPORTS[pid]=copy.deepcopy(row)
 path=location(b,pid)
 if path:
  temp=path.with_name('.'+uuid.uuid4().hex+'.tmp')
  try:
   row['auditPersisted']=True;path.parent.mkdir(exist_ok=True,parents=True);temp.write_text(json.dumps(row,ensure_ascii=False),encoding='utf-8');temp.replace(path)
  except OSError:row['auditPersisted']=False
  finally:
   try:temp.unlink(missing_ok=True)
   except OSError:pass
  with LOCK:REPORTS[pid]=copy.deepcopy(row)

def event(row,stage,**fields):
 row['events'].append(dict(stage=stage,at=int(time.time()*1000),**fields))

def plan(p,reason):
 if p.get('protocol')!='flashforge':return ['acquire-verified-file']
 if reason in ('no-candidates','no-compatible-candidate','thumbnail-mismatch','native-preview-unavailable','ambiguous-toolpaths','invalid-or-missing-file','file-content-changed'):
  return ['request-native-file','refresh-slicer-copies','acquire-verified-file']
 return ['acquire-verified-file','refresh-slicer-copies','acquire-verified-file-after-refresh']

def run(b,p,job,name,acquire,status):
 with LOCK:gate=GATES.setdefault(p['id'],threading.Lock())
 if not gate.acquire(blocking=False):return
 try:
  if not current(b,p,job,name):return
  key=context(b,p,job,name);row=load(b,p['id'],key)
  with LOCK:REPORTS[p['id']]=copy.deepcopy(row)
  initial=verify_file(b,p,job,name)
  if initial['verified']:
   row.update(phase='file-verified',recovered=True,verification=initial,trustedFile=initial);publish(b,p['id'],row);return
  if 0<row.get('nextInvestigationAt',0)-time.time()<=60:
   row.update(phase='waiting-evidence',recovered=False);publish(b,p['id'],row);return
  prior=status.get(p['id'],{});diagnosis=prior.get('diagnosis',{}) if prior.get('job')==job else {}
  reason=initial['reason'] if initial['reason'] not in ('unbound-file','file-bytes-unavailable') else diagnosis.get('reason','file-unavailable')
  actions=plan(p,reason);row.update(phase='diagnosing',reason=reason,plan=actions,cycles=row.get('cycles',0)+1,recovered=False)
  guarded=GuardedBackend(b,p,job,name,row.get('trustedFile') or {})
  event(row,'diagnosed',reason=reason,plannedActions=actions);publish(b,p['id'],row)
  for action in actions:
   if not current(b,p,job,name):
    row.update(phase='superseded',recovered=False);event(row,'aborted',reason='context-changed');publish(b,p['id'],row);return
   row.update(phase='repairing',action=action);event(row,'action-started',action=action);publish(b,p['id'],row)
   try:
    if action=='request-native-file':
     import current_file
     current_file.acquire(guarded,p,job,name)
    elif action=='refresh-slicer-copies':
     if hasattr(b,'DATA'):
      import creator_gcode
      creator_gcode.capture(b,p)
    else:
     # A budget slice is unfinished work, not new evidence. Continue the same
     # verified catalog before refreshing copies (which can rewrite aliases).
     previous_checked=-1
     for continuation in range(128):
      if not current(b,p,job,name):break
      acquire(guarded,p,job,name)
      from fleet_resilience import file_diagnosis
      scan=file_diagnosis(b,p)
      checked=scan.get('checkedSources')
      if scan.get('reason')!='scan-budget' or type(checked) is not int or checked<=previous_checked:break
      previous_checked=checked
      row.update(phase='recovering-file',diagnosis=scan,reason='scan-budget')
      event(row,'scan-continued',checkedSources=checked,remainingSources=scan.get('remainingSources'))
      publish(b,p['id'],row);b.notify()
   except Exception as error:event(row,'action-error',action=action,errorType=type(error).__name__)
   proof=verify_file(b,p,job,name)
   event(row,'verified' if proof['verified'] else 'not-resolved',action=action,reason=proof.get('reason'))
   row['verification']=proof
   if proof['verified']:
    row.update(phase='file-verified',recovered=True,nextInvestigationAt=0,trustedFile=proof)
    status[p['id']]=dict(job=job,ok=True,message='Archivo recuperado y verificado; esperando confirmación del visor.',recoveryVerified=True)
    publish(b,p['id'],row);b.notify();return
  if not current(b,p,job,name):row.update(phase='superseded',recovered=False)
  else:
   from fleet_resilience import file_diagnosis
   diagnosis=file_diagnosis(b,p);row.update(phase='waiting-evidence',reason=diagnosis['reason'],diagnosis=diagnosis,recovered=False,nextInvestigationAt=time.time()+60)
   status[p['id']]=dict(job=job,ok=False,message='La recuperación no está resuelta. Se volverá a investigar con evidencia reciente.',diagnosis=diagnosis,recoveryVerified=False)
  publish(b,p['id'],row);b.notify()
 finally:gate.release()

def viewer_report(b,pid,row):
 """One automatic viewer retry for a bound file; success needs a ready report."""
 if not hasattr(b,'DATA') or not hasattr(b,'vision'):return
 p=b.printer(pid);r=b.READINGS.get(pid,{})
 if not p:return
 job=b.vision.current_job(b,pid);name=r.get('filename');meta=b.gcode_info(pid) or {}
 if row.get('job')!=job or row.get('updated')!=meta.get('updated') or not current(b,p,job,name):return
 token=hashlib.sha256(json.dumps([context(b,p,job,name),meta.get('updated')]).encode()).hexdigest()
 viewer_id=row.get('viewerId','legacy');viewer_key=(pid,viewer_id)
 with LOCK:
  state=VIEWERS.get(viewer_key,{})
  if state.get('token')!=token:state=dict(token=token,attempted=False,phase='waiting')
  if row.get('phase')=='ready':state.update(phase='parsed-verified')
  elif row.get('phase')=='error' and not state['attempted']:
   state.update(phase='retry-requested',attempted=True,errorAttempt=row.get('attempt',0),job=job,updated=meta.get('updated'))
  elif row.get('phase')=='error' and row.get('attempt',0)>state.get('errorAttempt',0):state.update(phase='manual-review-required')
  state['timestamp']=int(time.time()*1000);VIEWERS[viewer_key]=state
  keys=sorted([k for k in VIEWERS if k[0]==pid],key=lambda k:VIEWERS[k].get('timestamp',0))
  for old in keys[:-16]:VIEWERS.pop(old,None)

def snapshot(b,pid):
 with LOCK:row=copy.deepcopy(REPORTS.get(pid,{}));viewers={k[1]:copy.deepcopy(v) for k,v in VIEWERS.items() if k[0]==pid};viewer=viewers.get('legacy',{})
 if not row:
  p=b.printer(pid);r=b.READINGS.get(pid,{})
  if p and r.get('filename'):
   row=load(b,pid,context(b,p,b.vision.current_job(b,pid),r['filename']))
 return dict(**{k:v for k,v in row.items() if k not in ('context','nextInvestigationAt')},viewer=viewer,viewers=viewers,usesRemoteAI=False,physicalSynchronizationVerified=False)
