"""Reference-image evidence for material changes; no model/threshold changes.
Smooth lighting changes and preserved bed texture cannot prove a new object.
"""
import numpy as np
from PIL import Image,ImageFilter

def highpass(image):
 array=np.asarray(image,dtype=np.float32)
 blurred=np.asarray(Image.fromarray(array.clip(0,255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)),dtype=np.float32)
 return array-blurred

def material_change(image,reference,mask):
 """Require new appearance at the component boundary, beyond illumination.
 Returns evidence for diagnostics, not an object identity or ML confidence.
 """
 from creator_optics import erosion
 ys,xs=np.where(mask)
 if len(xs)<20:return dict(confirmed=False,reason='insufficient-visible-area')
 y0=max(0,int(ys.min())-5);y1=min(mask.shape[0],int(ys.max())+6)
 x0=max(0,int(xs.min())-5);x1=min(mask.shape[1],int(xs.max())+6)
 a=image[y0:y1,x0:x1];r=reference[y0:y1,x0:x1];m=mask[y0:y1,x0:x1]
 ha=highpass(a);hr=highpass(r)
 # A moving lamp/shadow retains the registered random bed texture. Search only
 # two pixels for interpolation/registration uncertainty, never move geometry.
 best=-1.;rms_a=float(np.sqrt(np.mean(ha[m]**2)));rms_r=float(np.sqrt(np.mean(hr[m]**2)))
 if rms_r>=3 and .35<=rms_a/rms_r<=3:
  for dy in range(-2,3):
   for dx in range(-2,3):
    ay=slice(max(0,dy),min(m.shape[0],m.shape[0]+dy));ax=slice(max(0,dx),min(m.shape[1],m.shape[1]+dx))
    ry=slice(max(0,-dy),min(m.shape[0],m.shape[0]-dy));rx=slice(max(0,-dx),min(m.shape[1],m.shape[1]-dx))
    selected=m[ay,ax]&m[ry,rx]
    if selected.sum()<20:continue
    va=ha[ay,ax][selected].ravel();vr=hr[ry,rx][selected].ravel();va=va-va.mean();vr=vr-vr.mean()
    denom=float(np.linalg.norm(va)*np.linalg.norm(vr))
    if denom>1:best=max(best,float(va@vr/denom))
  if best>=.65:return dict(confirmed=False,reason='preserved-bed-texture',textureCorrelation=best)
 # A printed bed logo stays in the empty-bed reference. Accept only strong
 # texture correspondence under bounded per-channel exposure/shadow changes.
 # A changed boundary or new object remains material; this is never a zone mask.
 if best>=.65:return dict(confirmed=False,reason='preserved-bed-texture',textureCorrelation=best)
 a_flat=a[m].astype(float);r_flat=r[m].astype(float)
 if len(a_flat)>=40 and np.min(np.std(r_flat,axis=0))>=5:
  residuals=[];gains=[]
  for ch in range(3):
   design=np.column_stack((r_flat[:,ch],np.ones(len(r_flat))))
   gain,bias=np.linalg.lstsq(design,a_flat[:,ch],rcond=None)[0]
   gains.append(gain);residuals.append(np.abs(a_flat[:,ch]-(design@[gain,bias])))
  errors=np.stack(residuals,axis=1)
  if min(gains)>=.45 and max(gains)<=1.8 and float(errors.mean())<=3 and float(np.quantile(errors,.95))<=8:
   return dict(confirmed=False,reason='reference-marking-under-lighting-change',textureCorrelation=best)
 # A smooth brightness lobe can be large and persistent, but has no new
 # material boundary. Require a sharp residual on the component perimeter.
 boundary=m&~erosion(m,2)
 residual=np.linalg.norm(ha-hr,axis=2)
 edge=float(np.quantile(residual[boundary],.8)) if boundary.any() else 0.
 return dict(confirmed=edge>=14,reason='new-material-boundary' if edge>=14 else 'smooth-lighting-change',boundaryResidual=edge,textureCorrelation=best)
