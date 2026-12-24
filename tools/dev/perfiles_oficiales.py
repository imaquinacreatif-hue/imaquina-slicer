"""033: construye catalog/ y profiles_index.json con los perfiles del programa oficial de cada marca.

Nunca se usan los de OrcaSlicer. Fuentes (instaladas en el equipo de desarrollo; se elige la versión más nueva entre la
incluida en el programa y la que este se descargó):
  Snapmaker  -> Snapmaker Orca      Flashforge -> Flash Studio
  BBL        -> Bambu Studio        Creality   -> Creality Print
«include» (plantillas de Bambu Studio) se conserva y lo resuelve profile_catalog.resolve.
Uso: python tools/dev/perfiles_oficiales.py
"""
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PF, AD = Path(os.environ['ProgramFiles']), Path(os.environ['APPDATA'])
FUENTES = {
    'Snapmaker': ('Snapmaker Orca', [PF / 'Snapmaker_Orca/resources/profiles', AD / 'Snapmaker_Orca/system']),
    'Flashforge': ('Flash Studio', [PF / 'Flashforge/Flash Studio Desktop/resources/profiles', AD / 'Orca-Flashforge/system']),
    'BBL': ('Bambu Studio', [PF / 'Bambu Studio/resources/profiles', AD / 'BambuStudio/system']),
    'Creality': ('Creality Print', [*sorted((PF / 'Creality').glob('*/resources/profiles')), *sorted((AD / 'Creality/Creality Print').glob('*/system'))]),
}
TIPOS = ('machine', 'process', 'filament')


def version(base, marca):
    try:
        t = json.loads((base / (marca + '.json')).read_text(encoding='utf-8-sig'))['version']
        return tuple(int(x) for x in re.findall(r'\d+', t)), t
    except (OSError, ValueError, KeyError):
        return (), ''


def leer(carpeta):
    for ruta in sorted(carpeta.rglob('*.json')):
        tipo = next((p for p in ruta.relative_to(carpeta).parts[:-1] if p in TIPOS), None)
        if not tipo:
            continue
        valor = json.loads(ruta.read_text(encoding='utf-8-sig'))
        if isinstance(valor, dict) and (valor.get('name') or valor.get('inherits')):
            yield tipo, ruta, valor


def modelo_cama(carpeta, marca, nombre):
    """Copia el modelo 3D de la cama cuando el motor incluido no lo trae."""
    motor = ROOT / 'motor/resources/profiles' / marca / nombre
    if nombre and not motor.is_file() and (carpeta / nombre).is_file():
        destino = ROOT / 'bed_assets/modelos' / marca / nombre
        destino.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(carpeta / nombre, destino)


