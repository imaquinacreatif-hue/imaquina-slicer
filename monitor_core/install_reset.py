"""Explicit installation-only reset. Never executed by normal app startup."""
import os,shutil
from pathlib import Path

def reset_owned_data(local,roaming):
 removed=[]
 for base in dict.fromkeys((Path(local),Path(roaming))):
  target=base/'ImaquinaPrint'
  if not target.exists() and not target.is_symlink():continue
  if target.is_symlink() or target.is_file():target.unlink()
  else:
   # Windows junctions must be unlinked without traversing their destination.
   if getattr(target,'is_junction',lambda:False)():os.rmdir(target)
   else:shutil.rmtree(target)
  removed.append(str(target))
 return removed
