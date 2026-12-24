"""One fleet contract, derived hardware profiles and trusted shared-asset repair.
No printer commands, firmware changes or copying of another machine's toolpath.
"""
import hashlib,json,math,re,threading,time,uuid
from pathlib import Path
ENGINE='shared-c5p-gcode'
SCHEMA=1
FEATURES=('automatic-binding','layer-clock','pause-resume','late-join','physical-heads','camera-optional','active-fan','thermal-states','startup-phases','native-motion-evidence')
REPORTS={};LOCK=threading.RLock();ASSET_CACHE={}

def head_count(value):
 return value if type(value) is int and 1<=value<=16 else None

def profile(p,r=None,catalog=()):
 r=r or {};entry=next((v for v in catalog if v.get('id')==p.get('catalogId')),{})
 text=' '.join(str(v or '') for v in (p.get('catalogId'),p.get('model'),r.get('machineModel'))).lower()
 ad5x='ad5x' in text;creator=bool(re.search(r'creator[- ]?5',text)) and not ad5x
 configured_heads=p.get('physicalHeadCount')
 if 'physicalHeadCount' in p.get('autoSpecificationFields',[]) and p.get('technicalSpecsIdentity')!=[p.get(k) for k in ('brand','model','catalogId')]:configured_heads=None
 bundled=__import__('machine_registry').descriptor(p) if not __import__('machine_registry').protected(p) else {}
 known=next((v for v in (head_count(r.get('nozzleCount')),head_count(configured_heads),head_count(entry.get('physicalHeadCount')),head_count(bundled.get('physicalHeads'))) if v is not None),None)
 # Known physical models override material-slot counts and invalid saved profiles.
 heads=1 if ad5x else 4 if creator else known or 1
 camera_flag=r.get('nativeNotices',{}).get('detail',{}).get('camera')
 camera=p.get('cameraEnabled') is not False and camera_flag not in (0,False) and bool(p.get('camera') or r.get('cameraReported') or p.get('protocol')=='flashforge')
 import supervisor
 dims,dimension_source=supervisor.dimensions(p,r,catalog)
 if not dims and isinstance(bundled.get('bedSize'),list) and len(bundled['bedSize'])==3:dims=list(bundled['bedSize']);dimension_source='bundled-model-profile'
 if not dims and (ad5x or creator):dims=[220,220,220] if ad5x else [256,256,256];dimension_source='verified-model'
 return dict(dimensionSource=dimension_source,**({'bedSize':dims[:2]} if dims else {}),physicalHeads=heads,movingCarriages=1,cameraAvailable=camera,creatorProfile=creator,headCountSource='model' if ad5x or creator else 'reported-or-profile' if known else 'unconfirmed-one-head',viewProtocol='shared-xy-61',**({'nativePositionMode':'ad5x-detail-coordinate'} if ad5x else {'nativePositionMode':'moonraker-live-position'} if p.get('protocol')=='moonraker' else {}))

def desired(p,r=None,catalog=()):
 return dict(schema=SCHEMA,engine=ENGINE,reference='C5P',shared=True,commandTiming=True,cameraRequired=False,features=list(FEATURES),profile=profile(p,r,catalog))

def registration(p,r=None,catalog=()):
 result=__import__('machine_registry').attach(p);result['animationProtocol']=desired(result,r,catalog);return result

def audit(b,fleet,conn=None):
 reports={}
 for p in fleet:
  binding=__import__('machine_registry').binding(p)
  profile_changed=binding is not None and p.get('machineProfile')!=binding
  if profile_changed:p['machineProfile']=binding
  wanted=desired(p,b.READINGS.get(p['id'],{}),b.connection_setup.CATALOG)
  prior=p.get('animationProtocol');changed=prior!=wanted
  if changed or profile_changed:
   p['animationProtocol']=wanted
   if conn is not None:b.write(conn,'printer',p)
   else:
    with b.LOCK,b.connect() as c:b.write(c,'printer',p)
  with LOCK:
   previous=REPORTS.get(p['id'],{})
   report=dict(engine=ENGINE,reference='C5P',schema=SCHEMA,status='repaired' if prior is not None and changed else 'initialized' if changed else previous.get('status','verified'),configurationVerified=True,features=list(FEATURES),profile=wanted['profile'],checkedAt=int(time.time()*1000),repairedFields=[k for k in wanted if not isinstance(prior,dict) or prior.get(k)!=wanted[k]] if changed else previous.get('repairedFields',[]),recovery='native-thumbnail-verified-copy' if p.get('protocol')=='flashforge' else 'printer-file-api' if p.get('protocol') in ('moonraker','octoprint') or p.get('connectorCapabilities',{}).get('files') else 'linked-file-required')
   REPORTS[p['id']]=report;reports[p['id']]=dict(report)
 return reports

def recovery_needed(b,p):
 # Capability gate, not a brand/model exception. Thumbnail and job identity
 # remain mandatory in creator_gcode.match(require_thumbnail=True).
 if p.get('protocol')!='flashforge':return False
 r=b.READINGS.get(p['id'],{})
 if not r.get('ok') or not r.get('filename') or r.get('status') not in ('printing','paused','heating') or not 0<=time.time()*1000-r.get('timestamp',0)<15000:return False
 job=b.vision.current_job(b,p['id'])
 if not job:return False
 meta=b.gcode_info(p['id'])
 return not meta or meta.get('jobId')!=job or meta.get('jobFilename')!=r['filename']

def integrity(base):
 """Repair only from bundled reference bytes matching the release manifest."""
 base=Path(base);manifest=base/'fleet_protocol_manifest.json'
 try:
  expected=json.loads(manifest.read_text(encoding='utf-8'))['assets']
 except (OSError,ValueError,KeyError):return dict(ok=False,status='reference-missing',assets=[],message='No se pudo verificar el módulo compartido; reinstala esta entrega.')
 checks=[]
 with LOCK:
  for name,digest in expected.items():
   if Path(name).name!=name or not re.fullmatch(r'[a-z0-9_.-]+',name):return dict(ok=False,status='invalid-reference',assets=[])
   target=base/name;reference=base/'protocol_reference'/name
   try:
    st=target.stat();signature=(st.st_mtime_ns,st.st_size)
    cached=ASSET_CACHE.get(str(target))
    if cached and cached[:2]==(signature,digest):checks.append(dict(cached[2]));continue
    good=hashlib.sha256(target.read_bytes()).hexdigest()==digest
   except OSError:good=False
   state='verified'
   if not good:
    try:
     data=reference.read_bytes()
     if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('reference mismatch')
     temp=target.with_name('.'+name+'.'+uuid.uuid4().hex+'.repair')
     try:temp.write_bytes(data);temp.replace(target)
     finally:temp.unlink(missing_ok=True)
     if hashlib.sha256(target.read_bytes()).hexdigest()!=digest:raise ValueError('repair mismatch')
     state='repaired'
    except (OSError,ValueError):state='repair-required'
   check=dict(asset=name,status=state);checks.append(check)
   if state!='repair-required':
    st=target.stat();ASSET_CACHE[str(target)]=((st.st_mtime_ns,st.st_size),digest,dict(check))
 return dict(ok=all(c['status']!='repair-required' for c in checks),status='repaired' if any(c['status']=='repaired' for c in checks) else 'verified' if all(c['status']=='verified' for c in checks) else 'repair-required',assets=checks)
