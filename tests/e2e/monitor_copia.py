"""026 · paso del E2E con el entorno de la app (.venv-app): la copia que deja el envío a Flashforge es la que el
Monitor reconoce como archivo activo (mismo código de comparación que usa el Monitor). Uso: monitor_copia.py <job>"""
import json, shutil, sys, types
from pathlib import Path
REPO = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(REPO)); sys.path.insert(0, str(REPO / 'monitor_core'))
import print_transport, slicer_cache, creator_gcode
from flashforge_package import prepare
jid = sys.argv[1]; dev = REPO.parent
carpeta = dev / 'sandbox' / 'datos' / 'slicer' / 'laminados' / jid
paquete, _ = prepare(carpeta / 'resultado.3mf')
tmp = dev / 'pruebas' / 'salida' / 'monitor_026'; shutil.rmtree(tmp, ignore_errors=True)
nombre = 'Imaquina_' + jid[:12] + '.3mf'
copia = Path(print_transport.retain_for_monitor(types.SimpleNamespace(DATA=tmp), dict(protocol='flashforge'), paquete, nombre))
placas = slicer_cache.describe(copia, max_gcode=creator_gcode.LIMIT)
lectura = dict(filename=creator_gcode.canonical(nombre), layers=placas[0]['layers'], machineModel='Flashforge AD5X')
alias = json.loads(copia.with_suffix('.origin.json').read_text(encoding='utf-8'))['name']
out = dict(placas=[dict(index=p['index'], capas=p['layers'], modelo=p['model']) for p in placas],
           compatible=[slicer_cache.compatible(p, lectura) for p in placas],
           otras_capas=[slicer_cache.compatible(p, dict(lectura, layers=lectura['layers'] + 40)) for p in placas],
           otro_modelo=[slicer_cache.compatible(p, dict(lectura, machineModel='Flashforge Creator 5 Pro')) for p in placas],
           mismo_nombre=creator_gcode.canonical(alias) == creator_gcode.canonical(nombre), carpeta=copia.parent.name)
shutil.rmtree(tmp, ignore_errors=True)
print(json.dumps(out))
