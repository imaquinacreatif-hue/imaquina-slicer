"""Native HTTP/1.1 streaming multipart, including the 100-continue handshake.
Matches the aiohttp transport used by flashforge-python-api; never starts a print.
"""
import asyncio,io,json
import aiohttp

def upload(base,path,name,headers,callback=None):
 class ProgressFile(io.BufferedReader):
  def read(self,size=-1):
   chunk=super().read(min(size,65536) if size>0 else 65536)
   if chunk and callback:callback(self.tell(),self.total)
   return chunk
 async def send():
  timeout=aiohttp.ClientTimeout(total=600,sock_connect=15,sock_read=90)
  try:
   with ProgressFile(io.FileIO(path,'rb')) as file:
    file.total=path.stat().st_size;form=aiohttp.FormData();form.add_field('gcodeFile',file,filename=name,content_type='application/octet-stream')
    async with aiohttp.ClientSession(timeout=timeout,trust_env=False) as session:
     async with session.post(base+'/uploadGcode',data=form,headers=headers,expect100=True,allow_redirects=False) as response:
      raw=await response.content.read(8192);text=raw.decode('utf8',errors='replace')
      for key in ('serialNumber','checkCode'):
       secret=headers.get(key)
       if secret:text=text.replace(str(secret),'[oculto]')
      if response.status!=200:raise ValueError('HTTP '+str(response.status)+' en /uploadGcode: '+text[:800])
      try:return json.loads(raw)
      except ValueError:raise ValueError('/uploadGcode no devolvió una confirmación JSON válida') from None
  except (aiohttp.ClientError,asyncio.TimeoutError,OSError) as error:
   code=getattr(error,'winerror',None) or getattr(getattr(error,'os_error',None),'winerror',None) or getattr(error,'errno',None)
   raise ValueError('Falló la carga /uploadGcode'+(' (WinError '+str(code)+')' if code else '')+': '+type(error).__name__+'. No se solicitó iniciar; comprueba la recepción antes de repetir.') from None
 return asyncio.run(send())
