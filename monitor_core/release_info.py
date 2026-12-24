"""Runtime release identity, independent of the HTML and Windows shortcuts."""
import hashlib,json,sys,threading
from pathlib import Path
VERSION='V.Alfa'
INTERNAL_VERSION='0.1.0-alpha.19'
BUILD_ID='2026-12-02-alfa19'
LOCK=threading.Lock();CACHE=None

def file_digest(path):
 digest=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
 return digest.hexdigest()

def runtime():
 global CACHE
 with LOCK:
  if CACHE is not None:return dict(CACHE)
  result=dict(version=VERSION,internalVersion=INTERNAL_VERSION,build=BUILD_ID,frozen=bool(getattr(sys,'frozen',False)),copyVerified=False)
  if result['frozen']:
   executable=Path(sys.executable).resolve();result['executable']=str(executable)
   try:
    receipt=json.loads((executable.parent/'installed-version.json').read_text(encoding='utf-8'))
    result.update(receiptVersion=receipt.get('version'),copyVerified=receipt.get('version')==VERSION and receipt.get('build')==BUILD_ID and receipt.get('sha256')==file_digest(executable))
   except (OSError,ValueError,TypeError):pass
  CACHE=result;return dict(result)
