"""Regresión diferencial de colores y slots: 020 (tag base-020) frente a la versión actual.

Cada carga capturada de la interfaz (capturar_cargas.py) se prepara con el workflow.prepare() de cada versión,
en carpetas temporales separadas, sin motor ni impresoras. Se comparan los miembros del 3MF preparado
(colores, filamentos, extrusor por pieza/zona, pintura, negativos, modificadores, pausas) y el informe.

Modos:
  python regresion_colores.py ejecutar <carpeta_codigo> <salida.json> [variante]
  python regresion_colores.py comparar <base.json> <actual.json>
variante: "sin_editar" (por defecto) o "editado" (girar 90° + mover el primer objeto, edición que 020 ya admitía).
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path

DEV = Path(os.environ.get('IMAQUINA_DEV') or Path(__file__).resolve().parents[3])
CARGAS = DEV / 'pruebas' / 'salida' / 'cargas.json'
IGNORAR_INFORME = {'layoutSignature', 'objectEdits'}  # layoutSignature es nueva en 022; objectEdits es eco de la carga.


def huellas_3mf(path):
    out = {}
    with zipfile.ZipFile(path) as z:
        for n in sorted(z.namelist()):
            data = z.read(n)
            out[n] = hashlib.sha256(data).hexdigest()
            if n.endswith(('.config', '.json')) or n.endswith('model_settings.config'):
                out[n + '#texto'] = data.decode('utf8', 'replace')[:200000]
    return out


def ejecutar(codigo, salida, variante):
    codigo = Path(codigo).resolve(); salida = Path(salida).resolve()
    sys.path.insert(0, str(codigo)); os.chdir(codigo)
    from workflow import Workflow
    cargas = json.loads(CARGAS.read_text(encoding='utf8'))
    tmp = Path(tempfile.mkdtemp(prefix='regresion_', dir=str(DEV / 'sandbox')))
    try:
        wf = Workflow(tmp / 'slicer', auto_detect=False)
        res = []
        for c in cargas:
            src = Path(c['payload']['project'])
            dst = wf.directory / 'proyectos' / src.parent.name / src.name
            if not dst.exists():
                dst.parent.mkdir(parents=True, exist_ok=True); shutil.copyfile(src, dst)
            payload = json.loads(json.dumps(c['payload'])); payload['project'] = str(dst)
            payload.pop('layoutSignature', None)
            if variante == 'editado':
                data = wf.model(str(dst))
                from object_layout import key
                plate_parts = [p for p in data['parts'] if str(p.get('plate', '1')) == str(payload.get('plate', '1'))]
                k = key(plate_parts[0]) if plate_parts else None
                if k:
                    payload['objectEdits'] = {k: {'position': [120.0, 110.0, 0.0], 'rotation': [0.0, 0.0, 90.0], 'scale': [1.0, 1.0, 1.0]}}
            fila = {'archivo': c['archivo'], 'placa': c['placa'], 'impresora': c['printer']['id']}
            try:
                r = wf.prepare(c['printer'], payload)['prepared']
                fila['informe'] = {k: v for k, v in r['report'].items() if k not in IGNORAR_INFORME}
                fila['3mf'] = huellas_3mf(r['path'])
            except Exception as e:  # el mismo rechazo en ambas versiones también es paridad
                fila['error'] = type(e).__name__ + ': ' + str(e)
            res.append(fila)
            print(fila['archivo'], fila['placa'], fila['impresora'], 'error' if 'error' in fila else 'ok', flush=True)
        Path(salida).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf8')
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def comparar(a, b):
    A = json.loads(Path(a).read_text(encoding='utf8')); B = json.loads(Path(b).read_text(encoding='utf8'))
    difs = []
    for x, y in zip(A, B):
        caso = f"{x['archivo']} placa {x['placa']} {x['impresora']}"
        if x.get('error') != y.get('error'):
            difs.append((caso, 'error', x.get('error'), y.get('error'))); continue
        if 'error' in x:
            continue
        ix, iy = x['informe'], y['informe']
        for k in sorted(set(ix) | set(iy)):
            if json.dumps(ix.get(k), sort_keys=True) != json.dumps(iy.get(k), sort_keys=True):
                difs.append((caso, 'informe.' + k, ix.get(k), iy.get(k)))
        mx, my = x['3mf'], y['3mf']
        for k in sorted(set(mx) | set(my)):
            if k.endswith('#texto'):
                continue
            if mx.get(k) != my.get(k):
                difs.append((caso, '3mf:' + k, mx.get(k + '#texto', mx.get(k)), my.get(k + '#texto', my.get(k))))
    iguales = sum(1 for x in A if 'error' not in x)
    print(f'casos: {len(A)}  preparados: {iguales}  rechazados igual: {sum(1 for x in A if "error" in x)}  diferencias: {len(difs)}')
    for d in difs[:40]:
        print('-', d[0], d[1], '\n   020:', str(d[2])[:300], '\n   021:', str(d[3])[:300])
    return difs


if __name__ == '__main__':
    if sys.argv[1] == 'ejecutar':
        ejecutar(sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else 'sin_editar')
    else:
        sys.exit(1 if comparar(sys.argv[2], sys.argv[3]) else 0)
