# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""Local slicer processes. No shell, printer orders or implicit profile conversion."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import uuid
import zipfile

ENGINES = {
    'orca': ('OrcaSlicer', ['OrcaSlicer/orca-slicer.exe', 'OrcaSlicer/OrcaSlicer.exe'], ['orca-slicer', 'OrcaSlicer']),
    'snapmaker': ('Snapmaker Orca', ['Snapmaker_Orca/snapmaker-orca.exe', 'Snapmaker Orca/snapmaker-orca.exe', 'Snapmaker Orca/orca-slicer.exe'], ['snapmaker-orca']),
    'flashforge': ('Orca-Flashforge / Flash Studio', ['Orca-Flashforge/orca-flashforge.exe', 'Flash Studio/Flash Studio.exe'], ['orca-flashforge']),
    'creality': ('Creality Print', ['Creality Print/CrealityPrint.exe', 'Creality/Creality Print/CrealityPrint.exe'], ['CrealityPrint']),
    'bambu': ('Bambu Studio', ['Bambu Studio/bambu-studio.exe'], ['bambu-studio']),
}


def existing_path(value, suffixes=None):
    p = Path(str(value)).expanduser()
    if not p.is_absolute() or not p.is_file():
        raise ValueError('Selecciona una ruta absoluta a un archivo existente')
    if suffixes and p.suffix.lower() not in suffixes:
        raise ValueError('Tipo de archivo no permitido')
    if ';' in str(p) or any(c in str(p) for c in ('\r','\n','\x00')):
        raise ValueError('La ruta no puede contener punto y coma ni saltos de línea')
    return p.resolve()


def inspect_project(path):
    p = existing_path(path, {'.stl', '.3mf', '.obj'})
    with p.open('rb') as stream:source_hash=hashlib.file_digest(stream,'sha256').hexdigest()
    result = dict(sha256=source_hash,name=p.name, path=str(p), bytes=p.stat().st_size, format=p.suffix[1:],
                  conversion='pending-review', hasEmbeddedSettings=False, hasGcode=False)
    if p.suffix.lower() == '.3mf':
        if not zipfile.is_zipfile(p):
            raise ValueError('El 3MF no es un contenedor válido')
        with zipfile.ZipFile(p) as z:
            info = z.infolist()
            names = [i.filename.lower() for i in info]
            if not any(n.endswith('.model') for n in names):
                raise ValueError('El 3MF no contiene geometría de modelo')
            result['hasEmbeddedSettings'] = any(n.startswith('metadata/') and n.endswith(('.config', '.json')) for n in names)
            result['hasGcode'] = any(n.endswith(('.gcode', '.bgcode')) for n in names)
            result['parts'] = sum(n.endswith('.model') for n in names)
    elif p.suffix.lower() == '.stl':
        import struct
        with p.open('rb') as stream:
            header = stream.read(4096)
        binary = len(header) >= 84 and 84 + struct.unpack_from('<I',header,80)[0] * 50 == p.stat().st_size
        if not binary and not (header.lstrip().lower().startswith(b'solid') and b'facet' in header.lower() and b'vertex' in header.lower()):
            raise ValueError('El archivo no contiene un STL reconocible')
    elif p.suffix.lower() == '.obj':
        with p.open('rb') as stream:
            head = stream.read(64000).decode('utf-8',errors='replace')
        if not any(line.startswith('v ') for line in head.splitlines()):
            raise ValueError('El archivo no contiene un OBJ reconocible')
    result['notice'] = 'Revisar máquina, boquillas, materiales y soportes. La conversión automática entre fabricantes aún no está implementada.'
    return result


