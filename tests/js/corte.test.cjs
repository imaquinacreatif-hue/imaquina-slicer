// 048: «Cortar» en la vista (web/corte.js): mismas comprobaciones que tests/test_corte_048.py (mitades cerradas y volumen).
const test=require('node:test'),assert=require('node:assert'),fs=require('fs'),vm=require('vm'),path=require('path');
const ctx={window:{},Float32Array,Uint32Array,Uint8Array,Int32Array,Float64Array,Map,Set,Math,JSON,WeakMap,Array,Infinity,String};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../../web/corte.js'),'utf8'),ctx);const C=ctx.window.ImaquinaCorte;
function box(x0,y0,z0,x1,y1,z1){const V=[];for(const z of [z0,z1])for(const y of [y0,y1])for(const x of [x0,x1])V.push(x,y,z);
 return {P:Float32Array.from(V),I:Uint32Array.from([0,2,3,0,3,1,4,5,7,4,7,6,0,1,5,0,5,4,2,6,7,2,7,3,0,4,6,0,6,2,1,3,7,1,7,5])}}
function ring(r0=20,r1=30,h=10,n=48){const V=[],F=[],idx=(z,r,k)=>z*2*n+r*n+k%n;for(const z of [0,h])for(const r of [r0,r1])for(let k=0;k<n;k++){const a=2*Math.PI*k/n;V.push(r*Math.cos(a),r*Math.sin(a),z)}
 for(let a=0;a<n;a++){const b=a+1;F.push(idx(0,0,a),idx(0,0,b),idx(0,1,b),idx(0,0,a),idx(0,1,b),idx(0,1,a),idx(1,0,a),idx(1,1,b),idx(1,0,b),idx(1,0,a),idx(1,1,a),idx(1,1,b),
  idx(0,1,a),idx(0,1,b),idx(1,1,b),idx(0,1,a),idx(1,1,b),idx(1,1,a),idx(0,0,a),idx(1,0,b),idx(0,0,b),idx(0,0,a),idx(1,0,a),idx(1,0,b))}
 return {P:Float32Array.from(V),I:Uint32Array.from(F)}}
function volume(P,I){let s=0;for(let t=0;t<I.length;t+=3){const a=I[t]*3,b=I[t+1]*3,c=I[t+2]*3;s+=P[a]*(P[b+1]*P[c+2]-P[b+2]*P[c+1])-P[a+1]*(P[b]*P[c+2]-P[b+2]*P[c])+P[a+2]*(P[b]*P[c+1]-P[b+1]*P[c])}return s/6}
function closed(P,I){const k=i=>[P[i*3],P[i*3+1],P[i*3+2]].map(v=>v.toFixed(4)).join(','),e=new Map();for(let t=0;t<I.length;t+=3)for(const [a,b] of [[I[t],I[t+1]],[I[t+1],I[t+2]],[I[t+2],I[t]]]){const key=k(a)+'>'+k(b);e.set(key,(e.get(key)||0)+1)}
 for(const [key,n] of e){const [a,b]=key.split('>');if((e.get(b+'>'+a)||0)!==n)return false}return true}
function check(m,o,n){const [lo,hi]=C.cutMesh(m.P,m.I,o,n);assert.ok(closed(lo.positions,lo.indices),'abajo abierto');assert.ok(closed(hi.positions,hi.indices),'arriba abierto');
 assert.ok(Math.abs(volume(lo.positions,lo.indices)+volume(hi.positions,hi.indices)-volume(m.P,m.I))<1e-2*Math.max(1,Math.abs(volume(m.P,m.I))));return [lo,hi]}
test('cubo cortado: dos sólidos cerrados',()=>{const [lo]=check(box(0,0,0,10,10,10),[0,0,4],[0,0,1]);assert.ok(Math.abs(volume(lo.positions,lo.indices)-400)<1e-3)});
test('aro: el agujero no se tapa',()=>{const r=ring(),[lo]=check(r,[0,0,6],[0,0,1]);assert.ok(Math.abs(volume(lo.positions,lo.indices)-.6*volume(r.P,r.I))<1)});
test('cortes inclinado y vertical',()=>{check(box(0,0,0,10,20,30),[5,10,15],[.3,.2,1]);check(box(0,0,0,10,20,30),[5,10,15],[1,0,0]);check(ring(),[0,0,5],[1,0,0])});
test('cutGeometry: claves, pintura y placas como en corte.py',()=>{const b=box(0,0,0,10,10,10),paint=new Uint8Array(12);paint[4]=2;paint[5]=2;
 const g={parts:[{id:'p1',name:'Cubo',group:'g',positions:b.P,indices:b.I,paintSlots:paint,paintZones:[{slot:0},{slot:2}]},{id:'n1',name:'Hueco',group:'g',role:'negative_volume',positions:b.P,indices:b.I}],plates:[{id:'1',partIds:['p1','n1']}]};
 const out=C.cutGeometry(g,[{id:'x1',key:'g',origin:[0,0,5],normal:[0,0,1],keep:'both'},{id:'x2',key:'g#x1',origin:[0,0,8],normal:[0,0,1]}]);
 assert.strictEqual(out.parts.map(p=>p.id).join(','),'p1#x1a,p1#x1b#x2a,p1#x1b#x2b,n1');assert.strictEqual(out.plates[0].partIds.join(','),'p1#x1a,p1#x1b#x2a,p1#x1b#x2b,n1');
 assert.strictEqual(out.parts[0].group,'g');assert.strictEqual(out.parts[2].group,'g#x1#x2');assert.ok([...out.parts[0].paintSlots].includes(2))});
