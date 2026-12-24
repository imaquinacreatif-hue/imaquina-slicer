"""Owner-authorized local access. Never infer a printer's LAN toggle from Wi-Fi.
Only documented response codes are classified; raw replies/secrets are not echoed.
"""
import socket,urllib.error

def failure(error,service):
 if isinstance(error,urllib.error.HTTPError):
  if error.code==401:return f'{service}: HTTP 401, autorización requerida o no aceptada. No se comprobó el acceso.'
  if error.code==403:return f'{service}: HTTP 403, acceso prohibido por el servicio. No demuestra que el código sea incorrecto.'
  return f'{service}: respondió HTTP {error.code}; la API esperada no completó la consulta.'
 cause=error.reason if isinstance(error,urllib.error.URLError) else error
 if isinstance(cause,(TimeoutError,socket.timeout)):return f'{service}: tiempo de espera agotado. No se recibió una respuesta; autorización y modo de red sin comprobar.'
 if isinstance(cause,ConnectionRefusedError):return f'{service}: conexión rechazada por el destino. El servicio no aceptó la conexión; autorización sin comprobar.'
 return f'{service}: servicio inaccesible. No se pudo establecer comunicación; autorización y modo de red sin comprobar.'

def flashforge_response(raw):
 if not isinstance(raw,dict):return 'FlashForge /detail: respuesta no reconocible.'
 code=raw.get('code')
 if code in (0,'0'):return None
 if code in (-2,'-2'):return 'FlashForge /detail: el firmware respondió «LAN mode error» (código -2). Este servicio rechazó el modo actual; no es un rechazo del código de acceso. La vía de nube de FlashForge no está integrada en esta versión.'
 # Match only known firmware vocabulary, never print arbitrary response text.
 message=str(raw.get('message') or raw.get('msg') or '').casefold()
 if code in (1,'1') and 'sn is different' in message:return 'FlashForge /detail: la serie enviada no coincide con la identidad de la impresora que responde.'
 if code in (1,'1') and 'access code is different' in message:return 'FlashForge /detail: el firmware rechazó el código de acceso enviado (código 1).'
 if code in (-1,'-1'):return 'FlashForge /detail: el firmware rechazó los parámetros de la solicitud (código -1).'
 return 'FlashForge /detail: el firmware rechazó la solicitud. No se confirmó la causa ni se modificó el registro.'

def flashforge_detail(b,ip,port,serial,code,timeout=4):
 service=f'FlashForge {ip}:{port} /detail'
 try:raw=b.http_json(f'http://{ip}:{port}/detail','','POST',dict(serialNumber=serial,checkCode=code),timeout=timeout)
 except (OSError,TimeoutError) as error:raise ValueError(failure(error,service)) from None
 except ValueError:raise ValueError(service+': respuesta JSON no válida; autorización sin comprobar.') from None
 error=flashforge_response(raw)
 if error:raise ValueError(error)
 detail=raw.get('detail')
 if not isinstance(detail,dict) or not any(k in detail for k in ('status','rightTemp','nozzleTemps','printProgress','platTemp')):raise ValueError(service+': no devolvió un estado FlashForge reconocible.')
 return raw

def policy(protocol):
 rows={
  'flashforge':('Serie y código de acceso del propietario','API local cuando esté publicada; alternativa de nube con cuenta propietaria y módulo oficial FlashForge3.0.0 instalado. Validación física pendiente.'),
  'moonraker':('Cliente autorizado o clave API del propietario','Probar Moonraker en ambos modos; el interruptor de nube no demuestra disponibilidad local.'),
  'creality':('Servicio Creality OS de la impresora','Probar API local en ambos modos si está publicada; no hay vinculación Creality Cloud integrada.'),
  'octoprint':('Clave API con permisos','API local del servidor; el estado del interruptor LAN de la impresora no se publica.'),
  'prusalink':('HTTP Digest o clave API del propietario','API local PrusaLink. Prusa Connect no está integrado.'),
  'bambu':('Serie y código LAN; permiso del firmware','MQTT local. Firmware con autorización puede exigir Developer Mode; Bambu Connect y nube pendientes.'),
  'sdcp':('Identidad SDCP; permisos del dispositivo','API SDCP publicada. No hay vía de nube integrada.'),
  'snapmaker-sacp':('Autorización en pantalla / token del propietario','SACP publicado; U1 usa Moonraker. Nube Snapmaker no integrada.'),
  'manual':('Sin conector de red','Perfil manual: no habilita conexión en ninguno de los modos.')}
 auth,limit=rows.get(protocol,('Sin mecanismo verificado','Conector pendiente.'))
 return dict(ownerAuthorization=auth,modeSupport=limit,lanToggle='sin comprobar',bothModesPhysicallyVerified=False,cloudConnectorImplemented=protocol=='flashforge')

def owner_matches(machines,protocol,ip,port,identity):
 """Native ID or a MAC previously learned after successful communication.
 Model/name never identify hardware. Query neighbors without sending secrets.
 """
 import network_recovery as recovery
 matches=[p for p in machines if p.get('protocol')==protocol and ((identity and p.get('discoveryIdentity')==identity) or p.get('ip')==ip and p.get('port')==port)]
 anchored=[p for p in machines if p.get('protocol')==protocol and recovery.anchor(p)]
 if anchored:
  neighbors=recovery.neighbors();at_ip={r['mac'] for r in neighbors if r['ip']==ip and r.get('mac')}
  if len(at_ip)==1:
   mac=next(iter(at_ip))
   # A MAC at several IPs is not a unique current locator.
   if {r['ip'] for r in neighbors if r.get('mac')==mac}=={ip}:
    matches.extend(p for p in anchored if recovery.anchor(p)==mac)
 return list({p['id']:p for p in matches}.values())

def relocated(old,ip):
 import network_recovery as recovery
 p=dict(old)
 if old.get('ip')!=ip and p.get('camera'):
  p['camera']=recovery.camera_address(p['camera'],old.get('ip'),ip)
  calibration=p.get('layerCameraCalibration')
  if isinstance(calibration,dict) and calibration.get('cameraSignature')==[old.get('serial'),old.get('camera'),old.get('catalogId')]:
   p['layerCameraCalibration']=dict(calibration,cameraSignature=[old.get('serial'),p['camera'],old.get('catalogId')])
 return p
