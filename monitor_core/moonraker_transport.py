"""Moonraker transport; physical profiles, saved optical data and stock adapters are independent.
Read-only discovery of objects/config/webcams. No firmware changes or implicit controls.
"""
import moonraker_materials
import asyncio, hashlib, json, math, re, time, urllib.parse, urllib.request


def number(v):
 return v if type(v) in (int,float) and math.isfinite(v) else None


def endpoint(p):return f"http://{p['ip']}:{p['port']}"


def cached(b,p,name,seconds,load):
 # Never share data between endpoints or credentials, even for an unchanged ID.
 sig=hashlib.sha256(json.dumps([p.get(k) for k in ('id','ip','port','apiKey')]).encode()).hexdigest()
 key=('moonraker',sig,name);row=b.FILE_META.get(key)
 if row and time.monotonic()-row[0]<seconds:return row[1]
 value=load();b.FILE_META[key]=(time.monotonic(),value)
 return value


def camera_url(p,value):
 if not isinstance(value,str) or not value or len(value)>500:return None
 # Relative webcam paths are web-front-end paths, NOT relative to the API port.
 base=p.get('cameraOrigin') or f"http://{p['ip']}/"
 url=urllib.parse.urljoin(base,value);u=urllib.parse.urlsplit(url)
 if u.scheme!='http' or u.hostname!=p['ip'] or u.username or u.password or u.fragment:return None
 return url


def webcams(b,p):
 if __import__("snapmaker_u1").matches(p):
  native=__import__("snapmaker_u1").camera(p)
  if native:return native
 try:
  result=b.http_json(endpoint(p)+'/server/webcams/list',p.get('apiKey',''),timeout=2).get('result',{})
  rows=result.get('webcams',[])
 except Exception:return probe_camera(b,p,'unavailable')
 enabled=[v for v in rows if isinstance(v,dict) and v.get('enabled',True) and v.get('service','mjpegstreamer') in ('mjpegstreamer','mjpeg','uv4l-mjpeg')]
 # Multiple cameras need explicit choice; do not silently bind the wrong image.
 if len(enabled)!=1:return dict(cameraReported='',cameraDiscovery='selection-required') if enabled else probe_camera(b,p,'not-configured')
 item=enabled[0];url=camera_url(p,item.get('stream_url'))
 return dict(cameraReported=url or '',cameraDiscovery='configured-mjpeg' if url else 'unsupported-address-or-service',cameraOrientation={k:item.get(k,False if k!='rotation' else 0) for k in ('flip_horizontal','flip_vertical','rotation')})


def probe_camera(b,p,reason):
 # Read-only JPEG check of the existing shared LAN stream candidate. No commands,
 # scans, firmware access, redirects or assumptions based on a model name.
 if not hasattr(b,'local_opener'):return dict(cameraReported='',cameraDiscovery=reason)
 url=f"http://{p['ip']}:8080/?action=snapshot"
 try:
  with b.local_opener().open(urllib.request.Request(url,headers={'Accept':'image/jpeg'}),timeout=1.5) as response:
   body=response.read(1000000)
   if not body.startswith(b'\xff\xd8') or not body.endswith(b'\xff\xd9'):raise ValueError('not-jpeg')
  return dict(cameraReported=f"http://{p['ip']}:8080/?action=stream",cameraDiscovery='same-host-jpeg-probe',cameraStreamVerified=False)
 except Exception:return dict(cameraReported='',cameraDiscovery=reason)


def literal_tool_map(settings,names):
 result={}
 for name,cfg in settings.items():
  match=re.fullmatch(r'gcode_macro [tT](\d+)',name)
  if not match or not isinstance(cfg,dict):continue
  code=cfg.get('gcode','')
  # Conditional/template-dependent macros are not an identity proof.
  if not isinstance(code,str) or any(v in code for v in ('{','}')):continue
  targets=re.findall(r'^\s*ACTIVATE_EXTRUDER\s+EXTRUDER=(extruder\d*)\s*(?:;.*)?$',code,re.M|re.I)
  if len(targets)!=1 or targets[0] not in names:continue
  tool=0 if targets[0]=='extruder' else int(targets[0][8:])
  result[str(int(match[1]))]=tool
 if len(set(result.values()))!=len(result):return {}
 return result


