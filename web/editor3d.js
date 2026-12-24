'use strict';
// Editor 3D de preparación de Imaquina: selección, manipuladores, historial, atajos y vistas.
// Referencia de comportamiento: OrcaSlicer 2.5.3 (src/slic3r/GUI/Shortcuts.cpp, KBShortcutsDialog.cpp, AppConfig.cpp).
// Lee y escribe el estado de app.js (state.form.objectEdits / objectCopies): el mismo modelo de datos que
// guarda el espacio de trabajo y que object_layout.place aplica antes de enviar el proyecto al motor.
window.ImaquinaEditor=(()=>{
 const T=window.ImaquinaTransform,AXES=[[1,0,0],[0,1,0],[0,0,1]],AXIS_COLORS=['#ff5470','#5ee06e','#4aa3ff'],SEP='~';
 const memo={bases:{sig:null,value:null},scene:{sig:null,value:null},bounds:new Map(),local:new Map()};
 const H={undo:[],redo:[],pending:null,pendingLabel:'',project:null};
 let hover=null,drag=null,overlayFrame=0;

 // ---------- Escena: objetos base, copias e instancias ----------
 function bed(){return state.options?.machine?.bed||null}
 function bases(){
  const g=state.geometry,b=bed();if(!g||!b)return new Map();const sig=[g,JSON.stringify(state.dimensions||null),JSON.stringify(b)];
  if(memo.bases.value&&memo.bases.sig.every((v,i)=>v===sig[i]))return memo.bases.value;
  const value=basesOf(g,state.dimensions,b);memo.bases={sig,value};return value;
 }
 function basesOf(g,dims,b){
  const lo=g.bounds[0],hi=g.bounds[1],ratios=g.dimensions.map((v,i)=>(dims?.[i]??v)/(v||1)),mid=lo.map((v,i)=>(v+hi[i])/2),scaledLo=lo.map((v,i)=>mid[i]+(v-mid[i])*ratios[i]),scaledHi=hi.map((v,i)=>mid[i]+(v-mid[i])*ratios[i]),offset=[b[0]/2-(scaledLo[0]+scaledHi[0])/2,b[1]/2-(scaledLo[1]+scaledHi[1])/2,-scaledLo[2]],groups=new Map();
  for(const p of g.parts){const key=objectKey(p);if(!groups.has(key))groups.set(key,{key,parts:[],bounds:[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]]});const o=groups.get(key);o.parts.push(p);if(isPrintable(p)){let pb=p.bounds;if(!pb){pb=[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]];for(let n=0;n<p.positions.length;n++){const k=n%3;pb[0][k]=Math.min(pb[0][k],p.positions[n]);pb[1][k]=Math.max(pb[1][k],p.positions[n])}p.bounds=pb}for(let k=0;k<3;k++){o.bounds[0][k]=Math.min(o.bounds[0][k],mid[k]+(pb[0][k]-mid[k])*ratios[k]);o.bounds[1][k]=Math.max(o.bounds[1][k],mid[k]+(pb[1][k]-mid[k])*ratios[k])}}}
  const value=new Map();
  for(const o of groups.values()){if(!Number.isFinite(o.bounds[0][0]))continue;o.anchor=[(o.bounds[0][0]+o.bounds[1][0])/2,(o.bounds[0][1]+o.bounds[1][1])/2,o.bounds[0][2]];o.position=o.anchor.map((v,i)=>v+offset[i]);o.dimensions=o.bounds[1].map((v,i)=>v-o.bounds[0][i]);o.ratios=ratios;o.mid=mid;o.name=o.parts.find(isPrintable)?.name||o.key;o.partIds=new Set(o.parts.map(p=>p.id));o.printable=o.parts.filter(isPrintable);value.set(o.key,o)}
  return value;
 }
 const edits=()=>state.form?.objectEdits||{};
 const copies=()=>(state.form?.objectCopies||[]).filter(c=>bases().has(c.source));
 // Firma de la disposición de la placa (transformaciones, copias y escalado de placa): un laminado solo es enviable con la misma firma.
 function layoutSignature(){const B=bases(),keys=new Set(B.keys()),cs=copies();for(const c of cs)keys.add(c.source+SEP+c.id);const e=edits(),list=Object.keys(e).filter(k=>keys.has(k)).sort().map(k=>[k,e[k]]),tp=state.form?.towerPos||null,po=state.form?.partOffsets||null,ss=state.form?.shellSplits||null,xc=state.form?.objectCuts?.length?state.form.objectCuts:null,kc=state.form?.objectClones?.length?state.form.objectClones:null,pp=state.form?.extraPlates?.length||Object.keys(state.form?.objectPlates||{}).length?[state.form.extraPlates||[],state.form.objectPlates||{}]:null,ad=state.form?.addedParts?.length?state.form.addedParts:null,hr=state.form?.heightRanges&&Object.keys(state.form.heightRanges).length?state.form.heightRanges:null,text=JSON.stringify({e:list,c:cs.map(c=>[c.source,c.id]),d:state.dimensions||null,...(tp?{t:tp}:{}),...(po?{p:po}:{}),...(ss?{s:ss}:{}),...(xc?{x:xc}:{}),...(kc?{k:kc}:{}),...(pp?{pl:pp}:{}),...(ad?{ad}:{}),...(hr?{hr}:{})});if(!list.length&&!cs.length&&!state.dimensions&&!tp&&!po&&!ss&&!xc&&!kc&&!pp&&!ad&&!hr)return 'sin-cambios';let h1=0xdeadbeef,h2=0x41c6ce57;for(let i=0;i<text.length;i++){const ch=text.charCodeAt(i);h1=Math.imul(h1^ch,2654435761);h2=Math.imul(h2^ch,1597334677)}h1=Math.imul(h1^(h1>>>16),2246822507)^Math.imul(h2^(h2>>>13),3266489909);h2=Math.imul(h2^(h2>>>16),2246822507)^Math.imul(h1^(h1>>>13),3266489909);return 'v1-'+(h2>>>0).toString(16).padStart(8,'0')+(h1>>>0).toString(16).padStart(8,'0')+'-'+text.length}
 function instanceList(){
  const list=[];for(const [key,base] of bases())list.push({key,source:key,base,copy:null});
  for(const c of copies())list.push({key:c.source+SEP+c.id,source:c.source,base:bases().get(c.source),copy:c});
  return list.filter(i=>edits()[i.key]?.deleted!==true);
 }
 function matrixOf(inst,edit){return T.objectMatrix(inst.base,edit===undefined?edits()[inst.key]:edit)}
 // 027: cada parte (pieza, negativo, modificador) puede moverse dentro de su objeto. partOffsets[idParte]=[dx,dy,dz] en mm,
 // en los ejes del objeto (antes de su giro/escala), igual que object_layout.place en Python. Las copias comparten partes.
 const partOffsets=()=>state.form?.partOffsets||{};
 function offsetOf(id){const o=partOffsets()[id];return Array.isArray(o)&&o.length===3&&o.some(v=>v)?o:null}
 function hasOffsets(inst){return inst.base.parts.some(p=>offsetOf(p.id))}
 function partMatrixOf(inst,part,edit){const M=matrixOf(inst,edit),o=offsetOf(part.id);if(!o)return M;const D=inst.base.ratios||[1,1,1],R=M.slice();for(let i=0;i<3;i++)R[12+i]+=M[i]*o[0]/D[0]+M[4+i]*o[1]/D[1]+M[8+i]*o[2]/D[2];return R}
 // Vector del mundo -> desplazamiento en ejes del objeto (inversa de su parte lineal sin la escala de placa).
 function worldToLocal(inst,v){const M=matrixOf(inst),D=inst.base.ratios||[1,1,1],L=[[M[0]/D[0],M[4]/D[1],M[8]/D[2]],[M[1]/D[0],M[5]/D[1],M[9]/D[2]],[M[2]/D[0],M[6]/D[1],M[10]/D[2]]];
  const det=L[0][0]*(L[1][1]*L[2][2]-L[1][2]*L[2][1])-L[0][1]*(L[1][0]*L[2][2]-L[1][2]*L[2][0])+L[0][2]*(L[1][0]*L[2][1]-L[1][1]*L[2][0]);if(Math.abs(det)<1e-12)return v.slice();
  const inv=[[(L[1][1]*L[2][2]-L[1][2]*L[2][1])/det,(L[0][2]*L[2][1]-L[0][1]*L[2][2])/det,(L[0][1]*L[1][2]-L[0][2]*L[1][1])/det],[(L[1][2]*L[2][0]-L[1][0]*L[2][2])/det,(L[0][0]*L[2][2]-L[0][2]*L[2][0])/det,(L[0][2]*L[1][0]-L[0][0]*L[1][2])/det],[(L[1][0]*L[2][1]-L[1][1]*L[2][0])/det,(L[0][1]*L[2][0]-L[0][0]*L[2][1])/det,(L[0][0]*L[1][1]-L[0][1]*L[1][0])/det]];
  return inv.map(r=>r[0]*v[0]+r[1]*v[1]+r[2]*v[2])}
 function setPartOffset(id,o){const f=state.form;f.partOffsets={...(f.partOffsets||{})};const v=o.map(x=>Math.round(x*1000)/1000);if(v.every(x=>Math.abs(x)<1e-6))delete f.partOffsets[id];else f.partOffsets[id]=v;if(!Object.keys(f.partOffsets).length)f.partOffsets=null;memo.bounds.clear();checkMemo.sig=null;f.reviewed=false}
 // Parte seleccionada: con un solo objeto seleccionado y una de sus partes elegida (clic sobre ella o en el árbol).
 function activePart(){const sel=selection();if(sel.length!==1||!state.highlightPart)return null;const inst=instanceList().find(i=>i.key===sel[0]);const part=inst?.base.parts.find(p=>p.id===state.highlightPart);return part?{inst,part}:null}
 function partBounds(inst,part){return T.boundsOf([part.positions],partMatrixOf(inst,part))}
 function boundsOf(inst,edit){
  const M=matrixOf(inst,edit),offs=hasOffsets(inst),sig=inst.key+'|'+M.map(v=>v.toFixed(6)).join(',')+(offs?'|'+JSON.stringify(inst.base.printable.map(p=>offsetOf(p.id))):'');if(memo.bounds.has(sig))return memo.bounds.get(sig);
  const b=offs?inst.base.printable.reduce((acc,p)=>T.boundsOf([p.positions],partMatrixOf(inst,p,edit),acc),undefined):T.boundsOf(inst.base.printable.map(p=>p.positions),M);if(memo.bounds.size>400)memo.bounds.clear();memo.bounds.set(sig,b);return b;
 }
 // Caja local (ejes del objeto, sin escala de usuario) para el manipulador de escala orientado.
 function localBox(inst){if(memo.local.has(inst.base))return memo.local.get(inst.base);const b=inst.base,M=T.objectMatrix(b,{position:[0,0,0]}),box=T.boundsOf(b.printable.map(p=>p.positions),M);memo.local.set(b,box);return box}
 function outside(b){const B=bed();return Boolean(B)&&(b[0][0]<-.01||b[0][1]<-.01||b[0][2]<-.01||b[1][0]>B[0]+.01||b[1][1]>B[1]+.01||b[1][2]>(B[2]||Infinity)+.01)}
 // 032: todas las camas del proyecto a la vez, en cuadrícula como Orca (PartPlateList: separación de 1/5 de la cama). La placa
 // activa está en el origen; las demás se dibujan desplazadas y se pueden pulsar, o recibir piezas arrastradas.
 const neighborBases=new WeakMap();
 // 039: al elegir una placa por su nombre se ve solo esa; «Todas las placas» las muestra todas.
 function plateOffsets(){if(state.soloPlate)return [];const list=window.imaquinaPlates?.list?.()||[],B=bed();if(!B||list.length<2)return [];const cols=Math.ceil(Math.sqrt(list.length)),at=list.findIndex(p=>p.id===String(state.plate)),c0=at%cols,r0=Math.floor(at/cols);if(at<0)return [];
  return list.map((p,i)=>({id:p.id,name:p.name,offset:[(i%cols-c0)*B[0]*1.2,-(Math.floor(i/cols)-r0)*B[1]*1.2,0]}))}
 function neighbors(){const B=bed();return plateOffsets().filter(p=>p.id!==String(state.plate)).map(p=>{const g=window.imaquinaPlates.geometry(p.id),dims=state.plateDimensions?.[p.id]||null,sig=JSON.stringify([dims,B]);let m=neighborBases.get(g);if(!m||m.sig!==sig){m={sig,value:basesOf(g,dims,B)};neighborBases.set(g,m)}
  const list=[...m.value].map(([key,base])=>({key,base}));for(const c of state.form?.objectCopies||[])if(m.value.has(c.source))list.push({key:c.source+SEP+c.id,base:m.value.get(c.source)});
  const move=M=>{const r=new Float32Array(M);r[12]+=p.offset[0];r[13]+=p.offset[1];return r};
  return {...p,instances:list.filter(i=>edits()[i.key]?.deleted!==true).map(i=>({key:'@'+p.id+'|'+i.key,parts:i.base.partIds,matrix:move(matrixOf(i)),partMatrices:hasOffsets(i)?Object.fromEntries(i.base.parts.filter(q=>offsetOf(q.id)).map(q=>[q.id,move(partMatrixOf(i,q))])):null}))}})}
 function neighborHit(key){const m=/^@([^|]+)\|(.*)$/s.exec(key||'');return m?{plate:m[1],key:m[2]}:null}
 function plateAt(x,y){const B=bed();return plateOffsets().find(p=>x>=p.offset[0]&&x<=p.offset[0]+B[0]&&y>=p.offset[1]&&y<=p.offset[1]+B[1])||null}
 // Encuadra todas las camas.
 function framePlates(){const B=bed(),list=plateOffsets();if(list.length<2)return false;frameBounds([[Math.min(...list.map(p=>p.offset[0])),Math.min(...list.map(p=>p.offset[1])),0],[Math.max(...list.map(p=>p.offset[0]))+B[0],Math.max(...list.map(p=>p.offset[1]))+B[1],1]]);return true}
 // Al cambiar de placa activa las camas no se mueven en pantalla (salvo que la elegida no se viera: entonces se centra).
 function plateAnchor(id){const c=cam(),B=bed(),p=plateOffsets().find(x=>x.id===String(id));if(!c||!p||state.view!=='model')return null;const q=c.project([p.offset[0]+B[0]/2,p.offset[1]+B[1]/2,0]);return {q,zoom:state.zoom,pan:[...state.pan],visible:q[0]>0&&q[1]>0&&q[0]<c.width&&q[1]<c.height}}
 function restoreAnchor(a){if(!a)return;state.zoom=a.zoom;state.pan=[0,0];state.autoFrameLive=null;state.autoFramePending=false;const c=cam(),B=bed();if(!c||!B)return;const q=c.project([B[0]/2,B[1]/2,0]),to=a.visible?a.q:[c.width/2,c.height/2];state.pan=[(to[0]-q[0])*2/c.width,-(to[1]-q[1])*2/c.height]}
 // Lleva objetos a otra placa. delta = desplazamiento de su posición (al arrastrarlos, la diferencia entre las dos camas).
 function movePlate(list,target,delta=[0,0,0]){const f=state.form;f.objectPlates={...(f.objectPlates||{})};for(const inst of list){setEdit(inst.key,T.translate(inst.base,edits()[inst.key],delta));f.objectPlates[inst.key]=target}
  const keys=list.map(i=>i.key);clearSelection();window.syncSplitGeometry?.();memo.bounds.clear();checkMemo.sig=null;setTimeout(()=>{window.imaquinaPlates?.choose?.(target);if(typeof render==='function')render();select(keys);},0)}
 function scene(){
  const list=instanceList(),sel=new Set(selection());
  return list.map(i=>{const b=boundsOf(i),pm=hasOffsets(i)?Object.fromEntries(i.base.parts.filter(p=>offsetOf(p.id)).map(p=>[p.id,new Float32Array(partMatrixOf(i,p))])):null;return {key:i.key,parts:i.base.partIds,matrix:new Float32Array(matrixOf(i)),partMatrices:pm,selected:sel.has(i.key),hover:hover?.instance===i.key&&!sel.has(i.key),outside:outside(b),bounds:b,name:i.base.name+(i.copy?' · copia '+i.copy.id.slice(1):''),copy:Boolean(i.copy)}});
 }
 // Geometría estable para el visor: misma identidad mientras no cambien malla/cama (no reconstruye búferes al editar).
 function viewGeometry(){const g=state.geometry,B=bed();if(!g)return null;const sig=[g,JSON.stringify(B),JSON.stringify(state.options?.machine?.bedPolygon||null)];if(memo.scene.value&&memo.scene.sig.every((v,i)=>v===sig[i]))return memo.scene.value;const all=window.imaquinaPlates?.allParts?.()||g.parts,value={...g,parts:all.length>g.parts.length?all:g.parts,bed:B,bedPolygon:state.options?.machine?.bedPolygon,displayDimensions:null};memo.scene={sig,value};return value}

 // ---------- Comprobaciones de la placa (Integrado 023) ----------
 // Huella XY de cada objeto = envolvente convexa de sus puntos extremos (160 direcciones sobre una muestra de la malla
 // más los extremos exactos por eje), transformados con la matriz de la instancia. Se recalcula solo si cambia la matriz.
 const DIRS=(()=>{const out=[],n=160;for(let i=0;i<n;i++){const y=1-2*(i+.5)/n,r=Math.sqrt(Math.max(0,1-y*y)),t=i*2.399963229728653;out.push([Math.cos(t)*r,y,Math.sin(t)*r])}return out})();
 const checkMemo={base:new WeakMap(),hull:new Map(),parts:new Map(),sig:null,issues:[],tower:null};
 function hullCandidates(base){
  if(checkMemo.base.has(base))return checkMemo.base.get(base);
  const lists=base.printable.map(p=>p.positions);let total=0;for(const a of lists)total+=a.length/3;
  const stride=Math.max(1,Math.floor(total/30000)),best=DIRS.map(()=>[-Infinity,null]),ext=[0,1,2].flatMap(()=>[[Infinity,null],[-Infinity,null]]);let idx=0;
  for(const a of lists)for(let n=0;n<a.length;n+=3){const x=a[n],y=a[n+1],z=a[n+2],v=[x,y,z];
   for(let k=0;k<3;k++){if(v[k]<ext[2*k][0])ext[2*k]=[v[k],v];if(v[k]>ext[2*k+1][0])ext[2*k+1]=[v[k],v]}
   if((idx++)%stride)continue;for(let d=0;d<DIRS.length;d++){const D=DIRS[d],dot=x*D[0]+y*D[1]+z*D[2];if(dot>best[d][0])best[d]=[dot,v]}}
  const pts=[],seen=new Set();for(const [,v] of [...best,...ext])if(v){const k=v.join(',');if(!seen.has(k)){seen.add(k);pts.push(v)}}
  checkMemo.base.set(base,pts);return pts;
 }
 function convexHull(points){const pts=points.slice().sort((a,b)=>a[0]-b[0]||a[1]-b[1]);if(pts.length<3)return pts;const cross=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]),lower=[],upper=[];for(const q of pts){while(lower.length>=2&&cross(lower[lower.length-2],lower[lower.length-1],q)<=0)lower.pop();lower.push(q)}for(let i=pts.length-1;i>=0;i--){const q=pts[i];while(upper.length>=2&&cross(upper[upper.length-2],upper[upper.length-1],q)<=0)upper.pop();upper.push(q)}upper.pop();lower.pop();return lower.concat(upper)}
 function footprint(inst){if(hasOffsets(inst)){const b=boundsOf(inst);return [[b[0][0],b[0][1]],[b[1][0],b[0][1]],[b[1][0],b[1][1]],[b[0][0],b[1][1]]]}const M=matrixOf(inst),sig=inst.key+'|'+M.map(v=>v.toFixed(4)).join(',');if(checkMemo.hull.has(sig))return checkMemo.hull.get(sig);const hull=convexHull(hullCandidates(inst.base).map(v=>{const w=T.transformPoint(M,v);return [w[0],w[1]]}));if(checkMemo.hull.size>600)checkMemo.hull.clear();checkMemo.hull.set(sig,hull);return hull}
 // Separación por ejes separadores: >0 distancia mínima garantizada entre huellas; <0 profundidad de solape.
 function satGap(A,B){let best=-Infinity;for(const P of [A,B])for(let i=0;i<P.length;i++){const p=P[i],q=P[(i+1)%P.length];let nx=q[1]-p[1],ny=p[0]-q[0];const L=Math.hypot(nx,ny);if(L<1e-9)continue;nx/=L;ny/=L;let a0=Infinity,a1=-Infinity,b0=Infinity,b1=-Infinity;for(const v of A){const d=v[0]*nx+v[1]*ny;if(d<a0)a0=d;if(d>a1)a1=d}for(const v of B){const d=v[0]*nx+v[1]*ny;if(d<b0)b0=d;if(d>b1)b1=d}const sep=Math.max(b0-a1,a0-b1);if(sep>best)best=sep}return best}
 // Torre de purga: misma reserva y búsqueda que tower_layout.position (Python) para mostrar dónde la colocará la preparación.
 // 028: tamaño de la torre como la vista previa de Orca 2.3 (PartPlate::estimate_wipe_tower_size + Print::wipe_tower_data):
 // ancho = prime_tower_width; alto = el objeto más alto de la placa; fondo = volumen de purga por cambio / (0,2 mm × ancho),
 // con el mínimo por altura de WipeTower::min_depth_per_height {100 mm: 20, 250 mm: 40}.
 // 050: fondo real medido en el G-code de Orca 2.5.3. Con un cabezal por color (U1, Creator 5 Pro…) la torre solo recibe
 // el cebado: prime_volume × cambios / (capa × ancho) + unos 3,5 mm de paredes, sin el mínimo por altura (medido: 6,5 mm
 // con ancho 30, 4,3 mm con ancho 60). Con un solo extrusor (AD5X, K1…) se mantiene la estimación de la vista previa de Orca.
 function towerSize(ls,height,n){const t=ls?.primeTower;if(!t||n<2)return null;const w=t.width||35;let d;
  if(Array.isArray(t.flushRowMax)&&t.flushRowMax.length){const sum=t.flushRowMax.reduce((a,b)=>a+b,0);d=.6*sum*n/t.flushRowMax.length/(.2*w);const min=height<=100?20:height>=250?40:20+(height-100)/150*20;d=Math.max(min,d)}
  else d=(t.primeVolume??45)*(n-1)/((t.layerHeight||.2)*w)+3.5;return {width:w,depth:d,height:Math.max(.2,height)}}
 // 050: huella real de la base, medida en el G-code: «cone» ensancha solo el fondo, hasta 2·tan(ángulo/2)·altura, centrado
 // en la torre (49: se sumaba tan(ángulo)·altura a cada lado y en los dos ejes: 161 × 144 mm para una torre de 68 × 71 mm);
 // «rib» forma un cuadrado de unos max(ancho, fondo) + 0,3·nervio; el borde rodea la base. pad/padY = del rincón de la
 // reserva al origen de Orca (wipe_tower_x/y), que con cono queda en medio de la base.
