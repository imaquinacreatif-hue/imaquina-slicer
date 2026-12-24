"""Arranca Imaquina Slicer desde el código de trabajo con datos aislados.

No toca %LOCALAPPDATA% real: redirige LOCALAPPDATA e IMAQUINA_SLICER_DATA a
imaquina_dev/sandbox, y desactiva los workers de impresoras (--no-workers), así
no se conecta ni envía nada a máquinas reales.
Uso: python dev_server.py [--port 8799] [--app RUTA_CODIGO]
"""
import argparse, os, sys, runpy
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEV = Path(os.environ.get('IMAQUINA_DEV') or REPO.parent)
parser = argparse.ArgumentParser()
parser.add_argument('--port', default='8799')
parser.add_argument('--app', default=str(REPO))
parser.add_argument('--sandbox', default=os.environ.get('IMAQUINA_SANDBOX') or str(DEV / 'sandbox'))
parser.add_argument('--localappdata', help='Ruta explícita de LOCALAPPDATA (p. ej. una instalación aislada)')
parser.add_argument('--datos', help='Ruta explícita de datos de Imaquina Slicer')
args = parser.parse_args()

sandbox = Path(args.sandbox).resolve()
(sandbox / 'localappdata').mkdir(parents=True, exist_ok=True)
os.environ['LOCALAPPDATA'] = str(Path(args.localappdata).resolve() if args.localappdata else sandbox / 'localappdata')
os.environ['IMAQUINA_SLICER_DATA'] = str(Path(args.datos).resolve() if args.datos else sandbox / 'datos')
if 'sandbox' not in os.environ['LOCALAPPDATA'].lower() and 'aislad' not in os.environ['LOCALAPPDATA'].lower():
    raise SystemExit('LOCALAPPDATA debe ser un sandbox o una instalación aislada, nunca el real')
app = Path(args.app).resolve()
os.chdir(app)
sys.path.insert(0, str(app))
sys.argv = [str(app / 'app.py'), '--port', args.port, '--no-browser', '--no-workers']
runpy.run_path(str(app / 'app.py'), run_name='__main__')
