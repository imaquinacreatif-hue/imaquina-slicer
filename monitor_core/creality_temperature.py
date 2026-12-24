"""Explicit native Ender KE heater commands, isolated from FlashForge transport.
Wire: CrealityOfficial/CrealityPrint DeviceInterface.SetTargetNozzleTemp /
SetTargetBedTempTemp: method=set, nozzleTempControl, bedTempControl{num,val}.
No automatic replay; success means sent, never fictitious target confirmation.
"""
import asyncio,json,math,re,time
from temperature_control import signature

def limits(p,r):
 model=re.sub('[^a-z0-9]','',str(p.get('model') or p.get('catalogId') or '').lower())
 if p.get('protocol')!='creality' or 'ender3v3ke' not in model or r.get('nativeMachineModel')!='F005':return None
 reported=r.get('thermalLimits',{})
 def bounded(key,maximum):
  v=reported.get(key)
  return min(maximum,v) if type(v) in (int,float) and math.isfinite(v) and 0<v<=500 else None
 return dict(nozzle=bounded('nozzle',300),bed=bounded('bed',100))

def capabilities(p,r):
 cap=limits(p,r);heaters=[]
 for row in r.get('thermals',[]) if cap else []:
  name=row.get('name');key='nozzle' if name=='Cabezal T0' else 'bed' if name=='Cama' else None
  target=row.get('target')
  if key and cap[key] and type(target) in (int,float) and math.isfinite(target):heaters.append(dict(heater='tool:0' if key=='nozzle' else 'bed',name=name,label='Cabezal T1' if key=='nozzle' else 'Cama',minimum=0,maximum=cap[key]))
 return dict(signature=signature(p),heaters=heaters)

def send(p,heater,target):
 import websocket
 if heater not in ('tool:0','bed'):raise ValueError('Calentador no compatible')
 ws=websocket.create_connection(f"ws://{p['ip']}:{p['port']}",timeout=3,http_proxy_host=None,http_no_proxy=[p['ip']])
 try:ws.send(json.dumps(dict(method='set',params={'nozzleTempControl':target} if heater=='tool:0' else {'bedTempControl':{'num':0,'val':target}})))
 finally:ws.close()

async def set_target(b,p,payload):
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  stored=b.printer(p['id']);current=dict(stored) if stored else None;r=b.READINGS.get(p['id'],{});now=time.time()*1000
  if not current or signature(current)!=payload.get('signature') or not current.get('allowControl'):raise ValueError('La conexión cambió o el control no está habilitado.')
  if not r.get('ok') or not 0<=now-r.get('timestamp',0)<15000:raise ValueError('No hay datos recientes; no se envió el cambio.')
  heater=next((h for h in capabilities(current,r)['heaters'] if h['heater']==payload.get('heater')),None);target=payload.get('target')
  if not heater or type(target) not in (int,float) or not math.isfinite(target) or int(target)!=target or not 0<=target<=heater['maximum']:raise ValueError('Revisa el calentador y el rango de temperatura permitido.')
  from creality_monitor import read
  fresh,_=await asyncio.to_thread(read,current)
  if not r.get('nativeHostname') or fresh.get('nativeMachineModel')!=r.get('nativeMachineModel') or fresh.get('nativeHostname')!=r.get('nativeHostname') or not limits(current,fresh):raise ValueError('La identidad o los límites térmicos cambiaron; no se envió la orden.')
  fresh_heater=next((h for h in capabilities(current,fresh)['heaters'] if h['heater']==heater['heater']),None)
  if not fresh_heater or target>fresh_heater['maximum']:raise ValueError('Los límites térmicos cambiaron; no se envió la orden.')
  latest=b.printer(p['id'])
  if not latest or signature(latest)!=signature(current) or not latest.get('allowControl'):raise ValueError('La conexión cambió durante la comprobación.')
  try:await asyncio.to_thread(send,current,heater['heater'],int(target))
  except Exception:raise ValueError('No se confirmó el envío; podría haberse aplicado. Revisa el objetivo reportado antes de reenviar.') from None
 b.notify();return dict(ok=True,status='sent',heater=heater['heater'],target=int(target),message='Solicitud enviada; esperando el objetivo reportado por la impresora.')