def migracion(anterior):
    """Identificadores del catálogo 032 que ya no existen -> perfil oficial más parecido de la misma impresora."""
    import difflib
    import hashlib
    import sys
    sys.path.insert(0, str(ROOT))
    from profile_catalog import Catalog
    nuevo = Catalog()
    uid = lambda ruta: hashlib.sha256(ruta.replace('/', '\\').encode()).hexdigest()[:20]
    viejos = {uid(r['path']): r for r in anterior}
    nombres = {(r['path'].split('/')[1], r['value'].get('name')): r['value'] for r in anterior}

    def heredado(tipo, valor, clave):
        for _ in range(20):
            if clave in valor:
                return valor[clave]
            valor = nombres.get((tipo, valor.get('inherits')), {})
        return None
    tabla = {}
    plano = lambda t: re.sub(r'[^a-z0-9.]', '', t.lower().replace('mm', ''))
    for clave, fila in viejos.items():
        marca, tipo = fila['path'].split('/')[:2]
        valor = fila['value']
        if clave in nuevo.items or tipo not in TIPOS or valor.get('instantiation') in ('false', False) or valor.get('type') == 'machine_model':
            continue
        nombre = valor.get('name') or Path(fila['path']).stem
        compat = heredado(tipo, valor, 'compatible_printers') or []
        mejor = None
        for k, row in nuevo.items.items():
            if row['kind'] != tipo or row['vendor'] != marca or row['value'].get('instantiation') in ('false', False):
                continue
            d = nuevo.resolve(k)
            if tipo == 'machine':
                if d.get('printer_model') != heredado(tipo, valor, 'printer_model'):
                    continue
            elif not set(compat) & set(d.get('compatible_printers') or []):
                continue
            if tipo == 'filament' and d.get('filament_type') != heredado(tipo, valor, 'filament_type') or tipo == 'process' and str(d.get('layer_height')) != str(heredado(tipo, valor, 'layer_height')):
                continue
            nota = difflib.SequenceMatcher(None, plano(nombre), plano(row['name'])).ratio() + ('0.4 nozzle' in row['name']) * .3
            especiales = {'glow', 'marble', 'wood', 'matte', 'gradient', 'rainbow', 'starlight', 'translucent', 'luminous', 'galaxy', 'silk', 'lw', 'sparkle', 'metal', 'snapspeed', 'spectrum'}
            palabras = lambda t: set(re.findall('[a-z]+', t.lower())) & especiales
            nota -= .5 * len(palabras(row['name']) - palabras(nombre))
            if mejor is None or nota > mejor[0]:
                mejor = (nota, k)
        if mejor:
            tabla[clave] = mejor[1]
    return tabla


