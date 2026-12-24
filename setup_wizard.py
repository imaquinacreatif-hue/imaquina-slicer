"""Primer arranque guiado: idioma, aviso de uso y privacidad, impresoras e IA. Guarda el avance en asistente.json."""
import json
import threading
import time
from pathlib import Path

import idiomas
import startup_recovery

TERMS_VERSION = 2
STEPS = ('language', 'terms', 'printers', 'ai', 'done')
LOCK = threading.RLock()


def _preferences():
    import app_preferences
    return app_preferences


def _write(data, state):
    path = Path(data) / 'asistente.json'
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.pending')
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
    temp.replace(path)
    return state


def _accept(data, language):
    """El aviso aceptado aquí vale también para el Monitor (no vuelve a preguntarlo)."""
    prefs = _preferences()
    return prefs.save(data, dict(language=language, internetAllowed=prefs.load(data)['internetAllowed'], noticeAccepted=True))


def status(data):
    with LOCK:
        state, choice = idiomas.setup_state(data), idiomas.installed_choice(data)
        install = choice.get('installId')
        if choice.get('termsVersion') == TERMS_VERSION and choice.get('language') in idiomas.LANGUAGES and install and state.get('installId') != install:
            # Primera apertura tras instalar: el idioma y el aviso ya se aceptaron en el instalador.
            fresh = choice.get('fresh') is True or not state.get('completed')
            _accept(data, choice['language'])
            state = _write(data, dict(state, installId=install, language=choice['language'], termsVersion=TERMS_VERSION,
                                      termsAcceptedAt=choice.get('acceptedAt'),
                                      **(dict(completed=False, step='printers') if fresh else {})))
        step = state.get('step') if state.get('step') in STEPS else 'language'
        if step in ('printers', 'ai') and state.get('termsVersion') != TERMS_VERSION:
            step = 'language'
        return dict(ok=True, needed=state.get('completed') is not True, step=step, language=idiomas.current(data),
                    legacy=[] if state.get('completed') or state.get('legacy') else startup_recovery.legacy_printers(data),
                    languageChosen=state.get('language') in idiomas.LANGUAGES, termsAccepted=state.get('termsVersion') == TERMS_VERSION)


def action(data, payload):
    if payload.get('action') == 'legacy':  # 034: traer, o no, las impresoras del Monitor anterior
        if payload.get('choice') not in ('import', 'decline'):
            raise ValueError('Acción no permitida')
        if payload['choice'] == 'import':
            import bridge
            startup_recovery.bring_legacy(bridge)
    with LOCK:
        kind, state = payload.get('action'), idiomas.setup_state(data)
        if kind == 'language':
            language = payload.get('language')
            if language not in idiomas.LANGUAGES:
                raise ValueError('Idioma no válido')
            state['language'] = language
            if not state.get('completed') and state.get('termsVersion') != TERMS_VERSION:
                state['step'] = 'terms'
            if state.get('termsVersion') == TERMS_VERSION or _preferences().load(data)['noticeAccepted']:
                _accept(data, language)
        elif kind == 'terms':
            if payload.get('accepted') is not True:
                raise ValueError('Acepta el aviso para continuar')
            state.update(termsVersion=TERMS_VERSION, termsAcceptedAt=int(time.time() * 1000), step='printers')
            _accept(data, idiomas.current(data))
        elif kind == 'legacy':
            state['legacy'] = 'imported' if payload['choice'] == 'import' else 'declined'
        elif kind == 'step':
            if payload.get('step') not in STEPS or (payload['step'] not in ('language', 'terms') and state.get('termsVersion') != TERMS_VERSION):
                raise ValueError('Acepta el aviso para continuar')
            state['step'] = payload['step']
        elif kind == 'complete':
            if state.get('termsVersion') != TERMS_VERSION:
                raise ValueError('Acepta el aviso para continuar')
            state.update(completed=True, step='done')
        elif kind == 'restart':
            state.update(completed=False, step='language')
        else:
            raise ValueError('Acción no permitida')
        _write(data, state)
    return status(data)
