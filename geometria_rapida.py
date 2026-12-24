"""041: el G-code de cada trabajo se lee una sola vez y fuera del servicio (todas las impresoras, actuales y futuras).

Antes, al abrir el programa con una impresión grande en marcha (136 MB, 903 capas), el Monitor y la vigilancia releían el archivo
capa por capa a la vez dentro del servicio: unos 15 minutos con el procesador ocupado, y mientras tanto el panel no recibía
respuesta (0 impresoras, historial vacío, avisos de la IA sin mostrarse).

Ahora `geometry_cache.plan` (lo usan el Monitor y la vigilancia) mira primero la copia guardada en `datos/cache_geometria`; si no
la hay, la prepara otro proceso con prioridad baja y el servicio sigue respondiendo. El resultado es el mismo: se usa la misma
función de lectura. monitor_core no cambia."""
import hashlib
import os
import pickle
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent; FOLDER = 'cache_geometria'; KEEP = 6; WAIT = 3600
LOCK = threading.Lock(); BUILDING = {}


def read(path):
    """La misma lectura que hace el Monitor (geometry_cache), sin caché."""
    import layer_geometry
    size = path.stat().st_size
    if size > 100_000_000:
        return layer_geometry.plan_stream(path)
    text = path.read_text(encoding='utf-8-sig')
    return layer_geometry.plan(text, max_segments=2_000_000) if size > 32_000_000 else layer_geometry.plan(text)


def place(path, stat):
    key = '%s|%d|%d' % (str(path.resolve()).lower(), stat.st_mtime_ns, stat.st_size)
    return path.parent.parent / FOLDER / (hashlib.sha1(key.encode('utf8')).hexdigest() + '.plan')


def load(file):
    with open(file, 'rb') as f:
        if f.read(8) != b'IMQPLAN1':
            raise ValueError('copia no válida')
        return pickle.load(f)


def save(layers, file):
    file.parent.mkdir(parents=True, exist_ok=True); tmp = file.with_suffix('.tmp%d' % os.getpid())
    with open(tmp, 'wb') as f:
        f.write(b'IMQPLAN1'); pickle.dump(layers, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, file)


def tidy(folder):
    """Solo se guardan las copias más recientes."""
    try:
        rows = sorted((f for f in folder.iterdir() if f.is_file()), key=lambda f: f.stat().st_mtime, reverse=True)
    except OSError:
        return
    for f in rows[KEEP:] + [f for f in rows if '.tmp' in f.suffix and time.time() - f.stat().st_mtime > 7200]:
        try:
            f.unlink()
        except OSError:
            pass


def build(path, file):
    """Prepara la copia en otro proceso, con prioridad baja. Devuelve True si quedó lista."""
    flags = 0
    if os.name == 'nt':
        flags = getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0x4000) | getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
    env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(HERE), str(HERE / 'monitor_core')] + [p for p in sys.path if p]))
    try:
        done = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(path), str(file)], env=env, creationflags=flags,
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=WAIT)
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and file.exists()


def fewer_cores():
    """041: cada red neuronal usa un solo núcleo (antes dos), para que el programa siga respondiendo mientras vigila."""
    try:
        import onnxruntime as ort
    except Exception:
        return
    if getattr(ort.SessionOptions, 'imaquina', False):
        return
    base = ort.SessionOptions

    class Options(base):
        imaquina = True

        @property
        def intra_op_num_threads(self):
            return base.intra_op_num_threads.__get__(self)

        @intra_op_num_threads.setter
        def intra_op_num_threads(self, value):
            base.intra_op_num_threads.__set__(self, 1)

    ort.SessionOptions = Options


def install(b=None):
    fewer_cores()
    import geometry_cache
    if getattr(geometry_cache.plan, 'imaquina', False):
        return
    original = geometry_cache.plan

    def plan(path):
        path = Path(path); stat = path.stat(); key = (str(path.resolve()), stat.st_mtime_ns, stat.st_size)
        with geometry_cache.LOCK:
            if key in geometry_cache.CACHE:
                geometry_cache.CACHE.move_to_end(key); return geometry_cache.CACHE[key][0]
        if stat.st_size > __import__('gcode_limits').MAX_GCODE_BYTES:
            return original(path)
        file = place(path, stat)
        with LOCK:
            gate = BUILDING.setdefault(file, threading.Lock())
        with gate:                                   # si otro ya la está preparando, se espera a esa misma
            layers = None
            if file.exists():
                try:
                    layers = load(file)
                except Exception:
                    layers = None
            if layers is None and build(path, file):
                try:
                    layers = load(file)
                except Exception:
                    layers = None
            after = path.stat()
            if layers is None or after.st_mtime_ns != stat.st_mtime_ns or after.st_size != stat.st_size:
                return original(path)                # como antes, dentro del servicio
            for layer in layers:
                for value in layer.values():
                    if hasattr(value, 'flags'):
                        value.flags.writeable = False
            size = sum(v.nbytes for layer in layers for v in layer.values() if hasattr(v, 'nbytes'))
            with geometry_cache.LOCK:
                for old in list(geometry_cache.CACHE):
                    if old[0] == key[0]:
                        geometry_cache.CACHE.pop(old)
                geometry_cache.CACHE[key] = (layers, size)
                while len(geometry_cache.CACHE) > 1 and (len(geometry_cache.CACHE) > 8 or sum(v[1] for v in geometry_cache.CACHE.values()) > geometry_cache.MAX_BYTES):
                    geometry_cache.CACHE.popitem(last=False)
            threading.Thread(target=tidy, args=(file.parent,), daemon=True).start()
            return layers

    plan.imaquina = True; geometry_cache.plan = plan


if __name__ == '__main__':
    source, target = Path(sys.argv[1]), Path(sys.argv[2])
    try:
        save(read(source), target)
    except Exception:
        sys.exit(1)
