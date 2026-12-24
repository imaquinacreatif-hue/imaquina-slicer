"""Persisted print sessions. Global-counter attribution is explicitly approximate."""
import math,time,uuid,ff_materials
DENSITIES={'PLA':1.24,'PETG':1.27,'ABS':1.04,'ASA':1.07,'TPU':1.21}
def number(v):
 try:
  n=float(v);return n if math.isfinite(n) and n>=0 else None
 except (TypeError,ValueError):return None
def grams(meters,slot):
 material=slot.get('material','').upper();density=number(slot.get('density')) or next((v for k,v in DENSITIES.items() if k in material),None)
 return round(meters*math.pi*(1.75/2)**2*density,2) if density else None
def slots(p,r):
 count=int(p.get('slotCount',1 if p['id']=='ender' else 4))
 result=[]
 for sid in range(1,count+1):
  local=next((s for s in p.get('spools',[]) if s['slot']==sid),{})
  reported=next((s for s in r.get('slots',[]) if s['slot']==sid),{})
  real=reported or next((s for s in p.get('observedSlots',[]) if s['slot']==sid),{})
  s=dict(slot=sid,name=local.get('name',f'Bobina {sid}'),material=real.get('material') or local.get('material',''),color=real.get('color') or local.get('color','#999999'),present=real.get('present'),source='printer' if reported else 'cached' if real else 'manual',density=local.get('density'),initialGrams=local.get('initialGrams'),spoolId=local.get('spoolId'))
  result.append(s)
 return result
def file_materials(run):
 used=[t for t in run.get('planned',[]) if (number(t.get('grams')) or 0)>0]
 if not used and run.get('plannedToolCount')==1 and len(run.get('planned',[]))==1:used=run['planned']
 return used
def used_slots(run):
 """Resolve positive-use file materials; never assume tool N means slot N+1."""
 used=file_materials(run)
 if not used:return []
 observed=run.get('observedSlotsUsed',[])
 if len(used)==1 and observed:
  material=str(used[0].get('material','')).strip().upper()
  actual=[s['slot'] for s in run['slots'] if s['slot'] in observed and str(s.get('material','')).strip().upper()==material]
  if len(actual)==len(observed):return actual
  return []
 mapped=[]
 for tool in used:
  material=str(tool.get('material','')).strip().upper();color=str(tool.get('color','')).upper()
  matches=[s for s in run['slots'] if str(s.get('material','')).strip().upper()==material and str(s.get('color','')).upper()==color]
  explicit=next((s for s in run['slots'] if s['slot']==tool.get('slot') and str(s.get('material','')).strip().upper()==material),None)
  target=explicit or (matches[0] if len(matches)==1 else None)
  if target is None:return []
  if target['slot'] not in mapped:mapped.append(target['slot'])
 return mapped
def resolve_unassigned(run):
 mapped=used_slots(run);run['usedSlots']=mapped
 if len(mapped)==1 and run.get('unassignedMeters',0)>0:
  target=next(s for s in run['slots'] if s['slot']==mapped[0])
  target['meters']+=run['unassignedMeters'];target['grams']=grams(target['meters'],target);run['unassignedMeters']=0;run['attribution']='single-file-material'
 return run
