"""Read-only connection checks. No discovery scans, printer controls or firmware changes."""
import json, math, re, time, uuid, urllib.error
from pathlib import Path
CATALOG=json.loads((Path(__file__).resolve().parent/'printer-catalog.json').read_text(encoding='utf-8'))
PROTOCOLS={'flashforge':8898,'moonraker':7125,'creality':9999,'octoprint':80,'manual':80,'prusalink':80,'bambu':8883,'sdcp':3030,'snapmaker-sacp':8888}
def prepare(b,p,old=None):
 if not isinstance(p,dict):raise ValueError('Configuración no válida')
 old=old or {};protocol=p.get('protocol')
 route=old.get('connectionRoutes',{}).get(protocol,{})
 if protocol!=old.get('protocol') and p.get('ip')==route.get('ip'):
  p=dict(p)
  for k in ('code','apiKey'):
   if not p.get(k):p[k]=route.get(k,'')
 if protocol not in PROTOCOLS:raise ValueError('Selecciona un tipo de conexión válido')
 profile=next((r for r in CATALOG if r['id']==p.get('catalogId')),None)
 if p.get('catalogId') and not profile:raise ValueError('Modelo no válido')
 if profile and not __import__('moonraker_transport').profile_compatible(profile,protocol):raise ValueError('El modelo y el tipo de conexión no coinciden')
 ip=b.valid_ip(str(p.get('ip','')).strip()) if p.get('ip') else ''
 port=int(p.get('port') or (profile or {}).get('port') or PROTOCOLS[protocol])
 if not 1<=port<=65535:raise ValueError('El puerto debe estar entre 1 y 65535')
 serial=str(p.get('serial','')).strip()[:100]
 same=ip==old.get('ip') and protocol==old.get('protocol') and (protocol not in ('flashforge','bambu') or serial==old.get('serial'))
 cfg=dict(id='connection-check-'+uuid.uuid4().hex,protocol=protocol,ip=ip,port=port,serial=serial,
          code=str(p.get('code') or (old.get('code','') if same else ''))[:200],
          apiKey=str(p.get('apiKey') or (old.get('apiKey','') if same else ''))[:200],
          autoPort=p.get('autoPort') is True,catalogId=p.get('catalogId',''))
 cfg['username']=str(p.get('username') or old.get('username') or 'maker')[:100]
 cfg['authMode']=p.get('authMode') or old.get('authMode') or 'digest'
 if cfg['authMode'] not in ('digest','apiKey'):raise ValueError('Método de autorización no válido')
 if protocol!='manual' and not ip:raise ValueError('Introduce la IP que aparece en la pantalla de la impresora')
 if protocol=='flashforge' and (not serial or not cfg['code'] and not __import__('flashforge_cloud').linked(b)):raise ValueError('FlashForge necesita número de serie y código de acceso LAN')
 return cfg

def number(v):
 return float(v) if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) else None

def check(b,cfg):
 """Check only the selected IP. Never call read_one: that writes readings and print sessions."""
 start=time.monotonic();protocol=cfg['protocol']
 if __import__('fleet_runtime').supports(protocol):
  try:result=__import__('fleet_runtime').verify(cfg)
  finally:__import__('fleet_runtime').discard_session(protocol,cfg['id'])
  return dict(ok=True,connected=True,port=cfg['port'],summary={k:result['reading'].get(k) for k in ('status','nozzle','bed')},capabilities=result['identity'].get('capabilities',{}),message='Identidad y lectura verificadas mediante el conector '+protocol)
 if protocol=='manual':return dict(ok=True,connected=False,port=cfg['port'],message='Registro manual: no hay conexión de red ni vigilancia automática.')
 ports=[cfg['port']]
 if cfg['autoPort'] and protocol=='moonraker':ports=list(dict.fromkeys(ports+[80,7125,4408]))
 last='No hubo respuesta del servicio. Revisa IP, red y puerto.'
 for port in ports:
  p=dict(cfg,port=port);base=f"http://{cfg['ip']}:{port}"
  try:
   if protocol=='flashforge':
    raw=None
    if cfg['code']:
     try:raw=__import__('network_access').flashforge_detail(b,cfg['ip'],port,cfg['serial'],cfg['code'],timeout=3)
     except ValueError:
      if not __import__('flashforge_cloud').linked(b):raise
    if raw is None:raw=__import__('flashforge_cloud').detail(b,cfg)
    d=raw.get('detail')
    if not isinstance(d,dict) or not any(k in d for k in ('status','rightTemp','nozzleTemps','printProgress','platTemp')):raise ValueError('El servicio respondió, pero no es un estado FlashForge reconocible.')
    summary=dict(status=str(d.get('status','unknown'))[:40],nozzle=number(d.get('rightTemp')),bed=number(d.get('platTemp')))
   elif protocol=='moonraker':
    raw=b.http_json(base+'/server/info',cfg['apiKey'],timeout=3);info=raw.get('result',{})
    if not isinstance(info,dict) or not isinstance(info.get('moonraker_version'),str):raise ValueError('El puerto respondió, pero no es un servidor Moonraker reconocible.')
    summary=dict(status=str(info.get('klippy_state','unknown'))[:40])
   elif protocol=='octoprint':
    raw=b.http_json(base+'/api/version',cfg['apiKey'],timeout=3)
    if not isinstance(raw,dict) or 'octoprint' not in str(raw.get('text','')).lower():raise ValueError('El puerto respondió, pero no es un servidor OctoPrint reconocible.')
    summary=dict(status='server-connected')
   else:
    raw=b.creality_sync(p)
    if not raw.get('ok'):raise ValueError('No se recibieron datos Creality reconocibles.')
    summary={k:raw.get(k) for k in ('status','nozzle','bed')}
   return dict(ok=True,connected=True,port=port,summary=summary,milliseconds=round((time.monotonic()-start)*1000),message='Conexión comprobada · puerto '+str(port)+(' · monitoreo experimental' if protocol=='creality' else ''))
  except urllib.error.HTTPError as e:
   last=__import__('network_access').failure(e,protocol+' '+cfg['ip']+':'+str(port))
   if e.code in (401,403):raise ValueError(last) from None
  except ValueError as e:
   if protocol!='moonraker':raise
   last=str(e)
  except (OSError,TimeoutError) as e:last=__import__('network_access').failure(e,protocol+' '+cfg['ip']+':'+str(port))
 raise ValueError(last)
