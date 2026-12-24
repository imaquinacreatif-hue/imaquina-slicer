"""One requested reset for the redesigned release; later launches keep new records."""
from pathlib import Path
import json,sqlite3
MARKER='.inicio-limpio-2.2.0'
def initialize(directory,reset=False):
 directory=Path(directory)
 if directory.is_symlink():raise ValueError('La carpeta de datos no puede ser un enlace')
 directory.mkdir(parents=True,exist_ok=True)
 marker=directory/MARKER
 if marker.exists():return False
 if not reset:
  marker.write_text(json.dumps({'release':'2.2.1','resetCompleted':False}),encoding='utf-8')
  return False
 # Scoped to this application's data directory. Never follow links.
 import shutil
 for entry in directory.iterdir():
  if entry.is_symlink() or entry.is_file():entry.unlink()
  elif entry.is_dir():shutil.rmtree(entry)
 marker.write_text(json.dumps({'release':'2.2.0','resetCompleted':True}),encoding='utf-8')
 return True
