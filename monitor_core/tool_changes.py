"""Simulation preferences only. Never issue commands or alter printer telemetry."""
import math

def validate(payload):
 seconds=payload.get('seconds')
 if seconds is not None and (isinstance(seconds,bool) or not isinstance(seconds,(int,float)) or not math.isfinite(seconds) or not 0<=seconds<=600):raise ValueError('Tiempo de cambio: usa de 0 a 600 segundos, o automático')
 docks=payload.get('docks',{})
 if not isinstance(docks,dict) or len(docks)>16:raise ValueError('Posiciones de cabezal no válidas')
 result={}
 for tool,xy in docks.items():
  if not isinstance(tool,str) or not tool.isdigit() or not 0<=int(tool)<16 or not isinstance(xy,list) or len(xy)!=2 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or abs(v)>2000 for v in xy):raise ValueError('Coordenadas de cabezal no válidas')
  result[str(int(tool))]=xy
 return dict(seconds=seconds,docks=result)
