"""Compact, portable mass-per-meter profiles learned from complete weighed jobs."""
import math,json,time
from pathlib import Path
from monitoring import number,DENSITIES,file_materials
SCHEMA='imaquina-consumption-v1'
FIELDS=('n','sumMeters','sumGrams','sumMM','sumMG','sumGG','sumRates','sumRateSquared')
def family(material):return str(material or '').strip().upper()
def key(run,material):return '|'.join((str(run.get('protocol','unknown')),str(run.get('machineModel') or run.get('printer','unknown')),family(material)))
def nominal(material):
 density=next((v for k,v in DENSITIES.items() if k in family(material)),None)
 return math.pi*(1.75/2)**2*density if density else None
def eligibility(run):
 if not run.get('finished') or run.get('status')!='completed':return None,'El trabajo no tiene finalización correcta confirmada por la máquina.'
 if run.get('partial'):return None,'El seguimiento es parcial; faltan intervalos verificados para calibrar.'
 if any(v in run.get('issues',[]) for v in ('gap','counterJump','jobBoundary')):return None,'El contador presenta cortes o saltos; se conserva el pesaje sin entrenar.'
 if 'materialMismatch' in run.get('issues',[]):return None,'El material activo contradice al archivo; se conserva el pesaje sin entrenar.'
 if 'counterReset' in run.get('issues',[]):return None,'El contador se reinició; este trabajo no calibra el perfil.'
 meters=number(run.get('totalMeters'))
 if not run.get('counterObserved') or meters is None or meters<=0:return None,'No hay una longitud válida para comparar con la báscula.'
 planned=file_materials(run)
 if not planned:return None,'La máquina no entregó los materiales del archivo; no se usará una asignación manual.'
 materials={family(t.get('material')) for t in planned}
 if '' in materials or len(materials)!=1:return None,'La mezcla de materiales requiere pesos separados por material; se guarda sin entrenar.'
 material=next(iter(materials))
 if material in ('UNKNOWN','DESCONOCIDO','SIN REGISTRAR'):return None,'La máquina no identificó un material utilizable para calibrar.'
 weights=run.get('calibrationWeights')
 if not weights:return None,'Faltan los pesos de pieza y residuos.'
 total=sum(weights[k] for k in ('piece','purge','tower','other'))
 rate=total/meters
 base=nominal(material);low,high=(.25*base,4*base) if base else (.1,40)
 if not low<=rate<=high:return None,'Peso o longitud fuera del intervalo de comprobación; revisa las mediciones.'
 return (key(run,material),material,meters,total),'Muestra completa y material confirmado por el archivo de la máquina.'
def stats(material):return dict(material=material,**{k:0 for k in FIELDS})
def add(target,source):
 for k in FIELDS:target[k]+=source.get(k,0)
def derived(row):
 n=row['n'];rate=row['sumMG']/row['sumMM'] if row['sumMM'] else 0
 mean=row['sumRates']/n if n else 0;cv=math.sqrt(max(0,row['sumRateSquared']/n-mean*mean))/mean if mean else 1
 rmse=math.sqrt(max(0,row['sumGG']-2*rate*row['sumMG']+rate*rate*row['sumMM'])/n) if n else 0
 relative=rmse/(row['sumGrams']/n) if row['sumGrams'] and n else 1
 base=nominal(row['material']);ready=bool(n>=3 and cv<=.15 and relative<=.15 and ((.25*base<=rate<=4*base) if base else (.1<=rate<=40)))
 return dict(row,gramsPerMeter=rate,ready=ready,variation=cv,trainingError=relative)
def seed(b,c):
 old=c.execute("SELECT data FROM records WHERE id='calibration-seed'").fetchone()
 if old:return json.loads(old[0]).get('profiles',{})
 profiles={};path=b.BASE/'perfil_consumo.json'
 try:
  data=json.loads(path.read_text())
  if data.get('schema')==SCHEMA:
   for k,row in data.get('profiles',{}).items():
    if isinstance(k,str) and len(k)<=300 and isinstance(row,dict) and all(number(row.get(f)) is not None for f in FIELDS) and row['n']==int(row['n']) and 3<=row['n']<=1000000 and len(str(row.get('material','')))<=80:
     checked=derived(dict(material=row['material'],**{f:row[f] for f in FIELDS}))
     if checked['ready']:profiles[k]=checked
 except (OSError,ValueError,TypeError,KeyError,OverflowError):profiles={}
 b.write(c,'calibration-seed',dict(id='calibration-seed',profiles=profiles));return profiles
def rebuild(b,c):
 rows={k:dict(material=v['material'],**{f:v[f] for f in FIELDS}) for k,v in seed(b,c).items()}
 for (text,) in c.execute("SELECT data FROM records WHERE kind='run'"):
  run=json.loads(text)
  if not run.get('calibrationWeights'):continue
  sample,reason=eligibility(run);run['calibrationStatus']='accepted' if sample else 'excluded';run['calibrationReason']=reason
  if sample:
   k,material,m,g=sample;row=rows.setdefault(k,stats(material));rate=g/m
   add(row,dict(n=1,sumMeters=m,sumGrams=g,sumMM=m*m,sumMG=m*g,sumGG=g*g,sumRates=rate,sumRateSquared=rate*rate))
  b.write(c,'run',run)
 profiles={k:derived(v) for k,v in rows.items()};b.write(c,'calibration-profiles',dict(id='calibration-profiles',profiles=profiles,updated=int(time.time()*1000)));return profiles
def profiles(b,c):
 row=c.execute("SELECT data FROM records WHERE id='calibration-profiles'").fetchone()
 return json.loads(row[0])['profiles'] if row else rebuild(b,c)
def decorate(run,profiles):
 """Keep raw counters and theoretical historical values; calculate a separate estimate."""
 run=json.loads(json.dumps(run));lookup={}
 for slot in run.get('slots',[]):
  profile=profiles.get(key(run,slot.get('material')),{})
  if profile.get('ready'):
   slot['grams']=round(slot.get('meters',0)*profile['gramsPerMeter'],2);slot['gramsPerMeter']=profile['gramsPerMeter'];slot['massSource']='calibrated';slot['calibrationSamples']=profile['n']
   lookup[slot['slot']]=profile
  else:slot['massSource']='nominal'
 used=run.get('usedSlots',[])
 if used and all(sid in lookup for sid in used):run['massSource']='calibrated'
 else:run['massSource']='nominal'
 # An unknown color does not prevent mass conversion when the machine's
 # file metadata identifies one material for every used tool. Keep slot
 # attribution unresolved and never apply this shortcut to mixed materials.
 planned=file_materials(run)
 materials={family(t.get('material')) for t in planned}
 if len(materials)==1 and 'materialMismatch' not in run.get('issues',[]):
  material=next(iter(materials));profile=profiles.get(key(run,material),{})
  factor=profile.get('gramsPerMeter') if profile.get('ready') else nominal(material)
  if factor is not None and factor>0:
   for head in run.get('heads',{}).values():
    meters=number(head.get('meters'))
    parts=head.get('slots',{}).values()
    if meters is not None and all(family(part.get('material'))==material for part in parts):
     head['grams']=round(meters*factor,2)
     head['massSource']='single-file-material-calibrated' if profile.get('ready') else 'single-file-material-nominal'
     head['material']=material
 sample,reason=eligibility(run)
 if sample:
  k,material,meters,measured=sample;profile=profiles.get(k,{});run['weighingComparison']={'measured':measured,'nominal':round(meters*nominal(material),2) if nominal(material) else None,'adjusted':round(meters*profile['gramsPerMeter'],2) if profile.get('ready') else None}
 return run