def read(b,p):
 base=endpoint(p);key=p.get('apiKey','')
 names=cached(b,p,'objects',60,lambda:b.http_json(base+'/printer/objects/list',key)['result']['objects'])
 names=[v for v in names if isinstance(v,str)]
 selected=[v for v in names if v in ('print_stats','virtual_sdcard','display_status','webhooks','pause_resume','toolhead','motion_report','gcode_move','exclude_object','heater_bed','fan','AFC') or re.fullmatch(r'extruder\d*',v) or v.startswith(('heater_generic ','temperature_sensor ','fan_generic ','AFC_lane ','AFC_stepper ','AFC_extruder '))]
 query='&'.join(urllib.parse.quote(v,safe='') for v in selected)
 response=b.http_json(base+'/printer/objects/query?'+query,key)['result'];objs=response['status']
 def configuration():
  try:return b.http_json(base+'/printer/objects/query?configfile',key,timeout=2)['result']['status']['configfile'].get('settings',{})
  except Exception:return {}
 settings=cached(b,p,'configuration',60,configuration)
 ps=objs.get('print_stats',{});vs=objs.get('virtual_sdcard',{});bed=objs.get('heater_bed',{});info=ps.get('info') or {}
 status={'standby':'idle','complete':'completed'}.get(ps.get('state'),ps.get('state','unknown'))
 b.creator_support.capture_notices(b,p,dict(objs,status=status))
 filename=ps.get('filename','');meta={}
 if filename:
  try:meta=cached(b,p,'metadata:'+filename,60,lambda:b.http_json(base+'/server/files/metadata?filename='+urllib.parse.quote(filename,safe=''),key)['result'])
  except Exception:pass
 tool_names=sorted((v for v in names if re.fullmatch(r'extruder\d*',v)),key=lambda v:0 if v=='extruder' else int(v[8:]))
 active_name=objs.get('toolhead',{}).get('extruder');active_tool=(0 if active_name=='extruder' else int(active_name[8:])) if active_name in tool_names else None
 ext=objs.get(active_name or '',{});thermals=[];heaters=[];fans=[]
 for name in selected:
  v=objs.get(name,{})
  if 'temperature' in v and not name.startswith('temperature_sensor '):
   tool=(0 if name=='extruder' else int(name[8:])) if name in tool_names else None
   label='Cabezal T'+str(tool) if tool is not None else 'Cama' if name=='heater_bed' else name.split(' ',1)[-1]
   row=dict(name=label,actual=number(v.get('temperature')),target=number(v.get('target')),power=number(v.get('power')),heater=name)
   if tool is not None:row['physicalTool']=tool
   thermals.append(row)
   maximum=number(settings.get(name,{}).get('max_temp'))
   if number(v.get('target')) is not None and maximum is not None and maximum>0 and re.fullmatch(r'[a-zA-Z0-9_]+(?: [a-zA-Z0-9_]+)?',name):
    heaters.append(dict(heater='moon:'+name,name=label,label='Cabezal T'+str(tool+1) if tool is not None else label,minimum=0,maximum=int(maximum),nativeName=name))
  if name=='fan' or name.startswith('fan_generic '):
   speed=number(v.get('speed'));native=name[12:] if name.startswith('fan_generic ') else None
   if speed is not None and 0<=speed<=1 and (native is None or re.fullmatch(r'[a-zA-Z0-9_]+',native)):
    fans.append(dict(channel='moon:'+name,label=name,percent=round(speed*100),minimum=0,maximum=100,nativeName=native,physicalTool=None))
 position=objs.get('motion_report',{}).get('live_position')
 xyz=list(position[:3]) if isinstance(position,(list,tuple)) and len(position)>=3 and all(number(v) is not None for v in position[:3]) else None
 elapsed=number(ps.get('print_duration'));estimated=number(meta.get('estimated_time'));progress=number(vs.get('progress'));used=number(ps.get('filament_used'))
 mapping=literal_tool_map(settings,tool_names)
 afc_map=moonraker_materials.configured_map(settings,tool_names)
 published_map=moonraker_materials.runtime_map(objs,settings,tool_names)
 published_used=any(k not in afc_map for k in published_map)
 published_conflict=bool(published_map and any(k in afc_map and afc_map[k]!=v for k,v in published_map.items()))
 if published_conflict:afc_map={};mapping={}
 elif published_map:afc_map={**published_map,**afc_map}
 map_source='afc-published-lane-map' if published_used and not published_conflict else 'afc-config-explicit-map'
 if afc_map:mapping=afc_map
 from fleet_protocol import profile
 hardware=profile(p,{},getattr(getattr(b,'connection_setup',None),'CATALOG',()))
 physical_count=hardware['physicalHeads'] if hardware['headCountSource']!='unconfirmed-one-head' else None
 d=dict(ok=True,status=status,filename=filename,progress=max(0,min(100,progress*100)) if progress is not None else None,elapsed=elapsed,remaining=max(0,estimated-elapsed) if estimated is not None and elapsed is not None else None,estimatedDuration=estimated,layer=info.get('current_layer'),layers=info.get('total_layer'),thermals=thermals,nozzle=number(ext.get('temperature')),bed=number(bed.get('temperature')),speed=number(objs.get('motion_report',{}).get('live_velocity')),flow=None,position=xyz,positionSource='motion_report.live_position' if xyz else None,activeTool=active_tool,activeToolName=active_name,activeToolSource='toolhead',nozzleCount=physical_count,reportedExtruderObjects=len(tool_names),tools=[number(objs.get(v,{}).get('temperature')) for v in tool_names],perSlotConsumptionReported=False,cumulativeMeters=used/1000 if used is not None else None,telemetryProtocol='moonraker',toolHeadMap=mapping,toolHeadMapSource=(map_source if afc_map else 'klipper-config-literal-activate-extruder') if mapping else None,heaterCapabilities=heaters,fanChannels=fans,nativeCapabilities=dict(liveXYZ=xyz is not None,files=True,pause='pause_resume' in names),filePosition=number(vs.get('file_position')))
 # Separate interpreted G-code targets from instantaneous kinematic positions.
 # These targets may be ahead of physical execution; never relabel them live XYZ.
 gm=objs.get('gcode_move',{});target=gm.get('gcode_position');configured=gm.get('position');toolpos=objs.get('toolhead',{}).get('position')
 def xyz(v):return list(v[:3]) if isinstance(v,(list,tuple)) and len(v)>=3 and all(number(x) is not None for x in v[:3]) else None
 target=xyz(target);configured=xyz(configured);toolpos=xyz(toolpos)
 if target is not None:
  d.update(commandedPosition=target,commandedPositionSource='gcode_move.gcode_position',commandedPositionFrame='gcode',commandedPositionFilename=filename)
  d['nativeCapabilities']['commandedGcodeXYZ']=True
  if configured is not None:d['gcodeOriginShift']=[configured[i]-target[i] for i in range(3)]
  if configured is not None and toolpos is not None:d['commandTransformDelta']=[toolpos[i]-configured[i] for i in range(3)]
 current=objs.get('exclude_object',{}).get('current_object')
 if isinstance(current,str) and len(current)<=512:d.update(commandedObject=current,commandedObjectSource='exclude_object.current_object')
 d.update(moonraker_materials.normalize(objs,settings,active_tool))
 d.update(moonraker_materials.metadata(meta))
 d['cameraEnabled']=p.get('cameraEnabled',True) is not False
 d['extraTelemetry']={'sensors':{n:objs[n] for n in selected if n.startswith('temperature_sensor ')}}
 d.update(cached(b,p,'webcams',60,lambda:webcams(b,p)))
 if __import__("snapmaker_u1").matches(p):
  d.update(__import__("snapmaker_u1").telemetry(p,objs,mapping))
  d["u1FileCursor"]=__import__("u1_file_cursor").evidence(b,p,filename,vs)
 return d


