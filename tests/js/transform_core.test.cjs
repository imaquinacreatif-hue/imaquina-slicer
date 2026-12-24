// node --test tests/js   (Node 18+). Sin dependencias externas.
'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const T=require('../../web/transform_core.js');
const close=(a,b,eps=1e-6,msg='')=>{for(let i=0;i<a.length;i++)assert.ok(Math.abs(a[i]-b[i])<=eps,`${msg} [${i}] ${a[i]} != ${b[i]}`)};
const base={anchor:[5,5,0],position:[100,100,0],mid:[5,5,5],ratios:[1,1,1]};
const cube=new Float32Array([0,0,0,10,0,0,0,10,0,10,10,0,0,0,10,10,0,10,0,10,10,10,10,10]);

test('identidad: el anclaje va a position',()=>{const M=T.objectMatrix(base,{});close(T.transformPoint(M,[5,5,0]),[100,100,0])});
test('rotación Z 90° gira +X hacia +Y (regla de la mano derecha)',()=>{const M=T.objectMatrix(base,{rotation:[0,0,90]});close(T.transformPoint(M,[15,5,0]),[100,110,0])});
test('rotación X 90° gira +Y hacia +Z',()=>{const R=T.rotationMatrix([90,0,0]);close(T.apply3(R,[0,1,0]),[0,0,1])});
test('escala local antes de rotar',()=>{const M=T.objectMatrix(base,{rotation:[0,0,90],scale:[2,1,1]}),b=T.boundsOf([cube],M);close(T.size(b),[10,20,10])});
test('euler ida y vuelta en 2000 orientaciones',()=>{let s=1;const r=()=>(s=(s*16807)%2147483647)/2147483647;for(let n=0;n<2000;n++){const e=[r()*360-180,r()*178-89,r()*360-180],R=T.rotationMatrix(e),back=T.rotationMatrix(T.eulerFromMatrix(R));for(let i=0;i<3;i++)close(R[i],back[i],1e-6,'euler')}});
test('bloqueo de cardán y=±90 se reconstruye',()=>{for(const y of [90,-90]){const R=T.rotationMatrix([30,y,40]),back=T.rotationMatrix(T.eulerFromMatrix(R));for(let i=0;i<3;i++)close(R[i],back[i],1e-6,'gimbal')}});
test('rotateAbout conserva el pivote y compone en ejes de cama',()=>{const pivot=[100,100,5];let e=T.rotateAbout(base,{},T.axisAngle([0,0,1],90),pivot);e=T.rotateAbout(base,e,T.axisAngle([1,0,0],90),pivot);const M=T.objectMatrix(base,e),R=T.mul3(T.axisAngle([1,0,0],90),T.axisAngle([0,0,1],90));close(T.transformDirection(M,[1,0,0]),T.apply3(R,[1,0,0]));close(T.transformPoint(M,[5,5,5]),pivot)});
test('scaleAbout uniforme mantiene el centro',()=>{const M0=T.objectMatrix(base,{}),c0=T.center(T.boundsOf([cube],M0)),e=T.scaleAbout(base,{},2,c0),c1=T.center(T.boundsOf([cube],T.objectMatrix(base,e)));close(c1,c0);close(e.scale,[2,2,2])});
test('scaleAbout por eje local de objeto rotado',()=>{const e0={rotation:[0,0,90]},M0=T.objectMatrix(base,e0),c=T.center(T.boundsOf([cube],M0)),e=T.scaleAbout(base,e0,[3,1,1],c),b=T.boundsOf([cube],T.objectMatrix(base,e));close(T.size(b),[10,30,10]);close(T.center(b),c)});
test('scaleAbout rechaza factores no positivos',()=>{assert.throws(()=>T.scaleAbout(base,{},0,[0,0,0]));assert.throws(()=>T.scaleAbout(base,{},[1,-1,1],[0,0,0]))});
test('rotationBetween lleva una normal a -Z (apoyar cara)',()=>{for(const n of [[1,0,0],[0,0,1],[0,0,-1],[.3,-.4,.866]]){const R=T.rotationBetween(n,[0,0,-1]);close(T.apply3(R,n).map(v=>v/Math.hypot(...n)),[0,0,-1],1e-9)}});
test('transformNormal con escala no uniforme',()=>{const M=T.objectMatrix(base,{scale:[2,1,1]}),n=T.transformNormal(M,[1,1,0]);close(n,[1/Math.hypot(1,2),2/Math.hypot(1,2),0])});
test('ratios de placa se aplican alrededor de mid',()=>{const b2={...base,ratios:[2,2,2]},M=T.objectMatrix(b2,{});close(T.transformPoint(M,[5,5,5]),[100,100,5]);close(T.transformPoint(M,[7,5,10]),[104,100,15])});

test('vectores de paridad con object_layout.transform_matrix',()=>{
 const cases=[];let s=7;const r=()=>(s=(s*48271)%2147483647)/2147483647;
 for(let n=0;n<40;n++){const anchor=[r()*100,r()*100,r()*10],position=[r()*250,r()*250,r()*20],rotation=[r()*360-180,r()*360-180,r()*360-180],scale=[.2+r()*3,.2+r()*3,.2+r()*3],points=Array.from({length:5},()=>[r()*120-10,r()*120-10,r()*60]),M=T.objectMatrix({anchor,position:[0,0,0]},{position,rotation,scale});cases.push({name:'caso'+n,anchor,position,rotation,scale,points,expected:points.map(p=>T.transformPoint(M,p))})}
 const file=path.join(__dirname,'..','fixtures','transform_vectors.json');fs.writeFileSync(file,JSON.stringify(cases));assert.equal(JSON.parse(fs.readFileSync(file,'utf8')).length,40);
});
