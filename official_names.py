"""035: nombres de los ajustes y de sus opciones tal como los muestra el laminador oficial de cada marca.

nombres_oficiales.json lo genera tools/dev/nombres_oficiales.py a partir de las traducciones instaladas de cada programa."""
import json
from functools import lru_cache
from pathlib import Path

LANGS = ('es', 'en', 'fr')


@lru_cache(maxsize=1)
def table():
    try:
        return json.loads((Path(__file__).resolve().parent / 'nombres_oficiales.json').read_text(encoding='utf8'))
    except (OSError, ValueError):
        return {}


def name(text, vendor='', lang='es'):
    """`text` es el nombre original en inglés; si hay varios («A|B») el primero que conozca el programa de la marca."""
    if lang not in LANGS:
        lang = 'es'
    options = text.split('|')
    if lang == 'en':
        return options[0]
    for source in (vendor, 'motor', 'propio'):
        words = table().get(source, {}).get(lang, {})
        for option in options:
            if words.get(option):
                return words[option]
    return options[0]
