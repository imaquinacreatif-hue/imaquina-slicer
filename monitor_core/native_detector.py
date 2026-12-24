"""Shared, offline ONNX CPU inference; no Docker, network or printer commands."""
from pathlib import Path
import hashlib,threading,time
MODEL_SHA256='0a6ebd8e30dbf6a450c50f9c0a5406f04ba7eb1c99fd5996e888c78bb383b9aa'
MODEL_URL='https://www.obico.io/static_pub/ml-models/model-weights-5a6b1be1fa.onnx'
MODEL_NAME='Obico spaghetti ONNX 5a6b1be1fa'
class NativeDetector:
 def __init__(self,path=None):
  self.path=Path(path) if path else Path(__file__).resolve().parent/'model'/'spaghetti.onnx'
  self.session=None;self.lock=threading.Lock();self.last_ms=None
 def load(self):
  if self.session is not None:return
  if not self.path.is_file():raise ValueError('Falta el modelo nativo: recompila con COMPILAR_EXE.bat y reinstala el EXE completo')
  digest=hashlib.sha256()
  with self.path.open('rb') as f:
   for chunk in iter(lambda:f.read(1024*1024),b''):digest.update(chunk)
  if digest.hexdigest()!=MODEL_SHA256:raise ValueError('El modelo nativo no pasó la verificación de integridad; reinstala el EXE')
  try:import onnxruntime as ort;import cv2
  except ImportError:raise ValueError('Falta el motor nativo: recompila e instala el EXE completo')
  cv2.setNumThreads(2)
  opts=ort.SessionOptions();opts.intra_op_num_threads=2;opts.inter_op_num_threads=1;opts.log_severity_level=3
  opts.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
  self.session=ort.InferenceSession(str(self.path),sess_options=opts,providers=['CPUExecutionProvider'])
  inputs=self.session.get_inputs();outputs=self.session.get_outputs()
  if len(inputs)!=1 or inputs[0].shape!=[1,3,416,416] or len(outputs)!=2 or outputs[1].shape!=[1,845,1]:
   self.session=None;raise ValueError('El formato del modelo no es compatible con este motor')
 def analyze(self,jpeg,deadline=None,timing=None):
  if not isinstance(jpeg,bytes) or not 4<=len(jpeg)<=4000000:raise ValueError('Imagen no válida o mayor que 4 MB')
  with self.lock:
   self.load()
   import cv2,numpy as np
   started=time.monotonic();image=cv2.imdecode(np.frombuffer(jpeg,np.uint8),cv2.IMREAD_COLOR)
   if image is None or image.size==0:raise ValueError('No se pudo decodificar la imagen de cámara')
   if image.shape[0]*image.shape[1]>16000000:raise ValueError('La imagen supera 16 megapíxeles')
   detail_image=image
   image=cv2.resize(image,(416,416),interpolation=cv2.INTER_LINEAR)
   image=cv2.cvtColor(image,cv2.COLOR_BGR2RGB)
   tensor=np.transpose(image,(2,0,1))[None].astype(np.float32)/255.0
   if deadline is not None and time.monotonic()>=deadline:raise ValueError('La imagen caducó antes de iniciar la inferencia; esperando una nueva')
   run_started=time.monotonic();outputs=self.session.run(None,{self.session.get_inputs()[0].name:tensor});base_seconds=time.monotonic()-run_started
   values=outputs[1]
   if values.shape!=(1,845,1) or not np.isfinite(values).all():raise ValueError('Respuesta del motor nativo no válida')
   score=float(values.max())
   if not 0<=score<=1:raise ValueError('Puntuación del motor nativo no válida')
   if score<=.08:
    from spaghetti_detail import analyze
    if deadline is None:score=max(score,analyze(detail_image,self.session))
    else:score=max(score,analyze(detail_image,self.session,deadline=deadline,estimated_run_seconds=base_seconds*1.15,diagnostics=timing))
   if timing is not None:timing.update(baseInferenceMs=round(base_seconds*1000,2),remainingBudgetMs=round((deadline-time.monotonic())*1000,2) if deadline is not None else None)
   self.last_ms=round((time.monotonic()-started)*1000)
   # Match the upstream box reporting floor; this is not the alert threshold.
   return score if score>.08 else 0.0
DETECTOR=NativeDetector()
