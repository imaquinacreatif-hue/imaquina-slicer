// 034: ayudas de la calibración de la cama, para todas las impresoras. Se carga dentro del Monitor sin modificarlo:
// puntos hasta el borde, aviso en rojo al instante, esquinas que la cámara no ve (se calculan con los dos bordes que llegan a
// ellas), más puntos por borde para lentes que curvan las líneas, y la cama calculada dibujada encima para confirmarla.
(()=>{
 'use strict';
 if(window.__imaquinaCalibracion)return;window.__imaquinaCalibracion=true;
 // 037: los pitidos de las alertas los da el programa (5, uno cada 3 s); así no suenan dos veces.
 try{if(window.parent!==window)nativeAlertAudio=true}catch{}
 const L={es:0,en:1,fr:2},lang=()=>{try{return L[window.parent.document.documentElement.lang]??0}catch{return 0}};
 const T={
  corner:[['delantera izquierda (X0 Y0)','delantera derecha (X máximo)','trasera derecha (X e Y máximos)','trasera izquierda (Y máximo)'],['front left (X0 Y0)','front right (maximum X)','back right (maximum X and Y)','back left (maximum Y)'],['avant gauche (X0 Y0)','avant droit (X maximum)','arrière droit (X et Y maximum)','arrière gauche (Y maximum)']],
  edge:[['delantero','derecho','trasero','izquierdo'],['front','right','back','left'],['avant','droit','arrière','gauche']],
  hide:['Esta esquina no se ve','This corner is not visible','Ce coin n’est pas visible'],
  tip:['Esquina {n} ({c}). Si no se alcanza a ver en la imagen, pulsa el botón y la calculamos.','Corner {n} ({c}). If it cannot be seen in the image, press the button and we will work it out.','Coin {n} ({c}). S’il n’est pas visible sur l’image, appuyez sur le bouton et nous le calculerons.'],
  collect:['Esquina {n} no visible · borde {e} ({k} de 2): haz clic en dos o más puntos sobre el borde {e} de la cama, lo más separados posible y cerca de la esquina que falta.','Corner {n} not visible · {e} edge ({k} of 2): click two or more points on the {e} edge of the bed, well apart and near the missing corner.','Coin {n} non visible · bord {e} ({k} sur 2) : cliquez sur deux points ou plus du bord {e} du plateau, bien espacés et proches du coin manquant.'],
  next:['Seguir con el otro borde','Continue with the other edge','Continuer avec l’autre bord'],calc:['Calcular la esquina','Work out the corner','Calculer le coin'],cancel:['Cancelar','Cancel','Annuler'],
  ask:['La cuadrícula azul es la cama calculada. ¿Coincide con los bordes de la cama real?','The blue grid is the calculated bed. Does it match the edges of the real bed?','La grille bleue est le plateau calculé. Correspond-elle aux bords du plateau réel ?'],
  yes:['Sí, coincide','Yes, it matches','Oui, elle correspond'],more:['Ajustar con más puntos en los bordes','Adjust with more edge points','Ajuster avec plus de points sur les bords'],again:['Volver a marcar','Mark again','Recommencer'],
  extra:['Haz clic en puntos de los bordes reales de la cama, donde la cuadrícula se separe. Cada punto ajusta su borde ({k} añadidos).','Click points on the real edges of the bed, wherever the grid drifts away. Each point adjusts its edge ({k} added).','Cliquez sur les bords réels du plateau, là où la grille s’écarte. Chaque point ajuste son bord ({k} ajoutés).'],done:['Listo','Done','Terminé'],
  fix:[' Haz clic otra vez en el sitio correcto: el punto rojo se sustituye.',' Click again in the right place: the red point will be replaced.',' Cliquez de nouveau au bon endroit : le point rouge sera remplacé.'],
  confirmFirst:['Antes de seguir, confirma que la cuadrícula coincide con la cama.','Before continuing, confirm that the grid matches the bed.','Avant de continuer, confirmez que la grille correspond au plateau.'],
  near:['El punto {n} está casi encima de otro.','Point {n} is almost on top of another one.','Le point {n} est presque sur un autre.'],
  line:['El punto {n} queda en línea con los otros dos: no forma una esquina.','Point {n} is in line with the other two: it does not form a corner.','Le point {n} est aligné avec les deux autres : il ne forme pas un coin.'],
  cross:['El punto {n} cruza la cama. Marca las esquinas en orden, dando la vuelta.','Point {n} crosses the bed. Mark the corners in order, going around.','Le point {n} croise le plateau. Marquez les coins dans l’ordre, en faisant le tour.'],
  small:['El punto {n} deja la cama demasiado pequeña.','Point {n} makes the bed too small.','Le point {n} rend le plateau trop petit.'],
  mid:['El punto 6 (marca de 2 cm) debe quedar por encima de la base.','Point 6 (2 cm mark) must be above the base.','Le point 6 (repère 2 cm) doit être au-dessus de la base.'],
  top:['El punto 7 (marca de 4 cm) debe quedar por encima de la marca de 2 cm.','Point 7 (4 cm mark) must be above the 2 cm mark.','Le point 7 (repère 4 cm) doit être au-dessus du repère 2 cm.'],
  short:['El objeto se ve demasiado pequeño: la base y la marca de 4 cm están casi juntas.','The object looks too small: the base and the 4 cm mark are almost together.','L’objet paraît trop petit : la base et le repère 4 cm sont presque confondus.'],
  close:['Los puntos de un borde deben estar más separados.','The points on an edge must be further apart.','Les points d’un bord doivent être plus espacés.'],
  parallel:['Esos dos bordes no se cruzan. Vuelve a marcarlos.','Those two edges do not meet. Mark them again.','Ces deux bords ne se croisent pas. Recommencez.'],
  far:['La esquina calculada queda demasiado lejos. Vuelve a marcar los bordes.','The calculated corner is too far away. Mark the edges again.','Le coin calculé est trop éloigné. Recommencez les bords.']};
 const tx=(k,v={})=>Object.entries(v).reduce((s,[a,b])=>s.replaceAll('{'+a+'}',b),T[k][lang()]);
 const q=s=>document.querySelector(s),cam=()=>typeof cameraCalibration==='undefined'?null:cameraCalibration;
 const data=c=>c.ayuda??=({collect:null,extra:[],adjusting:false,base:null,fit:'',ok:false,bad:'',note:''});
 const size=()=>{const v=q('#layer-camera-canvas');return [v.width,v.height]};
 // ---- Geometría (en píxeles de la imagen) ----
 const px=p=>{const [w,h]=size();return [p[0]*w,p[1]*h]},unit=p=>{const [w,h]=size();return [p[0]/w,p[1]/h]};
 function curve(list){const n=list.length,m=[0,1].map(i=>list.reduce((s,p)=>s+p[i],0)/n);let a=0,b=0,d=0;for(const p of list){const x=p[0]-m[0],y=p[1]-m[1];a+=x*x;b+=x*y;d+=y*y}
  const t=.5*Math.atan2(2*b,a-d),u=[Math.cos(t),Math.sin(t)],v=[-u[1],u[0]],rows=list.map(p=>[(p[0]-m[0])*u[0]+(p[1]-m[1])*u[1],(p[0]-m[0])*v[0]+(p[1]-m[1])*v[1]]);
  let k=[0,0,0];if(n>=4){const r=Math.max(...rows.map(x=>Math.abs(x[0])),1),M=[[0,0,0,0],[0,0,0,0],[0,0,0,0]];for(const [s0,e] of rows){const s=s0/r,f=[1,s,s*s];for(let i=0;i<3;i++){for(let j=0;j<3;j++)M[i][j]+=f[i]*f[j];M[i][3]+=f[i]*e}}
   const z=solve(M);if(z)k=[z[0],z[1]/r,z[2]/r/r]}
  return {tangent(p){const s=(p[0]-m[0])*u[0]+(p[1]-m[1])*u[1],e=k[0]+k[1]*s+k[2]*s*s,g=k[1]+2*k[2]*s;return {o:[m[0]+s*u[0]+e*v[0],m[1]+s*u[1]+e*v[1]],d:[u[0]+g*v[0],u[1]+g*v[1]]}},m}}
 function solve(M){const n=M.length;for(let i=0;i<n;i++){let p=i;for(let r=i+1;r<n;r++)if(Math.abs(M[r][i])>Math.abs(M[p][i]))p=r;if(Math.abs(M[p][i])<1e-9)return null;[M[i],M[p]]=[M[p],M[i]];for(let r=0;r<n;r++)if(r!==i){const f=M[r][i]/M[i][i];for(let c=i;c<=n;c++)M[r][c]-=f*M[i][c]}}return M.map((r,i)=>r[n]/r[i])}
 function meet(A,B){let point=A.m;for(let i=0;i<12;i++){const a=A.tangent(point),b=B.tangent(point),c=a.d[0]*b.d[1]-a.d[1]*b.d[0];if(Math.abs(c)/(Math.hypot(...a.d)*Math.hypot(...b.d))<.06)return null;const t=((b.o[0]-a.o[0])*b.d[1]-(b.o[1]-a.o[1])*b.d[0])/c;point=[a.o[0]+t*a.d[0],a.o[1]+t*a.d[1]]}return point.every(Number.isFinite)?point:null}
 const turn=(a,b,c)=>(b[0]-a[0])*(c[1]-b[1])-(b[1]-a[1])*(c[0]-b[0]);
 function problem(points){const n=points.length;if(!n)return '';const last=points[n-1];
  if(n<=4){if(points.slice(0,-1).some(p=>Math.hypot(p[0]-last[0],p[1]-last[1])<.03))return tx('near',{n});if(n===3&&Math.abs(turn(...points))<.004)return tx('line',{n});
   if(n===4){const s=[0,1,2,3].map(i=>turn(points[i],points[(i+1)%4],points[(i+2)%4]));if(!(s.every(v=>v>1e-5)||s.every(v=>v<-1e-5)))return tx('cross',{n});const area=Math.abs(points.reduce((v,p,i)=>{const r=points[(i+1)%4];return v+p[0]*r[1]-p[1]*r[0]},0));if(area<.03)return tx('small',{n})}}
  if(n===6&&points[5][1]>=points[4][1])return tx('mid');
  if(n===7){if(points[6][1]>=points[5][1])return tx('top');const a=px(points[4]),b=px(points[6]);if(Math.hypot(a[0]-b[0],a[1]-b[1])<12)return tx('short')}
  return ''}
 // ---- Estado ----
 const edgesOf=i=>[(i+3)%4,i]; // bordes que llegan a la esquina i; el borde k une las esquinas k y k+1
 function startHidden(){const c=cam(),d=data(c);if(d.bad){c.points.pop();d.bad=''}if(c.points.length>=4)return;d.collect={corner:c.points.length,step:0,lists:[[],[]]};d.note='';redraw()}
 function addEdgePoint(c,d,p){const list=d.collect.lists[d.collect.step];if(d.note===tx('close'))d.note='';if(list.some(x=>{const a=px(x),b=px(p);return Math.hypot(a[0]-b[0],a[1]-b[1])<.04*Math.min(...size())})){d.note=tx('close')}else list.push(p);redraw()}
 function collectNext(){const c=cam(),d=data(c),k=d.collect;if(k.lists[k.step].length<2)return;d.note='';if(k.step===0){k.step=1;redraw();return}
  const curves=k.lists.map((list,s)=>{const edge=edgesOf(k.corner)[s],known=[edge,(edge+1)%4].filter(i=>i!==k.corner&&i<c.points.length&&c.points[i].every(v=>v>=0&&v<=1)).map(i=>c.points[i]);return curve((list.length>=3?[...list,...known]:list).map(px))});
  const found=meet(...curves);if(!found){d.note=tx('parallel');k.step=0;k.lists=[[],[]];redraw();return}
  const p=unit(found);if(p.some(v=>v< -.9||v>1.9)){d.note=tx('far');k.step=0;k.lists=[[],[]];redraw();return}
  d.collect=null;c.points.push(p);redraw()}
 function refit(c,d){d.base??=c.points.slice(0,4).map(p=>[...p]);const base=d.base.map(px),lines=[0,1,2,3].map(k=>curve(dropCurve([base[k],base[(k+1)%4],...d.extra.filter(x=>x.edge===k).map(x=>px(x.p))])));
  for(let i=0;i<4;i++)if(edgesOf(i).some(k=>d.extra.some(x=>x.edge===k))){const f=meet(...edgesOf(i).map(k=>lines[k]));if(f)c.points[i]=unit(f)}else c.points[i]=[...d.base[i]];
  d.fit=JSON.stringify(c.points.slice(0,4));d.ok=false}
 // El ajuste de un borde es la recta media de sus puntos (la comparación con el G-code usa bordes rectos).
 function dropCurve(list){if(list.length<4)return list;const n=list.length,m=[0,1].map(i=>list.reduce((s,p)=>s+p[i],0)/n);let a=0,b=0,d=0;for(const p of list){const x=p[0]-m[0],y=p[1]-m[1];a+=x*x;b+=x*y;d+=y*y}const t=.5*Math.atan2(2*b,a-d),u=[Math.cos(t),Math.sin(t)],h=Math.hypot(list[1][0]-list[0][0],list[1][1]-list[0][1])/2;return [[m[0]-u[0]*h,m[1]-u[1]*h],[m[0]+u[0]*h,m[1]+u[1]*h]]}
 function nearestEdge(c,p){const t=px(p),pts=c.points.slice(0,4).map(px);let best=0,value=Infinity;for(let k=0;k<4;k++){const a=pts[k],b=pts[(k+1)%4],l=Math.hypot(b[0]-a[0],b[1]-a[1])||1,s=Math.max(0,Math.min(1,((t[0]-a[0])*(b[0]-a[0])+(t[1]-a[1])*(b[1]-a[1]))/l/l)),v=Math.hypot(t[0]-a[0]-s*(b[0]-a[0]),t[1]-a[1]-s*(b[1]-a[1]));if(v<value){value=v;best=k}}return best}
 const redraw=()=>window.drawCameraCalibration();
 // ---- Dibujo ----
 function homography(corners){const A=[];[[0,0],[1,0],[1,1],[0,1]].forEach(([x,y],i)=>{const [u,v]=corners[i];A.push([x,y,1,0,0,0,-u*x,-u*y,u],[0,0,0,x,y,1,-v*x,-v*y,v])});const s=solve(A);return s&&((x,y)=>{const w=s[6]*x+s[7]*y+1;return w>1e-6?[(s[0]*x+s[1]*y+s[2])/w,(s[3]*x+s[4]*y+s[5])/w]:null})}
 function paint(){const c=cam();if(!c?.image||!q('#layer-camera-canvas'))return;const d=data(c),cv=q('#layer-camera-canvas'),ctx=cv.getContext('2d'),R=Math.max(6,cv.width/110),n=c.points.length;
  if(n<4){d.ok=false;d.adjusting=false;d.extra=[];d.base=null;d.fit=''}else if(d.fit&&d.fit!==JSON.stringify(c.points.slice(0,4))){d.extra=[];d.base=null;d.fit=''}
  if(d.collect&&d.collect.corner!==n)d.collect=null;
  d.bad=d.collect?'':problem(c.points);
  ctx.save();
  if(n>=4){const H=homography(c.points.slice(0,4).map(px));if(H){ctx.strokeStyle='#38a9ff';for(const [w,a] of [[R/3,1]]){ctx.lineWidth=w;ctx.globalAlpha=a;for(let i=0;i<=4;i++)for(const f of [t=>H(i/4,t),t=>H(t,i/4)]){ctx.beginPath();let on=false;for(let s=0;s<=20;s++){const p=f(s/20);if(!p){on=false;continue}on?ctx.lineTo(...p):ctx.moveTo(...p);on=true}ctx.stroke()}}ctx.globalAlpha=1}
   ctx.fillStyle='#ffb536';c.points.slice(0,4).forEach((p,i)=>{if(p.every(v=>v>=0&&v<=1))return;const e=px(p.map(v=>Math.max(.02,Math.min(.98,v))));ctx.beginPath();ctx.arc(...e,R,0,7);ctx.fill();ctx.font='bold '+Math.round(R*2.2)+'px sans-serif';ctx.fillText(String(i+1)+' ↗',Math.max(4,Math.min(cv.width-R*6,e[0]-R*5)),e[1]-R*1.5)})}
  const dots=(list,colour)=>{ctx.fillStyle=colour;for(const p of list){ctx.beginPath();ctx.arc(...px(p),R*.7,0,7);ctx.fill()}};
  if(d.collect){dots(d.collect.lists[0],'#d58bff');dots(d.collect.lists[1],'#58e08a')}
  dots(d.extra.map(x=>x.p),'#38e0ff');
  if(d.bad&&n){const p=px(c.points[n-1]);ctx.strokeStyle='#ff2d2d';ctx.lineWidth=R/2;ctx.beginPath();ctx.arc(...p,R*1.9,0,7);ctx.moveTo(p[0]-R,p[1]-R);ctx.lineTo(p[0]+R,p[1]+R);ctx.moveTo(p[0]+R,p[1]-R);ctx.lineTo(p[0]-R,p[1]+R);ctx.stroke()}
  ctx.restore();panel(c,d,n)}
 function panel(c,d,n){let box=q('#layer-camera-help');if(!box){box=document.createElement('div');box.id='layer-camera-help';box.dataset.noTranslate='';box.setAttribute('role','status');q('#layer-camera-canvas').before(box);
   const st=document.createElement('style');st.textContent='#layer-camera-canvas{width:auto!important;max-width:100%;max-height:60vh}#layer-camera-dialog>.dialog-head+p{display:none}#layer-camera-help{margin:10px 0;padding:12px 14px;border:1px solid #38a9ff;border-radius:10px;background:#07283c;display:flex;flex-wrap:wrap;gap:10px;align-items:center;font-size:15px}#layer-camera-help[hidden]{display:none}#layer-camera-help.bad{border-color:#ff2d2d;background:#4a1016}#layer-camera-help b{flex:1 1 320px;font-weight:600}#layer-camera-help button{padding:9px 14px;border-radius:8px}#layer-camera-help button.main{background:#e51982;color:#fff;border-color:#e51982}';document.head.append(st)}
  const b=(id,text,main,off)=>`<button type="button" data-cal="${id}" class="small-btn ${main?'main':''}" ${off?'disabled':''}>${text}</button>`;let text='',buttons='',bad=false;
  if(d.bad){text=d.bad+tx('fix');bad=true;if(n<=4)buttons=b('hide',tx('hide'))}
  else if(d.collect){const k=d.collect,count=k.lists[k.step].length;text=(d.note?d.note+' ':'')+tx('collect',{n:k.corner+1,e:T.edge[lang()][edgesOf(k.corner)[k.step]],k:count});bad=Boolean(d.note);buttons=b('next',tx(k.step?'calc':'next'),true,count<2)+b('cancel',tx('cancel'))}
  else if(n<4){text=tx('tip',{n:n+1,c:T.corner[lang()][n]});buttons=b('hide',tx('hide'))}
  else if(d.adjusting){text=tx('extra',{k:d.extra.length});buttons=b('done',tx('done'),true)}
  else if(n===4&&!d.ok){text=d.note||tx('ask');buttons=b('yes',tx('yes'),true)+b('more',tx('more'))+b('again',tx('again'))}
  const html=text?`<b>${text}</b>${buttons}`:'';box.hidden=!html;box.classList.toggle('bad',bad);if(box.dataset.html!==html){box.innerHTML=html;box.dataset.html=html}
  c.guideHint=text;c.guideBad=bad}
 // ---- Eventos ----
 document.addEventListener('pointerdown',e=>{if(e.target.id!=='layer-camera-canvas')return;const c=cam();if(!c?.image)return;const d=data(c),r=e.target.getBoundingClientRect(),p=[(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height].map(v=>Math.max(0,Math.min(1,v)));
  if(d.collect){e.stopPropagation();addEdgePoint(c,d,p)}
  else if(d.adjusting){e.stopPropagation();d.extra.push({edge:nearestEdge(c,p),p});refit(c,d);redraw()}
  else if(d.bad)c.points.pop();
  else if(c.points.length===4&&!d.ok){e.stopPropagation();d.note=tx('confirmFirst');redraw();d.note=''}},true);
 document.addEventListener('click',e=>{const undo=e.target.closest?.('#layer-camera-undo'),b=e.target.closest?.('[data-cal]'),c=cam();if(!c||!undo&&!b)return;const d=data(c);
  if(undo){if(d.collect){e.stopPropagation();e.preventDefault();const k=d.collect;d.note='';if(k.lists[k.step].length)k.lists[k.step].pop();else if(k.step)k.step=0;else d.collect=null;redraw()}else if(d.extra.length&&c.points.length===4){e.stopPropagation();e.preventDefault();d.extra.pop();refit(c,d);redraw()}return}
  const a=b.dataset.cal;if(a==='hide')startHidden();else if(a==='next')collectNext();else if(a==='cancel'){d.collect=null;d.note='';redraw()}
  else if(a==='yes'){d.ok=true;d.adjusting=false;redraw()}else if(a==='more'){d.adjusting=true;redraw()}else if(a==='done'){d.adjusting=false;redraw()}else if(a==='again'){c.points=[];d.extra=[];d.base=null;d.fit='';redraw()}},true);
 // El tamaño real de la cama, del perfil oficial de la impresora (el Monitor proponía siempre 256 × 256).
 async function realBed(pid){try{const p=state.printers.find(x=>x.id===pid),saved=p?.layerCameraCalibration?.bedSize;if(!p||saved&&!(saved[0]===256&&saved[1]===256))return;const r=await fetch('/slicer-api/profiles?model='+encodeURIComponent(p.model||''),{cache:'no-store'}),bed=(await r.json()).machine?.bed;if(!r.ok||!bed||!(bed[0]>=50&&bed[1]>=50)||cam()?.pid!==pid)return;q('#layer-camera-width').value=Math.round(bed[0]*10)/10;q('#layer-camera-depth').value=Math.round(bed[1]*10)/10;if(cam().image)redraw()}catch{}}
 const ready=setInterval(()=>{if(typeof drawCameraCalibration!=='function'||typeof openCameraCalibration!=='function')return;clearInterval(ready);
  const draw=drawCameraCalibration,open=openCameraCalibration;
  window.drawCameraCalibration=function(){const r=draw.apply(this,arguments);paint();return r};
  window.openCameraCalibration=function(pid,guided){const r=open.apply(this,arguments);if(guided)realBed(pid);return r}},100);
 window.ImaquinaCalibracion={problem,curve,meet};
})();
