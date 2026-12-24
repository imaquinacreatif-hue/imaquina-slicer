"""Construye el instalador completo de Windows x64 de una nueva revisión a partir del instalador aprobado anterior.

Formato (igual que 020): stub PE + ZIP + int64 little-endian con el tamaño del ZIP + b'IMAQ2215'. El stub contiene, en
su PowerShell codificado, el SHA-256 del ZIP; se sustituye ese valor (misma longitud) y nada más.

Contenido: se conservan byte a byte los componentes incluidos (Python, wheels con hash, WebView2, VC++, .NET, modelos
ONNX, lanzador). application.zip = la de la revisión anterior con los archivos cambiados/añadidos desde el tag base
(contenido del commit HEAD, no del árbol de trabajo), excluyendo herramientas y pruebas de desarrollo.

Uso: python construir_instalador.py --anterior RUTA_020.exe --salida CARPETA [--version 0.1.0-integrado.40] [--base base-020]
     (o --anterior RUTA_027.exe --version-anterior 0.1.0-integrado.27 --base <commit de la 027>)
"""
import argparse, base64, hashlib, io, json, os, re, struct, subprocess, sys, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SOLO_DESARROLLO = ('.claude/', 'tools/dev/', 'tests/e2e/', 'tests/js/', 'tests/test_', 'tests/fixtures/transform_vectors.json', '.gitignore', 'assets/', 'README.es.md', 'README.fr.md')
FECHA = (2026, 12, 10, 0, 0, 0)
COLA = b'IMAQ2215'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def git(*a):
    return subprocess.run(['git', *a], cwd=REPO, capture_output=True, check=True).stdout


def leer_instalador(path):
    data = Path(path).read_bytes()
    n = struct.unpack('<q', data[-16:-8])[0]
    if data[-8:] != COLA or not 0 < n <= len(data) - 16:
        raise SystemExit('El instalador anterior no tiene el formato esperado')
    return data[:len(data) - 16 - n], data[len(data) - 16 - n:len(data) - 16]


def parchear_stub(stub, zip_sha):
    m = re.search(rb'-EncodedCommand ([A-Za-z0-9+/=]+)', stub)
    cmd = base64.b64decode(m.group(1)).decode('utf-16le')
    viejo = re.search(r"\(Get-FileHash -LiteralPath \$z\)\.Hash-ne '([0-9a-f]{64})'", cmd).group(1)
    nuevo = base64.b64encode(cmd.replace(viejo, zip_sha).encode('utf-16le'))
    if len(nuevo) != len(m.group(1)):
        raise SystemExit('El comando del stub cambiaría de longitud')
    return stub[:m.start(1)] + nuevo + stub[m.end(1):]


