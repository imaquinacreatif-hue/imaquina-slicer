"""Read-only material-operation notices. Unknown firmware codes stay unknown."""
import math,re

def notice(printer,detail):
 def number(v):return float(v) if type(v) in (int,float) and math.isfinite(v) else None
 if re.search(r'creator.?5',' '.join(str(printer.get(k) or '') for k in ('catalogId','model')),re.I):return None
 # U1/Klipper: a firmware message is evidence of the named phase; no tool
 # parking/temperature/animation inference is used for multi-head machines.
 if isinstance(detail.get('print_stats'),dict):
  ps=detail['print_stats'];message=detail.get('display_status',{}).get('message')
  if ps.get('state')=='printing' and isinstance(message,str) and re.search(r'purge|purga|tool.?change|changing (?:tool|filament)|cambio de (?:material|filamento)|heat(?:ing)?|calent|temp[eé]rature',message,re.I):
   return ('activity:native-process','','Proceso reportado por la impresora: '+message[:300],'native')
  return None
 inner=detail.get('detail') if isinstance(detail.get('detail'),dict) else detail
 identity=' '.join(str(printer.get(k) or '') for k in ('catalogId','model'))+' '+str(inner.get('name') or '')
 if not re.search(r'ad5x',identity,re.I) or re.search(r'creator.?5',identity,re.I):return None
 if detail.get('status',inner.get('status'))!='printing':return None
 xyz=inner.get('coordinate');station=inner.get('matlStationInfo') or {}
 loaded=number(station.get('currentLoadSlot'));selected=number(station.get('currentSlot'))
 changing=loaded is not None and selected is not None and loaded>0 and selected>0 and loaded!=selected
 outside=isinstance(xyz,(list,tuple)) and len(xyz)>=3 and all(number(v) is not None for v in xyz[:3]) and (xyz[0]<-1 or xyz[0]>221 or xyz[1]<-1 or xyz[1]>221)
 if not outside and not changing:return None
 target=number(inner.get('rightTargetTemp'));actual=number(inner.get('rightTemp'))
 thermal=f' Cabezal: {actual:.1f}/{target:.1f} °C.' if actual is not None and target is not None else ''
 phase='Cambio de material: los slots seleccionado y cargado aún no coinciden.' if changing else 'Cabezal fuera de la cama: posible purga o espera del cambio de material.'
 return ('activity:material-wait','',phase+thermal+' Tras al menos 90 segundos sin avance, la impresora no comunicó un motivo de espera específico; la fase exacta no está confirmada y esto no prueba una parada.','inferred')