def profile_compatible(profile,protocol):
 return profile['protocol']==protocol or protocol=='moonraker' and profile['protocol']!='manual'


def preserve_connection(old,new):
 """Keep hardware/optical data under the same ID. Never copy between machines."""
 if old.get('protocol')==new.get('protocol'):return new
 fields=('ip','port','serial','code','apiKey','camera','autoPort')
 routes=dict(old.get('connectionRoutes',{}))
 if old.get('protocol') in ('flashforge','moonraker'):routes[old['protocol']]={k:old.get(k) for k in fields}
 new['connectionRoutes']=routes
 # A connector capability declaration from the old route is not portable.
 for k in ('connectorCapabilities','discoveryIdentity','connectionPhase'):
  new.pop(k,None)
 return new


def heater_caps(p,r):
 from temperature_control import signature
 return dict(signature=signature(p),heaters=r.get('heaterCapabilities',[]) if r.get('telemetryProtocol')=='moonraker' else [])


def fan_caps(p,r):
 from temperature_control import signature
 return dict(signature=signature(p),fans=r.get('fanChannels',[]) if r.get('telemetryProtocol')=='moonraker' else [],perHeadReported=False)


async def set_value(b,p,payload,kind):
 from temperature_control import signature
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  current=b.printer(p['id']);r=b.READINGS.get(p['id'],{})
  if not current or current.get('protocol')!='moonraker' or signature(current)!=payload.get('signature'):raise ValueError('La conexión cambió. Abre de nuevo el control.')
  if current.get('allowControl') is False:raise ValueError('Control desactivado para esta impresora.')
  if not r.get('ok') or not -1000<=time.time()*1000-r.get('timestamp',0)<=15000:raise ValueError('No hay datos recientes; no se envió el cambio.')
  if kind=='heater':
   item=next((v for v in heater_caps(current,r)['heaters'] if v['heater']==payload.get('heater')),None);value=payload.get('target')
   if not item or type(value) not in (int,float) or not math.isfinite(value) or value!=int(value) or not 0<=value<=item['maximum']:raise ValueError('Objetivo de temperatura no válido.')
   name=item['nativeName']
   if not re.fullmatch(r'[a-zA-Z0-9_]+(?: [a-zA-Z0-9_]+)?',name):raise ValueError('Calentador no válido.')
   script=f'SET_HEATER_TEMPERATURE HEATER="{name}" TARGET={int(value)}'
  else:
   item=next((v for v in fan_caps(current,r)['fans'] if v['channel']==payload.get('channel')),None);value=payload.get('percent')
   if not item or type(value) not in (int,float) or not math.isfinite(value) or value!=int(value) or not 0<=value<=100:raise ValueError('Porcentaje de ventilador no válido.')
   name=item.get('nativeName')
   if name is not None and not re.fullmatch(r'[a-zA-Z0-9_]+',name):raise ValueError('Ventilador no válido.')
   script=f'SET_FAN_SPEED FAN={name} SPEED={value/100:.4f}' if name else f'M106 S{round(value*255/100)}'
  try:reply=await asyncio.to_thread(b.http_json,endpoint(current)+'/printer/gcode/script',current.get('apiKey',''),'POST',dict(script=script))
  except Exception:raise ValueError('Recepción sin confirmar. Revisa el valor reportado antes de volver a enviarlo.') from None
  if not isinstance(reply,dict) or reply.get('result')!='ok':raise ValueError('El servidor no confirmó el cambio. Revisa el valor reportado.')
 b.notify();return dict(ok=True,status='accepted',message='Solicitud aceptada; esperando el valor reportado por la impresora.')

