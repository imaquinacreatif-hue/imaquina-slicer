"""Shared fan adapter; exposes only native addressed channels, never fake per-tool values."""
import asyncio,math,time
from temperature_control import signature,profile

def capabilities(p,r):
 if r.get('connectionRoute')=='flashforge-owner-cloud':return dict(signature=signature(p),fans=[],connectionLimit='Canal no implementado por nube; acceso local aprobado conservado.')
 if p.get('protocol')=='moonraker':return __import__('moonraker_transport').fan_caps(p,r)
 limits=profile(p,r);detail=(r.get('nativeNotices') or {}).get('detail',{})
 value=detail.get('coolingFanSpeed');fans=[]
 if limits and type(value) in (int,float) and math.isfinite(value) and 0<=value<=100:
  fans.append(dict(channel='part',label='Ventilador de capa · '+('cabezal T1' if limits['heads']==1 else 'canal reportado por la impresora'),percent=value,physicalTool=0 if limits['heads']==1 else None,minimum=0,maximum=100))
 return dict(signature=signature(p),fans=fans,perHeadReported=bool(limits and limits['heads']==1 and fans))

async def set_percent(b,p,payload):
 if p.get('protocol')=='moonraker':return await __import__('moonraker_transport').set_value(b,p,payload,'fan')
 async with b.POLL_LOCKS.setdefault(p['id'],asyncio.Lock()):
  current=b.printer(p['id'])
  if not current or signature(current)!=payload.get('signature'):raise ValueError('La conexión cambió. Abre de nuevo el ventilador.')
  r=b.READINGS.get(p['id'],{});age=time.time()-r.get('timestamp',0)/1000
  if not r.get('ok') or not -1<=age<=15:raise ValueError('No hay datos recientes; no se envió el cambio.')
  if r.get('status') not in ('printing','paused'):raise ValueError('Este control requiere un trabajo activo.')
  fan=next((f for f in capabilities(current,r)['fans'] if f['channel']==payload.get('channel')),None)
  if not fan:raise ValueError('Este canal de ventilación no está disponible.')
  value=payload.get('percent')
  if type(value) not in (int,float) or not math.isfinite(value) or value!=int(value) or not 0<=value<=100:raise ValueError('Introduce un porcentaje entero de 0 a 100.')
  if not current.get('serial') or not current.get('code'):raise ValueError('Falta el acceso LAN de esta impresora.')
  body=dict(serialNumber=current['serial'],checkCode=current['code'],payload=dict(cmd='printerCtl_cmd',args=dict(coolingFan=int(value))))
  try:reply=await asyncio.to_thread(b.http_json,f"http://{current['ip']}:{current['port']}/control",'','POST',body)
  except Exception:raise ValueError('Recepción sin confirmar. Revisa el porcentaje reportado antes de volver a enviarlo.') from None
  if not isinstance(reply,dict) or type(reply.get('code')) is not int or reply['code']!=0:raise ValueError('La impresora no aceptó el cambio de ventilación.')
 b.notify()
 return dict(ok=True,status='accepted',message='Solicitud aceptada; esperando el porcentaje reportado por la impresora.')
