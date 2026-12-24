"""U1-only interpretation of reported hardware. Never sends print/heater commands."""
import re

def matches(p):
 if p.get('protocol')!='moonraker':return False
 model=re.sub(r'[^a-z0-9]','',str(p.get('model','')).lower());brand=str(p.get('brand','')).strip().lower()
 return p.get('catalogId')=='snapmaker-u1' or model=='snapmakeru1' or model=='u1' and brand in ('','snapmaker')

def telemetry(p,objs,current_map):
 if not matches(p):return {}
 names=['extruder','extruder1','extruder2','extruder3'];rows=[objs.get(n,{}) for n in names]
 valid=all(type(v.get('extruder_index')) is int and v['extruder_index']==i and v.get('state') in ('ACTIVATE','PARKED') and type(v.get('active_pin')) is bool and type(v.get('park_pin')) is bool for i,v in enumerate(rows))
 active=[i for i,v in enumerate(rows) if v.get('state')=='ACTIVATE' and v.get('active_pin') is True and v.get('park_pin') is False]
 native=objs.get('toolhead',{}).get('extruder');selected=names.index(native) if native in names else None
 valid=valid and len(active)==1 and selected==active[0] and all(i==selected or v.get('state')=='PARKED' and v.get('park_pin') is True and v.get('active_pin') is False for i,v in enumerate(rows))
 # The U1 profile binds T0..T3 to the four reported extruder_index values.
 # An explicit configured map takes precedence; contradictory configuration is
 # not silently overwritten with a profile assumption.
 mapping={str(i):i for i in range(4)}
 conflict=any(str(k) not in mapping or mapping[str(k)]!=v for k,v in current_map.items())
 valid=valid and not conflict
 changing=any(v.get('activating_move') is True for v in rows)
 result=dict(u1Native=dict(schema=1,hardwareValidated=valid,activePhysical=selected if valid else None,changing=changing,headStates=[dict(index=i,state=v.get('state'),active=v.get('active_pin'),parked=v.get('park_pin')) for i,v in enumerate(rows)],mapSource='u1-profile-and-native-extruder-index' if valid else None,reason='configured-map-conflict' if conflict else 'native-hardware-confirmed' if valid else 'head-state-unconfirmed',physicalSynchronizationVerified=False))
 if valid:result.update(toolHeadMap=mapping,toolHeadMapSource='snapmaker-u1-native-extruder-index')
 return result

def camera(p):
 if not matches(p) or p.get('cameraEnabled') is False or p.get('camera'):return None
 from moonraker_transport import endpoint
 return dict(cameraReported=endpoint(p)+'/server/files/camera/monitor.jpg',cameraDiscovery='u1-native-snapshot-pending-verification',cameraStreamVerified=False)