class Engines:
    def __init__(self, directory, auto_detect=True):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.path = self.directory / 'laminadores.json'
        self.lock = threading.RLock()
        self.jobs = {}
        self.running = {}
        self.children = []
        try:
            self.config = json.loads(self.path.read_text(encoding='utf-8'))
        except FileNotFoundError:
            self.config = {'executables': {}, 'bindings': {}}
        if auto_detect:
            self.detect()

    def persist(self):
        temp = self.path.with_suffix('.pending')
        temp.write_text(json.dumps(self.config, indent=2, ensure_ascii=False), encoding='utf-8')
        os.replace(temp, self.path)

    def detect(self):
        # Filesystem/network PATH probes must never hold the state lock used by the UI.
        with self.lock:
            configured = dict(self.config['executables'])
        found_paths = {}
        for key, (_, relative, commands) in ENGINES.items():
            if configured.get(key):
                continue
            candidates = [Path(root) / rel for root in [os.environ.get('ProgramFiles'), os.environ.get('LOCALAPPDATA'), os.environ.get('ProgramFiles(x86)')] if root for rel in relative]
            candidates += [Path(p) for c in commands if (p := shutil.which(c))]
            found = next((str(p.resolve()) for p in candidates if p.is_file()), None)
            if found:
                found_paths[key] = found
        with self.lock:
            for key, value in found_paths.items():
                if not self.config['executables'].get(key):
                    self.config['executables'][key] = value
            self.persist()

    def snapshot(self):
        with self.lock:
            return dict(engines=[dict(id=k, name=v[0], executable=self.config['executables'].get(k, ''),
                                     installed=Path(self.config['executables'].get(k) or '/nonexistent').is_file(),
                                     mode='external-process') for k, v in ENGINES.items()],
                        bindings=json.loads(json.dumps(self.config['bindings'])), jobs=list(self.jobs.values()))

    def configure(self, payload, printer_ids):
        key = payload.get('engine')
        if key not in ENGINES:
            raise ValueError('Laminador desconocido')
        with self.lock:
            if 'executable' in payload:
                executable = existing_path(payload['executable'])
                if os.name == 'nt' and executable.suffix.lower() != '.exe':
                    raise ValueError('Selecciona el ejecutable .exe del laminador')
                self.config['executables'][key] = str(executable)
            if payload.get('printer'):
                pid = payload['printer']
                if pid not in printer_ids:
                    raise ValueError('Registra primero la impresora')
                # JSON profiles are optional for opening the external GUI, mandatory for headless slicing.
                profiles = {}
                for field in ('machine', 'process'):
                    value = payload.get(field)
                    profiles[field] = str(existing_path(value, {'.json'})) if value else ''
                filaments = payload.get('filaments', [])
                if not isinstance(filaments, list) or len(filaments) > 32:
                    raise ValueError('Lista de perfiles de material no válida')
                profiles['filaments'] = [str(existing_path(p, {'.json'})) for p in filaments]
                self.config['bindings'][pid] = dict(engine=key, profiles=profiles, reviewed=payload.get('reviewed') is True,
                                                     model=str(payload.get('model', ''))[:100])
            self.persist()
        return dict(ok=True)

    def executable(self, key):
        if key not in ENGINES:
            raise ValueError('Laminador desconocido')
        return existing_path(self.config['executables'].get(key, ''))

    def open_gui(self, key, project=None):
        args = [str(self.executable(key))]
        if project:
            args.append(inspect_project(project)['path'])
        # Project is an argument, never shell code. No arbitrary extra flags accepted.
        child = subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with self.lock:
            self.children = [p for p in self.children if p.poll() is None] + [child]
        return dict(ok=True, message='Se solicitó abrir el laminador externo; revisa el perfil de destino antes de imprimir.')

    def slice(self, pid, model, project):
        with self.lock:
            binding = json.loads(json.dumps(self.config['bindings'].get(pid, {})))
            if not binding or not binding.get('reviewed') or binding.get('model') != model:
                raise ValueError('Falta revisar y vincular perfiles para esta impresora y modelo')
            # Only Orca has a documented CLI contract verified for this phase. Forks stay GUI-only.
            if binding['engine'] != 'orca':
                raise ValueError('En fase 0 este laminador se integra abriendo su interfaz. CLI disponible solo para OrcaSlicer compatible.')
            if pid in self.running:
                raise ValueError('Esta impresora ya tiene un laminado en curso')
            profiles = binding['profiles']
            machine = existing_path(profiles.get('machine'), {'.json'})
            process = existing_path(profiles.get('process'), {'.json'})
            if not profiles.get('filaments'):
                raise ValueError('Selecciona al menos un perfil de filamento')
            materials = [existing_path(v, {'.json'}) for v in profiles['filaments']]
            for p in [machine, process, *materials]:
                value = json.loads(p.read_text(encoding='utf-8-sig'))
                if not isinstance(value, dict):
                    raise ValueError('Perfil JSON no válido')
                if value.get('inherits'):
                    raise ValueError('Para CLI exporta perfiles completos sin herencia pendiente; usa la interfaz del laminador para perfiles heredados')
                if 'post_process' in value and value['post_process']:
                    raise ValueError('Los perfiles CLI no admiten scripts de posprocesado en fase 0')
            input_file = inspect_project(project)
            if input_file['format'].lower() != 'stl':
                raise ValueError('En fase 0, CLI acepta STL. Revisa los proyectos multicolor 3MF en la interfaz del laminador.')
            uid = uuid.uuid4().hex
            folder = self.directory / 'laminados' / uid
            folder.mkdir(parents=True)
            # Freeze all inputs: changing a source/profile while the process runs cannot change this job.
            frozen = []
            for index, src in enumerate([Path(input_file['path']), process, machine, *materials]):
                dst = folder / (str(index) + src.suffix.lower())
                shutil.copyfile(src, dst)
                frozen.append(dst)
            output = folder / 'resultado.3mf'
            args = [str(self.executable('orca')), str(frozen[0]), '--load-settings', ';'.join(map(str, frozen[1:3])),
                    '--load-filaments', ';'.join(map(str, frozen[3:])), '--slice', '0', '--export-3mf', str(output)]
            self.jobs[uid] = dict(id=uid, printer=pid, model=model, name=input_file['name'], status='running',
                                  created=int(time.time()*1000), output='', message='Laminando en proceso independiente',
                                  inputSha256=hashlib.sha256(frozen[0].read_bytes()).hexdigest())
            self.running[pid] = uid
            threading.Thread(target=self._run, args=(uid, pid, args, folder, output), daemon=True).start()
            return dict(ok=True, id=uid)

    def _watch_progress(self, uid, folder, proc):
        """Avance real del motor: Orca escribe 'default_status_callback: percent=N … message=…' en su registro
        (nivel --debug 4) y 'Generating G-code: layer N' durante la exportación. Solo se lee lo nuevo del archivo."""
        import re
        stages = {'Slicing mesh': 'Cortando la malla en capas', 'Generating walls': 'Generando paredes',
                  'Generating perimeters': 'Generando paredes', 'Generating infill regions': 'Calculando regiones de relleno',
                  'Generating infill toolpath': 'Generando trayectorias de relleno', 'Generating support': 'Generando soportes',
                  'Detect overhangs for auto-lift': 'Detectando voladizos', 'Generating skirt & brim': 'Generando falda y borde',
                  'Optimizing toolpath': 'Optimizando trayectorias', 'Generating G-code': 'Generando G-code',
                  'Exporting G-code': 'Exportando G-code', 'Slicing': 'Laminando'}
        expected = 0
        with self.lock:
            report = self.jobs.get(uid, {}).get('report') or {}
            expected = int(report.get('estimatedLayers') or 0)
        offsets = {}
        best = 0
        while proc.poll() is None:
            time.sleep(0.5)
            for log in folder.glob('[0-9]*.log'):
                try:
                    with log.open('rb') as f:
                        f.seek(offsets.get(log, 0))
                        chunk = f.read()
                        offsets[log] = f.tell()
                except OSError:
                    continue
                for m in re.finditer(rb'default_status_callback: percent=(\d+)[^\n]*?message=([^,\n]*)', chunk):
                    percent = int(m.group(1))
                    message = m.group(2).decode('utf-8', 'replace').strip()
                    layer = re.match(r'Generating G-code: layer (\d+)', message)
                    if layer:
                        n = int(layer.group(1))
                        total = max(expected, n)
                        percent = 80 + int(19 * n / total) if total else percent
                        text = 'Generando G-code · capa ' + str(n) + (' de ~' + str(expected) if expected >= n else '')
                    else:
                        text = stages.get(message.split(':')[0].strip(), message[:80] or 'Laminando')
                    if percent < best:  # Orca repite etapas; la barra no retrocede.
                        percent = best
                    best = min(99, percent)
                    with self.lock:
                        job = self.jobs.get(uid)
                        if job and job.get('status') == 'running':
                            job.update(progress=best, message='Laminando · ' + text)

    def _run(self, uid, pid, args, folder, output):
        try:
            with (folder / 'motor.log').open('wb') as log:
                # 029: prioridad por encima de lo normal en Windows: si el equipo está ocupado el motor no se frena
                # (el G-code es el mismo; solo cambia cuánto tiempo de CPU recibe).
                flags = getattr(subprocess, 'ABOVE_NORMAL_PRIORITY_CLASS', 0)
                proc = subprocess.Popen(args, shell=False, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, cwd=folder, creationflags=flags)
                watcher = threading.Thread(target=self._watch_progress, args=(uid, folder, proc), daemon=True)
                watcher.start()
                try:
                    proc.wait(timeout=1800)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise ValueError('El motor superó 30 minutos y se detuvo. Descarga el diagnóstico del motor desde el historial.')
                watcher.join(timeout=2)
            result = proc
            if result.returncode != 0:
                code=result.returncode
                if code>2**31:code-=2**32
                if 128<=code<=255:code-=256
                details={-101:'Hay trayectorias en conflicto entre piezas o con la torre de purga. Se conserva el control de colisiones.',-102:'Hay trayectorias fuera del área imprimible del perfil seleccionado.',-51:'El motor rechazó parámetros de laminado; revisa el diagnóstico.',-14:'El motor agotó la memoria disponible.'};native={}
                try:native=json.loads((folder/'result.json').read_text(encoding='utf8'))
                except (OSError,ValueError):pass
                stdout=(folder/'motor.log').read_text(encoding='utf8',errors='replace').strip().splitlines()
                message=details.get(code,(stdout[0][:500] if stdout and not stdout[0].startswith('run found error') else native.get('error_string')) or 'El motor rechazó el proyecto')
                raise ValueError(message+' (Orca '+str(code)+'). Descarga el diagnóstico del motor desde el historial.')
            if not output.is_file() or not zipfile.is_zipfile(output):
                raise ValueError('El motor no generó un 3MF válido')
            with zipfile.ZipFile(output) as z:
                if not any(i.filename.lower().endswith(('.gcode', '.bgcode')) and i.file_size for i in z.infolist()):
                    raise ValueError('El archivo generado no contiene G-code laminado')
            update = dict(status='running' if self.jobs[uid].get('schemaVersion') else 'completed', _engineComplete=True, output=str(output), message='Archivo generado. Pendiente de revisión antes de envío.')
        except Exception as e:
            update = dict(status='failed', message=str(e), output='')
            # 029: dónde está el problema (objeto y altura), para marcarlo en el modelo.
            try:
                problem = locate_problem(folder, str(e))
                if problem: update['problem'] = problem
            except Exception:
                pass
        with self.lock:
            self.jobs[uid].update(update, finished=int(time.time()*1000))
            if not self.jobs[uid].get('_engineComplete') or not self.jobs[uid].get('schemaVersion'):self.running.pop(pid, None)
            (folder / 'resultado.json').write_text(json.dumps(self.jobs[uid], indent=2, ensure_ascii=False), encoding='utf-8')