async def cancel(b,p,expected_job,confirmed):
 if confirmed is not True or not expected_job:raise ValueError('Confirma la cancelación del trabajo activo')
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  current=b.printer(p['id']);r=b.READINGS.get(p['id'],{})
  from temperature_control import signature
  if not current or signature(current)!=signature(p) or current.get('allowControl') is False:raise ValueError('La conexión cambió; no se envió la orden')
  if not r.get('ok') or not -1000<=time.time()*1000-r.get('timestamp',0)<=15000 or r.get('status') not in ('printing','paused'):raise ValueError('No hay impresión activa con datos recientes')
  if b.vision.current_job(b,p['id'])!=expected_job:raise ValueError('El trabajo cambió; no se envió la orden')
  try:reply=await asyncio.to_thread(b.http_json,endpoint(current)+'/printer/print/cancel',current.get('apiKey',''),'POST')
  except Exception:raise ValueError('Cancelación sin confirmar. Revisa la impresora antes de volver a enviarla.') from None
  if not isinstance(reply,dict) or reply.get('result')!='ok':raise ValueError('El servidor no confirmó la cancelación')
 b.notify();return dict(ok=True,message='Cancelación aceptada; esperando confirmación del estado de la impresora.')

async def adopt_route(b,payload):
 """User explicitly chooses the two records of the same physical printer.
 Preserve both histories; move only the active connection to the original ID.
 """
 source_id=payload.get('source');target_id=payload.get('target')
 if payload.get('confirmed') is not True or not source_id or not target_id or source_id==target_id:raise ValueError('Selecciona el registro original de esta misma impresora.')
 ids=sorted([source_id,target_id])
 async with b.POLL_LOCKS.setdefault(ids[0],asyncio.Lock()):
  async with b.POLL_LOCKS.setdefault(ids[1],asyncio.Lock()):
   with b.LOCK,b.connect() as c:
    source=b.printer(source_id);target=b.printer(target_id);r=b.READINGS.get(source_id,{})
    if not source or not target or source.get('protocol')!='moonraker' or target.get('protocol') not in ('flashforge','moonraker'):raise ValueError('Selecciona una conexión Moonraker y el registro original de esta misma impresora.')
    if not r.get('ok') or r.get('telemetryProtocol')!='moonraker' or not -1000<=time.time()*1000-r.get('timestamp',0)<=15000:raise ValueError('Comprueba primero la conexión Moonraker; no hay datos recientes.')
    if any(v['id'] not in ids and v.get('ip')==source.get('ip') for v in b.printers()):raise ValueError('La dirección también está registrada en otro equipo.')
    updated=dict(target)
    for k in ('protocol','ip','port','apiKey','autoPort'):updated[k]=source.get(k)
    updated=preserve_connection(target,updated)
    updated['camera']=source.get('camera') or ''
    updated['connectionTransferredFrom']=source_id
    # Keep source data accessible without polling the same physical printer twice.
    archived=preserve_connection(source,dict(source,protocol='manual',ip='',visionEnabled=False,cameraEnabled=False,connectionTransferredTo=target_id))
    b.write(c,'printer',updated);b.write(c,'printer',archived)
   b.READINGS.pop(target_id,None);b.READINGS.pop(source_id,None)
   b.camera.stop(source_id);b.camera.stop(target_id)
 b.notify();return dict(ok=True,id=target_id,message='Conexión aplicada al registro original. Ambos historiales se conservaron.')

async def enable_camera(b,payload):
 if type(payload.get('enabled')) is not bool:raise ValueError('Selecciona el estado de la cámara.')
 pid=payload.get('id')
 async with b.POLL_LOCKS.setdefault(pid,asyncio.Lock()):
  with b.LOCK,b.connect() as c:
   p=b.printer(pid)
   if not p or p.get('protocol')!='moonraker':raise ValueError('Selecciona una conexión Moonraker.')
   p=dict(p,cameraEnabled=payload['enabled']);b.write(c,'printer',p)
  b.camera.stop(pid)
 b.notify();return dict(ok=True,message='Cámara habilitada; esperando verificar el video.' if payload['enabled'] else 'Cámara desactivada.')
