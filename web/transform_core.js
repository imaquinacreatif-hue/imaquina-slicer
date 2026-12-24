'use strict';
// Núcleo matemático único del editor 3D de Imaquina (vista, guardado y laminado usan el mismo modelo).
//
// Coordenadas: milímetros de cama, Z hacia arriba, origen en la esquina (0,0) de la cama del perfil.
// Una instancia se describe con edit = {position:[x,y,z], rotation:[rx,ry,rz] (grados), scale:[sx,sy,sz]}.
//   q      = mid + (p - mid) * ratios          (escalado de placa, opcional)
//   mundo  = R · S · (q - anchor) + position   con R = Rz·Ry·Rx (igual que object_layout.transform_matrix)
// anchor = centro XY e inferior Z de la caja de las piezas imprimibles del objeto sin transformar.
// "position" es por tanto dónde queda el anclaje transformado.
(function(root,factory){const api=factory();if(typeof module==='object'&&module.exports)module.exports=api;else root.ImaquinaTransform=api})(typeof self!=='undefined'?self:this,function(){
 const DEG=Math.PI/180,EPS=1e-9;
 const identityEdit=()=>({position:null,rotation:[0,0,0],scale:[1,1,1]});

 // Matriz 3x3 por filas. R = Rz(z)·Ry(y)·Rx(x).
 function rotationMatrix(rotation){
  const [x,y,z]=(rotation||[0,0,0]).map(v=>v*DEG),cx=Math.cos(x),sx=Math.sin(x),cy=Math.cos(y),sy=Math.sin(y),cz=Math.cos(z),sz=Math.sin(z);
  return [[cz*cy,cz*sy*sx-sz*cx,cz*sy*cx+sz*sx],[sz*cy,sz*sy*sx+cz*cx,sz*sy*cx-cz*sx],[-sy,cy*sx,cy*cx]];
 }
 const clean=v=>{const r=Math.round(v*1e6)/1e6;return Object.is(r,-0)?0:r};
 function normalizeAngle(a){a=((a+180)%360+360)%360-180;return clean(a===-180?180:a)}
 // Inversa de rotationMatrix. En el bloqueo de cardán (|cos y|≈0) fija x=0.
 function eulerFromMatrix(R){
  const sy=Math.max(-1,Math.min(1,-R[2][0]));let x,y=Math.asin(sy),z;
  if(Math.abs(Math.cos(y))>1e-7){x=Math.atan2(R[2][1],R[2][2]);z=Math.atan2(R[1][0],R[0][0])}else{x=0;z=Math.atan2(-R[0][1],R[1][1])}
  return [x,y,z].map(v=>normalizeAngle(v/DEG));
 }
 function mul3(A,B){return A.map((row,i)=>[0,1,2].map(j=>row[0]*B[0][j]+row[1]*B[1][j]+row[2]*B[2][j]))}
 function apply3(A,v){return [0,1,2].map(i=>A[i][0]*v[0]+A[i][1]*v[1]+A[i][2]*v[2])}
 function transpose3(A){return [0,1,2].map(i=>[A[0][i],A[1][i],A[2][i]])}
 // Rotación de ángulo (grados) alrededor de un eje unitario (Rodrigues).
 function axisAngle(axis,degrees){
  const n=Math.hypot(...axis)||1,[x,y,z]=axis.map(v=>v/n),a=degrees*DEG,c=Math.cos(a),s=Math.sin(a),t=1-c;
  return [[t*x*x+c,t*x*y-s*z,t*x*z+s*y],[t*x*y+s*z,t*y*y+c,t*y*z-s*x],[t*x*z-s*y,t*y*z+s*x,t*z*z+c]];
 }
 // Rotación mínima que lleva el vector unitario a hacia b.
 function rotationBetween(a,b){
  const na=Math.hypot(...a)||1,nb=Math.hypot(...b)||1;a=a.map(v=>v/na);b=b.map(v=>v/nb);
  const d=Math.max(-1,Math.min(1,a[0]*b[0]+a[1]*b[1]+a[2]*b[2]));
  if(d>1-1e-12)return [[1,0,0],[0,1,0],[0,0,1]];
  if(d<-1+1e-12){const helper=Math.abs(a[0])<.9?[1,0,0]:[0,1,0],axis=[a[1]*helper[2]-a[2]*helper[1],a[2]*helper[0]-a[0]*helper[2],a[0]*helper[1]-a[1]*helper[0]];return axisAngle(axis,180)}
  return axisAngle([a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],Math.acos(d)/DEG);
 }
 function resolved(base,edit){return {position:[...(edit?.position||base.position)],rotation:[...(edit?.rotation||[0,0,0])],scale:[...(edit?.scale||[1,1,1])]}}
 // Matriz 4x4 por columnas (lista de 16, formato WebGL) desde coordenadas de origen a cama.
 function objectMatrix(base,edit){
  const e=resolved(base,edit),R=rotationMatrix(e.rotation),L=R.map(row=>row.map((v,j)=>v*e.scale[j])),mid=base.mid||[0,0,0],ratios=base.ratios||[1,1,1],a=base.anchor;
  // p -> mid + (p-mid)*ratios -> L·(q-anchor)+position  =>  L·D·p + L·(mid - D·mid - anchor) + position
  const D=ratios,offset=[0,1,2].map(k=>mid[k]-D[k]*mid[k]-a[k]),t=[0,1,2].map(i=>L[i][0]*offset[0]+L[i][1]*offset[1]+L[i][2]*offset[2]+e.position[i]);
  return [L[0][0]*D[0],L[1][0]*D[0],L[2][0]*D[0],0, L[0][1]*D[1],L[1][1]*D[1],L[2][1]*D[1],0, L[0][2]*D[2],L[1][2]*D[2],L[2][2]*D[2],0, t[0],t[1],t[2],1];
 }
 function transformPoint(M,p){return [M[0]*p[0]+M[4]*p[1]+M[8]*p[2]+M[12],M[1]*p[0]+M[5]*p[1]+M[9]*p[2]+M[13],M[2]*p[0]+M[6]*p[1]+M[10]*p[2]+M[14]]}
 function transformDirection(M,v){return [M[0]*v[0]+M[4]*v[1]+M[8]*v[2],M[1]*v[0]+M[5]*v[1]+M[9]*v[2],M[2]*v[0]+M[6]*v[1]+M[10]*v[2]]}
 // Normal de cara transformada: (M^-1)^T · n, normalizada.
 function transformNormal(M,n){
  const a=M[0],b=M[4],c=M[8],d=M[1],e=M[5],f=M[9],g=M[2],h=M[6],i=M[10],A=e*i-f*h,B=-(d*i-f*g),C=d*h-e*g,Dd=-(b*i-c*h),E=a*i-c*g,F=-(a*h-b*g),G=b*f-c*e,H=-(a*f-c*d),I=a*e-b*d;
  const r=[A*n[0]+B*n[1]+C*n[2],Dd*n[0]+E*n[1]+F*n[2],G*n[0]+H*n[1]+I*n[2]],len=Math.hypot(...r)||1;return r.map(v=>v/len);
 }
 // Caja exacta de las piezas transformadas (todas sus coordenadas, sin muestreo).
 function boundsOf(list,M,out){
  out=out||[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]];
  for(const positions of list){for(let n=0;n<positions.length;n+=3){const x=positions[n],y=positions[n+1],z=positions[n+2];
   for(let k=0;k<3;k++){const v=M[k]*x+M[4+k]*y+M[8+k]*z+M[12+k];if(v<out[0][k])out[0][k]=v;if(v>out[1][k])out[1][k]=v}}}
  return out;
 }
 const finiteBounds=b=>b&&b[0].every(Number.isFinite)&&b[1].every(Number.isFinite);
 function unionBounds(list){const r=[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]];for(const b of list)if(finiteBounds(b))for(let k=0;k<3;k++){r[0][k]=Math.min(r[0][k],b[0][k]);r[1][k]=Math.max(r[1][k],b[1][k])}return r}
 const center=b=>[0,1,2].map(k=>(b[0][k]+b[1][k])/2);
 const size=b=>[0,1,2].map(k=>b[1][k]-b[0][k]);

 // ---- Operaciones de edición (devuelven un edit nuevo; nunca mutan) ----
 function translate(base,edit,delta){const e=resolved(base,edit);e.position=e.position.map((v,i)=>clean(v+(delta[i]||0)));return e}
 // Rotación Rd en el sistema de la cama alrededor de un pivote fijo: R'=Rd·R, p'=pivot+Rd·(p-pivot).
 function rotateAbout(base,edit,Rd,pivot){
  const e=resolved(base,edit),R=mul3(Rd,rotationMatrix(e.rotation)),rel=apply3(Rd,e.position.map((v,i)=>v-pivot[i]));
  e.rotation=eulerFromMatrix(R);e.position=rel.map((v,i)=>clean(v+pivot[i]));return e;
 }
 // Escala: factores en los ejes LOCALES del objeto alrededor de un pivote. L = R·diag(f)·Rᵀ.
 function scaleAbout(base,edit,factors,pivot){
  const e=resolved(base,edit),f=Array.isArray(factors)?factors:[factors,factors,factors];
  if(f.some(v=>!(v>0)||!Number.isFinite(v)))throw Error('La escala debe ser positiva');
  const R=rotationMatrix(e.rotation),L=mul3(mul3(R,[[f[0],0,0],[0,f[1],0],[0,0,f[2]]]),transpose3(R)),rel=apply3(L,e.position.map((v,i)=>v-pivot[i]));
  e.scale=e.scale.map((v,i)=>clean(v*f[i]));e.position=rel.map((v,i)=>clean(v+pivot[i]));return e;
 }
 function snapScale(value){return Math.abs(value-1)<1e-9?1:value}
 return {DEG,EPS,identityEdit,rotationMatrix,eulerFromMatrix,mul3,apply3,transpose3,axisAngle,rotationBetween,resolved,objectMatrix,transformPoint,transformDirection,transformNormal,boundsOf,unionBounds,finiteBounds,center,size,translate,rotateAbout,scaleAbout,normalizeAngle,clean,snapScale};
});
