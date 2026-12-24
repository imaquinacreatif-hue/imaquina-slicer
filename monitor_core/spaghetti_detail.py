"""Bounded colour-detail proposals; only the approved ONNX model can flag failure."""
import math,time

def candidates(image):
 import cv2,numpy as np
 h,w=image.shape[:2];size=max(40,min(w,h)//6)
 if min(w,h)<80:return []
 hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV);hue=hsv[:,:,0].astype(np.int16)
 valid=(hsv[:,:,1]>90)&(hsv[:,:,2]>50);total=max(1,int(valid.sum()));found=[]
 for center in range(0,180,15):
  distance=np.minimum((hue-center)%180,(center-hue)%180)
  selected=valid&(distance<=8);count=int(selected.sum())
  # Ignore dominant lighting colours. No particular filament colour is privileged.
  if count<10 or count/total>.04:continue
  mask=cv2.morphologyEx(selected.astype(np.uint8)*255,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
  contours,_=cv2.findContours(mask,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
  for contour in contours:
   x,y,cw,ch=cv2.boundingRect(contour);area=cv2.contourArea(contour)
   if area<10 or area>size*size*.5 or max(cw,ch)>size:continue
   cx,cy=x+cw/2,y+ch/2;rx=min(w-size,max(0,round(cx-size/2)));ry=min(h-size,max(0,round(cy-size/2)))
   found.append((area/(count/total),rx,ry,size,cx,cy))
 found.sort(reverse=True);result=[]
 for rank,x,y,size,cx,cy in found:
  if any(math.hypot(cx-a[3],cy-a[4])<size*.5 for a in result):continue
  result.append((x,y,size,cx,cy))
  if len(result)==3:break
 return result

def analyze(image,session,threshold=.08,deadline=None,estimated_run_seconds=None,diagnostics=None):
 import cv2,numpy as np
 best=0.0;started=time.monotonic();name=session.get_inputs()[0].name
 proposals=candidates(image)
 if diagnostics is not None:diagnostics.update(proposals=len(proposals),processed=0,budgetLimited=False)
 for x,y,size,cx,cy in proposals:
  if time.monotonic()-started>1:break
  if deadline is not None and time.monotonic()+max(.02,estimated_run_seconds or 0)+.02>=deadline:
   if diagnostics is not None:diagnostics['budgetLimited']=True
   break
  crop=image[y:y+size,x:x+size]
  tensor=cv2.cvtColor(cv2.resize(crop,(416,416),interpolation=cv2.INTER_LINEAR),cv2.COLOR_BGR2RGB)
  tensor=np.transpose(tensor,(2,0,1))[None].astype(np.float32)/255.0
  run_started=time.monotonic();outputs=session.run(None,{name:tensor});values=outputs[1]
  estimated_run_seconds=max(estimated_run_seconds or 0,(time.monotonic()-run_started)*1.15)
  if diagnostics is not None:diagnostics['processed']+=1
  if values.shape!=(1,845,1) or not np.isfinite(values).all():raise ValueError('Respuesta de detalle no válida')
  score=float(values.max())
  if not 0<=score<=1:raise ValueError('Puntuación de detalle no válida')
  if score<=threshold:continue
  boxes=outputs[0]
  if boxes.shape!=(1,845,1,4) or not np.isfinite(boxes).all():raise ValueError('Caja de detalle no válida')
  box=boxes.reshape(-1,4)[int(np.argmax(values))];x1,y1,x2,y2=[float(v) for v in box]
  # Require the model's detection box to include the proposed detail itself.
  if x1*size+x-1<=cx<=x2*size+x+1 and y1*size+y-1<=cy<=y2*size+y+1:best=max(best,score)
 return best
