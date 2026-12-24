"""Bounded large-file transport and metadata operations; no printer commands."""
import codecs,hashlib,json,math,re,time,uuid,urllib.parse
from pathlib import Path
from gcode_limits import MAX_GCODE_BYTES,BLOCK_BYTES
LINE=re.compile(r'[^\r\n\v\f\x1c-\x1e\x85\u2028\u2029]+')
COMMAND=re.compile(r'^\s*(G0?[0123]|M82|M83|G90|G91)\b',re.M|re.I)
def lines(text):
 for match in LINE.finditer(text):yield match[0]
def command_hash(text):
 h=hashlib.sha256();first=True
 for raw in lines(text):
  line=raw.split(';',1)[0].strip()
  if not line:continue
  if not first:h.update(b'\n')
  h.update(line.encode());first=False
 return h.hexdigest()
def validate_text(text,limit=MAX_GCODE_BYTES):
 if not isinstance(text,str) or not text or '\x00' in text:raise ValueError('Usa G-code de texto válido')
 size=0
 for at in range(0,len(text),BLOCK_BYTES):
  size+=len(text[at:at+BLOCK_BYTES].encode())
  if size>limit:raise ValueError('El G-code supera '+str(limit//1000000)+' MB')
 if COMMAND.search(text) is None:raise ValueError('No se reconoció G-code de texto')
def name_checked(name):
 name=str(name).replace('\\','/').split('/')[-1][:200]
 if not name.lower().endswith(('.gcode','.gco','.gc')):raise ValueError('Selecciona un archivo .gcode, .gco o .gc de texto')
 return name
def activate(b,pid,name,temp,job,filename):
 if not b.printer(pid):raise ValueError('Impresora no válida')
 with temp.open('rb') as source:content_sha=hashlib.file_digest(source,'sha256').hexdigest()
 with b.LOCK,b.connect() as c:
  if b.vision.current_job(b,pid)!=job or b.READINGS.get(pid,{}).get('filename','')!=filename:raise ValueError('El trabajo cambió; no se vinculó el archivo')
  path=b.DATA/'modelos'/(pid+'.gcode');temp.replace(path)
  reading=b.READINGS.get(pid,{})
  b.write(c,'gcode',dict(id='gcode-'+pid,printer=pid,name=name,size=path.stat().st_size,sha256=content_sha,updated=int(time.time()*1000),jobId=job,jobFilename=filename if reading.get('ok') and reading.get('status') in ('printing','paused','heating') and time.time()*1000-reading.get('timestamp',0)<15000 else ''))
 b.notify()
def save_text(b,pid,name,text,expected_job=None):
 validate_text(text);name=name_checked(name);job=b.vision.current_job(b,pid);filename=b.READINGS.get(pid,{}).get('filename','')
 if expected_job and job!=expected_job:raise ValueError('El trabajo cambió; no se vinculó el archivo')
 folder=b.DATA/'modelos';folder.mkdir(exist_ok=True);temp=folder/(uuid.uuid4().hex+'.tmp')
 try:
  with temp.open('wb') as out:
   for at in range(0,len(text),BLOCK_BYTES):out.write(text[at:at+BLOCK_BYTES].encode())
  activate(b,pid,name,temp,job,filename)
 finally:
  if temp.exists():temp.unlink()
def upload(b,handler):
 q=urllib.parse.parse_qs(urllib.parse.urlsplit(handler.path).query);pid=q.get('id',[''])[0];name=name_checked(q.get('name',[''])[0])
 if not b.printer(pid):raise ValueError('Impresora no válida')
 n=int(handler.headers.get('Content-Length',0))
 if handler.headers.get('Transfer-Encoding') or not 0<n<=MAX_GCODE_BYTES:raise ValueError('El G-code está vacío o supera 512 MB')
 job=b.vision.current_job(b,pid);filename=b.READINGS.get(pid,{}).get('filename','');folder=b.DATA/'modelos';folder.mkdir(exist_ok=True);temp=folder/(uuid.uuid4().hex+'.tmp')
 decoder=codecs.getincrementaldecoder('utf-8-sig')('strict');found=False;tail='';left=n
 try:
  with temp.open('wb') as out:
   while left:
    data=handler.rfile.read(min(left,BLOCK_BYTES))
    if not data:raise ValueError('El envío del G-code quedó incompleto')
    left-=len(data);text=decoder.decode(data)
    if '\x00' in text:raise ValueError('G-code binario no compatible')
    if not found:found=COMMAND.search(('\x01' if tail else '')+tail+text) is not None
    tail=text[-256:];out.write(data)
   decoder.decode(b'',final=True)
  if not found:raise ValueError('No se reconoció G-code de texto')
  activate(b,pid,name,temp,job,filename)
  return dict(ok=True,bytes=n)
 finally:
  if temp.exists():temp.unlink()
def send(handler,path):
 size=path.stat().st_size
 if not 0<size<=MAX_GCODE_BYTES:handler.send_json({'error':'G-code vacío o mayor de 512 MB'},413);return
 handler.send_response(200);handler.send_header('Content-Type','text/plain; charset=utf-8');handler.send_header('Cache-Control','no-store');handler.send_header('Content-Length',str(size));handler.end_headers()
 try:
  with path.open('rb') as source:
   while data:=source.read(BLOCK_BYTES):handler.wfile.write(data)
 except (BrokenPipeError,ConnectionResetError):pass
