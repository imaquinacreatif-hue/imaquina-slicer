"""Creator accounting keeps global totals across replacement heads.
Head allocation is an estimate from consecutive, corroborated selections.
"""
import json,time,uuid
import monitoring

def track(b,p,r):
 now=r['timestamp'];pid=p['id'];key='monitor-'+pid
 with b.LOCK,b.connect() as c:
  row=c.execute('SELECT data FROM records WHERE id=?',(key,)).fetchone()
  t=json.loads(row[0]) if row else dict(id=key,run=None,previous=None)
  run=t.get('run');prev=t.get('previous');status=r.get('status');filename=r.get('filename') or 'Impresión sin nombre'
  if run and run.get('creatorAccountingVersion')!=2:
   # Legacy absolute-counter totals cannot be attributed to this print.
   run['priorUnverifiedConsumption']=json.loads(json.dumps({k:run.get(k) for k in ('totalMeters','creatorTotalGrams','slots','heads','unassignedMeters')}))
   run.update(creatorAccountingVersion=2,totalMeters=0,unassignedMeters=0,unassignedHeadMeters=0,heads={},partial=True,usedSlots=[])
   run.pop('creatorTotalGrams',None);run.pop('consumptionMaterials',None)
   for slot in run.get('slots',[]):slot.update(meters=0,grams=monitoring.grams(0,slot))
   run.setdefault('issues',[]).append('legacyCounterTotalsUnverified');prev=None
  counter=monitoring.number(r.get('cumulativeMeters'));elapsed=monitoring.number(r.get('elapsed'))
  running=status in ('printing','paused','heating','error') and bool(r.get('filename'))
  def finish(reason):
   if run:
    run['status']=reason;run['finished']=now;run['duration']=run.get('lastElapsed',0);run['durationSource']='lastReading';b.write(c,'run',run)
  restarted=run and running and (filename!=run['name'] or elapsed is not None and prev and prev.get('elapsed') is not None and elapsed+15<prev['elapsed'])
  if restarted:finish('unknown');run=None;prev=None
  if running and run is None:
   run=dict(id='run-'+uuid.uuid4().hex,printer=pid,name=filename,status=status,firstSeen=now,lastSeen=now,partial=bool(elapsed and elapsed>0),slots=[dict(s,meters=0,grams=monitoring.grams(0,s)) for s in monitoring.slots(p,r)],unassignedMeters=0,unassignedHeadMeters=0,totalMeters=0,counterObserved=counter is not None,issues=[],planned=r.get('planned',[]),plannedToolCount=r.get('plannedToolCount'),protocol=p.get('protocol'),machineModel=r.get('machineModel'),slotEvidenceVersion=2,creatorAccountingVersion=2,heads={},usedSlots=[])
   # First absolute value is a baseline, not material used by this print.
   if counter is not None and counter>0:
    run['partial']=True;run['issues'].append('initialCounterBaselineOnly')
   prev=None
  evidence=r.get('consumptionEvidence')
  if run:
   run['lastSeen']=now;run['lastElapsed']=elapsed if elapsed is not None else run.get('lastElapsed',0)
   run['counterObserved']=run.get('counterObserved') or counter is not None
   if r.get('planned'):run['planned']=r['planned'];run['plannedToolCount']=r.get('plannedToolCount')
   if evidence:
    sid=evidence['slot'];run['usedSlots']=sorted(set(run.get('usedSlots',[]))|{sid})
    slot=next((s for s in run['slots'] if s['slot']==sid),None)
    if slot and not slot.get('material'):slot.update(material=evidence['material'],color=evidence.get('color'))
    material_key=str(sid)+':'+evidence['material']+':'+str(evidence.get('color'))
    run.setdefault('consumptionMaterials',{})[material_key]=dict(material=evidence['material'],color=evidence.get('color'))
   delta=0;gap=(now-prev['timestamp'])/1000 if prev else 0
   if prev and counter is not None and prev.get('counter') is not None:
    delta=counter-prev['counter']
    if delta<0:
     # Preserve consumed meters before reset; resume tally from the new counter.
     run['partial']=True;run['issues'].append('creatorCounterReset');delta=counter
    if delta>10 or gap<=0:
     run['partial']=True;run['issues'].append('counterJump');delta=0
    if gap>15:run['partial']=True;run['issues'].append('gap')
   if delta>0:
    run['totalMeters']+=delta
    before=prev.get('evidence') if prev else None
    stable=evidence and before==evidence and 0<gap<=15 and status=='printing' and prev.get('status')=='printing'
    if stable:
     sid=evidence['slot'];tool=evidence['tool'];slot=next(s for s in run['slots'] if s['slot']==sid)
     slot['meters']+=delta
     if slot.get('material')==evidence['material']:
      mass=monitoring.grams(delta,dict(material=evidence['material']));slot['grams']=round((slot.get('grams') or 0)+mass,4) if mass is not None and slot.get('grams') is not None else None
     else:slot['grams']=None
     h=run['heads'].setdefault(str(tool),dict(tool=tool,meters=0,grams=0,slots={},unassignedMeters=0,attribution='estimated-selector-and-temperature'))
     part=h['slots'].setdefault(str(sid)+':'+evidence['material'],dict(slot= sid,material=evidence['material'],color=evidence.get('color'),meters=0))
     h['meters']+=delta;part['meters']+=delta;part['grams']=monitoring.grams(part['meters'],part)
     masses=[v['grams'] for v in h['slots'].values()];h['grams']=round(sum(masses),2) if all(v is not None for v in masses) else None
     h['material']=evidence['material'];h['massSource']='creator-head-estimate'
     r['filamentRateMetersMin']=delta/gap*60
    else:run['unassignedMeters']+=delta;run['unassignedHeadMeters']+=delta
   if counter is not None:run['counterLast']=dict(timestamp=now,meters=counter)
   if counter is not None and 'counterBaseline' not in run:run['counterBaseline']=counter
   # Unknown transitions still have a mass when all observed materials match.
   materials=list(run.get('consumptionMaterials',{}).values())
   families={s.get('material','').upper() for s in materials}
   if len(families)==1:
    mass=monitoring.grams(run['totalMeters'],materials[0]);run['creatorTotalGrams']=mass
   else:run.pop('creatorTotalGrams',None)
   run['issues']=sorted(set(run['issues']));run['progress']=r.get('progress');run['status']=status
   b.write(c,'run',run)
   if not running and status in ('completed','idle','failed'):
    finish('completed' if status=='completed' else 'failed' if status=='failed' else 'unknown');run=None
  t['run']=run;t['previous']=dict(timestamp=now,counter=counter,filename=filename,status=status,elapsed=elapsed,evidence=evidence)
  b.write(c,'monitor',t)
 return run
