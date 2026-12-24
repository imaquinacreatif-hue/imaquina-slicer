"""Bounded local evidence from a context-validated animation client; no controls."""
import hashlib,json,math,threading,uuid
LOCK=threading.RLock();CACHE={}
FIELDS=('headState','headLogical','headPhysical','headRevision','headVerified','nativeLayer','simulatedLayer','syncStatus','finalStatus')
def path(b,pid):return b.DATA/'animation_audit'/(hashlib.sha256(pid.encode()).hexdigest()+'.json')
def load(b,pid):
 key=(str(b.DATA),pid)
 if key not in CACHE:
  try:
   p=path(b,pid)
   if p.stat().st_size>65536:raise ValueError('size')
   v=json.loads(p.read_text())
   if not isinstance(v,dict) or v.get('schema')!=1 or not isinstance(v.get('events'),list):raise ValueError('schema')
   CACHE[key]=v
  except (OSError,ValueError,TypeError):CACHE[key]={'schema':1,'events':[]}
 return CACHE[key]
def record(b,pid,row):
 if not any(k in row for k in ('headState','nativeLayer','simulatedLayer')):return
 safe={k:v for k,v in row.items() if k in FIELDS and (v is None or type(v) in (int,float,bool) and (not isinstance(v,float) or math.isfinite(v)) or isinstance(v,str) and len(v)<=96)}
 with LOCK:
  old=load(b,pid);context=(row.get('job'),row.get('updated'))
  if (old.get('job'),old.get('updated'))!=context:old={'schema':1,'job':context[0],'updated':context[1],'events':[]}
  if old.get('latest')==safe:return
  old.update(latest=safe,clientReported=True,physicalSynchronizationVerified=False)
  old['events']=(old['events']+[dict(safe,timestamp=row.get('timestamp'))])[-64:]
  p=path(b,pid);temporary=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
  try:
   p.parent.mkdir(parents=True,exist_ok=True);old['persisted']=True;temporary.write_text(json.dumps(old,ensure_ascii=False),encoding='utf-8');temporary.replace(p);old['persisted']=True
  except OSError:old['persisted']=False
  finally:
   try:temporary.unlink(missing_ok=True)
   except OSError:pass
  CACHE[(str(b.DATA),pid)]=old
def snapshot(b,pid):
 if not hasattr(b,'DATA'):return {}
 with LOCK:
  v=load(b,pid)
  return json.loads(json.dumps(v)) if v.get('events') else {}
