"""Verify a camera belongs to a connected printer before exposing its images."""
import re,time

def family(value):
 value=re.sub(r'[^a-z0-9]','',str(value).lower())
 if 'ad5x' in value:return 'ad5x'
 if 'creator5' in value:return 'creator5'
 return ''

def verify(printer,readings,fleet):
 pid=printer['id'];ip=printer.get('ip')
 if any(p['id']!=pid and p.get('ip')==ip and ip for p in fleet):
  raise ValueError('Dos equipos tienen la misma IP. Corrige sus conexiones antes de abrir la cámara.')
 if printer.get('protocol')!='flashforge':return
 reading=readings.get(pid,{})
 if not reading.get('ok') or time.time()*1000-reading.get('timestamp',0)>30000:
  raise ValueError('Esperando conexión verificada con este equipo para mostrar su cámara')
 expected=family(str(printer.get('catalogId',''))+' '+str(printer.get('model','')))
 actual=family(reading.get('machineModel',''))
 if expected and actual and expected!=actual:
  raise ValueError('La IP responde con otro modelo de impresora. Revisa la IP de este equipo.')
