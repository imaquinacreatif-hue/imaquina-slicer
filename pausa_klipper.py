"""062: pausas que Klipper sí respeta aunque se hayan excluido piezas durante la impresión.

Klipper (Snapmaker U1, Creator 5 Pro con OpenCreator, Creality KE y cualquier impresora Klipper que se registre) sigue
«dentro de una pieza excluida» desde que termina esa pieza hasta el siguiente movimiento. Si la última pieza de la capa
estaba excluida, la pausa llega en ese estado y la impresora la rechaza («Cannot pause while in an excluded region»):
así se perdió la pausa de la capa 150 en la U1 el 2026-12-20. Antes de cada pausa se añade un movimiento corto de Z
(sube 1 mm y vuelve) que saca a Klipper de ese estado sin extruir ni cambiar la posición final ni la velocidad.
Los archivos de Flashforge y Bambu Lab no se tocan."""
import os
from pathlib import Path

MARK = 'IMAQUINA_PAUSE_GUARD'
LINES = ('G91 ; ' + MARK, 'G1 Z1 ; ' + MARK, 'G1 Z-1 ; ' + MARK, 'G90 ; ' + MARK)
COMMANDS = ('M600', 'M601', 'M25', 'PAUSE', 'M400 U1')


def block():
    return '\n'.join(LINES) + '\n'


def is_klipper(path):
    """El propio G-code dice para qué firmware se laminó (lo escribe el motor al final del archivo)."""
    try:
        with Path(path).open('rb') as f:
            f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 400000)); tail = f.read()
    except OSError:
        return False
    return b'; gcode_flavor = klipper' in tail


def guard(path):
    """Añade la protección antes de cada pausa marcada por el motor (;PAUSE_PRINT). Devuelve cuántas protegió."""
    path = Path(path); temp = path.with_name(path.name + '.guard.pending'); count = 0; pending = False; previous = ''
    with path.open('r', encoding='utf8', errors='replace', newline='') as src, temp.open('w', encoding='utf8', newline='') as dst:
        for line in src:
            text = line.strip(); cmd = text.split(';', 1)[0].strip()
            if text.startswith(';PAUSE_PRINT') or text.lower().startswith('; pause print'):
                pending = True
            elif pending and cmd in COMMANDS:
                if MARK not in previous:
                    dst.write(block()); count += 1
                pending = False
            dst.write(line)
            if text:
                previous = text
    if count:
        os.replace(temp, path)
    else:
        temp.unlink(missing_ok=True)
    return count
