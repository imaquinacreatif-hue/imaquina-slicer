"""Second genuine trained ONNX model, separate from the approved Obico detector.
No network, torch/pickle execution or printer commands. Names/layout are pinned.
"""
from pathlib import Path
import ast,hashlib,threading,time
import numpy as np
MODEL_SHA256='78dc2425e05e79c2dcd146e84610d78ff3f642cd40cc03736874bd2f2e2d2252'
MODEL_NAME='SepRinder YOLOv8n seven-class ONNX'
LABELS=('blobbing','layer shift','normal','spaghetti','stringing','under extrusion','warping')
INPUT_SIZE=640;CANDIDATE_THRESHOLD=.45

def letterbox(image):
 import cv2
 h,w=image.shape[:2];scale=min(INPUT_SIZE/h,INPUT_SIZE/w);nw,nh=round(w*scale),round(h*scale)
 resized=cv2.resize(image,(nw,nh),interpolation=cv2.INTER_LINEAR)
 dw=(INPUT_SIZE-nw)/2;dh=(INPUT_SIZE-nh)/2;left=round(dw-.1);top=round(dh-.1)
 padded=np.full((INPUT_SIZE,INPUT_SIZE,3),114,dtype=np.uint8);padded[top:top+nh,left:left+nw]=resized
 tensor=np.ascontiguousarray(padded.transpose(2,0,1)[None],dtype=np.float32)/255.
 return tensor,(scale,left,top,w,h)

def iou(a,b):
 x=max(a[0],b[0]);y=max(a[1],b[1]);r=min(a[2],b[2]);bottom=min(a[3],b[3]);area=max(0,r-x)*max(0,bottom-y)
 return area/max(1e-12,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-area)

def decode(output,transform,threshold=CANDIDATE_THRESHOLD):
 if not isinstance(output,np.ndarray) or output.shape!=(1,11,8400) or not np.isfinite(output).all():raise ValueError('Formato de salida del segundo modelo no válido')
 values=output[0].T;scores=values[:,4:]
 if scores.min()<-1e-5 or scores.max()>1.00001:raise ValueError('Puntuaciones del segundo modelo no válidas')
 ids=scores.argmax(1);confidence=scores[np.arange(len(ids)),ids];indices=np.flatnonzero(confidence>=threshold)
 indices=indices[np.argsort(-confidence[indices],kind='stable')][:300];scale,left,top,w,h=transform;selected=[]
 for index in indices:
  cx,cy,bw,bh=values[index,:4]
  if bw<=0 or bh<=0:continue
  box=np.array([(cx-bw/2-left)/scale,(cy-bh/2-top)/scale,(cx+bw/2-left)/scale,(cy+bh/2-top)/scale],float)
  box[[0,2]]=np.clip(box[[0,2]],0,w);box[[1,3]]=np.clip(box[[1,3]],0,h)
  if (box[2]-box[0])*(box[3]-box[1])<9:continue
  label=LABELS[int(ids[index])]
  if any(v['label']==label and iou(box,v['box'])>.45 for v in selected):continue
  second=float(np.partition(scores[index],-2)[-2]);region=dict(x=float(box[0]/w),y=float(box[1]/h),w=float((box[2]-box[0])/w),h=float((box[3]-box[1])/h))
  selected.append(dict(label=label,classId=int(ids[index]),confidence=float(confidence[index]),normalScore=float(scores[index,2]),margin=float(confidence[index]-second),box=box.tolist(),region=region))
  if len(selected)>=32:break
 return selected

class FailureDetector:
 def __init__(self,path=None):
  self.path=Path(path) if path else Path(__file__).resolve().parent/'model/failures_yolov8n.onnx';self.session=None;self.lock=threading.RLock();self.last_ms=None
 def load(self):
  with self.lock:
   if self.session is not None:return
   if not self.path.is_file():raise ValueError('Falta el segundo modelo neuronal; reinstala el paquete completo')
   with self.path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
   if digest!=MODEL_SHA256:raise ValueError('El segundo modelo neuronal no pasó la verificación de integridad')
   import onnxruntime as ort
   options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1;options.log_severity_level=3;options.execution_mode=ort.ExecutionMode.ORT_SEQUENTIAL
   session=ort.InferenceSession(str(self.path),sess_options=options,providers=['CPUExecutionProvider']);inputs=session.get_inputs();outputs=session.get_outputs();meta=session.get_modelmeta().custom_metadata_map
   names=ast.literal_eval(meta.get('names','{}'))
   if names!={i:v for i,v in enumerate(LABELS)} or len(inputs)!=1 or inputs[0].name!='images' or inputs[0].shape!=[1,3,640,640] or inputs[0].type!='tensor(float)' or len(outputs)!=1 or outputs[0].shape!=[1,11,8400] or meta.get('task')!='detect':raise ValueError('Clases o formato del segundo modelo neuronal incompatibles')
   self.session=session
 def analyze(self,jpeg):
  if not isinstance(jpeg,bytes) or not 4<=len(jpeg)<=4_000_000:raise ValueError('Imagen no válida para el segundo modelo')
  from PIL import Image
  import io
  with self.lock:
   self.load();started=time.monotonic()
   with Image.open(io.BytesIO(jpeg)) as image:
    if image.width*image.height>16_000_000:raise ValueError('La imagen supera16megapíxeles')
    image=np.asarray(image.convert('RGB'))
   tensor,transform=letterbox(image);output=self.session.run(None,{'images':tensor})[0];detections=decode(output,transform);self.last_ms=round((time.monotonic()-started)*1000,2)
   return dict(model=MODEL_NAME,modelSha256=MODEL_SHA256,detections=detections,inferenceMs=self.last_ms,classes=list(LABELS))
DETECTOR=FailureDetector()
