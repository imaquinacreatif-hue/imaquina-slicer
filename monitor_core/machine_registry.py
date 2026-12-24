"""Persistent, data-driven machine profiles; never enables an unverified command.
C5P stays on the exact approved engine/configuration path.
"""
import copy,hashlib,json,math,re
from pathlib import Path
SCHEMA=1;CORE='alfa.1'
ROOT=Path(__file__).resolve().parent
CATALOG=json.loads((ROOT/'printer-catalog.json').read_text(encoding='utf-8'))
PROFILES={};_STAMP=object()
def refresh():
 global PROFILES,_STAMP
 try:st=(ROOT/'machine_profiles.json').stat();stamp=(st.st_mtime_ns,st.st_size)
 except OSError:stamp=None
 if stamp==_STAMP:return
 _STAMP=stamp
 try:
  data=json.loads((ROOT/'machine_profiles.json').read_text(encoding='utf-8'));profiles=data['profiles']
  if data.get('schema')!=SCHEMA or not isinstance(profiles,dict) or not all(isinstance(v,dict) and v.get('id')==k for k,v in profiles.items()):raise ValueError('registry schema')
  PROFILES=profiles
 except (OSError,ValueError,KeyError,TypeError):PROFILES={}
refresh()

def normalized(value):return re.sub('[^a-z0-9]','',str(value or '').lower())
def protected(p):
 text=normalized(p.get('catalogId') or p.get('model') or p.get('name'))
 legacy=not p.get('catalogId') and normalized(p.get('brand'))=='flashforge' and p.get('protocol')=='moonraker' and normalized(p.get('model')) in ('','flashforge') and p.get('physicalHeadCount') in (None,4)
 return ('creator5' in text or text=='c5p' or legacy) and 'ad5x' not in text
def identify(p):
 refresh()
 if p.get('catalogId') in PROFILES:return p['catalogId']
 brand=normalized(p.get('brand'));model=normalized(p.get('model') or p.get('name'))
 for key in PROFILES:
  entry=next((v for v in CATALOG if v['id']==key),{})
  if brand and brand==normalized(entry.get('brand')) and model==normalized(entry.get('model')):return key
 if brand=='creality' and re.fullmatch(r'(?:creality)?ender3v3ke(?:[a-z0-9]{4})?',model):return 'creality-ender-3-v3-ke'
 return 'generic:'+str(p.get('protocol') or 'manual')
def descriptor(p):
 key=identify(p)
 return copy.deepcopy(PROFILES.get(key,dict(id=key,name='Modelo por confirmar',renderer='generic',kinematics='unconfirmed',physicalHeads=None,bedSize=None,scene=None,status='profile-required')))
def binding(p):
 if protected(p):return None
 profile=descriptor(p);prior=p.get('machineProfile') or {};same=prior.get('profileId')==profile['id']
 if prior.get('schema')==SCHEMA and prior.get('identity')==[p.get(k) for k in ('brand','model','catalogId','protocol')] and isinstance(prior.get('profileId'),str) and not prior['profileId'].startswith('generic:') and prior['profileId'] not in PROFILES:return copy.deepcopy(prior)
 return dict(schema=SCHEMA,core=CORE,profileId=profile['id'],profileRevision=profile.get('revision',1),identity=[p.get(k) for k in ('brand','model','catalogId','protocol')],overrides=copy.deepcopy(prior.get('overrides',{})) if same and isinstance(prior.get('overrides'),dict) else {})
def attach(p):
 result=dict(p);wanted=binding(p)
 if wanted is not None:result['machineProfile']=wanted
 return result
def capabilities(p,r):
 fresh=r.get('ok') is True and type(r.get('timestamp')) in (int,float) and -1000<=__import__('time').time()*1000-r['timestamp']<=15000
 protocol=p.get('protocol');declared=p.get('connectorCapabilities') or {};profile=descriptor(p)
 pause=protocol!='creality' and __import__('fleet_runtime').pause_capable(p)
 camera=p.get('cameraEnabled') is not False and bool(p.get('camera') or r.get('cameraReported'))
 xyz=r.get('position') or (r.get('nativeNotices') or {}).get('detail',{}).get('coordinate')
 live=fresh and isinstance(xyz,list) and len(xyz)>=3 and all(type(v) in (int,float) and math.isfinite(v) for v in xyz[:3])
 return dict(gcode='integrated',scene='integrated' if profile.get('renderer')!='generic' else 'profile-required',fileRecovery='available' if protocol in ('flashforge','moonraker','octoprint','creality') or __import__('fleet_runtime').supports(protocol) and declared.get('files') is True else 'not-reported',nativeXYZ='reported' if live else 'not-reported',pauseResume='available' if pause else 'not-implemented',automaticAIPause='requires-camera-and-calibration' if pause and camera else 'camera-required' if pause else 'not-implemented',camera='configured' if camera else 'camera-required',thermalControl='capability-gated',fanControl='capability-gated',nativeMessages='available-when-reported',noProgressNotice='integrated' if protocol in ('flashforge','moonraker','creality') else 'not-implemented',filamentColour='declared-override' if (p.get('machineProfile') or {}).get('overrides',{}).get('filamentColor') else 'native-when-reported-or-gcode',connection='recent' if fresh else 'waiting')
def snapshot(fleet,readings):
 return {p['id']:dict(profile=descriptor(p),binding=binding(p),capabilities=capabilities(p,readings.get(p['id'],{})),physicalValidation='pending',release='V.Alfa') for p in fleet if not protected(p)}
def set_override(b,payload):
 pid=payload.get('id');colour=payload.get('filamentColor')
 if colour is not None and (not isinstance(colour,str) or not re.fullmatch(r'#[0-9A-Fa-f]{6}',colour)):raise ValueError('Color de filamento no válido')
 with b.LOCK,b.connect() as c:
  p=b.printer(pid)
  if not p or protected(p):raise ValueError('Este perfil conserva su configuración aprobada')
  wanted=binding(p)
  if payload.get('profileId')!=wanted['profileId']:raise ValueError('El modelo cambió; abre de nuevo el perfil')
  if descriptor(p).get('physicalHeads')!=1 or descriptor(p).get('renderer')!='cartesian-bed-y':raise ValueError('Este ajuste requiere un solo cabezal físico')
  updated=dict(p,machineProfile=wanted)
  if colour is None:updated['machineProfile']['overrides'].pop('filamentColor',None)
  else:updated['machineProfile']['overrides']['filamentColor']=colour.upper()
  b.write(c,'printer',updated)
 b.notify();return dict(ok=True,message='Perfil guardado en este monitor')
