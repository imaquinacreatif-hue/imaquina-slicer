// 058 (renders J y K aprobados): «Añadir pieza / pieza negativa / modificador / bloqueo de soportes / forzado de soportes»
// y «Modificador de rango de altura», como el clic derecho de Orca. Mismo cálculo que anadidos.py: cada forma se genera
// con su centro y tamaño en las coordenadas del objeto; la vista y el laminado usan los mismos números.
// Las partes viven en el formulario (state.form.addedParts / heightRanges), como los cortes: el archivo original no cambia.
// Vale para todas las impresoras.
window.ImaquinaAnadir=(()=>{
 const ROLES=[['normal_part','Añadir pieza','■'],['negative_part','Añadir pieza negativa','⊖'],['modifier_part','Añadir modificador','⚙'],['support_blocker','Añadir bloqueo de soportes','⊘'],['support_enforcer','Añadir forzado de soportes','⊕']];
 const SHAPES=[['file','Cargar archivo…'],['cube','Cubo'],['cylinder','Cilindro'],['sphere','Esfera'],['cone','Cono'],['slab','Losa'],['text','Texto'],['svg','SVG…']];
 const NAMES={normal_part:'Pieza',negative_part:'Volumen negativo',modifier_part:'Modificador',support_blocker:'Bloqueo de soportes',support_enforcer:'Forzar soportes'},SHAPE_NAMES={cube:'Cubo',cylinder:'Cilindro',sphere:'Esfera',cone:'Cono',slab:'Losa',file:'Archivo'};
 const PATTERNS=[['','Como el perfil'],['gyroid','Giroide'],['grid','Rejilla'],['honeycomb','Panal'],['cubic','Cúbico'],['zig-zag','Rectilíneo'],['triangles','Triángulos'],['line','Líneas'],['lightning','Relámpago'],['concentric','Concéntrico'],['adaptivecubic','Cúbico adaptativo']];
 const N=48,M=16,esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
 const T=t=>window.ImaquinaI18n?.t?ImaquinaI18n.t(t):t;
 // ---- formas de lado 1 (igual que anadidos.unit)
 function unit(kind){
  if(kind==='cube'||kind==='slab'){const v=[];for(const z of [-.5,.5])for(const y of [-.5,.5])for(const x of [-.5,.5])v.push([x,y,z]);return {v,t:[[0,2,1],[1,2,3],[4,5,6],[5,7,6],[0,1,4],[1,5,4],[2,6,3],[3,6,7],[0,4,2],[2,4,6],[1,3,5],[3,7,5]]}}
  const ring=[...Array(N)].map((_,i)=>[.5*Math.cos(2*Math.PI*i/N),.5*Math.sin(2*Math.PI*i/N)]);
  if(kind==='cylinder'||kind==='cone'){const v=[[0,0,-.5],[0,0,.5],...ring.map(([x,y])=>[x,y,-.5])],t=ring.map((_,i)=>[0,2+(i+1)%N,2+i]);
   if(kind==='cone'){ring.forEach((_,i)=>t.push([2+i,2+(i+1)%N,1]));return {v,t}}
   v.push(...ring.map(([x,y])=>[x,y,.5]));ring.forEach((_,i)=>t.push([1,2+N+i,2+N+(i+1)%N]));
   ring.forEach((_,i)=>{const b0=2+i,b1=2+(i+1)%N,t0=2+N+i,t1=2+N+(i+1)%N;t.push([b0,b1,t1],[b0,t1,t0])});return {v,t}}
  if(kind==='sphere'){const v=[[0,0,.5],[0,0,-.5]];for(let j=1;j<M;j++){const th=Math.PI*j/M;for(const [x,y] of ring)v.push([.5*Math.sin(th)*x*2,.5*Math.sin(th)*y*2,.5*Math.cos(th)])}
   const at=(j,k)=>2+(j-1)*N+k%N,t=[];for(let k=0;k<N;k++)t.push([0,at(1,k),at(1,k+1)]);
   for(let j=1;j<M-1;j++)for(let k=0;k<N;k++)t.push([at(j,k),at(j+1,k),at(j+1,k+1)],[at(j,k),at(j+1,k+1),at(j,k+1)]);
   for(let k=0;k<N;k++)t.push([1,at(M-1,k+1),at(M-1,k)]);return {v,t}}
  throw new Error('Forma no válida')}
 const files=new Map();   // ruta → {positions,indices,lo,hi} (malla del archivo cargado como parte)
 function fileMesh(path){if(files.has(path))return files.get(path);files.set(path,null);
  window.imaquinaLoadPartFile?.(path).then(g=>{const P=[],I=[];for(const p of g.parts.filter(p=>!p.role||p.role==='normal_part')){const base=P.length/3;P.push(...p.positions);for(const i of p.indices)I.push(i+base)}
   const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(let i=0;i<P.length;i++){const a=i%3;if(P[i]<lo[a])lo[a]=P[i];if(P[i]>hi[a])hi[a]=P[i]}
   files.set(path,{positions:P,indices:I,lo,hi});memo=new WeakMap();window.ImaquinaEditor?.geometryChanged()}).catch(()=>files.delete(path));return null}
 function build(spec){const [sx,sy,sz]=spec.size,[cx,cy,cz]=spec.at;let pos,idx;
  if(spec.shape==='file'){const f=fileMesh(spec.file);if(!f)return null;const d=[0,1,2].map(i=>Math.max(1e-9,f.hi[i]-f.lo[i])),mid=[0,1,2].map(i=>(f.lo[i]+f.hi[i])/2),k=[0,1,2].map(i=>spec.size[i]/d[i]);
   pos=new Float32Array(f.positions.length);for(let i=0;i<pos.length;i++){const a=i%3;pos[i]=(f.positions[i]-mid[a])*k[a]+spec.at[a]}idx=new Uint32Array(f.indices)}
  else{const u=unit(spec.shape);pos=new Float32Array(u.v.length*3);u.v.forEach(([x,y,z],i)=>{pos[i*3]=x*sx+cx;pos[i*3+1]=y*sy+cy;pos[i*3+2]=z*sz+cz});idx=new Uint32Array(u.t.flat())}
  const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(let i=0;i<pos.length;i++){const a=i%3;if(pos[i]<lo[a])lo[a]=pos[i];if(pos[i]>hi[a])hi[a]=pos[i]}return {pos,idx,lo,hi}}
 const keyOf=p=>String(p.instanceKey||p.group||p.id);
 let memo=new WeakMap();
 // Igual que anadidos.add_parts: misma clave y placa que la pieza principal del objeto.
 function apply(g,added){if(!g||!added?.length)return g;const key=JSON.stringify(added),m=memo.get(g);if(m?.key===key)return m.value;
  const parts=g.parts.slice(),plates=g.plates?.map(pl=>({...pl,partIds:[...pl.partIds]}));
  for(const spec of added){const owners=parts.filter(p=>keyOf(p)===spec.target);if(!owners.length)continue;const owner=owners.find(p=>!p.role||p.role==='normal_part')||owners[0],mesh=build(spec);if(!mesh)continue;
   const sub={...owner,id:owner.id+'+'+spec.id,name:spec.name||T(NAMES[spec.role])+' · '+T(SHAPE_NAMES[spec.shape]),role:spec.role,positions:mesh.pos,indices:mesh.idx,paintSlots:null,paintZones:[],facets:mesh.idx.length/3,vertexCount:mesh.pos.length/3,indexCount:mesh.idx.length,bounds:[mesh.lo,mesh.hi],added:spec.id};
   delete sub.normals;delete sub.cutOf;delete sub.splitOf;delete sub.cloneOf;if(spec.role==='normal_part'&&spec.settings?.extruder)sub.slot=spec.settings.extruder;
   parts.push(sub);for(const pl of plates||[])if(pl.partIds.includes(owner.id))pl.partIds.push(sub.id)}
  const value={...g,parts,plates,plateScenes:undefined};memo.set(g,{key,value});return value}
 // ---- menú del clic derecho (render J)
 function menuHTML(inst){if(!inst)return '';const off=!!inst.copy,it=(a,l,arg)=>`<button data-ctx="${a}" data-ctx-arg="${esc(arg)}"${off?' disabled':''}><span>${l}</span></button>`;
  return `<div class="ctx-group-title">Añadir al objeto</div>`+ROLES.map(([r,l,ic])=>`<div class="ctx-fly"><button type="button" class="ctx-fly-btn"${off?' disabled':''}><i>${ic}</i><span>${l}</span><b>›</b></button><div class="ctx-flyout" role="menu">${SHAPES.filter(([s])=>!['text','svg'].includes(s)||['normal_part','negative_part','modifier_part'].includes(r)).map(([s,n])=>it('add-part',n,r+':'+s)).join('')}</div></div>`).join('')+`<button data-ctx="height-range"${off?' disabled':''}><span><i>☰</i> Modificador de rango de altura</span></button><hr>`}
 document.addEventListener('click',e=>{const b=e.target.closest?.('.ctx-fly-btn');if(!b||b.disabled)return;e.stopPropagation();const fly=b.parentElement;fly.parentElement.querySelectorAll('.ctx-fly.open').forEach(x=>x!==fly&&x.classList.remove('open'));fly.classList.toggle('open')},true);
 const E=()=>window.ImaquinaEditor,form=()=>state.form;
 function objectBox(inst){const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const p of inst.base.printable.length?inst.base.printable:inst.base.parts){const b=p.bounds||[[0,0,0],[0,0,0]];for(let i=0;i<3;i++){lo[i]=Math.min(lo[i],b[0][i]);hi[i]=Math.max(hi[i],b[1][i])}}return [lo,hi]}
 const nextId=()=>'a'+((form().addedParts||[]).reduce((m,s)=>Math.max(m,Number(s.id.slice(1))||0),0)+1);
 const r2=v=>Math.round(v*100)/100;
 function placeFor(inst,role,shape,dims){const [lo,hi]=objectBox(inst),d=hi.map((v,i)=>Math.max(1,v-lo[i])),mid=lo.map((v,i)=>(v+hi[i])/2);
  let size=dims||(shape==='slab'?[d[0]*1.2,d[1]*1.2,Math.max(1,d[2]/5)]:Array(3).fill(Math.max(3,Math.min(40,Math.min(...d)*.5))));
  let at=[...mid];if(!dims&&shape!=='slab'){at=[hi[0]+size[0]/2+3,mid[1],lo[2]+size[2]/2]}   // 064: toda parte nueva (también negativa o modificador) al lado del objeto, apoyada en la cama; se arrastra a su sitio
  else if(dims){at=[mid[0],mid[1],lo[2]+size[2]/2]}
  return {size:size.map(r2),at:at.map(r2)}}
 // Una pieza nueva usa el filamento de la pieza principal (como al cortar o separar), o el que se elija en sus ajustes.
 function mapNew(spec){if(spec.role!=='normal_part')return;const f=form();f.mapping=f.mapping||{};for(const p of state.allGeometry?.parts||[])if(keyOf(p)===spec.target&&(!p.role||p.role==='normal_part')&&!p.added){const id=p.id+'+'+spec.id;f.mapping[id]=spec.settings?.extruder||f.mapping[p.id]||p.slot||1;break}}
 function push(inst,spec){const ed=E();ed.begin(T('Añadir'));const f=form();f.addedParts=[...(f.addedParts||[]),spec];memo=new WeakMap();ed.geometryChanged();mapNew(spec);ed.commit();window.invalidateObjectPreview?.();
  state.addedPanel={kind:'part',id:spec.id,path:state.project?.path};try{ed.select([inst.key]);ed.choosePart?.(inst.base.parts.find(p=>p.added===spec.id)?.id||'')}catch{}window.refreshObjectTree?.();renderPanel()}

 // ---- 059 (render R aprobado): «Texto» y «SVG…». El servidor convierte el texto (fuente de Windows) o el dibujo en una
 // malla cerrada (texto_svg.py) y la parte entra como «Cargar archivo…» (forma 'file'), con sus datos en spec.gen para
 // poder cambiarlos. Pieza = relieve, pieza negativa = grabado, modificador = ajustes en esa zona. Apoyada en la cara de
 // arriba del objeto; se puede arrastrar como cualquier parte añadida.
 let fontList=null;async function loadFonts(){if(fontList)return fontList;try{const r=await fetch('/slicer-api/fonts').then(r=>r.json());fontList=r.fonts||[]}catch{fontList=[]}return fontList}
 const post=(url,body)=>fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()).then(r=>{if(!r.ok)throw new Error(r.error||T('No se pudo generar la forma'));return r});
 const genFile=g=>g.kind==='svg'?post('/slicer-api/svg-part-again',g):post('/slicer-api/text-part',g);
 function ownBox(inst){const own=(inst.base.printable.length?inst.base.printable:inst.base.parts).filter(p=>!p.added);return own.length?objectBox({base:{printable:own,parts:own}}):objectBox(inst)}
 function onTop(inst,role,dims){const [lo,hi]=ownBox(inst),mid=lo.map((v,i)=>(v+hi[i])/2),z=role==='normal_part'?hi[2]+dims[2]/2:hi[2]-dims[2]/2;return {size:dims.map(r2),at:[r2(mid[0]),r2(mid[1]),r2(z)]}}
 async function addGen(inst,role,kind){
  try{if(kind==='text'){const [lo,hi]=objectBox(inst),w=hi[0]-lo[0],fam=(await loadFonts()).find(f=>f.family==='Segoe UI'&&f.style==='Bold')||fontList.find(f=>f.family==='Arial')||fontList[0]||{family:'',style:'Regular'};
    const g={kind:'text',text:'Texto',family:fam.family,style:fam.style,size:Math.max(2,Math.min(10,r2((hi[1]-lo[1])*.3))),depth:role==='normal_part'?1:.6,spacing:0,rotation:0};
    let r=await genFile(g);if(r.size[0]>w*.9&&w>2){g.size=Math.max(1,r2(g.size*w*.9/r.size[0]));r=await genFile(g)}
    const pl=onTop(inst,role,r.size);push(inst,{id:nextId(),target:inst.key,role,shape:'file',file:r.path,size:pl.size,at:pl.at,name:'Texto · '+g.text,gen:g});return}
   const inp=document.createElement('input');inp.type='file';inp.accept='.svg,image/svg+xml';inp.onchange=async()=>{const file=inp.files[0];if(!file)return;
    try{const [lo,hi]=objectBox(inst),width=Math.max(2,Math.min(40,r2((hi[0]-lo[0])*.5))),g={kind:'svg',width,depth:role==='normal_part'?1:.6,rotation:0,fileName:file.name};
     const r=await fetch('/slicer-api/svg-part',{method:'POST',headers:{'Content-Type':'image/svg+xml','X-Imaquina-Options':encodeURIComponent(JSON.stringify(g))},body:file}).then(r=>r.json());if(!r.ok)throw new Error(r.error||T('No se pudo leer el SVG'));
     g.source=r.source;const pl=onTop(inst,role,r.size);push(inst,{id:nextId(),target:inst.key,role,shape:'file',file:r.path,size:pl.size,at:pl.at,name:'SVG · '+file.name.replace(/\.svg$/i,''),gen:g});
     if(r.strokeOnly)toast(T('Algunas formas del SVG solo tienen trazo (sin relleno) y no se usaron.'),{level:'warning'})}catch(x){toast(x.message,{level:'error'})}};inp.click()}catch(x){toast(x.message,{level:'error'})}}
 function genHTML(spec){const g=spec.gen;if(!g)return '';if(!fontList&&g.kind==='text')loadFonts().then(()=>renderPanel());const types=[['normal_part','Relieve'],['negative_part','Grabado'],['modifier_part','Modificador']];
  const kind=`<div class="ap-seg" role="group">${types.map(([r,l])=>`<button type="button" data-ap-role="${r}" aria-pressed="${spec.role===r}">${l}</button>`).join('')}</div>`;
  const n=(name,label,value,step,min,max,unit)=>`<label><span>${label}</span><span class="ap-in"><input type="number" name="g_${name}" value="${value??''}" step="${step}" min="${min}" max="${max}">${unit?`<em data-no-translate>${unit}</em>`:''}</span></label>`;
  if(g.kind==='svg')return `<div class="ap-gen"><label class="ap-wide"><span>Archivo</span><span class="ap-file"><b data-user-content>${esc(g.fileName||'dibujo.svg')}</b></span></label><div class="ap-grid">${n('width','Ancho',g.width,'0.5',.5,500,'mm')}${n('depth','Profundidad',g.depth,'0.1',.05,100,'mm')}${n('rotation','Giro',g.rotation,'5',-360,360,'°')}</div><div class="ap-row"><span class="ap-label">Tipo</span>${kind}</div></div>`;
  const fams=[...new Set((fontList||[]).map(f=>f.family))],styles=(fontList||[]).filter(f=>f.family===g.family).map(f=>f.style);
  return `<div class="ap-gen"><label class="ap-wide"><span>Texto</span><input type="text" name="g_text" value="${esc(g.text)}" maxlength="200" data-user-content></label>
   <div class="ap-grid"><label class="ap-wide"><span>Fuente</span><select name="g_family">${(fams.length?fams:[g.family]).map(f=>`<option${f===g.family?' selected':''} data-no-translate>${esc(f)}</option>`).join('')}</select></label><label><span>Estilo</span><select name="g_style">${(styles.length?styles:[g.style]).map(s=>`<option${s===g.style?' selected':''} data-no-translate>${esc(s)}</option>`).join('')}</select></label>
   ${n('size','Tamaño (alto de letra)',g.size,'0.5',.5,300,'mm')}${n('depth','Profundidad',g.depth,'0.1',.05,100,'mm')}${n('rotation','Giro',g.rotation,'5',-360,360,'°')}${n('spacing','Espaciado',g.spacing,'0.1',-5,50,'mm')}</div><div class="ap-row"><span class="ap-label">Tipo</span>${kind}</div></div>`}
 let genBusy=0;
 async function regen(id,patch){const list=(state.form.addedParts||[]).map(s=>({...s,settings:{...(s.settings||{})}})),spec=list.find(s=>s.id===id);if(!spec?.gen)return;const g={...spec.gen,...patch};
  if(patch.family&&!patch.style){const st=(fontList||[]).filter(f=>f.family===g.family).map(f=>f.style);if(!st.includes(g.style))g.style=st.includes('Regular')?'Regular':st[0]||'Regular'}
  const ticket=++genBusy,er=document.querySelector('#ap-error');if(er)er.textContent=T('Generando…');
  try{const r=await genFile(g);if(ticket!==genBusy)return;const oldD=spec.size[2],keepTop=spec.role!=='normal_part';spec.file=r.path;spec.size=r.size.map(r2);spec.gen=g;
   spec.at=[spec.at[0],spec.at[1],r2(keepTop?spec.at[2]+oldD/2-r.size[2]/2:spec.at[2]-oldD/2+r.size[2]/2)];if(g.kind==='text')spec.name='Texto · '+g.text;
   change(()=>state.form.addedParts=list,true);if(er)er.textContent='';renderPanel()}catch(x){if(er)er.textContent=x.message}}
 function setRole(id,role){const list=(state.form.addedParts||[]).map(s=>({...s,settings:{...(s.settings||{})}})),spec=list.find(s=>s.id===id);if(!spec||spec.role===role)return;
  const d=spec.size[2],wasUp=spec.role==='normal_part',up=role==='normal_part';spec.role=role;if(wasUp!==up)spec.at=[spec.at[0],spec.at[1],r2(spec.at[2]+(up?d:-d))];if(!up)delete spec.settings.extruder;
  change(()=>{state.form.addedParts=list;mapNew(spec)},true);renderPanel()}
 document.addEventListener('change',e=>{const el=e.target;if(!el.closest?.('#added-panel')||!el.name?.startsWith('g_'))return;const P=state.addedPanel;if(!P?.id)return;const k=el.name.slice(2);
  const v=['text','family','style'].includes(k)?el.value:Number(el.value);if(typeof v==='number'&&!Number.isFinite(v))return;regen(P.id,{[k]:v})},true);
 document.addEventListener('click',e=>{const b=e.target.closest?.('#added-panel [data-ap-role]');if(!b)return;e.stopPropagation();const P=state.addedPanel;if(P?.id)setRole(P.id,b.dataset.apRole)},true);
 async function add(inst,arg){if(!inst||inst.copy)return;const [role,shape]=String(arg).split(':');if(shape==='text'||shape==='svg')return addGen(inst,role,shape);
  if(shape==='file'){const inp=document.createElement('input');inp.type='file';inp.accept='.stl,.3mf,.obj';inp.onchange=async()=>{const file=inp.files[0];if(!file)return;
    try{toast(T('Subiendo archivo…'));const r=await fetch('/slicer-api/project',{method:'POST',headers:{'X-Filename':encodeURIComponent(file.name),'X-Imaquina-Part':'1','Content-Type':'application/octet-stream'},body:file}).then(r=>r.json());if(!r.ok)throw new Error(r.error||T('No se pudo leer el archivo'));
     const g=await window.imaquinaLoadPartFile(r.path);const lo=[Infinity,Infinity,Infinity],hi=[-Infinity,-Infinity,-Infinity];for(const p of g.parts)for(let i=0;i<p.positions.length;i++){const a=i%3,x=p.positions[i];if(x<lo[a])lo[a]=x;if(x>hi[a])hi[a]=x}
     const pl=placeFor(inst,role,shape,hi.map((v,i)=>Math.max(.1,v-lo[i])));push(inst,{id:nextId(),target:inst.key,role,shape,file:r.path,size:pl.size,at:pl.at,name:file.name.replace(/\.[^.]+$/,'')});}catch(x){toast(x.message,{level:'error'})}};inp.click();return}
  const pl=placeFor(inst,role,shape);push(inst,{id:nextId(),target:inst.key,role,shape,size:pl.size,at:pl.at})}
 function addRange(inst){if(!inst||inst.copy)return;const [lo,hi]=objectBox(inst),h=hi[2]-lo[2],f=form(),rows=f.heightRanges?.[inst.key]||[],from=rows.length?rows[rows.length-1].to:r2(h/3),to=Math.min(r2(h),r2(from+Math.max(1,h/3)));
  const ed=E();ed.begin(T('Rango de altura'));f.heightRanges={...(f.heightRanges||{}),[inst.key]:[...rows,{from,to:to>from?to:r2(from+1),layer_height:null,infill:null,extruder:null}]};ed.commit();window.invalidateObjectPreview?.();state.addedPanel={kind:'range',key:inst.key,path:state.project?.path};renderPanel()}
 // ---- panel de ajustes (render K)
 const slots=()=>{const n=window.slotCount?.()||state.form?.colors?.length||1;return [...Array(n)].map((_,i)=>i+1)};
 const num=(name,label,value,step='any',min=0,max='',unit='')=>`<label><span>${label}</span><span class="ap-in"><input type="number" name="${name}" value="${value??''}" step="${step}" min="${min}"${max!==''?` max="${max}"`:''} placeholder="${T('perfil')}">${unit?`<em data-no-translate>${unit}</em>`:''}</span></label>`;
 const filSel=(name,value,blank='Como la pieza')=>`<label><span>Filamento</span><select name="${name}"><option value="">${blank}</option>${slots().map(i=>`<option value="${i}"${Number(value)===i?' selected':''} data-no-translate>T${i}</option>`).join('')}</select></label>`;
 function panelHTML(){const P=state.addedPanel;if(!P||!state.form||(P.path&&P.path!==state.project?.path))return '';
  if(P.kind==='range'){const rows=state.form.heightRanges?.[P.key]||[];const inst=E()?.instanceList?.().find(i=>i.key===P.key);if(!inst&&!rows.length)return '';
   return `<section class="added-panel" id="added-panel" data-kind="range"><header><i>☰</i><b>Rango de altura</b><small data-user-content>${esc(inst?.base?.name||'')}</small><button type="button" class="quiet" data-ap-close aria-label="Cerrar">✕</button></header><p class="small muted">Cambia los ajustes solo entre esas alturas (en mm desde la base del objeto).</p>
    ${rows.map((r,i)=>`<fieldset class="ap-range" data-range="${i}"><legend><span>Rango</span> <span data-no-translate>${i+1}</span></legend><div class="ap-grid">${num('from','Desde',r.from,'0.1',0,'','mm')}${num('to','Hasta',r.to,'0.1',0,'','mm')}${num('layer_height','Altura de capa',r.layer_height,'0.02',0.04,'1','mm')}${num('infill','Relleno',r.infill,'1',0,'100','%')}${num('walls','Paredes',r.walls,'1',0,'50')}${filSel('extruder',r.extruder,'Como el objeto')}</div><button type="button" class="quiet ap-del" data-range-del="${i}">Quitar este rango</button></fieldset>`).join('')}
    <div class="buttons"><button type="button" data-range-add>+ Añadir otro rango</button></div><p class="error" id="ap-error"></p></section>`}
  const spec=(state.form.addedParts||[]).find(s=>s.id===P.id);if(!spec)return '';const s=spec.settings||{},role=spec.role,info=(ROLES.find(r=>r[0]===role)||[])[2]||'•';
  const warn=(role==='support_blocker'||role==='support_enforcer')?`<p class="notice warning small"><span>${role==='support_blocker'?'Aquí no se ponen soportes.':'Aquí siempre se ponen soportes.'}</span> <b>Solo tiene efecto si los soportes están activados en el proceso.</b></p>`:'';
  return `<section class="added-panel" id="added-panel" data-kind="${esc(role)}"><header><i>${info}</i><b>${esc(T(NAMES[role]))}</b><small data-user-content>${esc(spec.name||T(SHAPE_NAMES[spec.shape]))}</small><button type="button" class="quiet" data-ap-close aria-label="Cerrar">✕</button></header>
   ${genHTML(spec)}${spec.gen?'':`<div class="ap-grid ap-size"><span class="ap-label">Tamaño</span>${['X','Y','Z'].map((a,i)=>`<label><span data-no-translate>${a}</span><span class="ap-in"><input type="number" name="size${i}" value="${spec.size[i]}" step="0.5" min="0.1"><em data-no-translate>mm</em></span></label>`).join('')}</div>`}
   <p class="small muted">Para moverla sola, arrástrala: queda elegida como parte del objeto.</p>${warn}
   ${role==='modifier_part'?`<div class="ap-grid">${num('infill','Relleno',s.infill,'1',0,'100','%')}<label><span>Patrón</span><select name="pattern">${PATTERNS.map(([v,l])=>`<option value="${v}"${(s.pattern||'')===v?' selected':''}>${l}</option>`).join('')}</select></label>${num('walls','Paredes',s.walls,'1',0,'50')}${num('top','Capas superiores',s.top,'1',0,'100')}${num('bottom','Capas inferiores',s.bottom,'1',0,'100')}${filSel('extruder',s.extruder)}</div>`:role==='normal_part'?`<div class="ap-grid">${filSel('extruder',s.extruder)}</div>`:''}
   <div class="buttons">${role==='modifier_part'?'<button type="button" data-ap-reset>Restablecer</button>':''}<button type="button" class="danger" data-ap-delete>Eliminar</button></div><p class="error" id="ap-error"></p></section>`}
 function renderPanel(){const a=document.activeElement;if(a&&a.closest?.('#added-panel')&&a.blur)a.blur();const old=document.querySelector('#added-panel'),html=state.page==='preparar'&&state.view!=='layers'?panelHTML():'';if(!html){old?.remove();return}if(old&&old.isConnected&&old.dataset.sig===html)return;const box=document.createElement('div');box.innerHTML=html;const el=box.firstElementChild;el.dataset.sig=html;if(old?.isConnected)old.replaceWith(el);else{old?.remove();document.querySelector('.stage')?.append(el)}place(el)}
 // Debajo de la lista «Objetos» para no taparla.
 function place(el){const st=el.parentElement,tree=document.querySelector('#object-tree')?.closest('.object-tree,details,section')||document.querySelector('#object-tree');if(!st||!tree)return;const s=st.getBoundingClientRect(),t=tree.getBoundingClientRect();if(!t.height)return;const top=Math.max(62,Math.round(t.bottom-s.top+8));el.style.top=top+'px';el.style.maxHeight=`calc(100% - ${top+78}px)`}
 const replace=()=>{const el=document.querySelector('#added-panel');if(el)place(el)};document.addEventListener('click',()=>setTimeout(replace,60));
 new ResizeObserver(replace).observe(document.documentElement);document.addEventListener('toggle',()=>{const el=document.querySelector('#added-panel');if(el)setTimeout(()=>place(el),0)},true);
 function change(mut,structural){const ed=E();ed.begin(T('Ajustes de la parte'));try{mut()}catch(x){const e=document.querySelector('#ap-error');if(e)e.textContent=x.message;ed.commit();return}if(structural){memo=new WeakMap();ed.geometryChanged()}ed.commit();window.invalidateObjectPreview?.();window.refreshObjectTree?.()}
 document.addEventListener('change',e=>{const p=e.target.closest?.('#added-panel');if(!p||e.target.name?.startsWith('g_'))return;const P=state.addedPanel,el=e.target,v=el.value===''||el.name==='pattern'?null:Number(el.value);if(v!==null&&!Number.isFinite(v))return;
  if(P.kind==='range'){const i=Number(el.closest('[data-range]')?.dataset.range);change(()=>{const rows=(state.form.heightRanges[P.key]||[]).map(r=>({...r}));rows[i][el.name]=v;if(el.name==='from'||el.name==='to'){if(rows[i].to<=rows[i].from)throw new Error(T('«Hasta» tiene que ser mayor que «Desde»'))}state.form.heightRanges={...state.form.heightRanges,[P.key]:rows}});return}  // sin redibujar: el foco sigue donde la persona lo puso
  const list=(state.form.addedParts||[]).map(s=>({...s,settings:{...(s.settings||{})}})),spec=list.find(s=>s.id===P.id);if(!spec)return;
  if(/^size\d$/.test(el.name)){if(!(v>=.1))return;const i=Number(el.name.slice(4));const old=spec.size[i];spec.size=[...spec.size];spec.size[i]=v;if(i===2&&spec.role==='normal_part')spec.at=[spec.at[0],spec.at[1],r2(spec.at[2]-old/2+v/2)];change(()=>state.form.addedParts=list,true)}
  else{if(el.name==='pattern')spec.settings.pattern=el.value||null;else spec.settings[el.name]=v;for(const k of Object.keys(spec.settings))if(spec.settings[k]==null)delete spec.settings[k];change(()=>{state.form.addedParts=list;if(el.name==='extruder')mapNew(spec)},el.name==='extruder')}const er=document.querySelector('#ap-error');if(er)er.textContent=''});
 document.addEventListener('click',e=>{const b=e.target.closest?.('#added-panel button');if(!b)return;const P=state.addedPanel;
  if('apClose' in b.dataset){state.addedPanel=null;renderPanel();return}
  if('apDelete' in b.dataset){try{E().releasePart?.()}catch{}remove(P.id);return}  // 064: también borra su desplazamiento
  if('apReset' in b.dataset){change(()=>{state.form.addedParts=(state.form.addedParts||[]).map(s=>s.id===P.id?{...s,settings:{}}:s)});renderPanel();return}
  if('rangeAdd' in b.dataset){const inst=E().instanceList().find(i=>i.key===P.key);if(inst)addRange(inst);return}
  if(b.dataset.rangeDel!==undefined){const i=Number(b.dataset.rangeDel);change(()=>{const rows=(state.form.heightRanges[P.key]||[]).filter((_,k)=>k!==i),hr={...state.form.heightRanges};if(rows.length)hr[P.key]=rows;else delete hr[P.key];state.form.heightRanges=Object.keys(hr).length?hr:null});if(!state.form.heightRanges?.[P.key])state.addedPanel=null;renderPanel()}});
 // Elegir en la lista de objetos una parte añadida abre sus ajustes.
 document.addEventListener('click',e=>{const b=e.target.closest?.('#object-tree [data-tree-part]');if(!b)return;const m=/\+(a\d+)$/.exec(b.dataset.treePart);state.addedPanel=m?{kind:'part',id:m[1],path:state.project?.path}:state.addedPanel?.kind==='range'?state.addedPanel:null;setTimeout(renderPanel,0)});
 // 064: «Suprimir» con una parte añadida elegida borra solo esa parte (no el objeto).
 function remove(id){if(!(state.form?.addedParts||[]).some(s=>s.id===id))return false;change(()=>{state.form.addedParts=(state.form.addedParts||[]).filter(s=>s.id!==id);const o=state.form.partOffsets;if(o){for(const k of Object.keys(o))if(k===id||k.endsWith('+'+id))delete o[k];if(!Object.keys(o).length)state.form.partOffsets=null}},true);state.addedPanel=null;renderPanel();return true}
 return {place:replace,apply,menuHTML,add,addRange,renderPanel,unit,remove,reset:()=>{memo=new WeakMap()}};
})();
