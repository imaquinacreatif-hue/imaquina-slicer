"""Valida un instalador de Imaquina Slicer sin ejecutarlo: estructura, huellas, versión y contenido.

Uso: python validar_instalador.py RUTA.exe [--version 0.1.0-integrado.22] [--partes]
Comprueba: cola IMAQ2215; SHA-256 del ZIP igual al que exige el stub; cada componente del manifiesto con su tamaño y
huella; versiones coherentes en manifiesto, scripts y aplicación; archivos del editor 3D presentes; sin archivos de
desarrollo; y, con --partes, que las partes .001… y el .bat reconstruyen exactamente el mismo EXE.
"""
import argparse, base64, hashlib, io, json, re, struct, sys, zipfile
from pathlib import Path

ap = argparse.ArgumentParser(); ap.add_argument('exe'); ap.add_argument('--version', default='0.1.0-integrado.22'); ap.add_argument('--partes', action='store_true')
a = ap.parse_args()
R = []


def ok(n, c, **d):
    R.append({'comprobación': n, 'ok': bool(c), **d}); print(('OK   ' if c else 'FALLA') + ' ' + n + ('' if c else ' ' + json.dumps(d, ensure_ascii=False)[:400]))


exe = Path(a.exe).read_bytes()
n = struct.unpack('<q', exe[-16:-8])[0]
ok('cola IMAQ2215 y tamaño de ZIP válidos', exe[-8:] == b'IMAQ2215' and 0 < n < len(exe))
stub, zbytes = exe[:len(exe) - 16 - n], exe[len(exe) - 16 - n:len(exe) - 16]
cmd = base64.b64decode(re.search(rb'-EncodedCommand ([A-Za-z0-9+/=]+)', stub).group(1)).decode('utf-16le')
esperado = re.search(r"\.Hash-ne '([0-9a-f]{64})'", cmd).group(1)
ok('el stub exige el SHA-256 real del ZIP', hashlib.sha256(zbytes).hexdigest() == esperado)
z = zipfile.ZipFile(io.BytesIO(zbytes))
ok('ZIP íntegro (CRC de todos los miembros)', z.testzip() is None)
man = json.loads(z.read('install_manifest.json'))
ok('versión del manifiesto', man['version'] == a.version, version=man['version'])
malos = []
for e in man['files']:
    try:
        d = z.read(e['path'])
    except KeyError:
        malos.append((e['path'], 'falta')); continue
    if len(d) != e['bytes'] or hashlib.sha256(d).hexdigest() != e['sha256']:
        malos.append((e['path'], 'huella'))
ok(f"{len(man['files'])} componentes del manifiesto con tamaño y huella exactos", not malos, malos=malos)
worker = z.read('setup_worker.ps1').decode('utf-8-sig')
ok('setup_worker exige la misma versión', worker.count(a.version) >= 5 and '0.1.0-integrado.20' not in worker)
app = zipfile.ZipFile(io.BytesIO(z.read('application.zip')))
nombres = set(app.namelist())
ok('application.zip íntegro', app.testzip() is None)
ver = re.search(r"VERSION\s*=\s*'([^']+)'", app.read('app.py').decode()).group(1)
ok('VERSION de la aplicación', ver == a.version, version=ver)
need = ['web/editor3d.js', 'web/transform_core.js', 'web/model_viewer.js', 'object_layout.py', 'workflow.py', 'web/index.html', 'web/i18n.js', 'web/setup.js', 'web/idiomas.json', 'web/idiomas_monitor.json', 'web/aviso_legal.json', 'idiomas.py', 'setup_wizard.py', 'motor/orca-slicer.exe']
ok('archivos del editor y motor presentes', all(x in nombres for x in need), faltan=[x for x in need if x not in nombres])
idx = app.read('web/index.html').decode()
ok('index carga transform_core, model_viewer, editor3d y app con la versión', all(f'{s}?v={a.version}' in idx for s in ('transform_core.js', 'model_viewer.js', 'editor3d.js', 'app.js')))
dev = [x for x in nombres if x.startswith(('.claude/', 'tools/dev/', 'tests/e2e/', '.git/'))]
ok('sin herramientas de desarrollo en la aplicación', not dev, dev=dev[:10])
if a.partes:
    carpeta = Path(a.exe).parent; partes = sorted(carpeta.glob(Path(a.exe).name + '.[0-9][0-9][0-9]'))
    unido = b''.join(p.read_bytes() for p in partes)
    ok(f'{len(partes)} partes reconstruyen el EXE byte a byte', unido == exe)
    bat = (carpeta / 'UNIR_INSTALADOR_IMAQUINA_SLICER.bat').read_text(encoding='ascii')
    ps = base64.b64decode(re.search(r'-EncodedCommand ([A-Za-z0-9+/=]+)', bat).group(1)).decode('utf-16le')
    ok('el .bat de unión verifica las huellas de cada parte y del EXE', all(hashlib.sha256(p.read_bytes()).hexdigest() in ps for p in partes) and hashlib.sha256(exe).hexdigest() in ps)
out = Path(a.exe).with_name('VALIDACION_INSTALADOR.json')
out.write_text(json.dumps({'exe': Path(a.exe).name, 'sha256': hashlib.sha256(exe).hexdigest(), 'resultados': R}, ensure_ascii=False, indent=1), encoding='utf-8')
sys.exit(0 if all(r['ok'] for r in R) else 1)
