"""FlashForge material evidence. Configured currentSlot is not proven live use.
Keep a small, redacted in-memory timeline without additional printer requests.
"""
import re,math,time,threading
from collections import defaultdict,deque
HISTORY=defaultdict(lambda:deque(maxlen=32));LOCK=threading.Lock()
PRIVATE=re.compile(r'password|token|secret|check.?code|serial|cloud|register|mac.?address|api.?key|rfid',re.I)
RELEVANT=re.compile(r'slot|matl|material|filament|feed|extrud|tool|nozzle|head|purge',re.I)
def safe(value,depth=0):
 if depth>5:return None
 if hasattr(value,'model_dump'):value=value.model_dump(by_alias=True)
 elif not isinstance(value,(str,int,float,bool,list,tuple,dict,type(None))) and hasattr(value,'__dict__'):value=vars(value)
 if isinstance(value,dict):return {str(k)[:80]:safe(v,depth+1) for k,v in list(value.items())[:100] if not PRIVATE.search(str(k)) and not str(k).startswith('_')}
 if isinstance(value,(tuple,list)):return [safe(v,depth+1) for v in value[:32]]
 if isinstance(value,str):return value[:160]
 if isinstance(value,float):return value if math.isfinite(value) else None
 return value if isinstance(value,(int,bool,type(None))) else None

def evidence(raw,station):
 fields=safe(raw) or {}
 return {'station':safe(station),'fields':{k:v for k,v in fields.items() if RELEVANT.search(k)} if isinstance(fields,dict) else {}}

def capture(pid,r):
 sample={k:r.get(k) for k in ('filename','status','progress','layer','elapsed','reportedSlot','activeSlot','activeSlotSource','cumulativeMeters','nativeMaterialState')}
 sample['timestamp']=int(time.time()*1000)
 with LOCK:HISTORY[pid].append(sample)
def history(pid):
 with LOCK:return list(HISTORY.get(pid,()))

def quarantine(run):
 """Preserve old values for audit; prevent known-unverified multicolor attribution.
Global meters and durations are preserved. Never redistribute by planned weights.
"""
 if run.get('protocol')!='flashforge' or run.get('slotEvidenceVersion')==2:return run
 materials=[x for x in run.get('planned',[]) if (x.get('grams') or 0)>0]
 if (run.get('plannedToolCount') or 0)<=1 and len(materials)<=1:return run
 run['legacySlotAttribution']=[dict(s) for s in run.get('slots',[]) if s.get('meters',0)>0]
 for s in run.get('slots',[]):s['meters']=0;s['grams']=0 if s.get('grams') is not None else None;s['activeSeconds']=None
 run['unassignedMeters']=run.get('totalMeters',0);run['observedSlotsUsed']=[];run['usedSlots']=[];run.pop('attribution',None)
 for head in run.get('heads',{}).values():head['slots']={};head['unassignedMeters']=head.get('meters',0);head['grams']=None
 run['slotEvidenceVersion']=2
 if 'unverifiedSlotAttribution' not in run.setdefault('issues',[]):run['issues'].append('unverifiedSlotAttribution')
 return run


def color(value):
 value=str(value or '').strip().lstrip('#')
 return '#'+value.upper() if re.fullmatch(r'[0-9a-fA-F]{6}',value) else '#999999'

def reported_selection(detail,palette,status):
 """Display firmware selection separately from verified consumption attribution."""
 station=detail.get('matlStationInfo') or {};valid={s['slot'] for s in palette if s.get('present') is not False}
 def slot(value):
  try:n=int(value)
  except (ValueError,TypeError):return None
  return n if n in valid else None
 selected=slot(station.get('currentSlot'));loaded=slot(station.get('currentLoadSlot'))
 live=status in ('printing','paused','heating')
 return dict(displaySlot=selected if live else None,loadedSlot=loaded,slotDisplaySource='printer-currentSlot' if selected and live else 'not-reported',slotChanging=bool(live and selected and loaded and selected!=loaded))
