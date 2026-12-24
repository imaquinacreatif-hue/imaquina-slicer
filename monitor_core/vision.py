"""Obico ML connector. One inference at a time, one shared upstream camera.
No model inference on UI thread; only a temporary capability grants one JPEG.
"""
import asyncio,json,time,secrets,socket,urllib.parse,urllib.request,threading,base64,binascii
from alerts import Incident
import vision_phase
import creator_support,vision_regions,creator_inference,layer_audit,creator_heads,layer_inspection,layer_runner
STATUS={};INCIDENTS={};FRAMES={};FRAME_LOCK=threading.Lock();PORT=8765
DETECTION_THRESHOLD=.08
EXTERNAL_THRESHOLD=.08
CLEAR_THRESHOLD=.08
SCAN_INTERVAL=2

def engine(p):return p.get('visionEngine','native')
def threshold(p):return EXTERNAL_THRESHOLD if engine(p)=='external' else DETECTION_THRESHOLD

def setup_issues(p):
 issues=[]
 if engine(p)=='external' and not p.get('detectorUrl'):issues.append('servidor de IA')
 if engine(p)=='external' and not p.get('detectorToken'):issues.append('token del detector')
 if not p.get('cameraEnabled',True):issues.append('cámara habilitada')
 if not __import__('fleet_runtime').pause_capable(p):issues.append('adaptador compatible con pausa')
 return issues

def frame(token):
 with FRAME_LOCK:
  now=time.time()
  for key in list(FRAMES):
   if FRAMES[key][0]<now:FRAMES.pop(key,None)
  value=FRAMES.get(token)
  return value[1] if value else None

def endpoint(b,value):
 u=urllib.parse.urlsplit(value)
 if u.scheme!='http' or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ('','/'):raise ValueError('Detector: usa http://IP-local:3333, sin rutas ni credenciales')
 host='127.0.0.1' if u.hostname=='localhost' else b.valid_ip(u.hostname)
 port=u.port or 3333
 return f'http://{host}:{port}'

def score(data):
 if not isinstance(data,dict) or not isinstance(data.get('detections'),list):raise ValueError('Respuesta de IA no reconocida')
 values=[]
 for det in data['detections']:
  # Official Obico model: (class name, confidence, box). Reject unknown classes.
  if not isinstance(det,(list,tuple)) or len(det)<2:raise ValueError('Detección de IA no reconocida')
  label=det[0];label=label.decode() if isinstance(label,bytes) else str(label)
  if label.lower() not in ('spaghetti','failure'):raise ValueError('Clase de IA no reconocida')
  value=float(det[1])
  if not 0<=value<=1:raise ValueError('Confianza de IA no válida')
  values.append(value)
 return max(values,default=0)

def infer(b,p,jpeg):
 if engine(p)=='native':
  from native_detector import DETECTOR
  if '_inferenceDeadlineMonotonic' in p:return DETECTOR.analyze(jpeg,deadline=p['_inferenceDeadlineMonotonic'],timing=p.get('_inferenceTiming'))
  return DETECTOR.analyze(jpeg)
 url=endpoint(b,p['detectorUrl']);host=urllib.parse.urlsplit(url).hostname
 with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
  sock.connect((host,3333));local=sock.getsockname()[0]
 # In Docker, localhost refers to the container: explicitly configure a LAN IP
 # in detectorCallback when ML runs on the same PC, never send the access token.
 local=p.get('detectorCallback') or local
 if local.startswith('127.'):raise ValueError('Configura la IP LAN de esta PC para que Docker pueda leer la imagen')
 token=secrets.token_urlsafe(32)
 with FRAME_LOCK:FRAMES[token]=(time.time()+25,jpeg)
 try:
  callback=f'http://{local}:{PORT}/api/vision-frame?token={token}'
  req=urllib.request.Request(url+'/p/?'+urllib.parse.urlencode({'img':callback}),headers={'Authorization':'Bearer '+p.get('detectorToken','')})
  with b.local_opener().open(req,timeout=15) as response:data=json.loads(response.read(200000))
  return score(data)
 finally:
  with FRAME_LOCK:FRAMES.pop(token,None)

def current_job(b,pid):
 with b.LOCK,b.connect() as conn:
  row=conn.execute("SELECT data FROM records WHERE id=? AND kind='monitor'",('monitor-'+pid,)).fetchone()
  run=json.loads(row[0]).get('run') if row else None
  return run.get('id') if run else None