def track(b,p,r):
 from creator_support import is_creator
 if is_creator(p,r):
  from creator_consumption import track as creator_track
  return creator_track(b,p,r)
 now=r['timestamp'];pid=p['id'];key='monitor-'+pid
 with b.LOCK,b.connect() as c:
  record=c.execute('SELECT data FROM records WHERE id=?',(key,)).fetchone()
  import json
  t=json.loads(record[0]) if record else {'id':key,'run':None,'previous':None}
  run=t.get('run');prev=t.get('previous');
  if run:ff_materials.quarantine(run)
  status=r.get('status');running=status in ('printing','paused','heating');filename=r.get('filename') or 'Impresión sin nombre';elapsed=number(r.get('elapsed'));counter=number(r.get('cumulativeMeters'));palette=slots(p,r)
  def finish(reason):
   if not run:return
   run['status']=reason;run['finished']=now
   if elapsed is not None and filename==run['name'] and elapsed>0:run['duration']=elapsed;run['durationSource']='printer'
   elif run.get('lastElapsed'):run['duration']=run['lastElapsed'];run['durationSource']='lastReading'
   else:run['duration']=(run.get('lastSeen',now)-run['firstSeen'])/1000;run['durationSource']='observed'
   b.write(c,'run',run)
  restarted=run and running and (filename!=run['name'] or elapsed is not None and prev and prev.get('elapsed') is not None and elapsed+15<prev['elapsed'])
  if restarted:finish('unknown');run=None;prev=None
  if running and run is None:
   # A lifetime counter from an earlier session is not a job baseline.
   if prev and (now-prev['timestamp']>15000 or elapsed is not None and elapsed>30):prev=None
   run=dict(id='run-'+uuid.uuid4().hex,printer=pid,name=filename,status='printing',firstSeen=now,lastSeen=now,partial=not prev or prev.get('status') in ('printing','paused','heating') or elapsed is not None and elapsed>30,slots=[dict(s,meters=0,grams=grams(0,s)) for s in palette],unassignedMeters=0,totalMeters=0,counterObserved=counter is not None,issues=[],planned=r.get('planned',[]),plannedToolCount=r.get('plannedToolCount'),protocol=p.get('protocol'),machineModel=r.get('machineModel') or p.get('brand') or pid,slotEvidenceVersion=2 if r.get('activeSlotSource')=='unverified-configured-selector' else 1)
  if run:
   if r.get('displaySlot') and status=='printing':run['reportedSlotsUsed']=sorted(set(run.get('reportedSlotsUsed',[]))|{r['displaySlot']})
   for target in run['slots']:
    current=next((s for s in palette if s['slot']==target['slot']),None)
    if target['meters']==0 and current and current['source']=='printer':
     for key in ('material','color','present','source'):target[key]=current[key]
   if status:
    run['lastSeen']=now
    if prev:
     seconds=(now-prev['timestamp'])/1000;sid=r.get('activeSlot')
     if 0<seconds<=15 and sid is not None and sid==prev.get('activeSlot') and status=='printing' and prev.get('status')=='printing':
      target=next((v for v in run['slots'] if v['slot']==sid),None)
      if target:target['activeSeconds']=(target.get('activeSeconds') or 0)+seconds
    if counter is not None:run['counterObserved']=True
    if elapsed is not None and elapsed>0:run['lastElapsed']=elapsed
    if r.get('planned'):run['planned']=r['planned'];run['plannedToolCount']=r.get('plannedToolCount');ff_materials.quarantine(run)
    if counter is not None and prev and prev.get('counter') is not None:
     delta=counter-prev['counter'];gap=(now-prev['timestamp'])/1000
     reason='counterReset' if delta<0 else 'counterJump' if delta>10 else 'gap' if gap>15 or gap<=0 else 'jobBoundary' if prev.get('filename') not in (None,filename) else None
     if reason:
      if reason not in run['issues']:run['issues'].append(reason)
      run['partial']=True
      audit=run.setdefault('counterExclusions',[])
      audit.append(dict(timestamp=now,previousTimestamp=prev['timestamp'],before=prev['counter'],after=counter,delta=delta,reason=reason))
      del audit[:-32]
      delta=0
     run.setdefault('counterBaseline',dict(timestamp=prev['timestamp'],meters=prev['counter']))
     run['counterLast']=dict(timestamp=now,meters=counter)
     if not reason and 0<=delta<=10 and 0<gap<=15 and status=='printing' and prev.get('status')=='printing':
      r['filamentRateMetersMin']=delta/gap*60
      active_material=next((v for v in palette if v['slot']==r.get('activeSlot')),None)
      if active_material and prev.get('activeSlot')==r.get('activeSlot') and prev.get('activeMaterial')==active_material.get('material') and prev.get('activeColor')==active_material.get('color'):r['filamentRateGramsMin']=grams(delta/gap*60,active_material)
      tool=r.get('activeTool')
      if tool is not None and tool==prev.get('activeTool'):
       head=run.setdefault('heads',{}).setdefault(str(tool),dict(tool=tool,meters=0,grams=0,slots={},unassignedMeters=0))
       head['meters']+=delta
       if active_material and prev.get('activeSlot')==r.get('activeSlot') and prev.get('activeMaterial')==active_material.get('material') and prev.get('activeColor')==active_material.get('color'):
        key=str(active_material['slot'])+':'+active_material['material'];part=head['slots'].setdefault(key,dict(active_material,meters=0));part['meters']+=delta
       else:head['unassignedMeters']+=delta
       masses=[grams(v['meters'],v) for v in head['slots'].values()];head['grams']=round(sum(masses),2) if head['unassignedMeters']==0 and all(v is not None for v in masses) else None
      elif delta>0:run['unassignedHeadMeters']=run.get('unassignedHeadMeters',0)+delta
     if delta<0:
      if 'counterReset' not in run['issues']:run['issues'].append('counterReset')
     elif delta>0:
      run['totalMeters']+=delta
      active=r.get('activeSlot')
      if active and active not in run.setdefault('observedSlotsUsed',[]):run['observedSlotsUsed'].append(active)
      materials=file_materials(run);current=next((s for s in palette if s['slot']==active),{})
      if len(materials)==1 and active and current.get('material') and str(current['material']).strip().upper()!=str(materials[0].get('material','')).strip().upper() and 'materialMismatch' not in run['issues']:run['issues'].append('materialMismatch')
      mapped=used_slots(run);sid=active or (mapped[0] if len(mapped)==1 else None);oldslot=prev.get('activeSlot') or (mapped[0] if len(mapped)==1 else None)
      same=sid and sid==oldslot and (len(mapped)==1 or gap<=15) and delta<=10 and status!='unknown' and prev.get('status')!='unknown'
      target=next((s for s in run['slots'] if s['slot']==sid),None)
      current=next((s for s in palette if s['slot']==sid),{})
      if same and target and target['color']==current.get('color') and target['material']==current.get('material') and target.get('spoolId')==current.get('spoolId'):
       target['meters']+=delta;target['grams']=grams(target['meters'],target)
      else:run['unassignedMeters']+=delta
      if gap>15 and 'gap' not in run['issues']:run['issues'].append('gap')
    resolve_unassigned(run)
    b.write(c,'run',run)
    if running:
     run['status']=status;run['progress']=r.get('progress');b.write(c,'run',run)
    elif status in ('completed','failed','error','idle'):
     # Idle by itself cannot distinguish a successful finish from cancellation.
     finish('completed' if status=='completed' else 'failed' if status in ('failed','error') else 'unknown');run=None
   t['run']=run
  t['previous']=dict(status=status,timestamp=now,counter=counter,filename=filename,activeSlot=r.get('activeSlot'),activeTool=r.get('activeTool'),activeMaterial=next((v.get('material') for v in palette if v['slot']==r.get('activeSlot')),None),activeColor=next((v.get('color') for v in palette if v['slot']==r.get('activeSlot')),None),elapsed=elapsed)
  b.write(c,'monitor',t)
 return run
