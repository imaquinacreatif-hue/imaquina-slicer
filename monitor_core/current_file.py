"""Request current-job bytes only from a URL explicitly advertised by its printer.
No guessed download endpoint; no print/control command or file execution.
"""
import io,zipfile,time,urllib.request,urllib.parse
from pathlib import Path
STATUS={};LIMIT=__import__('gcode_limits').MAX_GCODE_BYTES
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def canonical(value):return urllib.parse.unquote(str(value)).replace('\\','/').split('/')[-1].casefold()
def same_name(a,b):
 return bool({canonical(a),canonical(urllib.parse.unquote_plus(str(a)))} & {canonical(b),canonical(urllib.parse.unquote_plus(str(b)))})
def acquire(b,p,job,filename):
 pid=p['id'];r=dict(b.READINGS.get(pid,{}));STATUS[pid]=dict(state='requesting-current-file',job=job,timestamp=int(time.time()*1000))
 if p.get('protocol')!='flashforge' or not all(hasattr(b,k) for k in ('printer','http_json','vision')):return False
 def current():
  live=b.printer(pid);now=b.READINGS.get(pid,{})
  return live and all(live.get(k)==p.get(k) for k in ('ip','port','serial','code')) and b.vision.current_job(b,pid)==job and now.get('filename')==filename and now.get('ok') and now.get('status') in ('printing','paused','heating') and 0<=time.time()*1000-now.get('timestamp',0)<15000
 if not current():return False
 try:
  result=b.http_json('http://'+p['ip']+':'+str(p['port'])+'/gcodeList','','POST',dict(serialNumber=p['serial'],checkCode=p['code']),timeout=2)
  rows=result.get('gcodeListDetail') if type(result.get('code')) is int and result.get('code')==0 else None
  if not isinstance(rows,list):rows=[]
  urls=set()
  for row in rows:
   if not isinstance(row,dict) or not same_name(row.get('gcodeFileName',row.get('fileName','')),filename):continue
   for key in ('downloadUrl','gcodeFileUrl','fileUrl','url'):
    url=row.get(key)
    if not isinstance(url,str):continue
    u=urllib.parse.urlsplit(url)
    if u.scheme=='http' and u.hostname==p['ip'] and not u.username and not u.password and (u.port or 80)==int(p['port']) and u.path not in ('/control','/printGcode','/uploadGcode'):urls.add(url)
  if len(urls)!=1:
   STATUS[pid].update(state='no-advertised-download',message='Se solicitó el archivo actual; la impresora no anunció una URL única de descarga. Se buscan las copias verificables del trabajo.')
   return False
  url=urls.pop()
  with urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect()).open(urllib.request.Request(url,headers={'Cache-Control':'no-store'}),timeout=8) as response:
   data=response.read(LIMIT+1)
  if not data or len(data)>LIMIT:raise ValueError('Tamaño de archivo recibido no válido')
  if data.startswith(b'PK'):
   with zipfile.ZipFile(io.BytesIO(data)) as z:
    members=[v for v in z.infolist() if v.filename.lower().endswith(('.gcode','.gco','.gc'))]
    if len(members)!=1 or members[0].file_size>LIMIT:raise ValueError('El archivo recibido contiene varias placas o excede el límite')
    data=z.read(members[0])
  text=data.decode('utf-8-sig');b.valid_gcode(text,limit=LIMIT)
  if not current():raise ValueError('El trabajo cambió durante la recuperación')
  b.save_gcode(pid,Path(filename).stem+'.gcode',text,expected_job=job)
  STATUS[pid].update(state='received-current-file',bytes=len(data));return True
 except (OSError,ValueError,KeyError,UnicodeError,zipfile.BadZipFile):
  STATUS[pid].update(state='current-file-unavailable',message='La solicitud del archivo actual no produjo un archivo verificable; continúan las otras vías de recuperación.')
  return False
