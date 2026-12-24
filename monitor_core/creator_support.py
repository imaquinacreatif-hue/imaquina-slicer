"""Creator-only telemetry additions. Do not change the AD5X adapter."""
import json, math, re, time, uuid, threading

def is_creator(p, r=None):
 text=' '.join(str(v or '') for v in (p.get('catalogId'),p.get('model'),(r or {}).get('machineModel')))
 return bool(re.search(r'creator[- ]?5',text,re.I)) and not re.search(r'ad5x',text,re.I)

def deposition(p,r):
 if not is_creator(p,r):return True
 try:return r.get('ok') is True and r.get('status')=='printing' and float(r.get('layer') or 0)>=1
 except (TypeError,ValueError):return False

def consumption_evidence(p,r):
 """Separate approximate accounting from the existing slot/filament display."""
 if not is_creator(p,r):return
 station=r.get('nativeMaterialState',{}).get('station') or {}
 fields=r.get('nativeMaterialState',{}).get('fields') or {}
 targets=fields.get('nozzleTargetTemps') or []
 temps=fields.get('nozzleTemps') or r.get('tools') or []
 selected=station.get('currentSlot',station.get('current_slot'))
 try:selected=int(selected)
 except (TypeError,ValueError):selected=None
 hot=[]
 for i,t in enumerate(targets):
  try:
   if float(t)>=170 and i<len(temps) and abs(float(temps[i])-float(t))<=15:hot.append(i)
  except (TypeError,ValueError):pass
 # Firmware selection plus one matching hot head is evidence for an estimate,
 # not a per-head sensor. Multiple hot heads or a transition stay unassigned.
 valid=selected in (1,2,3,4) and hot==[selected-1] and station.get('stateAction',station.get('state_action'))==4 and not r.get('slotChanging')
 material=next((s for s in r.get('slots',[]) if s.get('slot')==selected and s.get('present') is not False),{})
 r['consumptionEvidence']=dict(tool=selected-1,slot=selected,material=material.get('material',''),color=material.get('color'),source='selector-and-single-hot-head-estimate') if valid and material.get('material') else None

def diagnostic_fields(detail,p=None):
 """Bounded native telemetry for troubleshooting; redact auth and image payloads."""
 p=p or {};secrets=[str(p.get(k) or '') for k in ('serial','code','apiKey','detectorToken')]
 private=re.compile(r'password|passwd|token|secret|auth|serial|checkcode|apikey|accesscode|image|thumbnail|capture|credential',re.I)
 def clean(value,depth=0):
  if depth>6:return '[límite de profundidad]'
  if isinstance(value,dict):return {str(k)[:100]:clean(v,depth+1) for k,v in list(value.items())[:120] if not private.search(str(k))}
  if isinstance(value,list):return [clean(v,depth+1) for v in value[:40]]
  if isinstance(value,str):
   text=value[:2000]
   for secret in secrets:
    if secret and (text==secret or len(secret)>=6 and secret in text):text=text.replace(secret,'[omitido]')
   return text
  if isinstance(value,(int,float,bool)) or value is None:return value if not isinstance(value,float) or math.isfinite(value) else None
  return '[tipo no exportable]'
 return clean(detail)

def native_fields(detail):return diagnostic_fields(detail)

def notice_messages(detail,printer=None):
 """Collect explicit firmware notice fields, including nested messages and lists.
 Never export arbitrary telemetry values or authentication/configuration fields.
 """
 result=[];seen=set()
 text_keys={'message','messages','msg','errormessage','errormsg','warningmessage','warningmsg','notice','notices','notification','notifications','alert','alerts','error','errors','warning','warnings','fault','faults','statemessage','displaymessage','errmsg','warnmsg','errorinfo','warninginfo','messagelist','dialogmessage','prompt','alarm','alarms','statusmessage','statustext','errortext','warningtext','pausemessage','pausereason','stopreason','errorreason','warningreason','errordetails','tips','tip'}
 secret=re.compile(r'password|token|secret|auth|serial|checkcode|apikey|accesscode',re.I)
 def clean(value):
  if isinstance(value,bool) or not isinstance(value,(str,int,float)):return ''
  text=str(value).strip()[:2000]
  return '' if text.lower() in ('','0','none','null','ok','success','e0000') else text
 def add(code,text):
  code=clean(code);text=clean(text)
  if not code and not text:return
  pair=(code,text)
  if pair in seen:return
  seen.add(pair);result.append(('native:'+code+':'+text,code,text or 'La impresora reportó el código '+code+'. Revisa su pantalla.','native'))
 def walk(value,depth=0,notice=False):
  if depth>8 or len(result)>=100:return
  if isinstance(value,dict):
   safe={re.sub(r'[_ -]','',str(k)).lower():v for k,v in value.items() if not secret.search(str(k))}
   codes={k:clean(v) for k,v in safe.items() if k in ('errorcode','warningcode','faultcode','noticecode','notificationcode','errcode','warncode') or k=='code' and (notice or 'message' in safe)}
   used=set()
   for key,item in safe.items():
    if key in ('doorstatus','coverstatus','lidstatus','topcoverstatus'):
     model=str((printer or {}).get('model') or safe.get('model') or '').lower()
     unsupported='ad5x' in model or ('creator' in model and 'pro' not in model)
     if not unsupported and isinstance(item,str) and item.strip().lower() in ('open','opened'):
      label='Puerta o cubierta abierta' if key=='doorstatus' else 'Cubierta superior abierta'
      add('sensor-'+key,label+' · estado recibido de la impresora')
    elif key in text_keys or notice and key in ('text','description','content','title'):
     prefix='warning' if key.startswith('warning') else 'error' if key.startswith('error') else 'fault' if key.startswith('fault') else 'notice'
     code=codes.get(prefix+'code') or codes.get('code') or ''
     if isinstance(item,(dict,list)):walk(item,depth+1,True)
     else:
      if clean(item):add(code,item);used.add(code)
    elif key=='webhooks' and isinstance(item,dict) and item.get('state')=='ready':continue
    elif isinstance(item,(dict,list)):walk(item,depth+1,False)
   for code in codes.values():
    if code and code not in used:add(code,'')
  elif isinstance(value,list):
   for item in value[:100]:walk(item,depth+1,notice)
  elif notice:add('',value)
 walk(detail)
 return result

