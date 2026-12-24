'use strict';
// 048: «Cortar» del laminador (todas las marcas e impresoras). Misma cuenta que corte.py (que es la que va al laminado):
// corta las piezas imprimibles de un objeto con un plano y cierra el corte con una tapa (cada mitad sigue siendo un sólido).
// form.objectCuts=[{id:'x1',key,origin:[x,y,z],normal:[a,b,c],keep:'both'|'lower'|'upper'}] en coordenadas de la malla original.
// Abajo conserva la clave del objeto (y negativos/modificadores); arriba es un objeto nuevo '<clave>#<id>', piezas '<pieza>#<id>b'.
window.ImaquinaCorte=(()=>{
 const SNAP=1e-6;
 const sub3=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross3=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norm=a=>{const l=Math.hypot(...a);return a.map(v=>v/l)};
 function basis(n){const a=Math.abs(n[0])<.9?[1,0,0]:[0,1,0],u=norm(cross3(n,a));return [u,cross3(n,u)]}
 const area=poly=>{let s=0;for(let i=0;i<poly.length;i++){const p=poly[(i+poly.length-1)%poly.length],q=poly[i];s+=p[0]*q[1]-q[0]*p[1]}return s/2};
 function inside(p,poly){let r=false;for(let i=0,j=poly.length-1;i<poly.length;j=i++){const [xi,yi]=poly[i],[xj,yj]=poly[j];if((yi>p[1])!==(yj>p[1])&&p[0]<(xj-xi)*(p[1]-yi)/(yj-yi)+xi)r=!r}return r}
 const cr=(o,a,b)=>(a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0]);
 const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
 function clean(loop,pts){const out=[];for(const i of loop)if(!out.length||!same(pts[out[out.length-1]],pts[i]))out.push(i);while(out.length>1&&same(pts[out[0]],pts[out[out.length-1]]))out.pop();return out}
 function segCross(p,q,a,b){const d1=cr(a,b,p),d2=cr(a,b,q),d3=cr(p,q,a),d4=cr(p,q,b);return (d1>0)!==(d2>0)&&(d3>0)!==(d4>0)&&d1&&d2&&d3&&d4}
 function bridge(outer,holes,pts){let poly=outer.slice();const d2=(a,b)=>(a[0]-b[0])**2+(a[1]-b[1])**2;
  for(const hole of holes.slice().sort((a,b)=>Math.max(...b.map(i=>pts[i][0]))-Math.max(...a.map(i=>pts[i][0])))){
   let k=0;for(let j=1;j<hole.length;j++)if(pts[hole[j]][0]>pts[hole[k]][0])k=j;const h=hole[k],hp=pts[h];
   const edges=poly.map((v,i)=>[pts[poly[(i+poly.length-1)%poly.length]],pts[v]]);for(const o of holes)if(o!==hole)o.forEach((v,i)=>edges.push([pts[o[(i+o.length-1)%o.length]],pts[v]]));
   const order=[...poly.keys()].sort((a,b)=>d2(pts[poly[a]],hp)-d2(pts[poly[b]],hp));let best=null;
   for(const j of order){const vp=pts[poly[j]];if(same(vp,hp)){best=j;break}if(!edges.some(([a,b])=>!same(a,vp)&&!same(b,vp)&&!same(a,hp)&&!same(b,hp)&&segCross(hp,vp,a,b))){best=j;break}}
   if(best===null)best=order[0];const ring=hole.slice(k).concat(hole.slice(0,k));poly=poly.slice(0,best+1).concat(ring,[h,poly[best]],poly.slice(best+1))}
  return poly}
 function earclip(poly,pts){const idx=poly.slice(),out=[];let guard=0;
  while(idx.length>3&&guard<10*poly.length+100){guard++;const n=idx.length;let found=null,best=null;
   for(let k=0;k<n;k++){const a=idx[(k+n-1)%n],b=idx[k],c=idx[(k+1)%n],pa=pts[a],pb=pts[b],pc=pts[c],c0=cr(pa,pb,pc);if(c0<=0)continue;if(best===null||c0>best[0])best=[c0,k];
    let ok=true;for(const m of idx){const pm=pts[m];if(m===a||m===b||m===c||same(pm,pa)||same(pm,pb)||same(pm,pc))continue;if(cr(pa,pb,pm)>=0&&cr(pb,pc,pm)>=0&&cr(pc,pa,pm)>=0){ok=false;break}}
    if(ok){found=k;break}}
   const k=found!==null?found:(best?best[1]:0),m=idx.length;out.push([idx[(k+m-1)%m],idx[k],idx[(k+1)%m]]);idx.splice(k,1)}
  if(idx.length===3)out.push(idx.slice());return out}
 function cap(pts,edges){const nxt=new Map();for(const [a,b] of edges){if(!nxt.has(a))nxt.set(a,[]);nxt.get(a).push(b)}
  const used=new Set(),K=(a,b)=>a+','+b,loops=[];
  for(const [a,b] of edges){if(used.has(K(a,b)))continue;const loop=[a];let cur=a,nb=b,ok=false;used.add(K(a,b));
   for(let s=0;s<=edges.length;s++){if(nb===loop[0]){ok=true;break}loop.push(nb);cur=nb;const cand=(nxt.get(cur)||[]).filter(x=>!used.has(K(cur,x)));if(!cand.length)break;nb=cand[0];used.add(K(cur,nb))}
   if(ok&&loop.length>=3)loops.push(loop)}
  const L=loops.map(l=>clean(l,pts)).filter(l=>l.length>=3),A=l=>area(l.map(i=>pts[i])),outers=L.filter(l=>A(l)>0),holes=L.filter(l=>A(l)<0),owned=new Map(outers.map(o=>[o,[]]));
  for(const h of holes){let best=null;for(const o of outers)if(inside(pts[h[0]],o.map(i=>pts[i]))){const a=A(o);if(!best||a<best[0])best=[a,o]}if(best)owned.get(best[1]).push(h)}
  return outers.flatMap(o=>earclip(bridge(o,owned.get(o),pts),pts))}
 // positions (x,y,z…), indices (a,b,c…) → [abajo, arriba]: {positions, indices, src (triángulo de origen, −1 = tapa)}
 function cutMesh(P,I,origin,normal){const n=norm(normal),nv=P.length/3,d=new Float64Array(nv),up=new Uint8Array(nv);
  for(let i=0;i<nv;i++){let v=(P[i*3]-origin[0])*n[0]+(P[i*3+1]-origin[1])*n[1]+(P[i*3+2]-origin[2])*n[2];if(Math.abs(v)<SNAP)v=SNAP;d[i]=v;up[i]=v>0?1:0}
  const S=[0,1].map(()=>({pos:[],tri:[],src:[],map:new Map(),cut:new Map()})),cutpts=new Map();
  const vid=(s,i)=>{const m=S[s].map;let r=m.get(i);if(r===undefined){r=S[s].pos.length/3;m.set(i,r);S[s].pos.push(P[i*3],P[i*3+1],P[i*3+2])}return r};
  const ekey=(i,j)=>i<j?i*nv+j:j*nv+i;
  const pid=(s,i,j)=>{const k=ekey(i,j);if(!cutpts.has(k)){const a=Math.min(i,j),b=Math.max(i,j),t=d[a]/(d[a]-d[b]);cutpts.set(k,[a,b,[0,1,2].map(q=>P[a*3+q]+(P[b*3+q]-P[a*3+q])*t)])}
   const m=S[s].cut;let r=m.get(k);if(r===undefined){r=S[s].pos.length/3;m.set(k,r);S[s].pos.push(...cutpts.get(k)[2])}return r};
  const capedges=[];
  for(let t=0;t<I.length/3;t++){let a=I[t*3],b=I[t*3+1],c=I[t*3+2];const sum=up[a]+up[b]+up[c];
   if(sum===0||sum===3){const s=sum?1:0;S[s].tri.push(vid(s,a),vid(s,b),vid(s,c));S[s].src.push(t);continue}
   if(up[b]!==up[a]&&up[b]!==up[c])[a,b,c]=[b,c,a];else if(up[c]!==up[a]&&up[c]!==up[b])[a,b,c]=[c,a,b];
   const lone=up[a],o=1-lone;S[lone].tri.push(vid(lone,a),pid(lone,a,b),pid(lone,a,c));S[lone].src.push(t);
   const pab=pid(o,a,b),pac=pid(o,a,c);S[o].tri.push(pab,vid(o,b),vid(o,c),pab,vid(o,c),pac);S[o].src.push(t,t);
   capedges.push(lone?[ekey(a,b),ekey(a,c)]:[ekey(a,c),ekey(a,b)])}
  if(capedges.length){const keys=[...cutpts.keys()].sort((x,y)=>x-y),at=new Map(keys.map((k,i)=>[k,i])),[u,w]=basis(n);
   const pts=keys.map(k=>{const r=sub3(cutpts.get(k)[2],origin);return [dot(r,u),dot(r,w)]});
   for(const tri of cap(pts,capedges.map(([a,b])=>[at.get(a),at.get(b)]))){const k3=tri.map(i=>keys[i]);S[0].tri.push(...k3.map(k=>S[0].cut.get(k)));S[0].src.push(-1);S[1].tri.push(...k3.slice().reverse().map(k=>S[1].cut.get(k)));S[1].src.push(-1)}}
  return S.map(s=>({positions:new Float32Array(s.pos),indices:new Uint32Array(s.tri),src:Int32Array.from(s.src)}))}
 const objectKey=p=>String(p.instanceKey||p.group||p.id);
 const printable=p=>!p.role||p.role==='normal_part';
 const memo=new WeakMap();
 function cutGeometry(g,cuts){if(!g||!cuts?.length)return g;const key=JSON.stringify(cuts),m=memo.get(g);if(m?.key===key)return m.value;
  let parts=g.parts.slice();const replaced={};
  for(const c of cuts){const keep=c.keep||'both',nk=c.key+'#'+c.id,out=[];
   for(const p of parts){if(objectKey(p)!==c.key||!printable(p)){out.push(p);continue}
    const halves=cutMesh(p.positions,p.indices,c.origin,c.normal),made=[];
    halves.forEach((h,k)=>{const half=k?'b':'a';if(!h.indices.length||(half==='a'&&keep==='upper')||(half==='b'&&keep==='lower'))return;
     const nt=h.indices.length/3,paint=p.paintSlots?new Uint8Array(nt):null,lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];
     if(paint)for(let j=0;j<nt;j++)paint[j]=h.src[j]>=0?p.paintSlots[h.src[j]]:0;
     for(let i=0;i<h.positions.length;i++){const a=i%3,x=h.positions[i];if(x<lo[a])lo[a]=x;if(x>hi[a])hi[a]=x}
     const counts=new Map();if(paint)for(const v of paint)counts.set(v,(counts.get(v)||0)+1);
     const sub={...p,id:p.id+'#'+c.id+half,name:p.name+(half==='b'?' · arriba':' · abajo'),positions:h.positions,indices:h.indices,paintSlots:paint,facets:nt,vertexCount:h.positions.length/3,indexCount:h.indices.length,bounds:[lo,hi],
      paintZones:(p.paintZones||[]).filter(z=>!paint||counts.has(z.slot)).map(z=>paint?{...z,facets:counts.get(z.slot)}:z),cutOf:p.id};
     delete sub.normals;
     if(half==='b'){if(p.instanceKey)sub.instanceKey=nk;else sub.group=nk}else if(!p.instanceKey)sub.group=objectKey(p);
     made.push(sub)});
    out.push(...made);replaced[p.id]=made.map(x=>x.id)}
   parts=out}
  const expand=id=>(replaced[id]||[id]).flatMap(x=>x!==id&&replaced[x]?expand(x):[x]);
  const value={...g,parts,plates:g.plates?.map(pl=>({...pl,partIds:pl.partIds.flatMap(expand)})),plateScenes:undefined};memo.set(g,{key,value});return value}
 return {cutMesh,cutGeometry};
})();
