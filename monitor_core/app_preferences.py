"""Per-install preferences. Optional public documentation is denied by default."""
import ctypes,json,locale,os,threading
from pathlib import Path
LOCK=threading.RLock();LANGUAGES=('es','en','fr');NOTICE_VERSION=1

def system_language():
 try:
  value=locale.windows_locale.get(ctypes.windll.kernel32.GetUserDefaultUILanguage(),'en') if os.name=='nt' else (locale.getlocale()[0] or 'en')
 except (AttributeError,OSError,ValueError):value='en'
 language=value.replace('_','-').split('-')[0].lower()
 return language if language in LANGUAGES else None

def load(data):
 with LOCK:
  try:value=json.loads((Path(data)/'preferences.json').read_text(encoding='utf-8'))
  except (OSError,ValueError):value={}
  detected=system_language()
  return dict(language=value.get('language') if value.get('language') in LANGUAGES else detected or 'en',detectedLanguage=detected,internetAllowed=value.get('internetAllowed') is True and value.get('noticeVersion')==NOTICE_VERSION,noticeAccepted=value.get('noticeVersion')==NOTICE_VERSION,noticeVersion=NOTICE_VERSION)

def save(data,payload):
 if not isinstance(payload,dict) or payload.get('language') not in LANGUAGES:raise ValueError('Idioma no válido')
 if type(payload.get('internetAllowed')) is not bool or payload.get('noticeAccepted') is not True:raise ValueError('Revisa las preferencias y el aviso de uso')
 with LOCK:
  path=Path(data)/'preferences.json';path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.pending')
  tmp.write_text(json.dumps(dict(language=payload['language'],internetAllowed=payload['internetAllowed'],noticeVersion=NOTICE_VERSION)),encoding='utf-8');tmp.replace(path)
 return load(data)
