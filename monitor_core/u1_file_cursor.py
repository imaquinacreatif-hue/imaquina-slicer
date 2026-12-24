"""Native parser byte bound on the exact already-bound local file; not live execution."""
import array,bisect,threading
from pathlib import Path
CACHE={};LOCK=threading.Lock()
def build(path,native_size):
 ends_lf=array.array('Q');ends_crlf=array.array('Q');lf=crlf=0
 with path.open('rb') as f:
  for line in f:
   content=line[:-2] if line.endswith(b'\r\n') else line[:-1] if line.endswith(b'\n') else line
   newline=line.endswith(b'\n');lf+=len(content)+int(newline);crlf+=len(content)+2*int(newline);ends_lf.append(lf);ends_crlf.append(crlf)
 return ends_lf if native_size==lf else ends_crlf if native_size==crlf else None

def evidence(b,p,filename,vs):
 if not hasattr(b,'DATA') or not hasattr(b,'gcode_info'):return {}
 meta=b.gcode_info(p['id']);size=vs.get('file_size');position=vs.get('file_position')
 if not meta or meta.get('jobFilename')!=filename or meta.get('jobId')!=b.vision.current_job(b,p['id']) or type(size) is not int or type(position) not in (int,float) or not 0<=position<=size:return {}
 path=Path(b.DATA)/'modelos'/(p['id']+'.gcode')
 try:
  st=path.stat()
  if st.st_size>100000000:return {}
  key=(str(path),st.st_mtime_ns,st.st_size,size,meta['updated']);row=CACHE.get(key)
  if row is None:
   with LOCK:
    if key not in CACHE:
     CACHE[key]={'pending':True}
     def load():
      try:result=build(path,size)
      except (OSError,ValueError):result=None
      with LOCK:
       CACHE[key]={'ends':result}
       while len(CACHE)>8:CACHE.pop(next(iter(CACHE)))
     threading.Thread(target=load,daemon=True).start()
   return {}
  ends=row.get('ends')
  if ends is None:return {}
  line=min(len(ends)-1,bisect.bisect_right(ends,int(position)))
  return dict(schema=1,filename=filename,version=meta['updated'],lineUpperBound=line,totalLines=len(ends),nativeBytes=size,source='byte-counted-bound-file',physicalCursor=False)
 except (OSError,KeyError):return {}
