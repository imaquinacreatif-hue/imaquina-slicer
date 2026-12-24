"""Installer-only removal of the retired publisher's own session profile.
Never called at normal startup. Printer data and the user's browser are untouched.
"""
import os,shutil
from pathlib import Path

def clean(folder):
 root=Path(folder)
 if root.is_symlink() or getattr(root,'is_junction',lambda:False)():raise ValueError('La carpeta de datos es un enlace; no se retirará ningún perfil automáticamente.')
 removed=[]
 for name in ('remote-webview','remote-device.json'):
  path=root/name
  if path.is_symlink():path.unlink()
  elif getattr(path,'is_junction',lambda:False)():os.rmdir(path)
  elif path.is_dir():shutil.rmtree(path)
  elif path.is_file():path.unlink()
  else:continue
  removed.append(name)
 return removed

def clean_default():
 root=os.environ.get('IMAQUINA_DATA_DIR') or str(Path(os.environ['LOCALAPPDATA'])/'ImaquinaPrint'/'datos')
 return clean(root)
