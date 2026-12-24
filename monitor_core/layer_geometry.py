"""Separate geometric inspection plan. The approved animation parser is untouched."""
import math,re
import numpy as np
from PIL import Image,ImageDraw

def plan(text,max_segments=1_000_000):
 layers=[];marked=bool(re.search(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',text,re.M|re.I));by_z={};x=y=z=0.;absolute=True;abs_e=True;extruders={};tool=0;current=None;segments=0;feature=None;tower=False
 for raw in text.splitlines():
  if re.match(r'\s*;\s*WIPE_TOWER_START',raw,re.I):tower=True
  if re.match(r'\s*;\s*WIPE_TOWER_END',raw,re.I):tower=False
  feature_match=re.match(r'\s*;(?:TYPE|FEATURE):\s*(.*)',raw,re.I)
  if feature_match:feature=feature_match[1].strip().lower();tower=('prime tower' in feature or 'wipe tower' in feature)
  if re.match(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',raw,re.I):current=dict(layer=len(layers)+1,z=None,height=None,segments=[],supportSegments=[]);layers.append(current);feature=None;continue
  if current is not None:
   m=re.fullmatch(r';(Z|HEIGHT):\s*(\d+(?:\.\d+)?)',raw.strip())
   if m:current['z' if m[1]=='Z' else 'height']=float(m[2]);continue
  line=raw.split(';',1)[0].strip().upper()
  if not line:continue
  m=re.match(r'^([GMT]\d+(?:\.\d+)?)(?:\s|$)',line)
  if not m:continue
  cmd=m[1];words={k:float(v) for k,v in re.findall(r'([XYZEIJRF])\s*(-?(?:\d+(?:\.\d*)?|\.\d+))',line)}
  if cmd in ('G18','G19','G90.1'):raise ValueError('Plano o centro de arco no compatible')
  if cmd=='G90':absolute=True;continue
  if cmd=='G91':absolute=False;continue
  if cmd=='M82':abs_e=True;continue
  if cmd=='M83':abs_e=False;continue
  if cmd.startswith('T'):tool=int(cmd[1:]);continue
  old_e=extruders.get(tool,0.)
  if cmd=='G92':
   x=words.get('X',x);y=words.get('Y',y);z=words.get('Z',z)
   if 'E' in words:extruders[tool]=words['E']
   continue
  if cmd not in ('G0','G00','G1','G01','G2','G02','G3','G03'):continue
  if cmd in ('G2','G02','G3','G03') and 'R' in words:raise ValueError('Arcos R sin soporte geométrico')
  nx=x if 'X' not in words else words['X'] if absolute else x+words['X'];ny=y if 'Y' not in words else words['Y'] if absolute else y+words['Y'];nz=z if 'Z' not in words else words['Z'] if absolute else z+words['Z'];ne=old_e if 'E' not in words else words['E'] if abs_e else old_e+words['E']
  points=[(nx,ny,nz)]
  if cmd in ('G2','G02','G3','G03'):
   cx=x+words.get('I',0);cy=y+words.get('J',0);radius=math.hypot(x-cx,y-cy)
   if radius<=0 or abs(math.hypot(nx-cx,ny-cy)-radius)>max(.1,radius*.001):raise ValueError('Arco inválido')
   start=math.atan2(y-cy,x-cx);sweep=math.atan2(ny-cy,nx-cx)-start;clockwise=cmd in ('G2','G02')
   if clockwise and sweep>=-1e-10:sweep-=2*math.pi
   if not clockwise and sweep<=1e-10:sweep+=2*math.pi
   steps=min(4096,max(1,math.ceil(abs(sweep)/min(math.pi/36,.5/radius))))
   points=[(cx+radius*math.cos(start+sweep*i/steps),cy+radius*math.sin(start+sweep*i/steps),z+(nz-z)*i/steps) for i in range(1,steps)]+[(nx,ny,nz)]
  px,py,pz=x,y,z
  for qx,qy,qz in points:
   if ne>old_e and math.hypot(qx-px,qy-py)>0 and not marked:
    key=round(qz,3)
    if key not in by_z:by_z[key]=dict(layer=len(by_z)+1,z=qz,height=None,segments=[]);layers.append(by_z[key])
    current=by_z[key]
   if current is not None and ne>old_e and math.hypot(qx-px,qy-py)>0:
    # Skip lifted extrusion and sequences that do not lie on this layer.
    if current['z'] is None:current['z']=qz
    if abs(qz-current['z'])<.03:
     current['segments'].append((px,py,qx,qy,qz));segments+=1
     if tower:current.setdefault('towerSegments',[]).append((px,py,qx,qy,qz))
     if feature and 'support' in feature:current.setdefault('supportSegments',[]).append((px,py,qx,qy,qz))
     else:current.setdefault('otherSegments',[]).append((px,py,qx,qy,qz))
     if segments>max_segments:raise ValueError('Demasiadas trayectorias para analizar')
   px,py,pz=qx,qy,qz
  x,y,z=nx,ny,nz;extruders[tool]=ne
 layers=[l for l in layers if l['segments'] and l['z'] is not None]
 if not marked:layers.sort(key=lambda l:l['z'])
 if not layers:raise ValueError('Capas sin trayectorias de extrusión')
 previous=0.
 for layer in layers:
  if layer['height'] is None:layer['height']=max(.01,layer['z']-previous)
  previous=layer['z']
 for layer in layers:
  layer['segments']=np.asarray(layer['segments'],dtype=np.float32).reshape(-1,5)
  layer['supportSegments']=np.asarray(layer.get('supportSegments',[]),dtype=np.float32).reshape(-1,5)
  layer['towerSegments']=np.asarray(layer.get('towerSegments',[]),dtype=np.float32).reshape(-1,5)
  layer['otherSegments']=np.asarray(layer.get('otherSegments',[]),dtype=np.float32).reshape(-1,5)
 return layers

def plan_stream(path,max_segments=20_000_000):
 from pathlib import Path
 path=Path(path)
 with path.open(encoding='utf-8-sig') as source:marked=any(re.match(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',v,re.I) for v in source)
 layers=[];by_z={};x=y=z=0.;absolute=True;abs_e=True;extruders={};tool=0;current=None;segments=0;feature=None;tower=False
 def freeze(layer):
  for key in ('segments','supportSegments','towerSegments','otherSegments'):layer[key]=np.asarray(layer.get(key,[]),dtype=np.float32).reshape(-1,5)
 with path.open(encoding='utf-8-sig') as source:
  return _stream_geometry(source,max_segments,marked)

def _stream_geometry(source,max_segments,marked):
 from array import array
 layers=[];by_z={};x=y=z=0.;absolute=True;abs_e=True;extruders={};tool=0;current=None;segments=0;feature=None;tower=False
 def freeze(layer):
  for key in ('segments','supportSegments','towerSegments','otherSegments'):layer[key]=np.asarray(layer.get(key,[]),dtype=np.float32).reshape(-1,5)
 for raw in source:
  if re.match(r'\s*;\s*WIPE_TOWER_START',raw,re.I):tower=True
  if re.match(r'\s*;\s*WIPE_TOWER_END',raw,re.I):tower=False
  feature_match=re.match(r'\s*;(?:TYPE|FEATURE):\s*(.*)',raw,re.I)
  if feature_match:feature=feature_match[1].strip().lower();tower=('prime tower' in feature or 'wipe tower' in feature)
  if re.match(r'^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)',raw,re.I):
   if current is not None:freeze(current)
   current=dict(layer=len(layers)+1,z=None,height=None,segments=array('f'),supportSegments=array('f'));layers.append(current);feature=None;continue
  if current is not None:
   m=re.fullmatch(r';(Z|HEIGHT):\s*(\d+(?:\.\d+)?)',raw.strip())
   if m:current['z' if m[1]=='Z' else 'height']=float(m[2]);continue
  line=raw.split(';',1)[0].strip().upper()
  if not line:continue
  m=re.match(r'^([GMT]\d+(?:\.\d+)?)(?:\s|$)',line)
  if not m:continue
  cmd=m[1];words={k:float(v) for k,v in re.findall(r'([XYZEIJRF])\s*(-?(?:\d+(?:\.\d*)?|\.\d+))',line)}
  if cmd in ('G18','G19','G90.1'):raise ValueError('Plano o centro de arco no compatible')
  if cmd=='G90':absolute=True;continue
  if cmd=='G91':absolute=False;continue
  if cmd=='M82':abs_e=True;continue
  if cmd=='M83':abs_e=False;continue
  if cmd.startswith('T'):tool=int(cmd[1:]);continue
  old_e=extruders.get(tool,0.)
  if cmd=='G92':
   x=words.get('X',x);y=words.get('Y',y);z=words.get('Z',z)
   if 'E' in words:extruders[tool]=words['E']
   continue
  if cmd not in ('G0','G00','G1','G01','G2','G02','G3','G03'):continue
  if cmd in ('G2','G02','G3','G03') and 'R' in words:raise ValueError('Arcos R sin soporte geométrico')
  nx=x if 'X' not in words else words['X'] if absolute else x+words['X'];ny=y if 'Y' not in words else words['Y'] if absolute else y+words['Y'];nz=z if 'Z' not in words else words['Z'] if absolute else z+words['Z'];ne=old_e if 'E' not in words else words['E'] if abs_e else old_e+words['E']
  points=[(nx,ny,nz)]
  if cmd in ('G2','G02','G3','G03'):
   cx=x+words.get('I',0);cy=y+words.get('J',0);radius=math.hypot(x-cx,y-cy)
   if radius<=0 or abs(math.hypot(nx-cx,ny-cy)-radius)>max(.1,radius*.001):raise ValueError('Arco inválido')
   start=math.atan2(y-cy,x-cx);sweep=math.atan2(ny-cy,nx-cx)-start;clockwise=cmd in ('G2','G02')
   if clockwise and sweep>=-1e-10:sweep-=2*math.pi
   if not clockwise and sweep<=1e-10:sweep+=2*math.pi
   steps=min(4096,max(1,math.ceil(abs(sweep)/min(math.pi/36,.5/radius))))
   points=[(cx+radius*math.cos(start+sweep*i/steps),cy+radius*math.sin(start+sweep*i/steps),z+(nz-z)*i/steps) for i in range(1,steps)]+[(nx,ny,nz)]
  px,py,pz=x,y,z
  for qx,qy,qz in points:
   if ne>old_e and math.hypot(qx-px,qy-py)>0 and not marked:
    key=round(qz,3)
    if key not in by_z:by_z[key]=dict(layer=len(by_z)+1,z=qz,height=None,segments=array('f'));layers.append(by_z[key])
    current=by_z[key]
   if current is not None and ne>old_e and math.hypot(qx-px,qy-py)>0:
    # Skip lifted extrusion and sequences that do not lie on this layer.
    if current['z'] is None:current['z']=qz
    if abs(qz-current['z'])<.03:
     current['segments'].extend((px,py,qx,qy,qz));segments+=1
     if tower:current.setdefault('towerSegments',array('f')).extend((px,py,qx,qy,qz))
     if feature and 'support' in feature:current.setdefault('supportSegments',array('f')).extend((px,py,qx,qy,qz))
     else:current.setdefault('otherSegments',array('f')).extend((px,py,qx,qy,qz))
     if segments>max_segments:raise ValueError('Demasiadas trayectorias para analizar')
   px,py,pz=qx,qy,qz
  x,y,z=nx,ny,nz;extruders[tool]=ne
 layers=[l for l in layers if len(l['segments']) and l['z'] is not None]
 if not marked:layers.sort(key=lambda l:l['z'])
 if not layers:raise ValueError('Capas sin trayectorias de extrusión')
 previous=0.
 for layer in layers:
  if layer['height'] is None:layer['height']=max(.01,layer['z']-previous)
  previous=layer['z']
 for layer in layers:
  layer['segments']=np.asarray(layer['segments'],dtype=np.float32).reshape(-1,5)
  layer['supportSegments']=np.asarray(layer.get('supportSegments',[]),dtype=np.float32).reshape(-1,5)
  layer['towerSegments']=np.asarray(layer.get('towerSegments',[]),dtype=np.float32).reshape(-1,5)
  layer['otherSegments']=np.asarray(layer.get('otherSegments',[]),dtype=np.float32).reshape(-1,5)
 return layers

def homography(corners,bed=256):
 # Corner order follows G-code axes: (0,0), (bed,0), (bed,bed), (0,bed).
 width,depth=bed if isinstance(bed,(list,tuple)) else (bed,bed)
 source=((0,0),(width,0),(width,depth),(0,depth));A=[];B=[]
 for (x,y),(u,v) in zip(source,corners):
  A.extend(((x,y,1,0,0,0,-u*x,-u*y),(0,0,0,x,y,1,-v*x,-v*y)));B.extend((u,v))
 solution=np.linalg.solve(np.asarray(A,dtype=float),B)
 return np.append(solution,1).reshape(3,3)

def project(H,points):
 points=np.asarray(points);xyz=np.column_stack((points,np.ones(len(points))))@H.T
 return xyz[:,:2]/xyz[:,2:3]

def raster(layers,completed,corners,shape,vertical=(0,0),height_scale=1.,projective=None,bed=256):
 h,w=shape;H=homography(corners,bed);mask=np.zeros((h,w),dtype=bool);vertical=np.array(vertical)*np.array((w,h))
 for layer in layers[:completed]:
  data=layer['segments']
  for offset in range(0,len(data),4096):
   chunk=data[offset:offset+4096]
   if not len(chunk):continue
   if projective is not None:
    def xyz(points):
     values=np.column_stack((points,np.ones(len(points))))@H.T+chunk[:,4:5]*np.asarray(projective)*height_scale
     if np.any(values[:,2]<=1e-8):raise ValueError('Geometría fuera de la perspectiva calibrada')
     return values[:,:2]/values[:,2:3]*np.array((w,h))
    xy0=xyz(chunk[:,:2]);xy1=xyz(chunk[:,2:4])
   else:
    xy0=project(H,chunk[:,:2])*np.array((w,h))+chunk[:,4:5]*vertical*height_scale
    xy1=project(H,chunk[:,2:4])*np.array((w,h))+chunk[:,4:5]*vertical*height_scale
   if not np.isfinite(xy0).all() or not np.isfinite(xy1).all():raise ValueError('Proyección no válida')
   steps=np.maximum(1,np.ceil(np.max(np.abs(xy1-xy0),axis=1)).astype(int))
   if steps.max()>2048:raise ValueError('Trayectoria fuera de la cámara')
   samples=np.arange(int(steps.max())+1);valid=samples[None,:]<=steps[:,None]
   fractions=samples[None,:]/steps[:,None]
   x=np.rint(xy0[:,0,None]+(xy1[:,0]-xy0[:,0])[:,None]*fractions).astype(int)
   y=np.rint(xy0[:,1,None]+(xy1[:,1]-xy0[:,1])[:,None]*fractions).astype(int)
   valid&=(x>=0)&(x<w)&(y>=0)&(y<h)
   mask[y[valid],x[valid]]=True
 # A camera pixel is the minimum meaningful sampling width.
 from creator_optics import dilate
 return dilate(mask,1)


def calibrate_vertical(corners,bottom,middle,top,middle_mm,top_mm,bed=256):
 H=homography(corners,bed);point=np.linalg.solve(H,np.array([*bottom,1.]));point/=point[2]
 width,depth=bed if isinstance(bed,(list,tuple)) else (bed,bed)
 if not 0<=point[0]<=width or not 0<=point[1]<=depth:raise ValueError('La base de la referencia debe estar sobre la cama')
 base=H@point;A=[];B=[]
 for (u,v),z in ((middle,middle_mm),(top,top_mm)):
  A.extend(((1,0,-u),(0,1,-v)));B.extend(((u*base[2]-base[0])/z,(v*base[2]-base[1])/z))
 result,_,rank,_=np.linalg.lstsq(A,B,rcond=None)
 if rank<3 or not np.isfinite(result).all():raise ValueError('Las marcas verticales no permiten calibrar la perspectiva')
 for expected,z in ((middle,middle_mm),(top,top_mm)):
  predicted=base+result*z
  if predicted[2]<=0 or np.linalg.norm(predicted[:2]/predicted[2]-expected)>.012:raise ValueError('La referencia vertical no coincide; revisa los puntos y las medidas')
 return result.tolist()
