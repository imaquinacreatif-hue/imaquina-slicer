"""Small bounded image operations using packaged NumPy/Pillow; no new ML weights."""
import io
import numpy as np
from PIL import Image,ImageDraw

def decode(jpeg,width=384):
 im=Image.open(io.BytesIO(jpeg)).convert('RGB')
 if im.width*im.height>16_000_000:raise ValueError('Imagen demasiado grande')
 im.thumbnail((width,width*2),Image.Resampling.BILINEAR)
 return np.asarray(im,dtype=np.float32)

def grey(a):return a[...,0]*.299+a[...,1]*.587+a[...,2]*.114 if a.ndim==3 else a

def ncc(image,template):
 image=grey(image).astype(np.float64);template=grey(template).astype(np.float64)
 h,w=template.shape;H,W=image.shape
 if min(h,w)<4 or h>H or w>W:return None
 t=template-template.mean();norm=np.sqrt((t*t).sum())
 if norm<1:return None
 shape=(H+h-1,W+w-1)
 cross=np.fft.irfft2(np.fft.rfft2(image,s=shape)*np.fft.rfft2(t[::-1,::-1],s=shape),s=shape)[h-1:H,w-1:W]
 def sums(a):
  integral=np.pad(a,((1,0),(1,0))).cumsum(0).cumsum(1)
  return integral[h:,w:]-integral[:-h,w:]-integral[h:,:-w]+integral[:-h,:-w]
 mean=sums(image);variance=np.maximum(sums(image*image)-mean*mean/(h*w),0)
 return np.divide(cross,norm*np.sqrt(variance),out=np.full_like(cross,-1),where=variance>h*w*9).clip(-1,1)

def dilate(a,r=1):
 if r<1:return a.copy()
 padded=np.pad(a,r);out=np.zeros_like(a,dtype=bool);h,w=a.shape
 for dy in range(2*r+1):
  for dx in range(2*r+1):out|=padded[dy:dy+h,dx:dx+w]
 return out

def erosion(a,r=1):return ~dilate(~a,r)

def exclusion(shape,zones):
 h,w=shape;mask=np.zeros(shape,dtype=bool)
 for z in zones:
  mask[max(0,int(z['y']*h)):min(h,int((z['y']+z['h'])*h)+1),max(0,int(z['x']*w)):min(w,int((z['x']+z['w'])*w)+1)]=True
 return mask

def mark(jpeg,region,label):
 import base64
 im=Image.open(io.BytesIO(jpeg)).convert('RGB');w,h=im.size;d=ImageDraw.Draw(im)
 x,y,rw,rh=[region[k] for k in ('x','y','w','h')]
 d.ellipse((max(0,x*w-8),max(0,y*h-8),min(w,(x+rw)*w+8),min(h,(y+rh)*h+8)),outline=(255,55,45),width=max(3,w//140))
 d.text((8,max(8,h-24)),label,fill=(255,65,50),stroke_width=1,stroke_fill='black')
 out=io.BytesIO();im.save(out,'JPEG',quality=90)
 if out.tell()>4_000_000:
  im.thumbnail((1600,1600));out=io.BytesIO();im.save(out,'JPEG',quality=85)
 return 'data:image/jpeg;base64,'+base64.b64encode(out.getvalue()).decode()

def region(mask):
 y,x=np.where(mask)
 if not len(x):return None
 h,w=mask.shape
 return dict(x=float(x.min()/w),y=float(y.min()/h),w=float((x.max()-x.min()+1)/w),h=float((y.max()-y.min()+1)/h))