# Read-only observation, independent of animation, AI and printer controls.
_NOTICE_SAMPLES={};_NOTICE_LOCK=threading.RLock()
def progress_notice(p,detail,now):
 # Retired: waiting/purge guesses do not identify a native machine fault.
 return None

def capture_notices(b,p,detail):
 if not isinstance(detail,dict):return
 detail=diagnostic_fields(detail,p);fields=native_fields(detail);pid=p['id'];now=int(time.time()*1000)
 inner=detail.get('detail') if isinstance(detail.get('detail'),dict) else detail
 status=str(detail.get('status',detail.get('state',inner.get('status','')))).lower();pending=notice_messages(detail,p)
 if isinstance(detail.get('pause_resume'),dict) and detail['pause_resume'].get('is_paused') is True:status='paused'
 if isinstance(detail.get('webhooks'),dict) and detail['webhooks'].get('state') in ('shutdown','error'):status='error'
 if status in ('pause','paused','pausing','error') and not pending:
  pending.append(('state:'+status,'','La impresora reporta '+status+'. Revisa el mensaje en su pantalla.','state'))
 with b.LOCK,b.connect() as c:
  rid='notices-'+pid;row=c.execute('SELECT data FROM records WHERE id=?',(rid,)).fetchone()
  record=json.loads(row[0]) if row else dict(id=rid,printer=pid,events=[])
  active={key for key,_,_,_ in pending}
  for event in record['events']:
   if event.get('active') and event['key'] not in active:event['active']=False;event['resolvedAt']=now
  for key,code,msg,source in pending:
   job_filename=inner.get('printFileName') or inner.get('filename')
   if key=='preparation' and job_filename:
    for previous in record['events']:
     if previous.get('active') and previous['key']==key and previous.get('jobFilename')!=job_filename:previous['active']=False;previous['resolvedAt']=now
   event=next((v for v in reversed(record['events']) if v['key']==key and v.get('active')),None)
   if event:event['lastSeen']=now
   else:record['events'].append(dict(id=uuid.uuid4().hex,key=key,code=code,message=msg,source=source,active=True,attended=False,firstSeen=now,lastSeen=now,jobFilename=job_filename))
  kept={e['id'] for e in [e for e in record['events'] if e.get('attended')][-24:]}
  record['events']=[e for e in record['events'] if not e.get('attended') or e['id'] in kept];record['fields']=fields;record['timestamp']=now;b.write(c,'machine-notices',record)
 b.notify()

def attend(b,pid,iid):
 with b.LOCK,b.connect() as c:
  row=c.execute('SELECT data FROM records WHERE id=? AND kind=?',('notices-'+pid,'machine-notices')).fetchone()
  record=json.loads(row[0]) if row else None
  event=next((v for v in record['events'] if v['id']==iid),None) if record else None
  if not event:raise ValueError('El aviso ya no está disponible')
  event['attended']=True;event['attendedAt']=int(time.time()*1000);b.write(c,'machine-notices',record)
 b.notify()

def view_records(rows):
 return {d['printer']:{**d,'events':[e for e in d.get('events',[]) if e.get('source')!='inferred']} for _,k,d in rows if k=='machine-notices'}


def read_progress(p,r,detail):
 """Creator numeric progress comes from the authenticated raw /detail fields.
 Filament selection and consumption fields deliberately remain untouched.
 """
 if not is_creator(p,r) or not isinstance(detail,dict):return
 for source,target in (('printLayer','layer'),('targetPrintLayer','layers'),('printDuration','elapsed')):
  value=detail.get(source)
  try:
   number=float(value)
   if not isinstance(value,bool) and math.isfinite(number) and number>=0:
    r[target]=int(number) if target in ('layer','layers') and number.is_integer() else number
  except (TypeError,ValueError):pass
 value=detail.get('printProgress')
 try:
  number=float(value)
  if not isinstance(value,bool) and math.isfinite(number) and 0<=number<=1:r['progress']=number*100
 except (TypeError,ValueError):pass
 value=detail.get('estimatedTime')
 try:
  number=float(value)
  if not isinstance(value,bool) and math.isfinite(number) and number>=0:r['remaining']=number
 except (TypeError,ValueError):pass
 r['creatorProgressSource']='detail'
