"""Installation-only choice. Nothing is erased during normal startup."""
import os,shutil
from pathlib import Path

def roots():
 local=Path(os.environ['LOCALAPPDATA'])/'ImaquinaPrint'
 roaming=Path(os.environ.get('APPDATA',os.environ['LOCALAPPDATA']))/'ImaquinaPrint'
 return list(dict.fromkeys((local,roaming)))

def has_previous_data():
 for root in roots():
  if root.is_symlink() or getattr(root,'is_junction',lambda:False)():return True
  if not root.exists():continue
  for child in root.iterdir():
   if child.name=='registros':continue
   if child.is_symlink() or child.is_file() or getattr(child,'is_junction',lambda:False)():return True
   if child.is_dir() and next(child.iterdir(),None) is not None:return True
 return False

def validate_reset():
 override=os.environ.get('IMAQUINA_DATA_DIR')
 standard=roots()[0]/'datos'
 if override and os.path.normcase(os.path.abspath(override))!=os.path.normcase(os.path.abspath(standard)):
  raise ValueError('Hay una carpeta de datos personalizada. Conserva los datos y revisa esa carpeta antes de una instalación limpia.')
 for root in roots():
  if root.is_symlink() or getattr(root,'is_junction',lambda:False)():
   raise ValueError('La carpeta de datos es un enlace. No se borrará automáticamente.')

def reset_after_install(*,confirmed=False):
 if confirmed is not True:raise ValueError('El borrado requiere una elección explícita en el instalador')
 validate_reset()
 removed=[]
 for root in roots():
  if not root.exists():continue
  for child in root.iterdir():
   # Keep installation diagnostics available if the installer later fails.
   if child.name=='registros':continue
   if child.is_symlink() or child.is_file():child.unlink()
   elif getattr(child,'is_junction',lambda:False)():os.rmdir(child)
   else:shutil.rmtree(child)
   removed.append(str(child))
 return removed
