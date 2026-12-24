"""Automatic camera work-volume mask, using validated per-printer projection.
Unexpected material INSIDE the monitored volume is retained. No G-code footprint
is used as an exclusion. Raw images remain available for head/blob inspection.
"""
import io
import numpy as np
from PIL import Image,ImageDraw
import layer_camera,layer_geometry,projection_check,creator_optics as optics

def context(b,p,jpeg,r):
 cfg=p.get('layerCameraCalibration')
 if projection_check.problem(cfg):return None
 image=optics.decode(jpeg);reg,message=layer_camera.registered(b,p,image,p.get('_visionZones',[]))
 if not reg or reg.get('projective') is None:return None
 bed=reg['bedSize'];width,depth=bed if isinstance(bed,(list,tuple)) else (bed,bed)
 # Use the full verified build height, so tall spaghetti is not excluded.
 # Spaghetti preprocessing never waits for parsing a G-code file.
 import supervisor
 dimensions,source=supervisor.dimensions(p,r,b.connection_setup.CATALOG)
 if not dimensions or len(dimensions)!=3:return None
 z=dimensions[2]
 H=layer_geometry.homography(reg['corners'],bed);vertical=np.asarray(reg['projective']);points=[]
 for height in (0,z):
  for x,y in ((0,0),(width,0),(width,depth),(0,depth)):
   q=H@np.array([x,y,1.])+vertical*height
   if q[2]<=1e-8:return None
   points.append(tuple(q[:2]/q[2]))
 return points

def mask(jpeg,points):
 if points is None:return jpeg
 # Convex hull includes both bed and overhead volume, never just the part.
 pts=sorted(set(points))
 def cross(o,a,b):return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
 low=[];high=[]
 for point in pts:
  while len(low)>=2 and cross(low[-2],low[-1],point)<=0:low.pop()
  low.append(point)
 for point in reversed(pts):
  while len(high)>=2 and cross(high[-2],high[-1],point)<=0:high.pop()
  high.append(point)
 hull=low[:-1]+high[:-1]
 if len(hull)<3:return jpeg
 image=Image.open(io.BytesIO(jpeg)).convert('RGB');w,h=image.size
 allowed=Image.new('L',(w,h));ImageDraw.Draw(allowed).polygon([(round(x*w),round(y*h)) for x,y in hull],fill=255)
 result=Image.composite(image,Image.new('RGB',(w,h),(127,127,127)),allowed);out=io.BytesIO();result.save(out,'JPEG',quality=95);return out.getvalue()
