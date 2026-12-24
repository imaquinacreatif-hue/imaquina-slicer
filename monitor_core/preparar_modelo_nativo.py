"""Build-time only. Download and verify the pinned model before freezing the EXE."""
from pathlib import Path
import hashlib,urllib.request,time,sys
from native_detector import MODEL_URL,MODEL_SHA256
ROOT=Path(__file__).resolve().parent
TARGET=ROOT/'model'/'spaghetti.onnx'
def valid(path):
 if not path.is_file():return False
 digest=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
 return digest.hexdigest()==MODEL_SHA256
def prepare():
 TARGET.parent.mkdir(exist_ok=True)
 if valid(TARGET):print('Modelo nativo ya disponible y verificado.');return
 temp=TARGET.with_suffix('.download')
 for attempt in range(1,4):
  try:
   print(f'Descargando modelo nativo (~193 MB), intento {attempt}/3...',flush=True)
   request=urllib.request.Request(MODEL_URL,headers={'User-Agent':'ImaquinaPrint-build/2.1'})
   with urllib.request.urlopen(request,timeout=30) as response,temp.open('wb') as out:
    count=0;progress=0
    while True:
     data=response.read(1024*1024)
     if not data:break
     count+=len(data)
     if count>300000000:raise ValueError('El archivo supera el tamaño permitido')
     out.write(data)
     if count-progress>=20*1024*1024:print(f'  {count//(1024*1024)} MB recibidos',flush=True);progress=count
   if not valid(temp):raise ValueError('El archivo no coincide con el SHA-256 esperado')
   temp.replace(TARGET);print('Modelo verificado. Se incluirá dentro del EXE.',flush=True);return
  except Exception as exc:
   temp.unlink(missing_ok=True)
   if attempt==3:raise RuntimeError('No se pudo descargar/verificar el modelo. Repite COMPILAR_EXE.bat; la aplicación instalada no se modificó.') from exc
   time.sleep(1)
if __name__=='__main__':
 try:prepare()
 except Exception as exc:print(str(exc),file=sys.stderr);sys.exit(1)
