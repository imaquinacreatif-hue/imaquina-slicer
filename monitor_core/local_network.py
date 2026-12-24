"""Read-only fleet evidence and current LAN interfaces. No new native commands."""
import time,math
import printer_discovery
ROUTES={}
def signature():return tuple(sorted(printer_discovery.interfaces()))
def changed(pid):
 now=signature();old=ROUTES.get(pid);ROUTES[pid]=now
 return old is not None and now!=old

def compatibility(b):
 now=time.time()*1000;rows=[]
 for p in b.printers():
  r=b.READINGS.get(p['id'],{});fresh=bool(r.get('ok') and 0<=now-r.get('timestamp',0)<15000);meta=b.gcode_info(p['id']);job=b.vision.current_job(b,p['id'])
  bound=bool(job and meta and meta.get('jobFilename') and meta.get('jobId')==job and meta.get('jobFilename')==r.get('filename'))
  entry=getattr(b.camera,'HUBS',{}).get(p['id']);hub=entry[1] if isinstance(entry,tuple) and len(entry)==2 else entry;recent=bool(hub and getattr(hub,'frame',None) and time.time()-getattr(hub,'updated',0)<5)
  protocol=p.get('protocol');caps=r.get('nativeCapabilities',{})
  rows.append(dict(id=p['id'],name=p.get('name') or p.get('model') or p['id'],model=p.get('model',''),protocol=protocol,liveReading=fresh,cameraFrameRecent=recent,gcodeBound=bound,liveXYZ=fresh and isinstance(r.get('position'),list) and len(r['position'])==3 and all(type(v) in (int,float) and math.isfinite(v) for v in r['position']),nativeLayer=fresh and r.get('layer') is not None,controlsDeclared=bool(caps.get('pause') or p.get('connectorCapabilities',{}).get('pause') or protocol=='flashforge'),physicalAcceptance='pendiente',firmwareChanged=False))
 for row in rows:row.update(__import__('network_access').policy(row['protocol']))
 return dict(interfaces=[dict(address=ip,broadcast=bcast) for ip,bcast in signature()],printers=rows,scope='local-network',remoteInternetAccess=False,physicalAcceptanceCertified=False)