# 029: ubicación de los errores del motor. Orca nombra el objeto y la altura en sus mensajes de error más comunes:
#  · «Conflicts of G-code paths have been found at layer N, z = Z mm. ... (A <-> B)»
#  · «Empty layers detected ... Object: NAME ... height/between Z1 and Z2»
#  · «object NAME has empty initial layer», «Nothing to be sliced», «floating cantilever» (a veces sin nombre)
# Se leen el mensaje final y las últimas líneas de error/aviso del registro. Si no hay nombre, el visor marca todos los
# objetos de la placa; si no hay altura, solo los objetos.
def locate_problem(folder, message=''):
    import re
    lines = []
    for log in sorted(Path(folder).glob('[0-9]*.log')) + [Path(folder) / 'motor.log']:
        try:
            text = log.read_text(encoding='utf-8', errors='replace')
        except OSError:
            continue
        rows = text.splitlines()[-4000:]
        keep = set()
        for i, l in enumerate(rows):
            if re.search(r'(?i)error|conflict|empty layer|floating|initial layer|nothing to be sliced|warning', l):keep.update(range(i, min(len(rows), i + 5)))
        lines += [rows[i] for i in sorted(keep)]
    try:
        native = json.loads((Path(folder) / 'result.json').read_text(encoding='utf8')).get('error_string') or ''
    except (OSError, ValueError):
        native = ''
    haystack = '\n'.join([message, native] + lines[-60:])
    objects, z, kind = [], [], None
    m = re.search(r'(?i)conflicts? of g-?code paths.*?layer\s*(\d+)[^\n]*?z\s*=\s*([\d.]+)[^\n]*?\(([^\n<]+?)\s*<->\s*([^\n)]+)\)', haystack)
    if m:
        kind = 'conflict'; z = [float(m.group(2))]; objects = [m.group(3).strip(), m.group(4).strip()]
    if not kind:
        m = re.search(r'(?i)empty layers?[^\n]*', haystack)
        if m:
            kind = 'empty-layer'
            tail = haystack[m.start():m.start() + 600]
            o = re.search(r'(?i)object(?:\s+name)?\s*[:"“]\s*"?([^"\n”]+?)"?\s*(?:\n|$|”)', tail)
            if o: objects = [o.group(1).strip()]
            nums = re.findall(r'(?i)(?:z\s*=|height[:\s]*|between|and|at)\s*([\d]+\.\d+|\d+)', tail)
            z = [float(v) for v in nums[:2]]
    if not kind:
        m = re.search(r'(?i)object\s+"?([^"\n]*?)"?\s+has\s+(?:an?\s+)?(empty initial layer|floating cantilever)', haystack)
        if m:
            kind = 'first-layer' if 'initial' in m.group(2).lower() else 'floating'
            if m.group(1).strip(): objects = [m.group(1).strip()]
            if kind == 'first-layer': z = [0.0]
    if not kind and re.search(r'(?i)no extrusions in the first layer|empty initial layer', haystack):
        kind, z = 'first-layer', [0.0]
    if not kind and re.search(r'(?i)nothing to be sliced', haystack):
        kind = 'nothing'
    if not kind:
        return None
    texts = {'conflict': 'Trayectorias en conflicto', 'empty-layer': 'Capas vacías (zona demasiado fina o malla defectuosa)',
             'first-layer': 'La pieza no toca la cama en la primera capa', 'floating': 'Voladizo sin apoyo',
             'nothing': 'No hay nada que laminar (piezas fuera de la placa o demasiado pequeñas)'}
    return dict(kind=kind, text=texts[kind], objects=objects[:4], z=z[:2])
