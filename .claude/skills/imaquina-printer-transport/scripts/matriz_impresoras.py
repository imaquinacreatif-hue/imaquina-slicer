"""Matriz de impresoras en el sandbox. Se niega a continuar si hay alguna IP que no sea de prueba."""
import ipaddress, json, os, sqlite3, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEV = Path(os.environ.get('IMAQUINA_DEV') or REPO.parent)
SANDBOX = Path(os.environ.get('IMAQUINA_SANDBOX') or DEV / 'sandbox')
PY_E2E = os.environ.get('IMAQUINA_PY_PRUEBAS') or str(DEV / '.venv-pruebas' / 'Scripts' / 'python.exe')
DB = SANDBOX / 'datos' / 'taller.sqlite3'

if 'sandbox' not in str(DB).lower() or not DB.is_file():
    sys.exit(f'No hay base de sandbox en {DB}')
PRUEBA = ipaddress.ip_network('192.0.2.0/24')
with sqlite3.connect(DB) as c:
    filas = [json.loads(d) for (d,) in c.execute("SELECT data FROM records WHERE kind='printer'")]
reales = [p for p in filas if p.get('ip') and not (ipaddress.ip_address(p['ip']) in PRUEBA or ipaddress.ip_address(p['ip']).is_loopback)]
if reales:
    sys.exit('El sandbox contiene direcciones que no son de prueba; no se ejecuta nada: ' + ', '.join(p['id'] + '=' + p['ip'] for p in reales))
print('sandbox seguro:', [(p['id'], p['ip']) for p in filas])
r = subprocess.run([PY_E2E, 'e2e_impresoras.py'], cwd=REPO / 'tests' / 'e2e', env=dict(os.environ, PYTHONIOENCODING='utf-8'))
sys.exit(r.returncode)
