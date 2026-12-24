"""Verificación completa del editor 3D. Ejecutar desde la raíz del repositorio con el servidor de sandbox iniciado.

Salida: código 0 solo si todo pasa. Resumen en ../pruebas/salida/verificar_editor.json
"""
import json, os, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEV = Path(os.environ.get('IMAQUINA_DEV') or REPO.parent)
PY_APP = os.environ.get('IMAQUINA_PY_APP') or str(DEV / '.venv-app' / 'Scripts' / 'python.exe')
PY_E2E = os.environ.get('IMAQUINA_PY_PRUEBAS') or str(DEV / '.venv-pruebas' / 'Scripts' / 'python.exe')
ENV = dict(os.environ, PYTHONIOENCODING='utf-8')
PASOS = [
    ('unitarias JS (núcleo de transformaciones)', ['node', '--test', 'tests/js/transform_core.test.cjs'], REPO),
    ('unitarias JS (cortar, 048)', ['node', '--test', 'tests/js/corte.test.cjs'], REPO),
    ('unitarias Python (colocación, copias, paridad JS↔Python)', [PY_APP, '-m', 'unittest', 'discover', '-s', 'tests', '-p', 'test_*.py'], REPO),
    ('quiralidad del visor (F legible)', [PY_E2E, 'espejo_f.py'], REPO / 'tests' / 'e2e'),
    ('E2E editor con ratón y teclado', [PY_E2E, 'e2e_editor.py'], REPO / 'tests' / 'e2e'),
    ('rendimiento con modelos grandes', [PY_E2E, 'e2e_rendimiento.py'], REPO / 'tests' / 'e2e'),
]
res = []
for nombre, cmd, cwd in PASOS:
    p = subprocess.run(cmd, cwd=cwd, env=ENV, capture_output=True, text=True, encoding='utf-8', errors='replace')
    cola = (p.stdout + p.stderr).strip().splitlines()[-3:]
    res.append({'paso': nombre, 'ok': p.returncode == 0, 'salida': cola})
    print(('OK   ' if p.returncode == 0 else 'FALLA') + ' ' + nombre + ' · ' + ' | '.join(cola)[:300])
salida = DEV / 'pruebas' / 'salida'; salida.mkdir(parents=True, exist_ok=True)
(salida / 'verificar_editor.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
sys.exit(0 if all(r['ok'] for r in res) else 1)