def nueva_aplicacion(app_vieja, base):
    cambios = [l.split('\t') for l in git('diff', '--name-status', '--no-renames', base, 'HEAD').decode().splitlines() if l]
    excluidos, borrados, reemplazos = [], [], {}
    for estado, ruta in cambios:
        if ruta.startswith(SOLO_DESARROLLO):
            excluidos.append(ruta); continue
        if estado == 'D':
            borrados.append(ruta); continue
        reemplazos[ruta] = git('show', f'HEAD:{ruta}')
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(app_vieja)) as zin, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
        presentes = set()
        for info in zin.infolist():
            if info.filename in borrados:
                continue
            presentes.add(info.filename)
            datos = reemplazos.get(info.filename, zin.read(info.filename))
            zi = zipfile.ZipInfo(info.filename, info.date_time if info.filename not in reemplazos else FECHA)
            zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = info.external_attr
            zout.writestr(zi, datos)
        for ruta in sorted(set(reemplazos) - presentes):
            zi = zipfile.ZipInfo(ruta, FECHA); zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o644 << 16
            zout.writestr(zi, reemplazos[ruta])
    return out.getvalue(), {'reemplazados': sorted(r for r in reemplazos if r in presentes), 'añadidos': sorted(set(reemplazos) - presentes), 'borrados': borrados, 'excluidos_desarrollo': excluidos}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--anterior', required=True); ap.add_argument('--salida', required=True)
    ap.add_argument('--version', default='0.1.0-integrado.54'); ap.add_argument('--base', default='base-020')
    # 028: si el 020 ya no está, se parte de un instalador posterior aprobado (que conserva sus componentes byte a byte)
    # indicando su versión y, como --base, el commit desde el que se construyó.
    ap.add_argument('--version-anterior', default='0.1.0-integrado.20')
    ap.add_argument('--partes', type=int, default=2)
    a = ap.parse_args()
    if git('status', '--porcelain', '--untracked-files=no').strip():
        raise SystemExit('Hay cambios sin confirmar: el instalador se construye desde un commit')
    vieja_ver = a.version_anterior
    numero = a.version.rsplit('.', 1)[-1]
    nombre = f'Alebrije_Slicer_{int(numero):03d}_RELEASED_Instalar.exe'
    salida = Path(a.salida); salida.mkdir(parents=True, exist_ok=True)

    stub, zip_viejo = leer_instalador(a.anterior)
    zin = zipfile.ZipFile(io.BytesIO(zip_viejo))
    manifest = json.loads(zin.read('install_manifest.json'))
    if manifest['version'] != vieja_ver:
        raise SystemExit('Se esperaba un instalador ' + vieja_ver)
    app, resumen = nueva_aplicacion(zin.read('application.zip'), a.base)
    nuevos = {'application.zip': app}
    # 032: los guiones del instalador viven en tools/dev/instalador (desde HEAD, como el resto).
    for ps in ('setup_worker.ps1', 'setup_windows.ps1', 'uninstall.ps1'):
        t = git('show', 'HEAD:tools/dev/instalador/' + ps).decode('utf-8-sig')
        t = re.sub(r'0\.1\.0-integrado\.\d+', a.version, t)
        t = re.sub(r'(Integrado|Integrated|Intégré) \d+', lambda m: f'{m.group(1)} {int(numero)}', t)
        nuevos[ps] = b'\xef\xbb\xbf' + t.encode('utf-8')
    nuevos['aviso_legal.json'] = git('show', 'HEAD:web/aviso_legal.json')
    for ruta in nuevos:
        if ruta not in {e['path'] for e in manifest['files']}:
            manifest['files'].append(dict(path=ruta, bytes=0, sha256=''))
    manifest['version'] = a.version
    for e in manifest['files']:
        if e['path'] in nuevos:
            e['bytes'] = len(nuevos[e['path']]); e['sha256'] = sha(nuevos[e['path']])
    nuevos['install_manifest.json'] = json.dumps(manifest, ensure_ascii=False, indent=2).encode('utf-8')

    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as zout:
        for info in zin.infolist():
            datos = nuevos.get(info.filename)
            if datos is None:
                datos = zin.read(info.filename)
            zi = zipfile.ZipInfo(info.filename, FECHA if info.filename in nuevos else info.date_time)
            zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = info.external_attr
            zout.writestr(zi, datos)
        for ruta in sorted(set(nuevos) - set(zin.namelist())):
            zi = zipfile.ZipInfo(ruta, FECHA); zi.compress_type = zipfile.ZIP_DEFLATED; zi.external_attr = 0o644 << 16
            zout.writestr(zi, nuevos[ruta])
    zip_nuevo = out.getvalue()
    exe = parchear_stub(stub, sha(zip_nuevo)) + zip_nuevo + struct.pack('<q', len(zip_nuevo)) + COLA
    (salida / nombre).write_bytes(exe)

    # Partes y script de unión verificable (mismo mecanismo que 020).
    tam = -(-len(exe) // a.partes); partes = []
    for i in range(a.partes):
        trozo = exe[i * tam:(i + 1) * tam]; pn = f'{nombre}.{i + 1:03d}'
        (salida / pn).write_bytes(trozo); partes.append((pn, len(trozo), sha(trozo)))
    ps = ("$ErrorActionPreference='Stop';$temp=$null;try{$r=$env:IMAQUINA_JOIN_DIR;"
          f"$names=@({','.join(repr(p[0]) for p in partes)});$sizes=@({','.join(str(p[1]) for p in partes)});$hashes=@({','.join(repr(p[2]) for p in partes)});"
          "for($i=0;$i-lt$names.Count;$i++){$p=Join-Path $r $names[$i];if(!(Test-Path -LiteralPath $p)){throw ('Falta '+$names[$i]+'. Extrae todas las partes en esta carpeta.')};"
          "if((Get-Item -LiteralPath $p).Length-ne$sizes[$i]-or(Get-FileHash -LiteralPath $p).Hash-ne$hashes[$i]){throw ('Parte incompleta o danada: '+$names[$i])}};"
          f"$output=Join-Path $r '{nombre}';if(Test-Path -LiteralPath $output){{if((Get-FileHash -LiteralPath $output).Hash-ne'{sha(exe)}'){{throw 'Ya existe un EXE diferente. Muevelo antes de volver a unir.'}}}}"
          "else{$temp=Join-Path $r ([guid]::NewGuid().ToString('N')+'.partial');$o=[IO.File]::Create($temp);try{foreach($name in $names){$s=[IO.File]::OpenRead((Join-Path $r $name));try{$s.CopyTo($o)}finally{$s.Dispose()}}}finally{$o.Dispose()};"
          f"if((Get-FileHash -LiteralPath $temp).Hash-ne'{sha(exe)}'){{throw 'La verificacion del EXE fallo'}};Move-Item -LiteralPath $temp -Destination $output;$temp=$null}};"
          f"Write-Host 'Instalador verificado. Ejecuta {nombre}';Start-Process explorer.exe -ArgumentList ('/select,\"'+$output+'\"');exit 0}}"
          "catch{Write-Host $_.Exception.Message;exit 1}finally{if($temp-and(Test-Path -LiteralPath $temp)){Remove-Item -LiteralPath $temp -Force}}")
    bat = ('@echo off\r\nsetlocal\r\nset "IMAQUINA_JOIN_DIR=%~dp0"\r\npowershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand '
           + base64.b64encode(ps.encode('utf-16le')).decode() + '\r\nset "join_result=%errorlevel%"\r\npause\r\nexit /b %join_result%\r\n')
    (salida / 'UNIR_INSTALADOR_IMAQUINA_SLICER.bat').write_text(bat, encoding='ascii', newline='')
    info = {'version': a.version, 'exe': nombre, 'bytes': len(exe), 'sha256': sha(exe), 'zip_sha256': sha(zip_nuevo),
            'application_zip_sha256': sha(app), 'commit': git('rev-parse', 'HEAD').decode().strip(), 'partes': partes, 'aplicacion': resumen,
            'componentes_conservados': sorted(i.filename for i in zin.infolist() if i.filename not in nuevos)}
    (salida / 'CONSTRUCCION.json').write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: info[k] for k in ('exe', 'bytes', 'sha256', 'commit')}, ensure_ascii=False))
    print('aplicación:', json.dumps(resumen, ensure_ascii=False)[:1500])


if __name__ == '__main__':
    main()
