"""Regresión diferencial de colores/slots: base-020 frente al código actual. Ejecutar desde la raíz del repositorio.

Requiere el servidor de sandbox (para capturar las cargas reales) y el worktree ../ref_020 del tag base-020.
Opción --sin-captura para reutilizar pruebas/salida/cargas.json.
"""
import os, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEV = Path(os.environ.get('IMAQUINA_DEV') or REPO.parent)
REF = Path(os.environ.get('IMAQUINA_REF') or DEV / 'ref_020')
PY_APP = os.environ.get('IMAQUINA_PY_APP') or str(DEV / '.venv-app' / 'Scripts' / 'python.exe')
PY_E2E = os.environ.get('IMAQUINA_PY_PRUEBAS') or str(DEV / '.venv-pruebas' / 'Scripts' / 'python.exe')
E2E = REPO / 'tests' / 'e2e'
SAL = DEV / 'pruebas' / 'salida'
sandbox = Path(os.environ.get('IMAQUINA_SANDBOX') or DEV / 'sandbox')
ENV = dict(os.environ, PYTHONIOENCODING='utf-8', PYTHONHASHSEED='0', LOCALAPPDATA=str(sandbox / 'localappdata'), IMAQUINA_SLICER_DATA=str(sandbox / 'datos'))

if not REF.is_dir():
    sys.exit(f'Falta la referencia {REF}: git worktree add {REF} base-020')
if '--sin-captura' not in sys.argv:
    subprocess.run([PY_E2E, 'capturar_cargas.py'], cwd=E2E, env=ENV, check=True)
fallos = 0
for variante in ('sin_editar', 'editado'):
    for nombre, codigo in (('ref_020', REF), ('actual', REPO)):
        subprocess.run([PY_APP, str(E2E / 'regresion_colores.py'), 'ejecutar', str(codigo), str(SAL / f'regresion_{nombre}_{variante}.json'), variante],
                       env=ENV, check=True, stdout=subprocess.DEVNULL)
    print(f'== {variante}')
    r = subprocess.run([PY_APP, str(E2E / 'regresion_colores.py'), 'comparar', str(SAL / f'regresion_ref_020_{variante}.json'), str(SAL / f'regresion_actual_{variante}.json')], env=ENV)
    fallos += r.returncode != 0
sys.exit(1 if fallos else 0)
