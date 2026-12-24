"""Bounded read of the current Creator preview published in native telemetry."""
import urllib.parse,urllib.request,base64,hashlib,io

def current_preview(b,p,r):
 import creator_support
 if p.get('protocol')!='flashforge' and not creator_support.is_creator(p,r):return None,None
 url=(r.get('nativeNotices') or {}).get('detail',{}).get('printFileThumbUrl')
 if not isinstance(url,str):return None,None
 try:
  parsed=urllib.parse.urlsplit(url)
  if parsed.scheme!='http' or parsed.hostname!=p['ip'] or parsed.port!=int(p['port']) or parsed.path!='/getThum' or parsed.query or parsed.fragment or parsed.username:return None,'RejectedPreviewAddress'
  request=urllib.request.Request(url,headers={'Accept':'image/png,image/jpeg'},method='GET')
  with b.local_opener().open(request,timeout=2) as response:data=response.read(4_000_001)
  if not 4<=len(data)<=4_000_000:return None,'InvalidPreviewSize'
  from PIL import Image
  im=Image.open(io.BytesIO(data))
  if im.width*im.height>4_000_000:return None,'InvalidPreviewPixels'
  im.verify();return data,None
 except (OSError,ValueError,KeyError,TypeError,AttributeError) as error:return None,type(error).__name__

def description(data,source):
 result=dict(source=source,sha256=hashlib.sha256(data).hexdigest(),bytes=len(data))
 try:
  from PIL import Image
  im=Image.open(io.BytesIO(data));result.update(width=im.width,height=im.height,format=im.format)
  # Small actual previews allow a failed identity check to be reproduced offline.
  if len(data)<=150000:result['imageData']=base64.b64encode(data).decode('ascii')
 except (OSError,ValueError):result['decodeError']=True
 return result


def diagnostics(b):
 """Explicit read-only export, also available after a manual model import."""
 import creator_support,time
 result={}
 for p in b.printers():
  r=dict(b.READINGS.get(p['id'],{}))
  if (p.get('protocol')!='flashforge' and not creator_support.is_creator(p,r)) or not r.get('ok') or r.get('status') not in ('printing','paused','heating'):continue
  if len(result)>=8:break
  data,error=current_preview(b,p,r)
  entry=dict(jobFilename=r.get('filename'),observedAt=int(time.time()*1000),actuatesPrinter=False,changesGcodeBinding=False)
  latest=b.READINGS.get(p['id'],{})
  if latest.get('filename')!=r.get('filename'):entry.update(status='job-changed')
  elif data is not None:entry.update(status='observed',preview=description(data,'current-getThum'))
  else:entry.update(status='unavailable',errorType=error or 'NoCurrentPreview')
  result[p['id']]=entry
 return result
