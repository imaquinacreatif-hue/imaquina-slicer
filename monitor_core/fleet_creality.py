"""Creality identity verification separated from temperature/job telemetry."""
def read(p):
 from creality_monitor import read as native
 return native(p)[0]
def identity(p):
 from fleet_discovery import creality
 d=creality(p['ip'],int(p.get('port',9999)))
 if not d:raise ValueError('No se identificó un servicio Creality nativo')
 return dict(d,capabilities=dict(telemetry=True,job=True,files=True,pause=False,resume=False,camera=False,liveXYZ=False))
def fetch(b,p,job):
 from creality_monitor import fetch as native
 return native(b,p,job)
def control(*a):raise ValueError('Este conector Creality aún no confirma control por IA; la lectura está separada')
