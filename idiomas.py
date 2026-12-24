"""Idiomas del programa (español, inglés y francés). El texto fuente es el español; el catálogo está en web/idiomas.json."""
import functools
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LANGUAGES = ('es', 'en', 'fr')


@functools.lru_cache(maxsize=1)
def catalog():
    try:
        return json.loads((ROOT / 'web' / 'idiomas.json').read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


@functools.lru_cache(maxsize=1)
def _templates():
    result = []
    for source in catalog():
        if '{' not in source:
            continue
        parts = re.split(r'(\{[a-z]\d*\})', source)
        regex = ''.join('([\\s\\S]+?)' if re.fullmatch(r'\{[a-z]\d*\}', p) else re.escape(p) for p in parts)
        result.append((len(re.sub(r'\{[a-z]\d*\}', '', source)), re.compile('^' + regex + '$'),
                       [p for p in parts if re.fullmatch(r'\{[a-z]\d*\}', p)], source))
    return sorted(result, key=lambda v: -v[0])


def translate(text, language):
    """Traduce un mensaje del programa; lo que no está en el catálogo (nombres, rutas…) se devuelve igual."""
    if language not in ('en', 'fr') or not isinstance(text, str) or not text.strip():
        return text
    key, data = ' '.join(text.split()), catalog()
    if key in data:
        return data[key].get(language) or text
    for _, regex, names, source in _templates():
        found = regex.match(key)
        if found:
            value = data[source].get(language) or source
            for name, part in zip(names, found.groups()):
                value = value.replace(name, translate(part, language))
            return value
    pieces = re.split(r'(?<=[.!?:]) ', key)
    if len(pieces) > 1:
        return ' '.join(translate(p, language) for p in pieces)
    return text


def monitor_translations():
    """Catálogo del Monitor más los textos que le faltaban (sin modificar monitor_core)."""
    data = json.loads((ROOT / 'monitor_core' / 'translations.json').read_text(encoding='utf-8'))
    try:
        for key, value in json.loads((ROOT / 'web' / 'idiomas_monitor.json').read_text(encoding='utf-8')).items():
            data.setdefault(key, value)
    except (OSError, ValueError):
        pass
    return data


def installed_choice(data):
    """Idioma y aviso aceptados en el instalador (%LOCALAPPDATA%\\ImaquinaSlicer\\instalacion.json)."""
    try:
        value = json.loads((Path(data).parent / 'instalacion.json').read_text(encoding='utf-8-sig'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def current(data):
    """Idioma activo: el elegido en el programa; si no, el del instalador; si no, el de Windows."""
    try:
        saved = json.loads((Path(data) / 'preferences.json').read_text(encoding='utf-8')).get('language')
        if saved in LANGUAGES:
            return saved
    except (OSError, ValueError, AttributeError):
        pass
    for value in (os.environ.get('IMAQUINA_IDIOMA'), setup_state(data).get('language'), installed_choice(data).get('language')):
        if value in LANGUAGES:
            return value
    return 'es' if os.environ.get('IMAQUINA_SLICER_DATA') else system()


def system():
    try:
        import ctypes
        import locale
        code = locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(), 'es')
    except (AttributeError, OSError, ValueError):
        code = 'es'
    code = code.replace('_', '-').split('-')[0].lower()
    return code if code in LANGUAGES else 'en'


def setup_state(data):
    try:
        value = json.loads((Path(data) / 'asistente.json').read_text(encoding='utf-8'))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}
