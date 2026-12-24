"""PrusaLink v1 connector, built against prusa3d/Prusa-Link-Web OpenAPI.
Printer XYZ may only be available while stationary; never label it live motion.
"""
import urllib.error,urllib.parse
from fleet_transport import json_get,request,number,reading,MAX_FILE,same_origin
STATES={'IDLE':'idle','READY':'idle','BUSY':'heating','PRINTING':'printing','PAUSED':'paused','FINISHED':'complete','STOPPED':'cancelled','ERROR':'error','ATTENTION':'error'}
def identity(p):
 v=json_get(p,'/api/version')
 if not any(k in v for k in ('api','server','firmware','text')):raise ValueError('El servicio no identifica su API PrusaLink')
 info=json_get(p,'/api/v1/info')
 if not any(k in info for k in ('serial','hostname','nozzle_diameter','mmu')):raise ValueError('El servicio no devolvió identidad PrusaLink')
 return dict(protocol='prusalink',brand='Prusa',identity=str(info.get('serial') or ''),name=str(info.get('name') or info.get('hostname') or 'PrusaLink'),model=str(info.get('model') or v.get('text') or ''),capabilities=dict(telemetry=True,job=True,files=True,pause=True,resume=True,camera=False,liveXYZ=False),authMode=p.get('authMode','digest'))
def read(p):
 d=json_get(p,'/api/v1/status');printer=d.get('printer')
 if not isinstance(printer,dict) or printer.get('state') not in STATES:raise ValueError('Estado PrusaLink no reconocido')
 stat=STATES[printer['state']];job=d.get('job') if isinstance(d.get('job'),dict) else {};detail={}
 if job.get('id') is not None:
  try:detail=json_get(p,'/api/v1/job')
  except urllib.error.HTTPError as e:
   if e.code not in (204,404):raise
  if detail.get('id') is not None and detail['id']!=job['id']:raise ValueError('El trabajo cambió entre las lecturas PrusaLink')
 file=detail.get('file') if isinstance(detail.get('file'),dict) else {};refs=file.get('refs') if isinstance(file.get('refs'),dict) else {}
 name=file.get('display_name') or file.get('name') or '';job={**job,**detail}
 result=reading(stat,filename=str(name),progress=number(job.get('progress'),100),elapsed=number(job.get('time_printing')),remaining=number(job.get('time_remaining')),nozzle=number(printer.get('temp_nozzle')),bed=number(printer.get('temp_bed')),nativeJobId=job.get('id'),nativeDownload=refs.get('download'),nativeFilePath=file.get('path'),position=None,positionSource='not-reported-live',thermals=[dict(name='Cabezal T1',actual=number(printer.get('temp_nozzle')),target=number(printer.get('target_nozzle'))),dict(name='Cama',actual=number(printer.get('temp_bed')),target=number(printer.get('target_bed')))])
 return result

def fetch(b,p,job):
 import fleet_runtime
 r=dict(b.READINGS.get(p['id'],{}));fleet_runtime.require_current(b,p,job,r)
 link=r.get('nativeDownload')
 if not isinstance(link,str) or not link:raise ValueError('PrusaLink no anunció descarga del archivo actual')
 data=request(p,same_origin(p,link),limit=MAX_FILE)
 fresh=read(p)
 if fresh.get('nativeJobId')!=r.get('nativeJobId') or fresh.get('filename')!=r.get('filename'):raise ValueError('El trabajo PrusaLink cambió durante la descarga')
 fleet_runtime.save_download(b,p,job,r,data)

def control(p,command,r):
 if command not in ('pause','resume') or not isinstance(r.get('nativeJobId'),int):raise ValueError('No hay ID de trabajo PrusaLink confirmado')
 request(p,'/api/v1/job/'+str(r['nativeJobId'])+'/'+command,method='PUT')