def snapshot():
 result={}
 for pid in set(STATUS)|set(INCIDENTS)|set(__import__('part_motion').STATUS)|set(__import__('failure_watch').STATUS):
  item=INCIDENTS.get(pid);payload=item.payload() if item else None
  if payload and hasattr(item,'captureNote'):payload.update(captureNote=item.captureNote,captureRegion=getattr(item,'captureRegion',None),captureReason=getattr(item,'captureReason',None))
  if payload:payload['reviewed']=getattr(item,'reviewed',None)
  result[pid]=dict(STATUS.get(pid,{}),incident=payload)
  if pid in creator_heads.STATUS:result[pid]['headTracking']=creator_heads.STATUS[pid]
  if pid in __import__('part_motion').STATUS:result[pid]['secondaryAnalysis']=__import__('part_motion').STATUS[pid]
  if pid in __import__('failure_watch').STATUS:result[pid]['neuralAnalysis']=__import__('failure_watch').STATUS[pid]
  if pid in layer_inspection.STATUS:result[pid]['layerAnalysis']={k:v for k,v in layer_inspection.STATUS[pid].items() if k!='capture'}
 return result
def acknowledge(b,pid,iid):
 item=INCIDENTS.get(pid)
 if not item or item.id!=iid:raise ValueError('La alerta ya no está activa')
 if not item.acknowledge():raise ValueError('La pausa ya se solicitó o la alerta ya fue atendida')
 b.notify()
def review_alert(b,pid,iid,is_failure):
 item=INCIDENTS.get(pid);p=b.printer(pid)
 if not item or item.id!=iid or not p:raise ValueError('La alerta cambió; vuelve a abrir su captura')
 if item.status not in ('acknowledged','paused','pause-requested','pause-error','closed'):raise ValueError('Atiende la alerta antes de clasificarla')
 result=__import__('vision_feedback').save(b,p,item,is_failure)
 item.reviewed=is_failure
 if is_failure is False and result.get('learned'):item.status='closed'
 b.notify();return result

async def test_detector_image(b,pid,image):
 p=b.printer(pid)
 if not p or (engine(p)=='external' and (not p.get('detectorUrl') or not p.get('detectorToken'))):raise ValueError('Configura primero el detector externo')
 if not isinstance(image,str) or not image.startswith('data:image/jpeg;base64,') or len(image)>5600000:raise ValueError('Selecciona una imagen JPEG de hasta 4 MB')
 try:jpeg=base64.b64decode(image.split(',',1)[1],validate=True)
 except (ValueError,binascii.Error):raise ValueError('Imagen JPEG no válida')
 if not 4<=len(jpeg)<=4000000 or not jpeg.startswith(b'\xff\xd8') or not jpeg.endswith(b'\xff\xd9'):raise ValueError('Imagen JPEG no válida o mayor que 4 MB')
 if getattr(worker,'busy',False):raise ValueError('El detector está analizando otra imagen; vuelve a intentarlo en unos segundos')
 worker.busy=True
 try:
  confidence=await asyncio.to_thread(infer,b,p,jpeg)
  return {'ok':True,'confidence':confidence,'highConfidence':confidence>=threshold(p),'threshold':threshold(p),'engine':engine(p),'message':'Análisis real de imagen de prueba. No activa incidentes ni envía órdenes a la impresora.'}
 except ValueError:raise
 except Exception:raise ValueError('No se pudo analizar la imagen: revisa el modelo nativo o la conexión del detector externo')
 finally:worker.busy=False

def start_supervised_test(b,pid,job,confirmed=False):
 if confirmed is not True:raise ValueError('Confirma que estás junto a la impresora y aceptas una pausa real')
 p=b.printer(pid);r=b.READINGS.get(pid,{});now=time.time()
 if not p or not p.get('visionEnabled') or not __import__('fleet_runtime').pause_capable(p):raise ValueError('Activa primero la vigilancia en una impresora con pausa compatible')
 if not r.get('ok') or r.get('status')!='printing' or now-r.get('timestamp',0)/1000>15:raise ValueError('La prueba requiere una impresión activa y datos recientes')
 active=current_job(b,pid)
 if not job or active!=job:raise ValueError('El trabajo cambió; vuelve a abrir la prueba')
 v=STATUS.get(pid,{})
 if v.get('status')!='monitoring' or now-v.get('timestamp',0)/1000>30:raise ValueError('Espera un análisis reciente del detector antes de probar las alertas')
 item=INCIDENTS.get(pid)
 if item and item.status not in ('closed','acknowledged'):raise ValueError('Ya hay una alerta o solicitud de pausa; atiéndela primero')
 INCIDENTS[pid]=Incident(pid,job,now,simulated=True);b.notify()
 return {'ok':True,'message':'Prueba iniciada: atiende la alerta o se solicitará una pausa real a los 15 segundos'}