def biblioteca(marca, bases, carpeta):
    """043: materiales genéricos («Generic PETG @System»…) de la biblioteca que trae el mismo programa oficial y muestra para
    todas sus impresoras. Se copian con su cadena de bases a <marca>/OrcaFilamentLibrary/filament. Sin biblioteca: nada."""
    fuentes = [b / 'OrcaFilamentLibrary' for b in bases if (b / 'OrcaFilamentLibrary').is_dir()]
    if not fuentes:
        return None
    fuente = max(fuentes, key=lambda f: version(f.parent, 'OrcaFilamentLibrary')[0])
    todos = {}
    for tipo, ruta, valor in leer(fuente):
        if tipo == 'filament':
            todos.setdefault(valor.setdefault('name', ruta.stem), (ruta.stem, valor))
    elegidos = {n for n, (_, v) in todos.items() if n.startswith('Generic ') and v.get('instantiation') in ('true', True)}
    pendientes = list(elegidos)
    while pendientes:
        padre = todos.get(pendientes.pop(), ('', {}))[1].get('inherits')
        if padre and padre in todos and padre not in elegidos:
            elegidos.add(padre)
            pendientes.append(padre)
    destino = carpeta / marca / 'OrcaFilamentLibrary' / 'filament'
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    for nombre in sorted(elegidos):
        stem, valor = todos[nombre]
        valor.setdefault('type', 'filament')
        (destino / (stem + '.json')).write_text(json.dumps(valor, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
    return dict(version=version(fuente.parent, 'OrcaFilamentLibrary')[1], perfiles=len(elegidos))


def indice(carpeta, origen):
    filas = []
    for ruta in sorted(carpeta.rglob('*.json')):
        if ruta.parent.name in TIPOS:
            filas.append(dict(path=ruta.relative_to(carpeta).as_posix(), value=json.loads(ruta.read_text(encoding='utf-8'))))
    (carpeta / 'origen.json').write_text(json.dumps(origen, ensure_ascii=False, indent=1), encoding='utf-8')
    (ROOT / 'profiles_index.json').write_text(json.dumps(dict(format=33, origin=origen, rows=filas), ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def solo_biblioteca():
    """Agrega (o renueva) solo la biblioteca de genéricos al catálogo actual, sin tocar los perfiles de cada marca."""
    destino = ROOT / 'catalog'
    origen = json.loads((destino / 'origen.json').read_text(encoding='utf-8'))
    for marca, (programa, bases) in FUENTES.items():
        bases = [b for b in bases if (b / marca).is_dir() and version(b, marca)[0]]
        lib = biblioteca(marca, bases, destino) if bases else None
        if lib:
            origen[marca]['biblioteca'] = lib
        print(marca, lib)
    indice(destino, origen)


def main():
    destino, nuevo = ROOT / 'catalog', ROOT / 'catalog.pending'
    if nuevo.exists():
        shutil.rmtree(nuevo)
    nuevo.mkdir()
    if (destino / 'LICENSE.txt').is_file():
        shutil.copy2(destino / 'LICENSE.txt', nuevo / 'LICENSE.txt')
    previa = destino / 'migracion.json'
    if previa.is_file():
        shutil.copy2(previa, nuevo / 'migracion.json')
    origen = {}
    for marca, (programa, bases) in FUENTES.items():
        bases = [b for b in bases if (b / marca).is_dir() and version(b, marca)[0]]
        if not bases:
            raise SystemExit('Instala ' + programa + ' para leer sus perfiles')
        base = max(bases, key=lambda b: version(b, marca)[0])
        perfiles = {}
        for tipo, ruta, valor in leer(base / marca):
            nombre = valor.setdefault('name', ruta.stem)
            # El mismo nombre dos veces: manda el archivo que se llama igual (es el que carga el programa).
            if (tipo, nombre) not in perfiles or ruta.stem == nombre:
                perfiles[tipo, nombre] = (ruta.stem, valor)
        # Bases de la biblioteca común del MISMO programa oficial que hereden sus perfiles. No se listan: solo son base.
        comunes = {}
        for b in [base, *bases]:
            for carpeta in ('OrcaFilamentLibrary',):
                if (b / carpeta).is_dir():
                    for tipo, ruta, valor in leer(b / carpeta):
                        comunes.setdefault((tipo, valor.get('name', ruta.stem)), (ruta.stem, valor))
        pendientes = True
        while pendientes:
            pendientes = False
            for (tipo, _), (_, valor) in list(perfiles.items()):
                for padre in [valor.get('inherits'), *(valor.get('include') or [])]:
                    if padre and (tipo, padre) not in perfiles:
                        if (tipo, padre) not in comunes:
                            print('  sin base:', marca, tipo, valor['name'], '->', padre)
                            perfiles.pop((tipo, valor['name']), None)
                            continue
                        stem, v = comunes[tipo, padre]
                        perfiles[tipo, padre] = (stem, dict(v, instantiation='false'))
                        pendientes = True
        usados = set()
        for (tipo, nombre), (stem, valor) in sorted(perfiles.items()):
            if valor.get('type') == 'machine_model':
                stem = nombre  # así lo busca profile_catalog.model_file
            while (tipo, stem.lower()) in usados:
                stem += '_'
            usados.add((tipo, stem.lower()))
            valor.setdefault('type', tipo)
            if valor['type'] == 'machine_model':
                modelo_cama(base / marca, marca, valor.get('bed_model', ''))
            ruta = nuevo / marca / tipo / (stem + '.json')
            ruta.parent.mkdir(parents=True, exist_ok=True)
            ruta.write_text(json.dumps(valor, ensure_ascii=False, indent=1), encoding='utf-8', newline='\n')
        origen[marca] = dict(programa=programa, version=version(base, marca)[1], perfiles=len(perfiles))
        lib = biblioteca(marca, bases, nuevo)
        if lib:
            origen[marca]['biblioteca'] = lib
        print(marca, origen[marca], base)
    indice(nuevo, origen)
    shutil.rmtree(destino)
    nuevo.rename(destino)
    if '--anterior' in sys.argv:  # índice del catálogo anterior, para no perder los perfiles guardados
        filas = json.loads(Path(sys.argv[sys.argv.index('--anterior') + 1]).read_text(encoding='utf-8'))['rows']
        tabla = migracion(filas)
        (destino / 'migracion.json').write_text(json.dumps(tabla, indent=1), encoding='utf-8')
        print('migrados', len(tabla))


if __name__ == '__main__':
    solo_biblioteca() if '--solo-biblioteca' in sys.argv else main()
