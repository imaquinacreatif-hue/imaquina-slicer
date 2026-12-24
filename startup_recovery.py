"""Bounded first-run import. Interrupted copies are retained, never deleted."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import uuid

SKIP_DIRS = {'videos','slicer_cache','creator_slicer_cache','captura_laminador',
             'flashstudio_uploads','respaldos','logs','registros'}
SKIP_FILES = {'taller.sqlite3','taller.sqlite3-wal','taller.sqlite3-shm',
              'acceso-local.key','origen-monitor.json'}
ACTIVE_LOCK = threading.Lock()
ACTIVE_IMPORTS = set()


def cancel_imports():
    with ACTIVE_LOCK:
        processes = list(ACTIVE_IMPORTS)
    for process in processes:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)


def write_status(path, **fields):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.pending')
    temp.write_text(json.dumps(dict(updated=time.time(), **fields), ensure_ascii=False), encoding='utf-8')
    os.replace(temp, path)


def read_status(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def recover_import(source, destination, status_file, budget=35):
    source, destination = Path(source), Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    moved = []

    def report(message, **extra):
        if time.monotonic() - started > budget:
            raise TimeoutError('La recuperación excedió el plazo. El original se conserva; consulta el registro de inicio.')
        write_status(status_file, stage='import', message=message, **extra)

    # Old 0.0.2 directories are quarantined outside live DATA so file scanning
    # cannot mistake retained partial G-code for a current job.
    for name in ('importacion.pending','importacion-003.pending'):
        old = destination / name
        if old.exists() or old.is_symlink():
            if old.is_symlink() or not old.is_dir():
                raise ValueError('La carpeta pendiente no es una carpeta local válida')
            report('Conservando la importación interrumpida')
            archive = destination.parent / 'recuperacion_importaciones'
            archive.mkdir(exist_ok=True)
            target = archive / (name + '-' + uuid.uuid4().hex)
            os.replace(old, target)
            moved.append(str(target))
    db = destination / 'taller.sqlite3'
    if db.is_file():
        report('Comprobando los registros locales existentes')
        with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
            if conn.execute('PRAGMA quick_check').fetchone() != ('ok',):
                raise ValueError('La base local necesita revisión. Se conserva sin sobrescribir.')
        write_status(status_file, stage='import', message='Registros locales conservados', done=True, recovered=moved)
        return
    source_db = source / 'taller.sqlite3'
    if not source_db.is_file():
        if moved:
            raise ValueError('Se conservó la importación interrumpida, pero falta la base original del Monitor. No se inició una base vacía.')
        write_status(status_file, stage='import', message='Listo para configurar el taller', done=True)
        return
    stage = destination / 'importacion-003.pending'
    stage.mkdir()
    copied = 0
    files = 0
    skipped = []
    last_report = 0

    def copy_file(src, dst):
        nonlocal copied, files, last_report
        if src.is_symlink():
            return
        dst.parent.mkdir(parents=True, exist_ok=True)
        report('Copiando configuración y archivos activos', file=src.name, bytes=copied, files=files)
        with src.open('rb') as incoming, dst.open('xb') as outgoing:
            while chunk := incoming.read(1024 * 1024):
                outgoing.write(chunk)
                copied += len(chunk)
                if time.monotonic() - last_report >= .3:
                    report('Copiando configuración y archivos activos', file=src.name, bytes=copied, files=files)
                    last_report = time.monotonic()
        files += 1

    def copy_directory(src, dst):
        dst.mkdir(parents=True, exist_ok=True)
        for child in src.iterdir():
            if child.is_symlink():
                continue
            if child.is_dir():
                copy_directory(child, dst / child.name)
            elif child.is_file():
                copy_file(child, dst / child.name)

    for item in source.iterdir():
        if item.is_symlink() or item.name in SKIP_FILES:
            continue
        if item.name in SKIP_DIRS or item.name.endswith(('.log','.tmp','.pending')):
            skipped.append(item.name)
            continue
        if item.is_dir():
            copy_directory(item, stage / item.name)
        elif item.is_file():
            copy_file(item, stage / item.name)
    report('Creando una copia consistente de la base del Monitor', bytes=copied, files=files)

    def backup_progress(status, remaining, total):
        report('Copiando base de datos', pages=total-remaining, totalPages=total, bytes=copied, files=files)

    # A sqlite Connection context manager commits/rolls back; it does NOT close.
    # Both handles must be closed before Windows can promote the copied DB.
    with closing(sqlite3.connect(source_db.as_uri() + '?mode=ro', uri=True, timeout=2)) as src, closing(sqlite3.connect(stage / 'taller.sqlite3')) as dst:
        src.backup(dst, pages=128, progress=backup_progress, sleep=.05)
        if dst.execute('PRAGMA quick_check').fetchone() != ('ok',):
            raise ValueError('La copia de la base no pasó la comprobación; el original no se modificó')
    report('Activando los registros recuperados', bytes=copied, files=files)
    if db.exists():
        raise ValueError('Aparecieron registros locales durante la recuperación. Se conserva la copia pendiente para revisión.')
    # Fill missing companion files only; never replace existing user edits.
    for file in sorted(stage.rglob('*')):
        if not file.is_file() or file == stage / 'taller.sqlite3':
            continue
        target = destination / file.relative_to(stage)
        if not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(file, target)
    os.replace(stage / 'taller.sqlite3', db)
    # Retain any files that were already present locally rather than delete them.
    archive = destination.parent / 'recuperacion_importaciones'
    archive.mkdir(exist_ok=True)
    os.replace(stage, archive / ('importacion-completada-' + uuid.uuid4().hex))
    (destination / 'origen-monitor.json').write_text(json.dumps(dict(source=str(source), imported=True,
        originalUnchanged=True, recovered=moved, archivesRetainedAtSource=skipped), ensure_ascii=False), encoding='utf-8')
    write_status(status_file, stage='import', message='Recuperación completada', done=True, bytes=copied, files=files,
                 recovered=moved, archivesRetainedAtSource=skipped)


def legacy_source():
    return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'ImaquinaPrint' / 'datos'


def _records(db):
    with closing(sqlite3.connect(Path(db).as_uri() + '?mode=ro', uri=True, timeout=2)) as conn:
        return conn.execute('SELECT id,kind,data FROM records').fetchall()


def legacy_printers(destination):
    """034: impresoras del Monitor anterior que aún no están aquí. Solo se leen: nunca se traen sin preguntar."""
    source, db = legacy_source() / 'taller.sqlite3', Path(destination) / 'taller.sqlite3'
    if not source.is_file() or (Path(destination) / 'origen-monitor.json').is_file():
        return []
    try:
        present = {key for key, _, _ in _records(db)} if db.is_file() else set()
        return [str(json.loads(data).get('name') or key) for key, kind, data in _records(source) if kind == 'printer' and key not in present]
    except (OSError, ValueError, sqlite3.Error):
        return []


def bring_legacy(b, timeout=180):
    """034: el usuario pidió traer lo del Monitor anterior. Se copia aparte y se añade lo que falte, sin reemplazar nada."""
    destination = Path(b.DATA)
    work = destination.parent / 'recuperacion_importaciones' / ('copia-' + uuid.uuid4().hex)
    ensure_import(work / 'datos', timeout=timeout, asked=True)
    copied = _records(work / 'datos' / 'taller.sqlite3')
    with b.LOCK, b.connect() as conn:
        for row in copied:
            conn.execute('INSERT OR IGNORE INTO records(id,kind,data) VALUES(?,?,?)', row)
    for file in sorted((work / 'datos').rglob('*')):
        target = destination / file.relative_to(work / 'datos')
        if file.is_file() and file.name not in SKIP_FILES and not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(file, target)
    write_status(destination / 'origen-monitor.json', source=str(legacy_source()), imported=True, originalUnchanged=True, asked=True)
    shutil.rmtree(work, ignore_errors=True)  # es una copia; el original sigue en su carpeta


def ensure_import(destination, progress=None, timeout=45, asked=False):
    destination = Path(destination)
    source = legacy_source()
    status_file = destination.parent / 'registros' / 'importacion-inicio.json'
    status_file.parent.mkdir(parents=True, exist_ok=True)
    pending = any((destination / name).exists() for name in ('importacion.pending','importacion-003.pending'))
    if not asked and not pending and not (destination / 'taller.sqlite3').exists():
        # 034: instalación nueva. Empieza vacía; si hay datos del Monitor anterior, el asistente pregunta antes.
        destination.mkdir(parents=True, exist_ok=True)
        state = dict(stage='import', message='Listo para configurar el taller', done=True)
        write_status(status_file, **state)
        if progress:
            progress(**state)
        return
    # Avoid showing an old successful status while a new recovery is running.
    write_status(status_file, stage='import', message='Revisando registros y copias pendientes')
    command = [sys.executable, str(Path(__file__).resolve()), '--source', str(source),
               '--destination', str(destination), '--status', str(status_file), '--budget', str(max(1, timeout-5))]
    process = subprocess.Popen(command, shell=False, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name=='nt' else 0)
    with ACTIVE_LOCK:
        ACTIVE_IMPORTS.add(process)
    deadline = time.monotonic() + timeout
    try:
        previous = None
        while process.poll() is None:
            state = read_status(status_file)
            if progress and state != previous:
                progress(**state)
                previous = state
            if time.monotonic() >= deadline:
                raise TimeoutError('La recuperación no respondió en el plazo de ' + str(timeout) + ' segundos. Se conservaron los datos; revisa importacion-inicio.json.')
            time.sleep(.1)
        state = read_status(status_file)
        if progress:
            progress(**state)
        if process.returncode != 0 or not state.get('done'):
            raise RuntimeError(state.get('error') or state.get('message') or 'No se pudo recuperar el taller')
    finally:
        if process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=3)
        with ACTIVE_LOCK:
            ACTIVE_IMPORTS.discard(process)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True)
    parser.add_argument('--destination', required=True)
    parser.add_argument('--status', required=True)
    parser.add_argument('--budget', type=float, default=35)
    args = parser.parse_args()
    try:
        recover_import(args.source, args.destination, args.status, args.budget)
    except BaseException as error:
        write_status(args.status, stage='error', message='No se pudo completar la recuperación', error=str(error), done=False)
        raise SystemExit(1)