async def worker(b):
 streaks={};last_frames={};next_due={};next_printer=0;fleet=[];fleet_due=0
 while True:
  now=time.time()
  if now>=fleet_due:fleet=b.printers();fleet_due=now+1
  for pid,item in list(INCIDENTS.items()):
   p=next((p for p in fleet if p['id']==pid),None);r=b.READINGS.get(pid,{})
   if item.status!='closed' and (not p or not p.get('visionEnabled') or current_job(b,pid)!=item.job):item.status='closed';b.notify();continue
   if item.status=='pause-requested' and r.get('ok') and r.get('status')=='paused':item.status='paused';b.notify()
   elif item.status=='paused' and r.get('ok') and r.get('status')=='printing':item.status='acknowledged';b.notify()
   if item.status=='alerting':
    # Inference outage does not erase an already confirmed incident. No pause
    # is transmitted with stale telemetry or against a different print job.
    if not p or not p.get('visionEnabled') or current_job(b,pid)!=item.job or r.get('ok') and r.get('status')!='printing':item.status='closed';b.notify();continue
    old=item.count
    if item.tick(now):
     async def request_pause(p,item):
      try:await b.control(p,'pause',item.job,automatic=True);item.status='pause-requested'
      except Exception:item.status='pause-error';item.error='No se pudo confirmar la solicitud de pausa. Revisa la impresora.'
      b.notify()
     asyncio.create_task(request_pause(p,item));b.notify()
    elif old!=item.count:b.notify()
  # Separate inference task; slow ML cannot delay the five-second clock.
  candidates=[p for p in fleet if p.get('visionEnabled') and (engine(p)=='native' or p.get('detectorUrl')) and p.get('cameraEnabled',True)]
  if candidates and not getattr(worker,'busy',False):
   for offset in range(len(candidates)):
    index=(next_printer+offset)%len(candidates);p=candidates[index];pid=p['id'];r=b.READINGS.get(pid,{})
    if now<next_due.get(pid,0):continue
    if not r.get('ok') or r.get('status')!='printing' or now-r.get('timestamp',0)/1000>15:
     STATUS[pid]={'status':'waiting','message':'Esperando datos recientes de una impresión activa'};streaks[pid]=(None,0,0);continue
    job=current_job(b,pid)
    if not job:continue
    if not vision_phase.allows(r):
     STATUS[pid]={'status':'waiting','message':'Preparación: esperando evidencia nativa de primera deposición'};streaks[pid]=(None,0,0);continue
    p=vision_regions.prepare(b,p,job)
    worker.busy=True;next_printer=index+1;next_due[pid]=now+SCAN_INTERVAL
    async def analyze(p,job):
     pid=p['id']
     try:
      import camera
      hub=camera.hub(dict(p,cameraReported=b.READINGS.get(pid,{}).get('cameraReported','')))
      if creator_support.is_creator(p,b.READINGS.get(pid,{})) and hasattr(hub,'snapshot_with_timestamp'):jpeg,stamp=await asyncio.to_thread(hub.snapshot_with_timestamp)
      else:jpeg=await asyncio.to_thread(hub.snapshot);stamp=hub.updated
      if time.time()-stamp>5 or stamp<=last_frames.get(pid,0):raise ValueError('No hay imagen nueva para analizar')
      last_frames[pid]=stamp
      captured_reading=dict(b.READINGS.get(pid,{}))
      import bed_context,fault_context
      try:work_volume=await asyncio.to_thread(bed_context.context,b,p,jpeg,captured_reading)
      except Exception:work_volume=None
      import vision_frame_pipeline
      prepared=[]
      def contextual_infer(bb,pp,jj):
       confidence,comparison=vision_frame_pipeline.analyze(bb,pp,jpeg,jj,captured_reading,stamp,job,work_volume,infer)
       prepared.append(comparison);return confidence
      confidence=await asyncio.to_thread(creator_inference.run,b,p,jpeg,contextual_infer)
      comparison=prepared[0]
      # Discard results if settings, print or connection changed during inference.
      live=b.printer(pid);reading=b.READINGS.get(pid,{})
      if not live or not live.get('visionEnabled') or any(live.get(k)!=p.get(k) for k in ('ip','port','serial','protocol','camera','cameraEnabled')) or (engine(live)!=engine(p) or engine(p)=='external' and live.get('detectorUrl')!=p.get('detectorUrl')) or current_job(b,pid)!=job or not reading.get('ok') or reading.get('status')!='printing' or time.time()-reading.get('timestamp',0)/1000>15:return
      if not vision_phase.allows(reading):return
      if vision_regions.effective(b,live,job)!=p.get('_visionZones',[]):return
      next_due[pid]=time.time()+SCAN_INTERVAL
      layer_context=await asyncio.to_thread(layer_audit.record,b,p,reading,confidence,stamp) if creator_support.is_creator(p,reading) else None
      comparison=fault_context.expire(comparison,captured_reading,stamp)
      STATUS[pid]={'status':'monitoring','confidence':confidence,'timestamp':int(time.time()*1000),'threshold':threshold(p),'engine':engine(p),'message':('IA nativa integrada' if engine(p)=='native' else 'IA externa')+' · spaghetti · umbral experimental '+str(round(threshold(p)*100))+'%'}
      STATUS[pid]['workVolumeExcluded']=work_volume is not None
      STATUS[pid]['comparison']=fault_context.public(comparison)
      if not comparison.get('ready'):
       STATUS[pid]['status']='limited';STATUS[pid]['message']=comparison['message']+' · confianza del modelo disponible, alertas sin comparación bloqueadas'
      if layer_context:STATUS[pid]['layerContext']=layer_context
      layer_result=layer_runner.schedule(b,p,captured_reading,jpeg,stamp,job) if captured_reading.get('layer')==reading.get('layer') else None
      if current_job(b,pid)!=job:return
      if (live.get('autoHeadExclusion',True)!=p.get('autoHeadExclusion',True) or live.get('layerInspectionEnabled',True)!=p.get('layerInspectionEnabled',True) or (live.get('layerCameraCalibration') or {}).get('id')!=(p.get('layerCameraCalibration') or {}).get('id')):return
      layer_high=bool(layer_result and layer_result.get('status')=='anomaly')
      model_verified,model_reason=fault_context.corroborate(pid,comparison,confidence,threshold(p),layer_result)
      STATUS[pid]['modelCandidateReason']=model_reason
      model_feedback_key=None
      if confidence>=threshold(p) and model_verified and not layer_high:
       feedback=__import__('vision_feedback');region=comparison.get('corroboratedRegion');meta=b.gcode_info(pid) or {}
       image=comparison.get('image')
       if image is not None and region:
        if feedback.matches(b,p,job,meta.get('updated'),'model-and-current-gcode',image,region):model_verified=False;STATUS[pid]['modelCandidateReason']='user-reviewed-same-appearance'
        else:model_feedback_key=feedback.remember_candidate(p,job,meta.get('updated'),'model-and-current-gcode',image,region)
      signal_high=(confidence>=threshold(p) and model_verified) or layer_high
      previous=streaks.get(pid,(None,0,0));high=previous[1]+1 if previous[0]==job and signal_high else 1 if signal_high else 0;low=previous[2]+1 if previous[0]==job and confidence<CLEAR_THRESHOLD and not layer_high else 1 if confidence<CLEAR_THRESHOLD and not layer_high else 0;streaks[pid]=(job,high,low)
      item=INCIDENTS.get(pid)
      if high>=1 and (not item or item.job!=job or item.status=='closed'):
       INCIDENTS[pid]=Incident(pid,job,time.time())
       INCIDENTS[pid].capture='data:image/jpeg;base64,'+base64.b64encode(jpeg).decode('ascii')
       if layer_high:
        item=INCIDENTS[pid];item.capture=layer_result['capture'];item.captureNote=layer_result['message'];item.captureRegion=layer_result['region'];item.captureReason=layer_result['kind'];item.feedbackEvidence=__import__('vision_feedback').evidence(layer_result.get('feedbackKey'))
       else:
        item=INCIDENTS[pid];region=comparison.get('corroboratedRegion')
        item.feedbackEvidence=__import__('vision_feedback').evidence(model_feedback_key);item.captureReason='model-and-current-gcode';item.captureNote='Modelo corroborado con material nuevo en el volumen previsto del trabajo';item.captureRegion=region
        if region:item.capture=__import__('creator_optics').mark(jpeg,region,'Material nuevo corroborado con el G-code')
      elif item and item.status=='acknowledged' and layer_high and getattr(item,'reviewed',None) is False:
       evidence=__import__('vision_feedback').evidence(layer_result.get('feedbackKey'))
       old=getattr(item,'feedbackEvidence',None)
       if evidence and (not old or evidence['kind']!=old['kind'] or not __import__('vision_feedback').same(evidence['signature'],old['signature'])):item.status='closed'
      elif low>=3 and item and item.status=='acknowledged':item.status='closed'
     except Exception as error:
      next_due[pid]=time.time()+30
      STATUS[pid]={'status':'unavailable','message':'IA sin análisis válido: revisa cámara y modelo nativo' if engine(p)=='native' else 'IA sin análisis válido: revisa detector, IP LAN y cámara'};streaks[pid]=(job,0,0)
      if creator_support.is_creator(p,b.READINGS.get(pid,{})):
       STATUS[pid]['errorType']=type(error).__name__
       if isinstance(error,ValueError):STATUS[pid]['message']=str(error)[:250]
     finally:worker.busy=False;b.notify()
    asyncio.create_task(analyze(dict(p),job));break
  await asyncio.sleep(.2)