function towerReserve(ls,height,n){const t=ls?.primeTower;if(!t)return null;const margin=2,w=t.width||35,sz=towerSize(ls,height,Math.max(2,n||2)),d=sz?.depth||w;let bw=w,bd=d,oy=0;
 if(t.wall==='cone'){bd=Math.max(d,2*Math.tan((t.coneAngle||0)*Math.PI/360)*height);oy=(bd-d)/2}else if(t.wall==='rib'){bw=bd=Math.max(w,d)+.3*(t.ribLength||0)}
 const ex=(t.brim||0)+margin;return {width:w,brim:t.brim,margin,depth:d,bodyW:bw,bodyD:bd,pad:ex,padY:ex+oy,extent:bw+2*ex,depthExtent:bd+2*ex}}
 function partRects(inst,gap){const M=matrixOf(inst),sig=inst.key+'|'+M.map(v=>v.toFixed(4)).join(',')+JSON.stringify(inst.base.printable.map(p=>offsetOf(p.id)));let rects=checkMemo.parts.get(sig);if(!rects){rects=inst.base.printable.map(p=>T.boundsOf([p.positions],partMatrixOf(inst,p)));if(checkMemo.parts.size>600)checkMemo.parts.clear();checkMemo.parts.set(sig,rects)}return rects.map(b=>[b[0][0]-gap,b[0][1]-gap,b[1][0]+gap,b[1][1]+gap])}
 function towerSpot(items,ls,height,n){const B=bed(),r=towerReserve(ls,height,n);if(!B||!r)return null;const gap=ls.objectGap||7,objects=items.flatMap(i=>partRects(i,gap)),dist=(x,y,o)=>Math.hypot(Math.max(o[0]-x,0,x-o[2]),Math.max(o[1]-y,0,y-o[3]));let best=null;
  // 027: posición elegida por el usuario (arrastrando la torre). towerPos = origen de la torre (wipe_tower_x/y de Orca).
  const tp=state.form?.towerPos;if(Array.isArray(tp)&&tp.length===2){const x=clampTowerSpot(tp[0]-r.pad,B[0],r),y=clampTowerSpot(tp[1]-r.padY,B[1],r,1);return {...r,x,y,manual:true,overlap:towerOverlap(x,y,r,objects)}}
  const D=r.depthExtent;for(let x=2;x<=Math.floor(B[0]-r.extent-2);x+=5)for(let y=2;y<=Math.floor(B[1]-D-2);y+=5){if(objects.some(o=>x<o[2]&&x+r.extent>o[0]&&y<o[3]&&y+D>o[1]))continue;const clearance=objects.length?Math.min(...objects.map(o=>dist(x+r.extent/2,y+D/2,o))):0,edge=Math.min(x,y,B[0]-x-r.extent,B[1]-y-D);if(!best||clearance>best.c||(clearance===best.c&&edge>best.e))best={c:clearance,e:edge,x,y}}
  // 049: sin hueco libre la torre se sigue viendo (en rojo, en la esquina trasera derecha) para que se pueda arrastrar.
  if(best)return {...r,x:best.x,y:best.y};const x=Math.max(0,B[0]-r.extent),y=Math.max(0,B[1]-D);return {...r,x,y,none:true,overlap:true}}
 // 029: al soltar la torre sobre una pieza se lleva al espacio libre más cercano (no se queda superpuesta).
 function nearestFreeTower(x,y,tw){const B=bed(),gap=state.layoutSettings?.objectGap||7,objects=instanceList().flatMap(i=>partRects(i,gap));let best=null;for(let px=0;px<=B[0]-tw.extent;px+=2.5)for(let py=0;py<=B[1]-(tw.depthExtent||tw.extent);py+=2.5){if(towerOverlap(px,py,tw,objects))continue;const d=Math.hypot(px-x,py-y);if(!best||d<best.d)best={d,x:px,y:py}}return best}
 function clampTower(v,size,extent){return Math.max(0,Math.min(Math.max(0,size-extent),v))}
 // 044: la torre elegida por el usuario solo tiene que caber en la cama (ancho + borde), no toda su zona reservada.
 function clampTowerSpot(v,size,r,axis){const br=Math.max(0,r.brim||0),ex=r.pad,len=axis?(r.bodyD??r.width):(r.bodyW??r.width),far=Math.max(br,size-len-br);return Math.max(br,Math.min(far,v+ex))-ex}
 // La torre y su borde (sin el margen de 5 mm de la reserva) no deben tocar ninguna pieza (con su separación).
 function towerOverlap(x,y,r,objects){const m=r.margin??5,a=[x+m,y+m,x+r.extent-m,y+(r.depthExtent||r.extent)-m];return objects.some(o=>a[0]<o[2]&&a[2]>o[0]&&a[1]<o[3]&&a[3]>o[1])}
 function towerAt(x,y){const tw=checkMemo.tower,c=cam();if(!tw||!c)return null;const p=c.onPlane(x,y,0);if(p&&p[0]>=tw.x&&p[0]<=tw.x+tw.extent&&p[1]>=tw.y&&p[1]<=tw.y+(tw.depthExtent||tw.extent))return p;
  // 028: también al pulsar sobre el volumen de la torre (sus caras laterales o superior)
  const {x0,y0,w,d,h}=towerBoxPoints(tw),hull=convexHull([[x0,y0,0],[x0+w,y0,0],[x0+w,y0+d,0],[x0,y0+d,0],[x0,y0,h],[x0+w,y0,h],[x0+w,y0+d,h],[x0,y0+d,h]].map(q=>{const s=c.project(q);return [c.rect.left+s[0],c.rect.top+s[1]]}));let inside=false;for(let i=0,j=hull.length-1;i<hull.length;j=i++){const a=hull[i],b=hull[j];if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])inside=!inside}return inside?(p||[x0+w/2,y0+d/2,0]):null}
 function issueName(i){return i.base.name+(i.copy?' · copia '+i.copy.id.slice(1):'')}
 function plateIssues(){
  const B=bed();if(!B||!state.geometry||!state.form)return [];if(drag&&checkMemo.sig)return checkMemo.issues;
  const items=instanceList(),ls=state.layoutSettings||null,slots=typeof activeSlotList==='function'?activeSlotList():[];
  const sig=JSON.stringify([items.map(i=>i.key+':'+matrixOf(i).map(v=>v.toFixed(3)).join(',')),B,ls,slots,pendingColors(),state.form.colors,state.form.towerPos||null]);if(sig===checkMemo.sig)return checkMemo.issues;
  const data=items.map(i=>({inst:i,b:boundsOf(i)})),issues=[],H=B[2]||Infinity;
  const tooBig=data.filter(d=>{const z=T.size(d.b);return z[0]>B[0]+.01||z[1]>B[1]+.01||z[2]>H+.01});
  for(const d of tooBig){const z=T.size(d.b);issues.push({kind:'size',blocking:true,keys:[d.inst.key],text:`“${issueName(d.inst)}” mide ${z.map(v=>v.toFixed(0)).join(' × ')} mm y supera el volumen de impresión (${B.map(v=>Number(v).toFixed(0)).join(' × ')} mm)`,actions:[['fit-scale','Reducir para que quepa'],['select-issue','Seleccionar']]})}
  const out=data.filter(d=>outside(d.b)&&!tooBig.includes(d));
  if(out.length)issues.push({kind:'outside',blocking:true,keys:out.map(d=>d.inst.key),text:out.length===1?`“${issueName(out[0].inst)}” está fuera de la cama`:out.length+' objetos están fuera del volumen de impresión',actions:[['center-outside','Centrar en la cama'],['drop-outside','Colocar en la cama'],['arrange','Organizar placa'],['select-outside','Seleccionar']]});
  const support=Boolean(ls?.supports?.enabled),margin=support?3:0,pairs=[],near=[];
  for(let a=0;a<data.length;a++)for(let b=a+1;b<data.length;b++){const A=data[a],C=data[b];if(A.b[0][0]>C.b[1][0]+margin||C.b[0][0]>A.b[1][0]+margin||A.b[0][1]>C.b[1][1]+margin||C.b[0][1]>A.b[1][1]+margin)continue;const gap=satGap(footprint(A.inst),footprint(C.inst));if(gap<-.2)pairs.push([A.inst,C.inst]);else if(support&&gap<margin)near.push([A.inst,C.inst])}
  if(pairs.length)issues.push({kind:'collision',blocking:false,keys:[...new Set(pairs.flat().map(i=>i.key))],pairs:pairs.map(p=>p.map(i=>i.key)),text:pairs.length===1?`“${issueName(pairs[0][0])}” y “${issueName(pairs[0][1])}” se superponen (colisión)`:pairs.length+' pares de piezas se superponen (colisión)',actions:[['arrange','Organizar placa'],['select-issue','Seleccionar']]});
  if(near.length)issues.push({kind:'supports',blocking:false,keys:[...new Set(near.flat().map(i=>i.key))],pairs:near.map(p=>p.map(i=>i.key)),text:`Soportes activados: ${near.length===1?'“'+issueName(near[0][0])+'” y “'+issueName(near[0][1])+'” están':near.length+' pares de piezas están'} a menos de ${margin} mm; sus soportes podrían tocarse`,actions:[['arrange','Organizar placa'],['select-issue','Seleccionar']]});
  const height=Math.max(0,...data.map(d=>d.b[1][2]).filter(Number.isFinite)),tones=[...slots.map(v=>state.form.colors?.[v-1]||'#9aa4ad'),...pendingColors()]/* 031: lo pendiente cuenta con su color original */,tower=tones.length>1?towerSpot(items,ls,height,tones.length):null;if(tower){tower.size=towerSize(ls,height,tones.length);tower.colors=tones;if(tower.manual&&tower.size)tower.overlap=towerOverlap(tower.x,tower.y,tower,items.flatMap(i=>partRects(i,ls?.objectGap||7)))}
  if(tower?.none)issues.push({kind:'tower',blocking:true,keys:[],text:`La torre de purga (${tower.extent.toFixed(0)} × ${tower.depthExtent.toFixed(0)} mm con su borde) no cabe sin tocar una pieza. Arrástrala a un hueco o pulsa «Organizar placa».`,actions:[['arrange','Organizar placa']]});
  else if(tower?.overlap)issues.push({kind:'tower',blocking:true,keys:[],text:'La torre de purga quedó encima de una pieza (o sin su separación). Arrástrala a un espacio libre.',actions:[['tower-auto','Colocación automática de la torre']]});
  checkMemo.sig=sig;checkMemo.issues=issues;checkMemo.tower=tower||null;return issues;
 }
 // Organizar: filas por profundidad (de mayor a menor) con separación de seguridad, dejando libre la esquina de la torre.
 function arrange(){
  // Separación: base (perfil + borde) + margen para soportes. Los soportes de árbol de Orca pueden apoyarse
  // decenas de mm fuera de la huella de la pieza (medido en el G-code real de Starship: hasta 38 mm),
  // así que se busca la mayor separación que quepa, desde la deseada hasta la mínima.
  const B=bed(),list=instanceList();if(!B||!list.length)return false;const ls=state.layoutSettings||null,slots=typeof activeSlotList==='function'?activeSlotList():[],margin=5;
  const brim=ls?.brim?.type!=="no_brim"&&ls?.brim?.width>0?2*ls.brim.width:0,sup=ls?.supports?.enabled?(/tree/i.test(ls.supports.type||'')?30:10):0,base=Math.max(5,(ls?.objectGap||0)+brim),want=base+sup+(state.arrangeExtra||0);
  const height=Math.max(0,...list.map(i=>boundsOf(i)[1][2]).filter(Number.isFinite)),r=slots.length+pendingColors().length>1?towerReserve(ls,height,slots.length+pendingColors().length):null,tp=state.form?.towerPos,obstacle=r?(Array.isArray(tp)?(()=>{const x=clampTowerSpot(tp[0]-r.pad,B[0],r),y=clampTowerSpot(tp[1]-r.padY,B[1],r,1);return [x,y,x+r.extent,y+r.depthExtent]})():[B[0]-margin-r.extent,B[1]-margin-r.depthExtent,B[0]-margin,B[1]-margin]):null;
  const items=list.map(i=>{const b=boundsOf(i);return {i,b,w:b[1][0]-b[0][0],d:b[1][1]-b[0][1]}}).sort((a,b)=>b.d-a.d||b.w-a.w);
  if(items.some(o=>o.w>B[0]-2*margin||o.d>B[1]-2*margin))return false;
  const pack=gap=>{let x=margin,y=margin,row=0;const placed=[];
   for(const o of items){for(let guard=0;guard<1000;guard++){if(x+o.w>B[0]-margin+1e-6){x=margin;y+=row+gap;row=0}if(y+o.d>B[1]-margin+1e-6)return null;if(obstacle&&x<obstacle[2]+gap&&x+o.w>obstacle[0]-gap&&y<obstacle[3]+gap&&y+o.d>obstacle[1]-gap){x=obstacle[2]+gap;continue}break}placed.push([o,x,y]);x+=o.w+gap;row=Math.max(row,o.d)}
   return placed};
  let placed=null,used=base;for(let g=want;g>=base-1e-9;g-=2){placed=pack(g);if(placed){used=g;break}}
  if(!placed)return false;state.arrangeGap=used;
  let dx=0,dy=0;if(!obstacle){const maxX=Math.max(...placed.map(([o,x])=>x+o.w)),maxY=Math.max(...placed.map(([o,,y])=>y+o.d));dx=(B[0]-maxX-margin)/2;dy=(B[1]-maxY-margin)/2}
  for(const [o,px,py] of placed)setEdit(o.i.key,T.translate(o.i.base,edits()[o.i.key],[px+dx-o.b[0][0],py+dy-o.b[0][1],-o.b[0][2]]));
  return true;
 }
 function fitScale(keys){const B=bed(),list=instanceList().filter(i=>keys.includes(i.key));for(const inst of list){const b=boundsOf(inst),z=T.size(b),k=Math.min(1,...[0,1,2].map(a=>((a<2?B[a]:(B[2]||Infinity))*.98)/(z[a]||1)));if(k<1)setEdit(inst.key,T.scaleAbout(inst.base,edits()[inst.key],k,T.center(b)))}dropToBed(list);const b=worldBounds(list.map(i=>i.key)),c=T.center(b);for(const inst of list){const bb=boundsOf(inst);if(outside(bb))setEdit(inst.key,T.translate(inst.base,edits()[inst.key],[B[0]/2-T.center(bb)[0],B[1]/2-T.center(bb)[1],0]))}return c}
 // 028: torre en 3D con su ancho, fondo y alto estimados y una franja por cada color que se purgará en ella.
 /* 050: la caja muestra la base real (con cono, su fondo en la cama), no solo la sección de arriba. */function towerBoxPoints(tw){const x0=tw.x+tw.pad,y0=tw.y+tw.pad,w=tw.bodyW||tw.size?.width||tw.width,d=tw.bodyD||tw.size?.depth||tw.width,h=tw.size?.height||0;return {x0,y0,w,d,h}}
 function drawTowerBox(ctx,c,tw,hot,active){const {x0,y0,w,d,h}=towerBoxPoints(tw),cols=tw.colors?.length?tw.colors:['#9aa4ad'],n=cols.length,P=(x,y,z)=>c.project([x,y,z]);
  const quad=(pts,fill,alpha)=>{ctx.beginPath();pts.forEach((p,i)=>{const q=P(...p);i?ctx.lineTo(q[0],q[1]):ctx.moveTo(q[0],q[1])});ctx.closePath();ctx.globalAlpha=alpha;ctx.fillStyle=fill;ctx.fill();ctx.globalAlpha=1};
  const band=k=>[y0+d*k/n,y0+d*(k+1)/n],sideA=active?.6:.42,topA=active?.85:.7;
  for(const x of [x0,x0+w])for(let k=0;k<n;k++){const [a,b]=band(k);quad([[x,a,0],[x,b,0],[x,b,h],[x,a,h]],cols[k],sideA)}
  quad([[x0,y0,0],[x0+w,y0,0],[x0+w,y0,h],[x0,y0,h]],cols[0],sideA);quad([[x0,y0+d,0],[x0+w,y0+d,0],[x0+w,y0+d,h],[x0,y0+d,h]],cols[n-1],sideA);
  for(let k=0;k<n;k++){const [a,b]=band(k);quad([[x0,a,h],[x0+w,a,h],[x0+w,b,h],[x0,b,h]],cols[k],topA)}
  ctx.strokeStyle='rgba('+hot+',.95)';ctx.lineWidth=active?2:1.3;const E=[[[x0,y0,0],[x0+w,y0,0]],[[x0+w,y0,0],[x0+w,y0+d,0]],[[x0+w,y0+d,0],[x0,y0+d,0]],[[x0,y0+d,0],[x0,y0,0]],[[x0,y0,h],[x0+w,y0,h]],[[x0+w,y0,h],[x0+w,y0+d,h]],[[x0+w,y0+d,h],[x0,y0+d,h]],[[x0,y0+d,h],[x0,y0,h]],[[x0,y0,0],[x0,y0,h]],[[x0+w,y0,0],[x0+w,y0,h]],[[x0+w,y0+d,0],[x0+w,y0+d,h]],[[x0,y0+d,0],[x0,y0+d,h]]];
  ctx.beginPath();for(const [a,b] of E){const p=P(...a),q=P(...b);ctx.moveTo(p[0],p[1]);ctx.lineTo(q[0],q[1])}ctx.stroke()}
 function drawChecks(ctx,c){
  plateIssues();const tw=checkMemo.tower,poly=(pts,fill,stroke,dash)=>{if(!pts.length)return;ctx.beginPath();pts.forEach((p,i)=>{const q=c.project([p[0],p[1],0]);i?ctx.lineTo(q[0],q[1]):ctx.moveTo(q[0],q[1])});ctx.closePath();if(fill){ctx.fillStyle=fill;ctx.fill()}if(stroke){ctx.setLineDash(dash||[]);ctx.strokeStyle=stroke;ctx.lineWidth=1.6;ctx.stroke();ctx.setLineDash([])}};
  if(tw){const r=[[tw.x,tw.y],[tw.x+tw.extent,tw.y],[tw.x+tw.extent,tw.y+(tw.depthExtent||tw.extent)],[tw.x,tw.y+(tw.depthExtent||tw.extent)]],hot=tw.overlap?'255,77,109':'186,140,255',active=hover?.tower||drag?.type==='tower';if(drag?.type==='tower')poly(r,'rgba('+hot+',.10)','rgba('+hot+',.8)',[6,4]);/* 029: la torre se dibuja en la escena 3D con profundidad; aquí solo sin WebGL */if($('#model-preview')?.dataset.renderer!=='webgl-depth')drawTowerBox(ctx,c,tw,hot,active);
   // 028: la leyenda solo aparece al pasar el ratón o al arrastrar (antes estaba fija y molestaba).
   if(active){const q=c.project([tw.x+tw.pad+tw.width/2,tw.y+tw.pad+(tw.size?.depth||tw.width)/2,tw.size?.height||0]);ctx.fillStyle='#e7d9ff';ctx.font='11px system-ui';ctx.textAlign='center';ctx.fillText((tw.manual?'Torre de purga':'Torre de purga (automática)')+(tw.size?` · ${tw.size.width.toFixed(0)}×${tw.size.depth.toFixed(0)}×${tw.size.height.toFixed(0)} mm`:'')+' · arrastra para mover',q[0],q[1]-8);ctx.textAlign='start'}}
  const byKey=new Map(instanceList().map(i=>[i.key,i]));
  for(const issue of checkMemo.issues){if(issue.kind==='collision'||issue.kind==='supports'){for(const k of issue.keys){const i=byKey.get(k);if(i)poly(footprint(i),issue.kind==='collision'?'rgba(255,60,90,.30)':'rgba(255,190,60,.22)',issue.kind==='collision'?'#ff4d6d':'#ffbe3c')}}
   if(issue.kind==='outside'||issue.kind==='size'){for(const k of issue.keys){const i=byKey.get(k);if(i)poly(footprint(i),'rgba(255,60,90,.22)','#ff4d6d',[5,3])}}}
 }
 function worldBounds(keys){const list=instanceList().filter(i=>!keys||keys.includes(i.key));return T.unionBounds(list.map(i=>boundsOf(i)))}

 // ---------- Selección ----------
 function selection(){const valid=new Set(instanceList().map(i=>i.key));state.editSelection=(state.editSelection||[]).filter(k=>valid.has(k));state.objectEditing=state.editSelection[0]||null;return state.editSelection}
 function select(keys,{add=false,toggle=false}={}){let current=add||toggle?[...selection()]:[];for(const k of keys){const at=current.indexOf(k);if(toggle&&at>=0)current.splice(at,1);else if(at<0)current.push(k)}state.editSelection=current;state.objectEditing=current[0]||null;state.objectPanelOpen=current.length>0;state.assignmentOverlay=false;afterSelection()}
 function choosePart(id){state.highlightPart=id;if(['rotate','scale','flatten'].includes(state.gizmo))state.gizmo='move';afterSelection();window.refreshObjectTree?.()}
 function releasePart(){if(!state.highlightPart)return false;state.highlightPart=null;afterSelection();window.refreshObjectTree?.();return true}
 function clearSelection(){state.editSelection=[];state.objectEditing=null;state.objectPanelOpen=false;afterSelection()}
 function selected(){const s=new Set(selection());return instanceList().filter(i=>s.has(i.key))}

 // ---------- Historial (una entrada por gesto/acción) ----------
 const snap=()=>JSON.stringify({e:state.form?.objectEdits||{},c:state.form?.objectCopies||[],t:state.form?.towerPos||null,p:state.form?.partOffsets||null,s:state.form?.shellSplits||null,x:state.form?.objectCuts||null,k:state.form?.objectClones||null,pl:[state.form?.extraPlates||null,state.form?.objectPlates||null],ad:state.form?.addedParts||null,hr:state.form?.heightRanges||null,pt:String(state.plate)});
 function resetHistoryIfProjectChanged(){const p=state.project?.path||null;if(H.project!==p){H.project=p;H.undo=[];H.redo=[];H.pending=null}}
 function begin(label){resetHistoryIfProjectChanged();if(H.pending===null){H.pending=snap();H.pendingLabel=label||''}}
 function commit(){if(H.pending===null)return false;const now=snap(),changed=now!==H.pending;if(changed){H.undo.push({s:H.pending,label:H.pendingLabel});if(H.undo.length>200)H.undo.shift();H.redo.length=0}H.pending=null;updateHistoryButtons();return changed}
 function restore(s){const v=JSON.parse(s);state.form.objectEdits=v.e;state.form.objectCopies=v.c;if(v.pt===undefined||v.pt===String(state.plate))state.form.towerPos=v.t||null;else state.form.towerPosByPlate={...(state.form.towerPosByPlate||{}),[v.pt]:v.t||null};state.form.partOffsets=v.p||null;const ss=JSON.stringify([state.form.shellSplits||null,state.form.objectClones||null,state.form.extraPlates||null,state.form.objectPlates||null,state.form.objectCuts||null]);state.form.shellSplits=v.s||null;state.form.objectCuts=v.x||null;state.form.objectClones=v.k||null;state.form.extraPlates=v.pl?.[0]||null;state.form.objectPlates=v.pl?.[1]||null;const ad0=JSON.stringify(state.form.addedParts||null);state.form.addedParts=v.ad||null;state.form.heightRanges=v.hr||null;memo.bounds.clear();checkMemo.sig=null;if(ad0!==JSON.stringify(v.ad||null))window.ImaquinaAnadir?.renderPanel();if(ss!==JSON.stringify([v.s||null,v.k||null,v.pl?.[0]||null,v.pl?.[1]||null,v.x||null])||ad0!==JSON.stringify(v.ad||null)){window.syncSplitGeometry?.();if(!(window.imaquinaPlates?.list?.()||[]).some(p=>p.id===String(state.plate)))window.imaquinaPlates?.choose?.((window.imaquinaPlates.list()[0]||{}).id||'1');if(typeof render==='function')setTimeout(render,0)}}
 function undo(){resetHistoryIfProjectChanged();commit();const item=H.undo.pop();if(!item)return false;H.redo.push({s:snap(),label:item.label});restore(item.s);edited(true);return true}
 function redo(){resetHistoryIfProjectChanged();const item=H.redo.pop();if(!item)return false;H.undo.push({s:snap(),label:item.label});restore(item.s);edited(true);return true}
 function historyState(){return {undo:H.undo.length,redo:H.redo.length,pending:H.pending!==null,labels:H.undo.map(i=>i.label)}}

 // ---------- Escritura de transformaciones ----------
 function setEdit(key,edit){state.form.objectEdits??={};const keep=state.form.objectEdits[key]||{};state.form.objectEdits[key]={...keep,position:edit.position.map(T.clean),rotation:edit.rotation.map(T.clean),scale:edit.scale.map(v=>T.clean(T.snapScale(v)))}}
 function current(inst){return T.resolved(inst.base,edits()[inst.key])}
 // Tras editar: el laminado anterior deja de corresponder (invalida y exige volver a laminar).
 function edited(structural){selection();invalidateObjectPreview();if(structural)render();else{syncFields();drawPreview()}}
 function dropToBed(list,{onlyAbove=false}={}){for(const inst of list){const b=boundsOf(inst);if(!Number.isFinite(b[0][2]))continue;if(onlyAbove&&b[0][2]<=0)continue;if(Math.abs(b[0][2])>1e-9)setEdit(inst.key,T.translate(inst.base,edits()[inst.key],[0,0,-b[0][2]]))}}
 function translateSelection(delta,list=selected()){for(const inst of list)setEdit(inst.key,T.translate(inst.base,edits()[inst.key],delta))}
 function rotateSelection(R,pivot,list=selected()){for(const inst of list)setEdit(inst.key,T.rotateAbout(inst.base,edits()[inst.key],R,pivot))}

 // ---------- Acciones (botones y atajos) ----------
 function action(name,arg){
  const list=selected();if(!state.form)return;
  if(name==='clear'&&state.highlightPart){H.pending=null;releasePart();return}
  if(name==='delete'&&activePart()){const ap=activePart();if(ap.part.added&&window.ImaquinaAnadir?.remove(ap.part.added)){state.highlightPart=null;afterSelection();window.refreshObjectTree?.()}else toast('Esta parte viene del archivo: no se borra así. Pulsa Esc para volver a todo el objeto.');return}  // 064
  if(name==='properties'){if(!list.length){toast('Selecciona una pieza para ver y editar sus valores X, Y, Z');return}state.objectPanelOpen=true;state.objectPanelCollapsed=false;afterSelection();return}
  if(name==='clear'){clearSelection();return}
  const needs=['delete','drop','center','duplicate','clone','reset','rotate-left','rotate-right','nudge','remove-instance','rot90'];if(needs.includes(name)&&!list.length){toast('Selecciona una pieza haciendo clic sobre ella en la cama');return}
  // 030: «＋ Placa» en la barra: placa nueva; con selección, la selección pasa a ella (un solo paso de deshacer)
  if(name==='add-plate'){if(list.length&&!list.some(i=>i.copy||copies().some(c=>c.source===i.key))){begin('add-plate');const id=window.imaquinaPlates?.add?.(false);if(!id){H.pending=null;return}action('move-to-plate',id)}else{if(list.length)toast('Las instancias se quedan con su original: se añadió una placa vacía');window.imaquinaPlates?.add?.()}return}
  if(name==='undo'){if(!undo())toast('No hay cambios para deshacer');return}
  if(name==='redo'){if(!redo())toast('No hay cambios para rehacer');return}
  begin(name);
  if(name==='delete'){let unclone=false;for(const inst of list){const kc=(state.form.objectClones||[]).find(c=>c.source+'#'+c.id===inst.key);if(kc&&!inst.copy&&!(state.form.objectClones||[]).some(c=>c.source===inst.key)&&!copies().some(c=>c.source===inst.key)){state.form.objectClones=state.form.objectClones.filter(c=>c!==kc);delete state.form.objectEdits?.[inst.key];unclone=true}else if(inst.copy)state.form.objectCopies=state.form.objectCopies.filter(c=>c!==inst.copy);else state.form.objectEdits[inst.key]={...(state.form.objectEdits?.[inst.key]||{}),deleted:true}}if(state.form.objectEdits)for(const inst of list)if(inst.copy)delete state.form.objectEdits[inst.key];if(unclone){window.syncSplitGeometry?.();memo.bounds.clear();checkMemo.sig=null}clearSelection()}
  else if(name==='drop')dropToBed(list);
  else if(name==='center'){const b=worldBounds(list.map(i=>i.key)),B=bed(),c=T.center(b);translateSelection([B[0]/2-c[0],B[1]/2-c[1],0],list)}
  else if(name==='reset'){for(const inst of list){const keep=state.form.objectEdits?.[inst.key]||{};state.form.objectEdits[inst.key]={...(keep.deleted?{deleted:true}:{})};if(inst.copy){const src=bases().get(inst.source),b0=T.boundsOf(src.printable.map(p=>p.positions),T.objectMatrix(src,{}));setEdit(inst.key,T.translate(src,{},[T.size(b0)[0]+5,0,0]))}else if((state.form.objectClones||[]).some(c=>c.source+'#'+c.id===inst.key)){const b0=T.boundsOf(inst.base.printable.map(p=>p.positions),T.objectMatrix(inst.base,{}));setEdit(inst.key,T.translate(inst.base,{},[T.size(b0)[0]+5,0,0]))}else delete state.form.objectEdits[inst.key]}}
  else if(name==='duplicate'||name==='clone'){
   // 056: «Clonar» = varias copias independientes de una vez (pide cuántas) y después acomoda la placa, como Orca.
   const times=name==='clone'?Math.max(1,Math.min(100,Math.round(Number(arg)||1))):1;
   // 029: «Duplicar» crea un objeto independiente (como «Clonar» en Orca): sus partes son propias, con colores, slots y
   // pintura que se pueden cambiar sin afectar al original. «Añadir instancia» sigue creando copias que lo comparten.
   const f=state.form,created=[],plan=[];f.objectClones=[...(f.objectClones||[])];let n=f.objectClones.reduce((m,c)=>Math.max(m,Number(c.id.slice(1))||0),0);
   for(let t=1;t<=times;t++)for(const inst of list){n++;const id='k'+n,src=inst.copy?inst.source:inst.key,nk=src+'#'+id,width=T.size(boundsOf(inst))[0];f.objectClones.push({id,source:src});plan.push([nk,T.translate(inst.base,edits()[inst.key],[(width+5)*t,0,0])])}
   window.syncSplitGeometry?.();memo.bounds.clear();checkMemo.sig=null;
   for(const [nk,ed] of plan){for(const p of state.geometry.parts.filter(q=>String(q.instanceKey||q.group||q.id)===nk&&q.cloneOf)){const o=p.cloneOf;if(f.mapping?.[o]!=null)f.mapping[p.id]=f.mapping[o];if(f.colorChoice)for(const [k,v] of Object.entries(f.colorChoice)){const [a,z]=k.split('/');if(a===o)f.colorChoice[p.id+(z!==undefined?'/'+z:'')]=v}if(f.paintMapping?.[o])f.paintMapping[p.id]={...f.paintMapping[o]};const off=f.partOffsets?.[o];if(off)f.partOffsets={...f.partOffsets,[p.id]:off.slice()}}setEdit(nk,ed);created.push(nk)}
   window.refreshColorRows?.();state.editSelection=created;state.objectEditing=created[0];state.objectPanelOpen=true
   if(name==='clone'){memo.bounds.clear();checkMemo.sig=null;if(!arrange())toast(`Se crearon ${created.length} copias, pero no caben todas en la cama con separación: reduce el número o pásalas a otra placa.`,{level:'warning'})}}
  else if(name==='move-to-plate'){const f=state.form,target=String(arg||'');if(!(window.imaquinaPlates?.list?.()||[]).some(p=>p.id===target)||target===String(state.plate)){H.pending=null;return}
   if(list.some(i=>i.copy||copies().some(c=>c.source===i.key))){H.pending=null;toast('Las instancias (copias) se quedan con su original: quítalas primero o usa «Duplicar» para crear objetos independientes');return}
   // 029: el objeto conserva su sitio en la cama al cambiar de placa (su posición pasa a ser explícita).
   movePlate(list,target)}
  else if(name==='add-instance'){const created=[];state.form.objectCopies??=[];let n=state.form.objectCopies.reduce((m,c)=>Math.max(m,Number(c.id.slice(1))||0),0);
   for(const inst of list){n++;const id='c'+n,key=inst.source+SEP+id,b=boundsOf(inst),width=T.size(b)[0];state.form.objectCopies.push({id,source:inst.source,plate:String(state.plate||'1')});setEdit(key,T.translate(inst.base,edits()[inst.key],[width+5,0,0]));created.push(key)}
   state.editSelection=created;state.objectEditing=created[0];state.objectPanelOpen=true}
  else if(name==='remove-instance'){const src=list[0].source,own=(state.form.objectCopies||[]).filter(c=>c.source===src);if(!own.length){toast('Este objeto no tiene copias que quitar');H.pending=null;return}const last=own[own.length-1];state.form.objectCopies=state.form.objectCopies.filter(c=>c!==last);delete state.form.objectEdits?.[src+SEP+last.id]}
  else if(name==='rotate-left'||name==='rotate-right'){const pivot=T.center(worldBounds(list.map(i=>i.key)));rotateSelection(T.axisAngle([0,0,1],name==='rotate-left'?45:-45),pivot,list);dropToBed(list)}
  else if(name==='nudge'){const ap=activePart();if(ap){const l=worldToLocal(ap.inst,arg),o=offsetOf(ap.part.id)||[0,0,0];setPartOffset(ap.part.id,o.map((v,i)=>v+l[i]))}else translateSelection(arg,list)}
  else if(name==='cut'){const inst=list[0];
   // 048: «Cortar» con un plano horizontal a la altura elegida (desde la cama). Misma cuenta en web/corte.js (vista) y corte.py (laminado).
   if(list.length!==1||inst.copy){H.pending=null;toast('Selecciona un solo objeto (no una copia) para cortarlo');return}
   if(copies().some(c=>c.source===inst.key)||(state.form.objectClones||[]).some(c=>c.source===inst.key)){H.pending=null;toast('Elimina primero las copias y duplicados de este objeto para cortarlo');return}
   if(hasOffsets(inst)){H.pending=null;toast('Vuelve a su sitio las partes movidas por separado de este objeto antes de cortarlo');return}
   const b=boundsOf(inst),z=cutHeight(inst);if(!(z>b[0][2]+.05&&z<b[1][2]-.05)){H.pending=null;toast('Elige una altura de corte dentro de la pieza');return}
   const Mi=invert(matrixOf(inst)),P=(x,y,zz)=>T.transformPoint(Mi,[x,y,zz]),cx=(b[0][0]+b[1][0])/2,cy=(b[0][1]+b[1][1])/2,o=P(cx,cy,z),ux=P(cx+1,cy,z).map((v,i)=>v-o[i]),uy=P(cx,cy+1,z).map((v,i)=>v-o[i]);
   let n=[ux[1]*uy[2]-ux[2]*uy[1],ux[2]*uy[0]-ux[0]*uy[2],ux[0]*uy[1]-ux[1]*uy[0]];const ln=Math.hypot(...n);if(!(ln>1e-12)){H.pending=null;toast('No se pudo calcular el plano de corte');return}n=n.map(v=>Math.round(v/ln*1e9)/1e9);
   // La inversa de objectMatrix (que ya incluye la escala de placa) lleva el plano a las coordenadas de la malla original.
   const origin=o.map(v=>Math.round(v*1e6)/1e6),normal=n;
   const f=state.form,keep=state.cutKeep||'both',id='x'+((f.objectCuts||[]).reduce((m,c)=>Math.max(m,Number(c.id.slice(1))||0),0)+1),nk=inst.key+'#'+id,before=inst.base.anchor.slice(),e=edits()[inst.key],oldIds=inst.base.printable.map(p=>p.id);
   f.objectCuts=[...(f.objectCuts||[]),{id,key:inst.key,origin,normal,keep}];
   // La parte de arriba va a la misma placa que el objeto; con «solo la de arriba» el objeto original deja de existir: sin edición ni placa propias.
   if(f.objectPlates?.[inst.key]!=null)f.objectPlates={...f.objectPlates,[nk]:f.objectPlates[inst.key]};window.syncSplitGeometry?.();memo.bounds.clear();checkMemo.sig=null;
   for(const p of state.geometry.parts.filter(q=>oldIds.includes(q.cutOf))){const o2=p.cutOf;if(f.mapping?.[o2]!=null)f.mapping[p.id]=f.mapping[o2];if(f.colorChoice)for(const [k,v] of Object.entries(f.colorChoice)){const [a,zz]=k.split('/');if(a===o2)f.colorChoice[p.id+(zz!==undefined?'/'+zz:'')]=v}if(f.paintMapping?.[o2])f.paintMapping[p.id]={...f.paintMapping[o2]}}
   const fresh=[inst.key,nk].filter(k=>bases().has(k));
   if(e){const R=T.rotationMatrix(e.rotation||[0,0,0]),S=e.scale||[1,1,1];for(const k of fresh){const d=bases().get(k).anchor.map((v,i)=>v-before[i]),Ld=[0,1,2].map(i=>R[i][0]*S[0]*d[0]+R[i][1]*S[1]*d[1]+R[i][2]*S[2]*d[2]);setEdit(k,{position:(e.position||inst.base.position).map((v,i)=>v+Ld[i]),rotation:(e.rotation||[0,0,0]).slice(),scale:S.slice()})}}
   // Sin transformación propia cada mitad ya queda donde estaba (posición por defecto = su ancla + el centrado de la placa).
   if(keep==='upper'){if(f.objectEdits&&inst.key in f.objectEdits){f.objectEdits={...f.objectEdits};delete f.objectEdits[inst.key]}if(f.objectPlates&&inst.key in f.objectPlates){f.objectPlates={...f.objectPlates};delete f.objectPlates[inst.key]}memo.bounds.clear()}
   const top=instanceList().find(i=>i.key===nk);
   if(top&&state.cutFlip!==false){const tb=boundsOf(top);setEdit(nk,T.rotateAbout(top.base,edits()[nk],T.axisAngle([1,0,0],180),T.center(tb)));dropToBed([top])}
   if(top&&keep==='both'){const lb=boundsOf(instanceList().find(i=>i.key===inst.key)),tb=boundsOf(top),dx=lb[1][0]+8-tb[0][0];setEdit(nk,T.translate(top.base,edits()[nk],[dx,0,0]))}
   state.highlightPart=null;state.gizmo='select';state.editSelection=fresh.filter(k=>instanceList().some(i=>i.key===k));window.refreshColorRows?.();
   }
  else if(name==='split'){const inst=list[0];if(list.length!==1||inst.copy){H.pending=null;toast('Selecciona un solo objeto (no una copia) para separarlo');return}
   const targets=inst.base.printable.filter(p=>(window.imaquinaBodies?.(p)||0)>1);if(!targets.length){H.pending=null;toast('«'+inst.base.name+'» no tiene cuerpos sueltos que separar: ya es una sola malla continua. Para mover sus partes por separado, elige la parte y arrástrala.');return}
   if(copies().some(c=>c.source===inst.key)||(state.form.objectClones||[]).some(c=>c.source===inst.key)){H.pending=null;toast('Elimina primero las copias y duplicados de este objeto para separarlo');return}
   const before=bases().get(inst.key).anchor.slice(),e=edits()[inst.key],f=state.form;f.shellSplits={...(f.shellSplits||{})};for(const p of targets)f.shellSplits[p.id]=arg==='parts'?'parts':'objects';
   window.syncSplitGeometry?.();memo.bounds.clear();checkMemo.sig=null;
   for(const p of targets)for(const sub of state.geometry.parts.filter(q=>q.splitOf===p.id)){if(f.mapping?.[p.id]!=null)f.mapping[sub.id]=f.mapping[p.id];if(f.colorChoice)for(const [k,v] of Object.entries(f.colorChoice)){const [a,z]=k.split('/');if(a===p.id)f.colorChoice[sub.id+(z!==undefined?'/'+z:'')]=v}if(f.paintMapping?.[p.id])f.paintMapping[sub.id]={...f.paintMapping[p.id]};const o=f.partOffsets?.[p.id];if(o){f.partOffsets={...f.partOffsets,[sub.id]:o.slice()}}}
   const fresh=[...bases().keys()].filter(k=>k===inst.key||k.startsWith(inst.key+'#s'));
   // Cada cuerpo queda donde estaba: posición nueva = anterior + L·(ancla nueva − ancla anterior).
   if(e){const R=T.rotationMatrix(e.rotation||[0,0,0]),S=e.scale||[1,1,1];for(const k of fresh){const d=bases().get(k).anchor.map((v,i)=>v-before[i]),Ld=[0,1,2].map(i=>R[i][0]*S[0]*d[0]+R[i][1]*S[1]*d[1]+R[i][2]*S[2]*d[2]);setEdit(k,{position:(e.position||bases().get(inst.key).position).map((v,i)=>v+Ld[i]),rotation:(e.rotation||[0,0,0]).slice(),scale:S.slice()})}}
   state.highlightPart=null;state.editSelection=arg==='parts'?[inst.key]:fresh;if(arg==='parts')window.setObjectTree?.(true);}
  else if(name==='part-reset'){const ap=activePart();if(!ap){H.pending=null;return}setPartOffset(ap.part.id,[0,0,0])}
  else if(name==='rot90'){const pivot=T.center(worldBounds(list.map(i=>i.key)));rotateSelection(T.axisAngle(AXES[arg]||AXES[2],90),pivot,list);dropToBed(list)}
  else if(name==='arrange'){if(!arrange()){H.pending=null;toast('No caben todas las piezas en la cama con separación de seguridad. Reduce su tamaño o elimina copias.',{level:'error'});return}}
  else if(name==='fit-scale'){fitScale(arg&&arg.length?arg:list.map(i=>i.key))}
  else if(name==='tower-auto'){if(!state.form.towerPos){H.pending=null;toast('La torre ya está en colocación automática');return}begin('tower');state.form.towerPos=null;checkMemo.sig=null;state.form.reviewed=false}
  else if(name==='select-all'){H.pending=null;select(instanceList().map(i=>i.key));return}
  commit();edited(['delete','duplicate','clone','add-instance','remove-instance','reset','cut'].includes(name));
 }

 // ---------- Vistas de cámara (Orca: Ctrl+0..6) ----------
 const VIEWS={iso:[.5,.65],top:[0,Math.PI/2],bottom:[0,-Math.PI/2],front:[0,0],rear:[Math.PI,0],left:[Math.PI/2,0],right:[-Math.PI/2,0]};
 function view(name){const v=VIEWS[name];if(!v)return;state.angle=v[0];state.tilt=v[1];state.zoom=1;state.pan=[0,0];state.fitBed=true;state.cameraView=name;drawPreview()}
 function frameBounds(b){const canvas=$('#model-preview'),g=viewGeometry();if(!canvas||!g||!T.finiteBounds(b))return;const cam=window.ImaquinaModelViewer.camera(canvas,g,{yaw:state.angle,tilt:state.tilt,zoom:1,pan:[0,0],fitBed:true}),pts=[];for(const x of [b[0][0],b[1][0]])for(const y of [b[0][1],b[1][1]])for(const z of [b[0][2],b[1][2]])pts.push(cam.project([x,y,z]));
  const minX=Math.min(...pts.map(p=>p[0])),maxX=Math.max(...pts.map(p=>p[0])),minY=Math.min(...pts.map(p=>p[1])),maxY=Math.max(...pts.map(p=>p[1])),w=cam.width,h=cam.height,zoom=Math.max(.08,Math.min(25,Math.min(w*.8/Math.max(1,maxX-minX),h*.8/Math.max(1,maxY-minY))));
  const cx=(minX+maxX)/2-w/2,cy=(minY+maxY)/2-h/2;state.zoom=zoom;state.pan=[-2*cx*zoom/w,2*cy*zoom/h];drawPreview()}
 // 029: piezas pequeñas en una cama grande se pierden: al abrir el proyecto se encuadran (con la torre) si ocupan menos
 // de un tercio de la cama. «Restablecer vista» vuelve a mostrar la cama completa.
 function autoFrame(){const B=bed(),all=instanceList();if(!B||!all.length)return false;let b=worldBounds(null);if(!T.finiteBounds(b))return false;const tb=towerBox();if(tb)b=[[Math.min(b[0][0],tb.x0),Math.min(b[0][1],tb.y0),0],[Math.max(b[1][0],tb.x0+tb.w),Math.max(b[1][1],tb.y0+tb.d),Math.max(b[1][2],tb.h)]];const z=T.size(b);if(Math.max(z[0],z[1])>=Math.max(B[0],B[1])/3)return false;const m=Math.max(z[0],z[1])*.35+8;frameBounds([[b[0][0]-m,b[0][1]-m,0],[b[1][0]+m,b[1][1]+m,b[1][2]]]);return true}
 function fitSelection(){const keys=selection();frameBounds(worldBounds(keys.length?keys:null))}
 function zoomAt(canvas,clientX,clientY,factor){const rect=canvas.getBoundingClientRect(),w=rect.width,h=rect.height,X=clientX-rect.left,Y=clientY-rect.top,z0=state.zoom,z1=Math.max(.08,Math.min(25,z0*factor)),px=(state.pan[0]||0)*w/2,py=(state.pan[1]||0)*h/2,X0=(X-w/2-px)/z0,Y0=(h/2-Y-py)/z0;state.zoom=z1;state.pan=[(X-w/2-X0*z1)*2/w,(h/2-Y-Y0*z1)*2/h]}

 // ---------- Manipuladores ----------
 function cam(){const canvas=$('#model-preview'),g=viewGeometry();return canvas&&g?window.ImaquinaModelViewer.camera(canvas,g,{yaw:state.angle,tilt:state.tilt,zoom:state.zoom,pan:state.pan,fitBed:state.fitBed}):null}
 function gizmoFrame(c){const list=selected();if(!list.length||state.view!=='model')return null;const ap=activePart();if(ap){const b=partBounds(ap.inst,ap.part),center=T.center(b),len=Math.max(14,96/c.pixelsPerMm);return {list,b,center,len,part:ap}}const b=worldBounds(list.map(i=>i.key)),center=T.center(b),len=Math.max(14,96/c.pixelsPerMm);return {list,b,center,len}}
 function screenDist(p,a,b){const dx=b[0]-a[0],dy=b[1]-a[1],L=dx*dx+dy*dy||1,t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/L));return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)}
 function ring(c,f,axis){const u=AXES[(axis+1)%3],v=AXES[(axis+2)%3],pts=[];for(let i=0;i<=72;i++){const a=i/72*Math.PI*2;pts.push(c.project(f.center.map((x,k)=>x+(Math.cos(a)*u[k]+Math.sin(a)*v[k])*f.len)))}return pts}
 function scaleHandles(c,f){
  if(f.list.length===1){const inst=f.list[0],e=current(inst),R=T.rotationMatrix(e.rotation),box=localBox(inst),half=T.size(box).map((v,k)=>v*e.scale[k]/2),hs=[];for(let k=0;k<3;k++)for(const s of [1,-1]){const dir=[R[0][k],R[1][k],R[2][k]],p=f.center.map((x,i)=>x+dir[i]*(half[k]+6/c.pixelsPerMm)*s);hs.push({kind:'axis',axis:k,sign:s,dir,world:p,screen:c.project(p)})}const corner=f.center.map((x,i)=>x+[R[i][0]*half[0]+R[i][1]*half[1]+R[i][2]*half[2]][0]);hs.push({kind:'uniform',world:corner,screen:c.project(corner)});return hs}
  const b=f.b,corner=[b[1][0],b[1][1],b[1][2]];return [{kind:'uniform',world:corner,screen:c.project(corner)}];
 }
 function hitGizmo(clientX,clientY){
  const c=cam();if(!c)return null;const f=gizmoFrame(c);if(!f)return null;const p=[clientX-c.rect.left,clientY-c.rect.top],o=c.project(f.center),mode=state.gizmo;
  if(mode==='move'){let best=null;for(let k=0;k<3;k++){const e=c.project(f.center.map((x,i)=>x+AXES[k][i]*f.len)),d=screenDist(p,o,e);if(d<9&&(!best||d<best.d))best={type:'move-axis',axis:k,d}}const quad=planeQuad(c,f);if(inside(p,quad))return {type:'move-plane'};return best}
  if(mode==='rotate'){let best=null;for(let k=0;k<3;k++){const pts=ring(c,f,k);for(let i=1;i<pts.length;i++){const d=screenDist(p,pts[i-1],pts[i]);if(d<8&&(!best||d<best.d))best={type:'rotate',axis:k,d}}}return best}
  if(mode==='scale'){for(const h of scaleHandles(c,f))if(Math.hypot(p[0]-h.screen[0],p[1]-h.screen[1])<10)return {type:'scale',handle:h};return null}
  return null;
 }
 function planeQuad(c,f){const a=.3*f.len,b=.55*f.len;return [[a,a],[b,a],[b,b],[a,b]].map(([x,y])=>c.project([f.center[0]+x,f.center[1]+y,f.center[2]]))}
 function inside(p,poly){let r=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const a=poly[i],b=poly[j];if((a[1]>p[1])!==(b[1]>p[1])&&p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0])r=!r}return r}
 function drawOverlay(){
  overlayFrame=0;const canvas=$('#model-preview'),overlay=ensureOverlay();if(!overlay||!canvas)return;const dpr=Math.min(window.devicePixelRatio||1,2),w=canvas.clientWidth,h=canvas.clientHeight;/* 053: la capa de la selección se pone exactamente sobre el visor (en el Laminador el visor va junto a la barra de herramientas); si cubría todo el contenedor, el dibujo quedaba estirado y corrido */Object.assign(overlay.style,{inset:'auto',left:canvas.offsetLeft+'px',top:canvas.offsetTop+'px',width:w+'px',height:h+'px'});overlay.width=Math.round(w*dpr);overlay.height=Math.round(h*dpr);const ctx=overlay.getContext('2d');ctx.setTransform(dpr,0,0,dpr,0,0);ctx.clearRect(0,0,w,h);
  overlay.dataset.gizmo=state.gizmo||'select';overlay.dataset.selection=String(selection().length);if(state.view!=='model'||!state.geometry)return;const c=cam();if(!c)return;
  if(drag?.type==='marquee'){ctx.strokeStyle='#4aa3ff';ctx.fillStyle='rgba(74,163,255,.12)';ctx.lineWidth=1;const r=drag.rect;ctx.fillRect(r[0],r[1],r[2]-r[0],r[3]-r[1]);ctx.strokeRect(r[0],r[1],r[2]-r[0],r[3]-r[1])}
  drawChecks(ctx,c);
  if(state.gizmo==='cut'&&selected().length===1){const inst=selected()[0],b=boundsOf(inst),z=cutHeight(inst),m=4,q=[[b[0][0]-m,b[0][1]-m],[b[1][0]+m,b[0][1]-m],[b[1][0]+m,b[1][1]+m],[b[0][0]-m,b[1][1]+m]].map(([x,y])=>c.project([x,y,z]));
   ctx.fillStyle='rgba(229,25,130,.28)';ctx.strokeStyle='#ff5fae';ctx.lineWidth=2;ctx.beginPath();q.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();ctx.fill();ctx.stroke();const t=q[1];ctx.font='600 12px Segoe UI,system-ui,sans-serif';ctx.fillStyle='#fff';ctx.fillText('✂ '+z.toFixed(1)+' mm',t[0]+8,t[1]);return}
  const f=gizmoFrame(c);if(!f)return;
  // Caja de selección con esquinas (como Orca) en coordenadas de cama.
  const b=f.b,corners=[];for(const x of [0,1])for(const y of [0,1])for(const z of [0,1])corners.push(c.project([b[x][0],b[y][1],b[z][2]]));ctx.strokeStyle='rgba(255,196,80,.95)';ctx.lineWidth=1.4;const edges=[[0,1],[2,3],[4,5],[6,7],[0,2],[1,3],[4,6],[5,7],[0,4],[1,5],[2,6],[3,7]];for(const [i,j] of edges){const a=corners[i],q=corners[j];ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(a[0]+(q[0]-a[0])*.22,a[1]+(q[1]-a[1])*.22);ctx.moveTo(q[0],q[1]);ctx.lineTo(q[0]+(a[0]-q[0])*.22,q[1]+(a[1]-q[1])*.22);ctx.stroke()}
  const o=c.project(f.center),active=drag?.gizmo||hover?.gizmo;
  if(state.gizmo==='move'){for(let k=0;k<3;k++){const e=c.project(f.center.map((x,i)=>x+AXES[k][i]*f.len)),hot=active?.type==='move-axis'&&active.axis===k;ctx.strokeStyle=hot?'#fff':AXIS_COLORS[k];ctx.lineWidth=hot?5:3.5;ctx.beginPath();ctx.moveTo(o[0],o[1]);ctx.lineTo(e[0],e[1]);ctx.stroke();const ang=Math.atan2(e[1]-o[1],e[0]-o[0]);ctx.fillStyle=ctx.strokeStyle;ctx.beginPath();ctx.moveTo(e[0]+Math.cos(ang)*12,e[1]+Math.sin(ang)*12);ctx.lineTo(e[0]+Math.cos(ang+2.5)*9,e[1]+Math.sin(ang+2.5)*9);ctx.lineTo(e[0]+Math.cos(ang-2.5)*9,e[1]+Math.sin(ang-2.5)*9);ctx.fill();ctx.font='bold 12px system-ui';ctx.fillText('XYZ'[k],e[0]+Math.cos(ang)*18-4,e[1]+Math.sin(ang)*18+4)}
   const quad=planeQuad(c,f);ctx.fillStyle=active?.type==='move-plane'?'rgba(255,255,255,.55)':'rgba(255,214,90,.35)';ctx.beginPath();quad.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.closePath();ctx.fill()}
  if(state.gizmo==='rotate'){for(let k=0;k<3;k++){const pts=ring(c,f,k),hot=active?.type==='rotate'&&active.axis===k;ctx.strokeStyle=hot?'#fff':AXIS_COLORS[k];ctx.lineWidth=hot?4.5:3;ctx.beginPath();pts.forEach((p,i)=>i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1]));ctx.stroke()}if(drag?.type==='rotate'){ctx.fillStyle='#fff';ctx.font='bold 13px system-ui';ctx.fillText((drag.angle>=0?'+':'')+drag.angle.toFixed(1)+'°',o[0]+12,o[1]-12)}}
  if(state.gizmo==='scale'){for(const hd of scaleHandles(c,f)){const hot=active?.type==='scale'&&active.handle.kind===hd.kind&&active.handle.axis===hd.axis&&active.handle.sign===hd.sign;ctx.fillStyle=hot?'#fff':hd.kind==='uniform'?'#ffd34d':AXIS_COLORS[hd.axis];ctx.strokeStyle='#111';ctx.lineWidth=1;ctx.beginPath();ctx.rect(hd.screen[0]-6,hd.screen[1]-6,12,12);ctx.fill();ctx.stroke()}if(drag?.type==='scale'){ctx.fillStyle='#fff';ctx.font='bold 13px system-ui';ctx.fillText(drag.factors.map(v=>(v*100).toFixed(1)+'%').join(' · '),o[0]+12,o[1]-12)}}
  if(state.gizmo==='flatten'){ctx.fillStyle='rgba(15,20,26,.82)';ctx.fillRect(12,h-74,360,30);ctx.fillStyle='#ffd34d';ctx.font='13px system-ui';ctx.fillText('Apoyar cara: haz clic en la cara que debe quedar sobre la cama',22,h-54)}
 }
 function scheduleOverlay(){if(!overlayFrame)overlayFrame=requestAnimationFrame(drawOverlay)}
 function ensureOverlay(){const canvas=$('#model-preview');if(!canvas)return null;let o=$('#editor-overlay');if(!o){o=document.createElement('canvas');o.id='editor-overlay';o.setAttribute('aria-hidden','true');canvas.after(o)}return o}

 // ---------- Puntero ----------
 function pointerDown(e,canvas){state.autoFrameLive=null;
  if(state.view!=='model'||!state.geometry||!bed())return false;closeContextMenu();const pan=e.button===1||e.button===2;if(pan){drag={type:'pan',x:e.clientX,y:e.clientY,start:[e.clientX,e.clientY],button:e.button};return true}
  if(e.button!==0)return false;canvas.focus?.({preventScroll:true});
  const gizmo=hitGizmo(e.clientX,e.clientY);
  if(gizmo){const c=cam(),f=gizmoFrame(c);if(f?.part){if(!gizmo.type.startsWith('move')){toast('Con una parte elegida solo se puede mover. Pulsa Esc para volver a todo el objeto.');return true}begin('part');drag={type:'part-move',gizmo,start:[e.clientX,e.clientY],inst:f.part.inst,part:f.part.part,startOffset:(offsetOf(f.part.part.id)||[0,0,0]).slice(),center:f.center,axis:gizmo.axis,plane:f.center[2],moved:false};return true}begin(gizmo.type);drag={type:gizmo.type.startsWith('move')?'move':gizmo.type,gizmo,start:[e.clientX,e.clientY],startEdits:Object.fromEntries(f.list.map(i=>[i.key,current(i)])),list:f.list,center:f.center,axis:gizmo.axis,angle:0,factors:[1,1,1],moved:false};if(gizmo.type==='rotate'){const hit=planeHit(c,e.clientX,e.clientY,f.center,AXES[gizmo.axis]);drag.v0=hit?hit.map((v,i)=>v-f.center[i]):null;drag.last=[e.clientX,e.clientY]}return true}
  if(e.shiftKey){drag={type:'marquee',start:[e.clientX,e.clientY],rect:[0,0,0,0],add:e.ctrlKey||e.metaKey};return true}
  const hit=window.ImaquinaModelViewer.pickGPU(canvas,e.clientX,e.clientY,{instances:[...scene(),...neighbors().flatMap(n=>n.instances)],auxiliary:true});
  {const other=neighborHit(hit?.instance);if(other){drag={type:'orbit',x:e.clientX,y:e.clientY,start:[e.clientX,e.clientY],pickPlate:other.plate,pick:other.key,pivot:orbitPivot()};return true}}
  {const ap=activePart();if(ap&&hit?.instance===ap.inst.key&&hit.part===ap.part.id&&!(e.ctrlKey||e.metaKey)&&state.gizmo!=='flatten'){const b=partBounds(ap.inst,ap.part);begin('part');drag={type:'part-move',free:true,start:[e.clientX,e.clientY],inst:ap.inst,part:ap.part,startOffset:(offsetOf(ap.part.id)||[0,0,0]).slice(),center:T.center(b),moved:false};return true}}
  // 064: un clic sobre un negativo, modificador o parte añadida la elige directamente (y se puede arrastrar sin soltar).
  {const inst=hit?.instance&&hit.part?instanceList().find(i=>i.key===hit.instance):null,P=inst?.base.parts.find(p=>p.id===hit.part);if(P&&!inst.copy&&((P.role&&P.role!=='normal_part')||P.added)&&!(e.ctrlKey||e.metaKey)&&state.gizmo!=='flatten'){if(!(selection().length===1&&selection()[0]===inst.key))select([inst.key]);choosePart(P.id);const b=partBounds(inst,P);begin('part');drag={type:'part-move',free:true,start:[e.clientX,e.clientY],inst,part:P,startOffset:(offsetOf(P.id)||[0,0,0]).slice(),center:T.center(b),moved:false};return true}}
  if(!hit?.instance&&state.gizmo!=='flatten'){const p=towerAt(e.clientX,e.clientY);if(p){const tw=checkMemo.tower;begin('tower');drag={type:'tower',start:[e.clientX,e.clientY],from:p,orig:[tw.x,tw.y],moved:false};canvas.style.cursor='grabbing';return true}}
  if(state.gizmo==='flatten'){drag={type:'click-flatten',start:[e.clientX,e.clientY],hit};return true}
  if(hit?.instance){const sel=selection();if(e.ctrlKey||e.metaKey){drag={type:'click-toggle',start:[e.clientX,e.clientY],key:hit.instance};return true}if(!sel.includes(hit.instance)){drag={type:'orbit',x:e.clientX,y:e.clientY,start:[e.clientX,e.clientY],pick:hit.instance,pivot:orbitPivot()};return true}const c=cam(),f=gizmoFrame(c),plane=f.b[0][2];begin('move');drag={type:'move',free:true,start:[e.clientX,e.clientY],plane,from:c.onPlane(e.clientX,e.clientY,plane),startEdits:Object.fromEntries(f.list.map(i=>[i.key,current(i)])),list:f.list,moved:false,narrow:sel.length>1&&sel.includes(hit.instance)?hit.instance:null,pickPart:sel.length===1&&hit.part?hit.part:null};if(activePart()){state.highlightPart=null;drag.list=selected()}return true}
  drag={type:'orbit',x:e.clientX,y:e.clientY,start:[e.clientX,e.clientY],pivot:orbitPivot()};return true;
 }
 function planeHit(c,x,y,center,normal){const r=c.ray(x,y),den=r.direction[0]*normal[0]+r.direction[1]*normal[1]+r.direction[2]*normal[2];if(Math.abs(den)<.08)return null;const t=((center[0]-r.origin[0])*normal[0]+(center[1]-r.origin[1])*normal[1]+(center[2]-r.origin[2])*normal[2])/den;return r.origin.map((v,i)=>v+r.direction[i]*t)}
 function orbitPivot(){const c=cam();if(!c)return null;const f=selection().length?gizmoFrame(c):null;if(f?.center)return f.center.slice();const b=bed(),p=c.onPlane(c.rect.left+c.width/2,c.rect.top+c.height/2,0);if(!p||!b)return null;return [Math.max(0,Math.min(b[0],p[0])),Math.max(0,Math.min(b[1],p[1])),0]}
 function pointerMove(e,canvas){
  if(!drag){if(state.view==='model'&&state.geometry){const g=hitGizmo(e.clientX,e.clientY),t=!g&&towerAt(e.clientX,e.clientY),prev=JSON.stringify(hover);hover=g?{gizmo:g}:t?{tower:true}:null;canvas.style.cursor=g?'grab':t?'move':'';if(JSON.stringify(hover)!==prev)scheduleOverlay()}return false}
  const c=cam();if(!c)return true;const dx=e.clientX-(drag.x??drag.start[0]),dy=e.clientY-(drag.y??drag.start[1]);
  if(drag.type==='pan'){state.pan[0]+=dx*2/(canvas.clientWidth||1);state.pan[1]-=dy*2/(canvas.clientHeight||1);drag.x=e.clientX;drag.y=e.clientY;state.cameraView='custom';schedulePreview();return true}
  if(drag.type==='orbit'){const s0=drag.pivot?c.project(drag.pivot):null;state.angle+=dx*.004;state.tilt=Math.max(-Math.PI/2+.01,Math.min(Math.PI/2-.01,state.tilt+dy*.004));if(s0){const c1=cam(),s1=c1&&c1.project(drag.pivot);if(s1&&Number.isFinite(s1[0])&&Number.isFinite(s1[1])){state.pan=[(state.pan[0]||0)+(s0[0]-s1[0])*2/(canvas.clientWidth||1),(state.pan[1]||0)-(s0[1]-s1[1])*2/(canvas.clientHeight||1)]}}drag.x=e.clientX;drag.y=e.clientY;state.cameraView='custom';schedulePreview();return true}
  if(drag.type==='marquee'){const r=c.rect;drag.rect=[Math.min(drag.start[0],e.clientX)-r.left,Math.min(drag.start[1],e.clientY)-r.top,Math.max(drag.start[0],e.clientX)-r.left,Math.max(drag.start[1],e.clientY)-r.top];scheduleOverlay();return true}
  if(drag.type==='click-toggle'||drag.type==='click-flatten')return true;
  if(drag.type==='tower'){const to=c.onPlane(e.clientX,e.clientY,0),tw=checkMemo.tower,B=bed();if(!to||!tw||!B)return true;if(!drag.moved&&Math.hypot(e.clientX-drag.start[0],e.clientY-drag.start[1])<3)return true;drag.moved=true;let x=drag.orig[0]+to[0]-drag.from[0],y=drag.orig[1]+to[1]-drag.from[1];if(e.shiftKey){x=Math.round(x/5)*5;y=Math.round(y/5)*5}x=clampTowerSpot(x,B[0],tw);y=clampTowerSpot(y,B[1],tw,1);state.form.towerPos=[+(x+tw.pad).toFixed(1),+(y+(tw.padY??tw.pad)).toFixed(1)];checkMemo.sig=null;const items=instanceList();checkMemo.tower={...tw,x,y,manual:true,overlap:towerOverlap(x,y,tw,items.flatMap(i=>partRects(i,state.layoutSettings?.objectGap||7)))};scheduleOverlay();schedulePreview();return true}
  const total=[e.clientX-drag.start[0],e.clientY-drag.start[1]];if(!drag.moved&&Math.hypot(...total)<3)return true;drag.moved=true;
  if(drag.type==='part-move'){let delta;
   if(drag.free&&drag.center){/* 064: sin intersectar un plano (cerca del horizonte se disparaba): se resuelve qué X/Y mueve el ratón lo mismo en pantalla */const o=c.project(drag.center),px=c.project(drag.center.map((v,i)=>v+(i===0?1:0))),py=c.project(drag.center.map((v,i)=>v+(i===1?1:0)));const a=[px[0]-o[0],px[1]-o[1]],b=[py[0]-o[0],py[1]-o[1]],det=a[0]*b[1]-a[1]*b[0];if(!Number.isFinite(det)||Math.abs(det)<1e-6)return true;delta=[(total[0]*b[1]-total[1]*b[0])/det,(a[0]*total[1]-a[1]*total[0])/det,0];const lim=Math.max(...(bed()||[300,300]))*1.5;if(Math.hypot(delta[0],delta[1])>lim)return true}
   else if(drag.free||drag.gizmo?.type==='move-plane'){const from=drag.from||c.onPlane(drag.start[0],drag.start[1],drag.plane),to=c.onPlane(e.clientX,e.clientY,drag.plane);if(!from||!to)return true;delta=[to[0]-from[0],to[1]-from[1],0]}
   else{const a=c.axis(AXES[drag.axis],drag.center),L=a[0]*a[0]+a[1]*a[1];const t=L<1e-6?0:(total[0]*a[0]+total[1]*a[1])/L;delta=[0,0,0];delta[drag.axis]=t}
   if(e.shiftKey)delta=delta.map(v=>Math.round(v));const local=worldToLocal(drag.inst,delta);setPartOffset(drag.part.id,drag.startOffset.map((v,i)=>v+local[i]));drag.delta=delta;invalidateObjectPreview();syncFields();schedulePreview();return true}
  if(drag.type==='move'){let delta;
   if(drag.free||drag.gizmo?.type==='move-plane'){const plane=drag.plane??drag.center[2],from=drag.from||c.onPlane(drag.start[0],drag.start[1],plane),to=c.onPlane(e.clientX,e.clientY,plane);delta=from&&to?[to[0]-from[0],to[1]-from[1],0]:window.ImaquinaModelViewer.bedDelta(canvas,viewGeometry(),total[0],total[1],{yaw:state.angle,tilt:state.tilt,zoom:state.zoom,fitBed:state.fitBed})}
   else{const a=c.axis(AXES[drag.axis],drag.center),L=a[0]*a[0]+a[1]*a[1];const t=L<1e-6?0:(total[0]*a[0]+total[1]*a[1])/L;delta=[0,0,0];delta[drag.axis]=t}
   if(e.shiftKey)delta=delta.map(v=>Math.round(v));
   for(const inst of drag.list)setEdit(inst.key,T.translate(inst.base,drag.startEdits[inst.key],delta));drag.delta=delta}
  else if(drag.type==='rotate'){const axis=AXES[drag.axis],hit=drag.v0?planeHit(c,e.clientX,e.clientY,drag.center,axis):null;let angle;
   if(hit&&drag.v0){const v1=hit.map((v,i)=>v-drag.center[i]),cr=[drag.v0[1]*v1[2]-drag.v0[2]*v1[1],drag.v0[2]*v1[0]-drag.v0[0]*v1[2],drag.v0[0]*v1[1]-drag.v0[1]*v1[0]];angle=Math.atan2(cr[0]*axis[0]+cr[1]*axis[1]+cr[2]*axis[2],drag.v0[0]*v1[0]+drag.v0[1]*v1[1]+drag.v0[2]*v1[2])/T.DEG;if(drag.prevAngle!==undefined){while(angle-drag.prevAngle>180)angle-=360;while(angle-drag.prevAngle<-180)angle+=360}drag.prevAngle=angle}
   else{angle=(drag.angleFallback||0)+(e.clientX-drag.last[0])*.5;drag.angleFallback=angle;drag.last=[e.clientX,e.clientY]}
   if(e.shiftKey)angle=Math.round(angle/15)*15;drag.angle=angle;const R=T.axisAngle(axis,angle);for(const inst of drag.list)setEdit(inst.key,T.rotateAbout(inst.base,drag.startEdits[inst.key],R,drag.center))}
  else if(drag.type==='scale'){const h=drag.gizmo.handle,o=c.project(drag.center),s0=[drag.start[0]-c.rect.left-o[0],drag.start[1]-c.rect.top-o[1]],s1=[e.clientX-c.rect.left-o[0],e.clientY-c.rect.top-o[1]],dir=h.kind==='axis'?c.axis(h.dir,drag.center).map(v=>v*h.sign):s0,len=Math.hypot(...dir)||1,u=dir.map(v=>v/len),d0=s0[0]*u[0]+s0[1]*u[1],d1=s1[0]*u[0]+s1[1]*u[1];let k=Math.max(.01,d0>2?d1/d0:1);if(e.shiftKey)k=Math.round(k*20)/20||.05;
   const uniform=h.kind==='uniform'||state.objectUniform!==false||drag.list.length>1,factors=uniform?[k,k,k]:[0,1,2].map(i=>i===h.axis?k:1);drag.factors=factors;for(const inst of drag.list)setEdit(inst.key,T.scaleAbout(inst.base,drag.startEdits[inst.key],factors,drag.center))}
  invalidateObjectPreview();syncFields();schedulePreview();return true;
 }
 // 028: menú contextual del área de modelado con las funciones habituales de Orca sobre una pieza.
 function closeContextMenu(){document.querySelector('.ctx-menu')?.remove()}
 function openContextMenu(x,y,canvas){closeContextMenu();const one=selection().length===1,hit=window.ImaquinaModelViewer.pickGPU(canvas,x,y,{instances:scene(),auxiliary:one});
  if(hit?.instance&&!selection().includes(hit.instance))select([hit.instance]);
  const sel=selected(),inst=sel.length===1?sel[0]:null,part=inst&&hit?.instance===inst.key?inst.base.parts.find(p=>p.id===hit.part):null,ap=activePart(),bodies=inst?inst.base.printable.reduce((n,p)=>n+Math.max(1,window.imaquinaBodies?.(p)||1),0):0,canSplit=inst&&!inst.copy&&inst.base.printable.some(p=>(window.imaquinaBodies?.(p)||0)>1);
  const it=(act,label,key='',off=false,arg)=>`<button data-ctx="${act}"${arg!==undefined?` data-ctx-arg="${esc(arg)}"`:''}${off?' disabled':''}><span>${label}</span>${key?`<kbd>${key}</kbd>`:''}</button>`,sep='<hr>';let html='';
  if(sel.length){
   if(ap)html+=`<div class="ctx-title">Parte «${esc(ap.part.name)}»</div>`+it('part-reset','Volver la parte a su sitio','',!offsetOf(ap.part.id))+it('release-part','Mover el objeto completo','Esc')+sep;
   else if(part&&inst.base.parts.length>1)html+=it('choose-part','Elegir esta parte para moverla sola','',false,part.id)+sep;
   html+=`<div class="ctx-title">${sel.length>1?sel.length+' objetos':esc(inst.base.name+(inst.copy?' · copia':''))}</div>`;
   html+=it('delete','Eliminar','Supr')+it('clone-ask','Clonar…','Ctrl+K')+it('add-instance','Añadir instancia','+')+it('remove-instance','Quitar instancia','−',!inst?.copy&&!copies().some(c=>c.source===inst?.key))+sep+it('copy','Copiar','Ctrl+C')+it('paste','Pegar','Ctrl+V',!state.clipboard?.length)+sep;
   html+=it('center','Centrar en la cama')+it('drop','Colocar sobre la cama')+it('flatten','Apoyar sobre una cara','F',sel.length!==1)+it('fit-scale','Escalar para ajustar a la cama')+it('reset','Restablecer giro y escala')+sep;
   html+=`<div class="ctx-sub"><span>Girar 90°</span>${it('rot90','X','',false,0)}${it('rot90','Y','',false,1)}${it('rot90','Z','',false,2)}</div>`;
   html+=`<div class="ctx-sub"><span>Separar${inst?` · ${bodies} cuerpo${bodies===1?'':'s'}`:''}</span>${it('split','En objetos','',!canSplit,'objects')}${it('split','En partes','',!canSplit,'parts')}</div>`+sep;
   html+=it('change-filament','Cambiar filamento / color…','',!sel.some(i=>i.base.printable.length))+it('properties','Valores (posición, giro, escala)…')+sep;
   if(inst&&window.ImaquinaAnadir)html+=window.ImaquinaAnadir.menuHTML(inst);  // 058: «Añadir…» como en Orca (render J)
   // 029: mover a otra placa (cama) o a una nueva
   {const plates=(window.imaquinaPlates?.list?.()||[]).filter(p=>p.id!==String(state.plate));html+=`<div class="ctx-sub ctx-plates"><span>Mover a la placa</span>${plates.map(p=>it('move-to-plate',esc(p.added?p.name:p.id),'',false,p.id)).join('')}${it('move-to-plate','＋ Nueva','',false,'new')}</div>`+sep}
  }
  html+=it('select-all','Seleccionar todo','Ctrl+A')+it('arrange','Acomodar placa','A')+(sel.length?it('clear','Deseleccionar','Esc'):'');
  const m=document.createElement('div');m.className='ctx-menu';m.setAttribute('role','menu');m.innerHTML=html;document.body.append(m);const w=m.offsetWidth,h=m.offsetHeight;m.style.left=Math.min(x,innerWidth-w-6)+'px';m.style.top=Math.max(6,Math.min(y,innerHeight-h-6))+'px';
  m.addEventListener('click',ev=>{const b=ev.target.closest('[data-ctx]');if(!b||b.disabled)return;const a=b.dataset.ctx,arg=b.dataset.ctxArg;closeContextMenu();
   if(a==='move-to-plate'&&arg==='new'){begin();const id=window.imaquinaPlates?.add?.(false);if(!id){H.pending=null;return}action('move-to-plate',id);return}
   if(a==='flatten'){setGizmo('flatten',true);return}if(a==='release-part'){releasePart();return}if(a==='choose-part'){choosePart(arg);return}
   if(a==='clone-ask'){cloneAsk();return}if(a==='copy'){copySel();return}if(a==='paste'){pasteSel();return}
   if(a==='add-part'){window.ImaquinaAnadir?.add(inst,arg);return}if(a==='height-range'){window.ImaquinaAnadir?.addRange(inst);return}
   if(a==='change-filament'){if(sel.length>1&&window.changeFilamentMany){window.changeFilamentMany(sel.flatMap(i=>i.base.printable.map(p=>p.id)));return}const p=inst.base.printable[0];if(p&&typeof selectPiece==='function')selectPiece(p.id);return}
   action(a,a==='rot90'?Number(arg):arg)});
  scheduleOverlay()}
 document.addEventListener('pointerdown',e=>{if(!e.target.closest?.('.ctx-menu'))closeContextMenu()},true);document.addEventListener('keydown',e=>{if(e.key==='Escape'&&document.querySelector('.ctx-menu')){closeContextMenu();e.stopPropagation()}},true);window.addEventListener('blur',closeContextMenu);
 function pointerUp(e,canvas){
  const d=drag;drag=null;if(!d)return false;const r=canvas.getBoundingClientRect();
  // 028: clic derecho sin arrastrar = menú contextual (como Orca); arrastrar con el botón derecho sigue desplazando la vista.
  if(d.type==='pan'&&d.button===2&&Math.hypot(e.clientX-d.start[0],e.clientY-d.start[1])<4){openContextMenu(e.clientX,e.clientY,canvas);return true}
  if(d.type==='pan'||d.type==='orbit'){if(d.type==='orbit'&&Math.hypot(e.clientX-d.start[0],e.clientY-d.start[1])<4){const at=d.pick?null:cam()?.onPlane(e.clientX,e.clientY,0),plate=d.pickPlate||at&&plateAt(at[0],at[1])?.id;if(plate&&plate!==String(state.plate)){window.imaquinaPlates.choose(plate);if(d.pick)select([d.pick]);scheduleOverlay();return true}if(d.pick)select([d.pick]);else clearSelection()}scheduleOverlay();return true}
  if(d.type==='marquee'){const c=cam(),rect=d.rect,keys=scene().filter(i=>{const b=i.bounds,pts=[];for(const x of [0,1])for(const y of [0,1])for(const z of [0,1])pts.push(c.project([b[x][0],b[y][1],b[z][2]]));const cx=pts.reduce((s,p)=>s+p[0],0)/8,cy=pts.reduce((s,p)=>s+p[1],0)/8;return cx>=rect[0]&&cx<=rect[2]&&cy>=rect[1]&&cy<=rect[3]}).map(i=>i.key);select(keys,{add:d.add});scheduleOverlay();return true}
  if(d.type==='click-toggle'){if(Math.hypot(e.clientX-d.start[0],e.clientY-d.start[1])<4)select([d.key],{toggle:true});return true}
  if(d.type==='tower'){canvas.style.cursor='move';if(!d.moved){H.pending=null;scheduleOverlay();return true}const tw=checkMemo.tower;if(tw?.overlap){const f=nearestFreeTower(tw.x,tw.y,tw);if(f){state.form.towerPos=[+(f.x+tw.pad).toFixed(1),+(f.y+(tw.padY??tw.pad)).toFixed(1)];toast('La torre de purga no puede quedar sobre una pieza: se colocó en el espacio libre más cercano')}}checkMemo.sig=null;state.form.reviewed=false;commit();edited(false);updateFitStatus();return true}
  if(d.type==='click-flatten'){if(Math.hypot(e.clientX-d.start[0],e.clientY-d.start[1])<4)flattenAt(canvas,e.clientX,e.clientY,d.hit);return true}
  if(d.type==='part-move'){if(!d.moved){H.pending=null;scheduleOverlay();return true}commit();edited(false);updateFitStatus();window.refreshObjectTree?.();return true}
  if(!d.moved){H.pending=null;if(d.narrow){select([d.narrow]);return true}if(d.pickPart){choosePart(d.pickPart);return true}scheduleOverlay();afterSelection();return true}
  // Como ensure_on_bed de Orca (sin objetos hundidos): tras mover, girar o escalar cada objeto queda apoyado en la cama.
  if(d.type==='rotate'||d.type==='scale')dropToBed(d.list);else if(d.type==='move'){dropToBed(d.list);
   // 032: soltar la pieza sobre otra cama la pasa a esa placa.
   const b=worldBounds(d.list.map(i=>i.key)),t=b&&plateAt((b[0][0]+b[1][0])/2,(b[0][1]+b[1][1])/2);
   if(t&&t.id!==String(state.plate)){if(d.list.some(i=>i.copy||copies().some(c=>c.source===i.key)))toast('Las instancias (copias) se quedan con su original: quítalas primero o usa «Duplicar» para crear objetos independientes');else{movePlate(d.list,t.id,[-t.offset[0],-t.offset[1],0]);commit();state.form.reviewed=false;invalidateObjectPreview();return true}}}
  commit();edited(false);return true;
 }
 function flattenAt(canvas,x,y,hit){
  if(!hit?.instance){toast('Haz clic sobre una cara de la pieza');return}const inst=instanceList().find(i=>i.key===hit.instance);if(!inst)return;
  const result=window.ImaquinaModelViewer.rayHit(canvas,viewGeometry(),x,y,{key:inst.key,parts:inst.base.partIds,matrix:matrixOf(inst)},{yaw:state.angle,tilt:state.tilt,zoom:state.zoom,pan:state.pan,fitBed:state.fitBed});
  if(!result){toast('No se encontró la cara bajo el cursor');return}
  begin('flatten');const pivot=T.center(boundsOf(inst));setEdit(inst.key,T.rotateAbout(inst.base,edits()[inst.key],T.rotationBetween(result.normal,[0,0,-1]),pivot));dropToBed([inst]);if(!selection().includes(inst.key))state.editSelection=[inst.key];commit();edited(false);state.lastFlatten={normal:result.normal,instance:inst.key};
 }
 function wheel(e,canvas){if(state.view!=='model')return false;zoomAt(canvas,e.clientX,e.clientY,Math.exp(-e.deltaY*.001));state.cameraView='custom';drawPreview();return true}

 // ---------- Teclado (atajos verificados de Orca 2.5.3) ----------
 // Solo un diálogo modal bloquea los atajos; los avisos flotantes no modales (p. ej. "Laminado iniciado") no.
 function modalOpen(){try{return !!document.querySelector('dialog:modal')}catch{return [...document.querySelectorAll('dialog[open]')].some(d=>d.id!=='notice-dialog')}}
 function keydown(e){
  if(state.page!=='preparar'||!state.geometry||state.view!=='model'||state.inspectionOpen)return;const t=e.target;if(t&&(t.isContentEditable||/^(INPUT|SELECT|TEXTAREA)$/.test(t.tagName))||modalOpen())return;
  const ctrl=e.ctrlKey||e.metaKey,k=e.key;let done=true;
  if(ctrl&&!e.shiftKey&&k.toLowerCase()==='z')action('undo');else if(ctrl&&(k.toLowerCase()==='y'||(e.shiftKey&&k.toLowerCase()==='z')))action('redo');
  else if(ctrl&&k.toLowerCase()==='a')action('select-all');else if(ctrl&&k.toLowerCase()==='k')cloneAsk();
  // 056: copiar y pegar piezas (Ctrl+C / Ctrl+V). Pegar crea una copia independiente, como «Duplicar».
  else if(ctrl&&!e.shiftKey&&k.toLowerCase()==='c'&&selection().length)copySel();
  else if(ctrl&&!e.shiftKey&&k.toLowerCase()==='v'&&state.clipboard?.length)pasteSel();
  else if(ctrl&&/^[0-6]$/.test(k))view(['iso','top','bottom','front','rear','left','right'][Number(k)]);
  else if(!ctrl&&k==='Escape'){if(releasePart()){}else if(state.gizmo&&state.gizmo!=='select'&&!selection().length)setGizmo('select');else clearSelection()}
  else if(!ctrl&&(k==='Delete'||k==='Backspace')){const ap=activePart();if(ap){if(ap.part.added&&window.ImaquinaAnadir?.remove(ap.part.added)){state.highlightPart=null;afterSelection();window.refreshObjectTree?.()}else toast('Esta parte viene del archivo: no se borra con Suprimir. Pulsa Esc para volver a todo el objeto.');return}action('delete')}
  else if(!ctrl&&(k==='+'||k==='Add'))action('add-instance');else if(!ctrl&&(k==='-'||k==='Subtract'))action('remove-instance');
  else if(!ctrl&&/^(ArrowLeft|ArrowRight|ArrowUp|ArrowDown)$/.test(k)){const step=e.shiftKey?1:10,map={ArrowLeft:[-step,0,0],ArrowRight:[step,0,0],ArrowUp:[0,step,0],ArrowDown:[0,-step,0]};action('nudge',map[k])}
  else if(!ctrl&&k==='PageUp')action('rotate-left');else if(!ctrl&&k==='PageDown')action('rotate-right');
  else if(!ctrl&&!e.altKey&&/^[mrsfMRSF]$/.test(k))setGizmo({m:'move',r:'rotate',s:'scale',f:'flatten'}[k.toLowerCase()],true);
  else done=false;
  if(done){e.preventDefault();e.stopPropagation()}
 }
 function copySel(){state.clipboard=selection().slice();}
 function pasteSel(){const keys=(state.clipboard||[]).filter(x=>instanceList().some(i=>i.key===x));if(!keys.length){toast('Las piezas copiadas ya no están en esta placa');return}select(keys);action('duplicate')}
 // 056: «Clonar…»: pide cuántas copias independientes y después acomoda la placa (render B aprobado).
 function cloneAsk(){const list=selected();if(!list.length){toast('Selecciona una pieza haciendo clic sobre ella en la cama');return}
  const name=list.length===1?(scene().find(i=>i.key===list[0].key)?.name||list[0].base.name):list.length+' objetos';
  modal(`<div class="clone-dlg"><h2>Clonar «<span data-user-content>${esc(name)}</span>»</h2><p class="small muted">¿Cuántas copias más quieres?</p><div class="clone-step"><button type="button" data-clone-step="-1" aria-label="Una menos">−</button><input id="clone-n" type="number" min="1" max="100" step="1" value="${state.cloneLast||1}" aria-label="Número de copias"><button type="button" data-clone-step="1" aria-label="Una más">＋</button><span class="small muted">copias</span></div><div class="clone-mini" id="clone-mini"></div><p class="small muted">Se acomodan solas en la cama, aprovechando el espacio y dejando sitio a la torre de purga. Si no caben todas, te avisa.</p><button class="primary full" id="clone-go"></button></div>`);
  const inp=document.getElementById('clone-n'),go=document.getElementById('clone-go'),mini=document.getElementById('clone-mini');
  const paint=()=>{const n=Math.max(1,Math.min(100,Math.round(Number(inp.value)||1)));go.textContent=n===1?'Clonar 1 copia':`Clonar ${n} copias`;mini.innerHTML='<i></i>'.repeat(Math.min(n,12))+(n>12?'<b>…</b>':'');return n};
  paint();inp.oninput=paint;inp.select();inp.focus();
  document.querySelectorAll('[data-clone-step]').forEach(b=>b.onclick=()=>{inp.value=Math.max(1,Math.min(100,(Number(inp.value)||1)+Number(b.dataset.cloneStep)));paint()});
  const run=()=>{const n=paint();state.cloneLast=n;document.getElementById('modal').close();action('clone',n)};go.onclick=run;inp.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();run()}}}
 // 048: «Cortar». Altura del plano (mm desde la cama) para el objeto elegido; por defecto, la mitad de la pieza.
 function cutHeight(inst){const b=boundsOf(inst);if(state.cutKey!==inst.key||!Number.isFinite(state.cutZ)){state.cutKey=inst.key;state.cutZ=Math.round((b[0][2]+b[1][2])/2*10)/10}return Math.min(b[1][2],Math.max(b[0][2],state.cutZ))}
 function invert(m){const A=[[m[0],m[4],m[8]],[m[1],m[5],m[9]],[m[2],m[6],m[10]]],det=A[0][0]*(A[1][1]*A[2][2]-A[1][2]*A[2][1])-A[0][1]*(A[1][0]*A[2][2]-A[1][2]*A[2][0])+A[0][2]*(A[1][0]*A[2][1]-A[1][1]*A[2][0]);if(Math.abs(det)<1e-15)return m.slice();
  const B=[[(A[1][1]*A[2][2]-A[1][2]*A[2][1])/det,(A[0][2]*A[2][1]-A[0][1]*A[2][2])/det,(A[0][1]*A[1][2]-A[0][2]*A[1][1])/det],[(A[1][2]*A[2][0]-A[1][0]*A[2][2])/det,(A[0][0]*A[2][2]-A[0][2]*A[2][0])/det,(A[0][2]*A[1][0]-A[0][0]*A[1][2])/det],[(A[1][0]*A[2][1]-A[1][1]*A[2][0])/det,(A[0][1]*A[2][0]-A[0][0]*A[2][1])/det,(A[0][0]*A[1][1]-A[0][1]*A[1][0])/det]],t=[m[12],m[13],m[14]];
  // Matriz por columnas (formato WebGL): out[c*4+r] = B[r][c]; traslación = −B·t
  const out=new Array(16).fill(0);for(let r=0;r<3;r++){for(let c=0;c<3;c++)out[c*4+r]=B[r][c];out[12+r]=-(B[r][0]*t[0]+B[r][1]*t[1]+B[r][2]*t[2])}out[15]=1;return out}
 function cutPanelHTML(inst){const b=boundsOf(inst),z=cutHeight(inst),lo=b[0][2],hi=b[1][2],k=state.cutKeep||'both',flip=state.cutFlip!==false,name=scene().find(i=>i.key===inst.key)?.name||inst.base.name;
  return `<div class="object-editor cut-panel" id="object-editor" role="region" aria-label="Cortar la pieza"><button class="object-close" data-object-action="close" aria-label="Cerrar panel">×</button><strong>✂ Cortar · ${esc(name)}</strong>
   <label class="cut-row">Altura del corte · mm<span class="cut-z"><input type="range" data-cut-z min="${lo.toFixed(2)}" max="${hi.toFixed(2)}" step="0.1" value="${z.toFixed(2)}" aria-label="Altura del corte"><input type="number" data-cut-z min="${lo.toFixed(2)}" max="${hi.toFixed(2)}" step="0.1" value="${z.toFixed(2)}" aria-label="Altura del corte en mm"></span></label>
   <p class="small muted cut-info">La pieza mide ${(hi-lo).toFixed(1)} mm de alto · el plano rosa marca el corte.</p>
   <fieldset class="cut-keep"><legend>Conservar</legend>${[['both','Las dos partes'],['lower','Solo la de abajo'],['upper','Solo la de arriba']].map(([v,l])=>`<label><input type="radio" name="cut-keep" value="${v}" ${k===v?'checked':''}> ${l}</label>`).join('')}</fieldset>
   <label class="check cut-flip"><input type="checkbox" data-cut-flip ${flip?'checked':''} ${k==='lower'?'disabled':''}> Apoyar la parte de arriba sobre el corte (cara plana en la cama)</label>
   <div class="buttons"><button class="primary" data-editor-action="cut">✂ Cortar</button><button data-gizmo="select">Cancelar</button></div></div>`}
 function setGizmo(mode,toggle){const was=state.gizmo;state.gizmo=toggle&&state.gizmo===mode?'select':mode;if(state.gizmo==='cut'){if(selection().length!==1){toast('Selecciona la pieza que quieres cortar y vuelve a pulsar «Cortar»');state.gizmo=was==='cut'?'select':(was||'select')}else{state.objectPanelOpen=true;state.objectPanelCollapsed=false;state.cutZ=NaN}}document.querySelectorAll('[data-gizmo]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.gizmo===state.gizmo)));if(state.gizmo==='cut'||was==='cut')afterSelection();scheduleOverlay()}

 // ---------- Panel numérico (mm, °, %) ----------
 function panelValues(){const list=selected();if(!list.length)return null;const b=worldBounds(list.map(i=>i.key)),c=T.center(b),size=T.size(b);if(list.length===1){const e=current(list[0]);return {single:true,position:[c[0],c[1],b[0][2]],rotation:e.rotation,scale:e.scale.map(v=>v*100),size}}return {single:false,position:[c[0],c[1],b[0][2]],rotation:[0,0,0],scale:[100,100,100],size}}
 function panelHTML(){
  const list=selected();if(state.gizmo==='cut'&&list.length===1&&state.view!=='layers'&&!list[0].copy)return cutPanelHTML(list[0]);if(!list.length||!state.objectPanelOpen||state.view==='layers')return '';const v=panelValues(),title=list.length===1?scene().find(i=>i.key===list[0].key)?.name||list[0].base.name:list.length+' objetos seleccionados';
  const rows=[['position','Posición · mm',v.position],...(v.single?[['rotation','Rotación · °',v.rotation]]:[]),['scale','Escala · %',v.scale],['size','Tamaño · mm',v.size]];
  return `<div class="object-editor${state.objectPanelCollapsed?' collapsed':''}" id="object-editor" role="region" aria-label="Transformación de la selección"><button class="object-close" data-object-action="close" aria-label="Cerrar panel">×</button><button class="object-collapse" data-object-action="collapse" aria-expanded="${state.objectPanelCollapsed?'false':'true'}" title="${state.objectPanelCollapsed?'Mostrar los campos':'Plegar el panel para ver la pieza'}">${state.objectPanelCollapsed?'▸':'▾'}</button><strong title="Coordenadas de cama · posición = centro X/Y y base Z de la caja transformada">${esc(title)}</strong><div class="xyz-head"><span></span><b>X</b><b>Y</b><b>Z</b></div>${rows.map(([kind,label,values])=>`<div class="xyz-fields"><span>${label}</span>${values.map((val,i)=>`<input type="number" step="${kind==='rotation'?1:.1}" data-object-field="${kind}" data-axis="${i}" value="${Number(val).toFixed(kind==='scale'?2:3)}" aria-label="${label} ${'XYZ'[i]}" ${(!v.single&&kind==='scale'&&i>0)||(kind==='position'&&i===2)?'disabled':''} ${kind==='position'&&i===2?'title="Los objetos se apoyan siempre sobre la cama, como en Orca"':''}>`).join('')}</div>`).join('')}<div class="buttons quick-orient"><label class="check" title="Escala uniforme"><input id="object-uniform" type="checkbox" ${state.objectUniform===false&&v.single?'':'checked'} ${v.single?'':'disabled'}>Uniforme</label><span>Girar 90°</span><button data-editor-action="rot90" data-axis="0" title="Girar 90° alrededor de X">X</button><button data-editor-action="rot90" data-axis="1" title="Girar 90° alrededor de Y">Y</button><button data-editor-action="rot90" data-axis="2" title="Girar 90° alrededor de Z">Z</button><button data-gizmo="flatten" title="Elige la cara que quedará apoyada sobre la cama (F)">Apoyar cara…</button></div><div class="buttons"><button data-editor-action="drop">Colocar en la cama</button><button data-editor-action="center">Centrar</button><button data-editor-action="reset">Restablecer</button></div><p class="small" id="object-fit-note"></p></div>`;
 }
 function syncFields(){const v=panelValues();if(v){for(const el of document.querySelectorAll('[data-object-field]')){if(el===document.activeElement)continue;const k=Number(el.dataset.axis),val=v[el.dataset.objectField]?.[k];if(val!==undefined)el.value=Number(val).toFixed(el.dataset.objectField==='scale'?2:3)}}updateFitStatus();updateHistoryButtons();scheduleOverlay()}
 // Edición numérica: misma operación del manipulador con pivote en el centro de la caja; conserva la base Z.
 function applyField(kind,axis,value){
  const list=selected();if(!list.length||!Number.isFinite(value))return;const b=worldBounds(list.map(i=>i.key)),c=T.center(b),bottom=b[0][2];
  if(kind==='position'){const cur=[c[0],c[1],bottom],delta=[0,0,0];delta[axis]=value-cur[axis];translateSelection(delta,list);return}
  if(kind==='rotation'&&list.length===1){const inst=list[0],e=current(inst);e.rotation=[...e.rotation];e.rotation[axis]=value;setEdit(inst.key,e);const nb=boundsOf(inst),nc=T.center(nb);translateSelection([c[0]-nc[0],c[1]-nc[1],bottom-nb[0][2]],list);return}
  if(value<=0)return;
  if(kind==='scale'){if(list.length>1){const k=value/100;for(const inst of list)setEdit(inst.key,T.scaleAbout(inst.base,edits()[inst.key],k,c))}else{const inst=list[0],e=current(inst),k=value/100/e.scale[axis];setEdit(inst.key,T.scaleAbout(inst.base,edits()[inst.key],state.objectUniform===false?[0,1,2].map(i=>i===axis?k:1):k,c))}}
  if(kind==='size'){const size=T.size(b)[axis];if(!(size>0))return;if(list.length>1||state.objectUniform!==false){const k=value/size;for(const inst of list)setEdit(inst.key,T.scaleAbout(inst.base,edits()[inst.key],k,c))}else{const inst=list[0];
    // Eje local más alineado con el eje de cama pedido; iteración corta porque la caja girada no es lineal.
    for(let n=0;n<6;n++){const nb=boundsOf(inst),cur=T.size(nb)[axis];if(Math.abs(cur-value)<1e-4)break;const R=T.rotationMatrix(current(inst).rotation),j=[0,1,2].reduce((best,i)=>Math.abs(R[axis][i])>Math.abs(R[axis][best])?i:best,0);setEdit(inst.key,T.scaleAbout(inst.base,edits()[inst.key],[0,1,2].map(i=>i===j?value/cur:1),T.center(nb)))}}}
  const nb=worldBounds(list.map(i=>i.key));translateSelection([0,0,bottom-nb[0][2]],list);
 }
 // 027: el panel de valores se coloca debajo de la barra de modelado (su alto cambia con el ancho del visor).
 let stripRO=null,stripEl=null;
 function placePanel(){const st=document.querySelector('.stage .tool-strip');if(st===stripEl)return;stripEl=st;stripRO?.disconnect();if(!st)return;const set=()=>{if(st.isConnected)document.documentElement.style.setProperty('--strip-h',Math.ceil(st.offsetHeight)+'px')};set();if(window.ResizeObserver){stripRO=new ResizeObserver(set);stripRO.observe(st)}}
 function updateFitStatus(){placePanel();
  const items=scene(),bad=items.filter(i=>i.outside),issues=plateIssues(),el=$('#bed-fit-warning'),note=$('#object-fit-note'),chip=$('#bed-fit-chip');
  const blocking=issues.filter(i=>i.blocking),text=issues.length?(issues[0].text+(issues.length>1?' · +'+(issues.length-1)+' aviso'+(issues.length>2?'s':''):'')):'Dentro del volumen de impresión · sin colisiones';
  if(el){el.textContent=text;el.className=blocking.length?'error':issues.length?'warning':''}if(note){const own=issues.filter(i=>i.keys?.some(k=>selection().includes(k)));note.textContent=own.length?own.map(i=>i.text).join(' · '):'';note.hidden=!own.length}
  if(chip){chip.hidden=!issues.length;chip.dataset.keys=bad.map(i=>i.key).join('|');chip.dataset.kinds=issues.map(i=>i.kind).join(' ');const html=issues.map((i,n)=>`<div class="plate-issue ${i.blocking?'blocking':'warning'}" data-issue="${n}" data-kind="${i.kind}"><span>${esc(i.text)}</span>${i.actions.map(([a,l])=>`<button data-editor-action="${a}" data-issue-index="${n}">${esc(l)}</button>`).join('')}</div>`).join('');if(chip.dataset.html!==html){chip.innerHTML=html;chip.dataset.html=html}}
  return bad;
 }
 function updateHistoryButtons(){const u=$('[data-editor-action="undo"]'),r=$('[data-editor-action="redo"]');if(u)u.disabled=!H.undo.length&&H.pending===null;if(r)r.disabled=!H.redo.length}
 function afterSelection(){const panel=$('#object-editor'),html=panelHTML();if(panel&&html)panel.outerHTML=html;else if(panel&&!html)panel.remove();else if(!panel&&html)$('.stage')?.insertAdjacentHTML('afterbegin',html);const choice=$('#object-choice');if(choice)choice.value=selection().length===1?selection()[0]:'';document.querySelectorAll('[data-needs-selection]').forEach(b=>b.disabled=!selection().length);const hint=$('#tool-hint'),n=selection().length;placePanel();const ap=activePart();if(hint&&ap){hint.innerHTML='Parte «'+esc(ap.part.name)+'» seleccionada · arrástrala o usa las flechas para moverla · Esc o Deseleccionar: volver a todo el objeto'+(offsetOf(ap.part.id)?' · <button data-editor-action="part-reset" class="link-button">Volver la parte a su sitio</button>':'')}else if(hint)hint.textContent=n?(n===1?'1 pieza seleccionada':n+' piezas seleccionadas')+' · arrastra para mover · Supr para eliminar':'Selecciona una pieza · Ctrl+clic para seleccionar varias';syncFields();drawPreview()}

 // Barra de herramientas del visor: manipuladores (M/R/S/F) y vistas (Ctrl+0..6), como en Orca.
 function toolbarHTML(){if(!state.geometry||state.view==='layers'||!bed())return '';const g=state.gizmo||'select',sel=selection().length,b=(id,label,key,icon)=>`<button data-gizmo="${id}" aria-pressed="${g===id}" title="${label}${key?' ('+key+')':''}">${icon}<span>${label}</span></button>`,a=(id,label,icon,title,needs)=>`<button data-editor-action="${id}" title="${title||label}" ${needs?'data-needs-selection '+(sel?'':'disabled'):''}>${icon}<span>${label}</span></button>`,v=(id,label,key)=>`<button data-camera-view="${id}" title="${label} (Ctrl+${key})">${label}</button>`,sep='<i class="tool-sep" aria-hidden="true"></i>';
  // 026: barra única de modelado (como la referencia): manipular, colocar, copiar, historial y valores.
  return `<div class="gizmo-bar tool-strip" role="toolbar" aria-label="Herramientas de edición 3D">${b('select','Seleccionar','Esc','⬚')}${b('move','Mover','M','✥')}${b('rotate','Rotar','R','⟳')}${b('scale','Escalar','S','⤢')}${b('flatten','Apoyar cara','F','▱')}${b('cut','Cortar','','✂')}${sep}${a('center','Centrar','⊙','Centrar en la cama',true)}${a('drop','Sobre cama','↓','Bajar la pieza hasta apoyarla en la cama',true)}${a('arrange','Acomodar','▦','Separa todas las piezas de la placa sin colisiones, dejando sitio a la torre de purga')}${a('add-plate','＋ Placa','⊞','Añadir una placa (cama) nueva. Con piezas seleccionadas, las lleva a la placa nueva')}${sep}${a('duplicate','Duplicar','⧉','Duplicar como objeto independiente, con sus propios colores (Ctrl+K)',true)}${a('delete','Eliminar','🗑','Eliminar (Supr)',true)}${sep}<button data-editor-action="undo" title="Deshacer (Ctrl+Z)" ${H.undo.length?'':'disabled'}>↶<span>Deshacer</span></button><button data-editor-action="redo" title="Rehacer (Ctrl+Y)" ${H.redo.length?'':'disabled'}>↷<span>Rehacer</span></button>${sep}${a('properties','Valores','XYZ','Posición, rotación, escala y tamaño exactos de la selección',true)}${a('clear','Deseleccionar','⊘','Quitar la selección (Esc)',true)}<div class="tool-hint" id="tool-hint">${sel?(sel===1?'1 pieza seleccionada':sel+' piezas seleccionadas')+' · arrastra para mover · Supr para eliminar':'Selecciona una pieza · Ctrl+clic para seleccionar varias'}</div></div><div class="camera-bar" role="toolbar" aria-label="Vistas de cámara"><button data-action="reset-view" class="camera-reset" title="Encuadrar de nuevo la cama y las piezas">Restablecer vista</button>${v('iso','Iso',0)}${v('top','Superior',1)}${v('bottom','Inferior',2)}${v('front','Frontal',3)}${v('rear','Trasera',4)}${v('left','Izquierda',5)}${v('right','Derecha',6)}<button data-camera-view="fit-selection" title="Ajustar a la selección">Ajustar selección</button></div><div class="bed-fit-chip plate-check" id="bed-fit-chip" hidden role="status" aria-live="polite"></div>`}
 function objectToolbarHTML(){
  if(!state.geometry||!state.form)return '';if(!bed())return '<p class="notice">Selecciona un perfil de máquina para mostrar las dimensiones reales de su cama.</p>';const list=instanceList(),sel=selection(),B=bed();
  return `<div class="object-toolbar">${window.viewerSliceButton?window.viewerSliceButton(B):`<span>Cama: ${B.map(v=>Number(v).toFixed(0)).join(' × ')} mm</span>`}<span id="bed-fit-warning">Dentro del volumen de impresión</span></div>`}

 // ---------- Eventos globales ----------
 document.addEventListener('keydown',keydown,true);
 document.addEventListener('click',e=>{
  const g=e.target.closest('[data-gizmo]');if(g){setGizmo(g.dataset.gizmo);return}
  const v=e.target.closest('[data-camera-view]');if(v){if(v.dataset.cameraView==='fit-selection')fitSelection();else view(v.dataset.cameraView);return}
  const a=e.target.closest('[data-editor-action]');if(!a)return;const name=a.dataset.editorAction;
  if(name.endsWith('-outside')){const keys=($('#bed-fit-chip')?.dataset.keys||'').split('|').filter(Boolean);if(!keys.length)return;state.editSelection=keys;if(name==='select-outside'){afterSelection();return}action(name==='drop-outside'?'drop':'center');return}
  if(a.dataset.issueIndex!==undefined){const issue=plateIssues()[Number(a.dataset.issueIndex)];if(name==='select-issue'){if(issue?.keys?.length)select(issue.keys);return}if(name==='fit-scale'){action('fit-scale',issue?.keys||[]);return}}
  action(name,a.dataset.axis!==undefined?Number(a.dataset.axis):undefined);
 });
 document.addEventListener('focusin',e=>{if(e.target.matches?.('[data-object-field]')&&state.form)begin('field')});
 // 048: panel «Cortar»: altura (deslizador y número sincronizados), qué conservar y apoyar la parte de arriba.
 document.addEventListener('input',e=>{const el=e.target;if(!el.matches?.('[data-cut-z]'))return;const v=Number(el.value);if(!Number.isFinite(v))return;state.cutZ=v;document.querySelectorAll('[data-cut-z]').forEach(x=>{if(x!==el)x.value=v.toFixed(2)});scheduleOverlay()},true);
 document.addEventListener('change',e=>{const el=e.target;if(el.name==='cut-keep'){state.cutKeep=el.value;const f=$('[data-cut-flip]');if(f)f.disabled=el.value==='lower'}if(el.matches?.('[data-cut-flip]'))state.cutFlip=el.checked},true);
 document.addEventListener('input',e=>{const el=e.target;if(!el.matches?.('[data-object-field]')||!state.form||el.value==='')return;begin('field');applyField(el.dataset.objectField,Number(el.dataset.axis),Number(el.value));invalidateObjectPreview();syncFields();drawPreview()},true);
 document.addEventListener('change',e=>{const el=e.target;if(el.matches?.('[data-object-field]')){if(commit())edited(false);syncFields()}if(el.id==='object-uniform')state.objectUniform=el.checked;if(el.id==='object-choice'){if(el.value)select([el.value]);else clearSelection()}},true);
 document.addEventListener('focusout',e=>{if(e.target.matches?.('[data-object-field]')){if(commit())edited(false)}});

 // Para pruebas: dónde se dibuja la torre (mm en la cama y punto en pantalla).
 function towerBox(){plateIssues();const tw=checkMemo.tower;if(!tw?.size)return null;const {x0,y0,w,d,h}=towerBoxPoints(tw);return {x0,y0,w,d,h,colors:tw.colors||[],overlap:Boolean(tw.overlap),hot:Boolean(hover?.tower||drag?.type==='tower')}}
 function towerInfo(){plateIssues();const tw=checkMemo.tower,c=cam();if(!tw)return null;const m=[tw.x+tw.pad+tw.width/2,tw.y+tw.pad+tw.width/2,0],q=c?c.project(m):null;return {...tw,center:m,screen:q&&c?[c.rect.left+q[0],c.rect.top+q[1]]:null}}
 return {geometryChanged:()=>{memo.bounds.clear();checkMemo.sig=null;if(typeof render==='function')render();else window.syncSplitGeometry?.()},bed,contextMenu:(x,y)=>{const c=document.querySelector('#model-preview');if(c)openContextMenu(x,y,c)},closeContextMenu,screenOf:p=>{const c=cam();if(!c)return null;const q=c.project(p);return [c.rect.left+q[0],c.rect.top+q[1]]},choosePart,releasePart,activePart:()=>{const a=activePart();return a&&{instance:a.inst.key,part:a.part.id}},partOffset:id=>offsetOf(id),partBounds:id=>{const a=activePart();return a&&a.part.id===id?partBounds(a.inst,a.part):null},towerInfo,towerBox,towerReserveFor:towerReserve,autoFrame,framePlates,neighbors,plateOffsets,plateAnchor,restoreAnchor,plateIssues,arrange,layoutSignature,bases,scene,viewGeometry,instanceList,worldBounds,selection,select,clearSelection,pointerDown,pointerMove,pointerUp,wheel,drawOverlay,scheduleOverlay,toolbarHTML,objectToolbarHTML,panelHTML,syncFields,action,view,fitSelection,setGizmo,undo,redo,historyState,begin,commit,updateFitStatus,applyField,flattenAt,boundsOf,matrixOf,current,
  // Ayudas de prueba: lectura del estado sin modificarlo.
  probe:(points)=>{const c=cam();if(!c)return null;const P=w=>{const q=c.project(w);return [q[0]+c.rect.left,q[1]+c.rect.top]},f=gizmoFrame(c);return {pixelsPerMm:c.pixelsPerMm,rect:[c.rect.left,c.rect.top,c.rect.width,c.rect.height],points:(points||[]).map(P),centers:Object.fromEntries(scene().map(i=>[i.key,P(T.center(i.bounds))])),gizmo:f?{center:P(f.center),len:f.len,axes:[0,1,2].map(k=>P(f.center.map((x,i)=>x+AXES[k][i]*f.len*.7))),plane:P([f.center[0]+.425*f.len,f.center[1]+.425*f.len,f.center[2]]),rings:[0,1,2].map(k=>ring(c,f,k).map(q=>[q[0]+c.rect.left,q[1]+c.rect.top])),scale:scaleHandles(c,f).map(h=>({kind:h.kind,axis:h.axis??null,sign:h.sign??null,at:[h.screen[0]+c.rect.left,h.screen[1]+c.rect.top]}))}:null}},
  // 026: al volver de Laminado a Modelo 3D la barra de modelado se vuelve a dibujar (antes quedaba sin herramientas).
  refreshToolbar:()=>{const st=$('.stage');if(!st)return;st.querySelectorAll('.gizmo-bar,.camera-bar,#bed-fit-chip').forEach(e=>e.remove());const html=toolbarHTML();if(!html)return;const anchor=st.querySelector('#stage-process');if(anchor)anchor.insertAdjacentHTML('beforebegin',html);else st.insertAdjacentHTML('afterbegin',html);updateFitStatus()},
  pickAt:(x,y)=>{const canvas=$('#model-preview');return canvas?window.ImaquinaModelViewer.pickGPU(canvas,x,y,{instances:scene()}):null},
  debug:()=>({selection:selection(),gizmo:state.gizmo||'select',history:historyState(),instances:scene().map(i=>({key:i.key,bounds:i.bounds,outside:i.outside,selected:i.selected})),camera:{yaw:state.angle,tilt:state.tilt,zoom:state.zoom,pan:state.pan,view:state.cameraView||null}})};
})();
