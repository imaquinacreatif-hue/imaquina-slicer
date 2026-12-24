"""Bounded firmware thumbnail letterboxing; never identifies from metadata alone."""
import numpy as np
from PIL import Image
def letterboxed(left,right):
 # Only downscale the larger image into the exact smaller canvas, centred.
 if left.width*left.height<right.width*right.height:left,right=right,left
 if left.size==right.size or min(*left.size,*right.size)<32:return False
 scale=min(right.width/left.width,right.height/left.height)
 if not 0<scale<1:return False
 size=(max(1,int(left.width*scale)),max(1,int(left.height*scale)))
 def flatten(im,bg):
  canvas=Image.new('RGBA',im.size,bg);canvas.alpha_composite(im.convert('RGBA'));return np.asarray(canvas.convert('RGB'),dtype=np.float32)
 for resample in (Image.Resampling.BICUBIC,Image.Resampling.HAMMING,Image.Resampling.LANCZOS):
  thumb=left.convert('RGBA').resize(size,resample);canvas=Image.new('RGBA',right.size);canvas.paste(thumb,((right.width-size[0])//2,(right.height-size[1])//2))
  for bg in ((0,0,0,255),(255,255,255,255)):
   a=flatten(canvas,bg);b=flatten(right,bg);background=np.asarray(bg[:3],dtype=np.float32)
   ink=(np.max(abs(a-background),axis=2)>32)|(np.max(abs(b-background),axis=2)>32)
   if ink.sum()<100:continue
   delta=abs(a-b)
   if float(delta.mean())>1.5 or float(delta[ink].mean())>10:continue
   av=a.flatten()-a.mean();bv=b.flatten()-b.mean();den=float(np.linalg.norm(av)*np.linalg.norm(bv))
   if den>0 and float(np.dot(av,bv)/den)>=.997:return True
 return discarded_alpha_letterbox(left,right)

def discarded_alpha_letterbox(left,right):
 # Creator firmware can discard PNG alpha *before* fitting into its square
 # preview. Resizing RGBA first premultiplies alpha and changes edge RGB. Keep
 # the same fit, centring, filters and numerical acceptance bounds as above.
 # This is a storage/render conversion, never a rotation/crop/shape matcher.
 if left.mode!='RGBA' or left.getextrema()[3][0]==255:return False
 scale=min(right.width/left.width,right.height/left.height)
 if not 0<scale<1:return False
 size=(max(1,int(left.width*scale)),max(1,int(left.height*scale)))
 source=left.convert('RGB');target=right.convert('RGB')
 b=np.asarray(target,dtype=np.float32)
 for resample in (Image.Resampling.BICUBIC,Image.Resampling.HAMMING,Image.Resampling.LANCZOS):
  thumb=source.resize(size,resample)
  for bg in ((0,0,0),(255,255,255)):
   canvas=Image.new('RGB',right.size,bg);canvas.paste(thumb,((right.width-size[0])//2,(right.height-size[1])//2))
   a=np.asarray(canvas,dtype=np.float32);background=np.asarray(bg,dtype=np.float32)
   ink=(np.max(abs(a-background),axis=2)>32)|(np.max(abs(b-background),axis=2)>32)
   if ink.sum()<100:continue
   delta=abs(a-b)
   if float(delta.mean())>1.5 or float(delta[ink].mean())>10:continue
   av=a.flatten()-a.mean();bv=b.flatten()-b.mean();den=float(np.linalg.norm(av)*np.linalg.norm(bv))
   if den>0 and float(np.dot(av,bv)/den)>=.997:return True
 return False
