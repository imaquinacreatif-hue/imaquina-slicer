"""Explicit per-heater setpoints; no scheduling, retry, G-code or motion changes.
Wire format follows bundled flashforge_python_api1.6.0 TempControl.
Model limits follow official Flashforge product/manual specifications.
"""
import asyncio,hashlib,json,math,re,time

def signature(p):
 return hashlib.sha256(json.dumps([p.get(k) for k in ('id','protocol','ip','port','serial','model')],separators=(',',':')).encode()).hexdigest()

def profile(p,r):
 if p.get('protocol')!='flashforge':return None
 model=re.sub(r'[^a-z0-9]','',str(r.get('machineModel') or p.get('model') or p.get('catalogId') or '').lower())
 if 'creator5pro' in model:return dict(heads=4,nozzle=320,bed=120,chamber=65,creator=True)
 if 'creator5' in model:return dict(heads=4,nozzle=320,bed=120,chamber=None,creator=True)
 if 'ad5x' in model:return dict(heads=1,nozzle=300,bed=110,chamber=None,creator=False)
 return None

def capabilities(p,r):
 if r.get('connectionRoute')=='flashforge-owner-cloud':return dict(signature=signature(p),heaters=[],connectionLimit='Canal no implementado por nube; acceso local aprobado conservado.')
 if p.get('protocol')=='moonraker':return __import__('moonraker_transport').heater_caps(p,r)
 if p.get('protocol')=='creality':
  from creality_temperature import capabilities as native_capabilities
  return native_capabilities(p,r)
 limits=profile(p,r)
 if not limits:return dict(signature=signature(p),heaters=[])
 result=[]
 for row in r.get('thermals',[]):
  name=str(row.get('name',''));m=re.fullmatch(r'Cabezal T(\d+)',name,re.I)
  heater=None;maximum=None;label=name
  if m and int(m[1])<limits['heads']:
   index=int(m[1]);heater='tool:'+str(index);maximum=limits['nozzle'];label='Cabezal T'+str(index+1)
  elif name.lower()=='cama':heater='bed';maximum=limits['bed']
  elif name.lower()=='cámara térmica' and limits['chamber'] is not None:heater='chamber';maximum=limits['chamber']
  if heater and type(row.get('target')) in (int,float) and math.isfinite(row['target']):result.append(dict(heater=heater,name=name,label=label,minimum=0,maximum=maximum))
 return dict(signature=signature(p),heaters=result)

def command_args(limits,heater,target):
 args=dict(rightNozzle=-200,leftNozzle=-200,platform=-200,chamber=-200)
 if limits['creator']:args['nozzles']=[-200]*4
 if heater.startswith('tool:'):
  index=int(heater.split(':')[1])
  if limits['creator']:args['nozzles'][index]=target  # literal0 switches a Creator nozzle off
  else:args['rightNozzle']=target if target else -100
 else:args['platform' if heater=='bed' else 'chamber']=target if target else -100
 return args

async def set_target(b,p,payload):
 if p.get('protocol')=='moonraker':return await __import__('moonraker_transport').set_value(b,p,payload,'heater')
 if p.get('protocol')=='creality':
  from creality_temperature import set_target as native_set_target
  return await native_set_target(b,p,payload)
 # Only this explicit endpoint sends a temperature request. A state refresh,
 # opening a dialog, confirmation polling or an error never resends a command.
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  current=b.printer(p['id'])
  if not current or signature(current)!=payload.get('signature'):raise ValueError('La conexión cambió. Abre de nuevo el objetivo de esta impresora.')
  r=b.READINGS.get(p['id'],{})
  if not r.get('ok') or time.time()-r.get('timestamp',0)/1000>15 or r.get('timestamp',0)>time.time()*1000+1000:raise ValueError('No hay datos recientes de la impresora; no se envió el cambio.')
  caps=capabilities(current,r);heater=next((h for h in caps['heaters'] if h['heater']==payload.get('heater')),None)
  if not heater:raise ValueError('Este calentador no admite edición con el adaptador actual.')
  target=payload.get('target')
  if type(target) not in (int,float) or not math.isfinite(target) or target!=int(target) or not heater['minimum']<=target<=heater['maximum']:raise ValueError('Introduce una temperatura entera entre 0 y '+str(heater['maximum'])+' °C.')
  target=int(target)
  if not current.get('serial') or not current.get('code'):raise ValueError('Falta el acceso LAN de esta impresora; no se envió el cambio.')
  # Nothing is guessed from a slot/active tool. The addressed physical heater
  # comes from the exact row selected and a server-side capability whitelist.
  args=command_args(profile(current,r),heater['heater'],target)
  body=dict(serialNumber=current['serial'],checkCode=current['code'],payload=dict(cmd='temperatureCtl_cmd',args=args))
  try:reply=await asyncio.to_thread(b.http_json,f"http://{current['ip']}:{current['port']}/control",'', 'POST',body)
  except Exception as error:raise ValueError('No se pudo confirmar la recepción. El cambio podría haberse aplicado; revisa el objetivo reportado antes de volver a enviarlo.') from None
  if not isinstance(reply,dict) or type(reply.get('code')) is not int or reply['code']!=0:raise ValueError('La impresora no confirmó el cambio de temperatura.')
 b.notify()
 return dict(ok=True,status='accepted',heater=heater['heater'],target=target,message='Solicitud aceptada por la impresora; esperando el objetivo reportado.')
