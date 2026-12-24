/* Display-only command timeline. Never sends commands or rewrites printer data. */
'use strict';
function planPrintTiming(model,text){
 const lines=text.split(/\r?\n/),profile=(name,fallback)=>{const value=text.match(new RegExp('^\\s*;\\s*'+name+'\\s*=\\s*([\\d.]+)','im'));return value&&+value[1]>0?+value[1]:fallback;};
 const caps=['x','y','z','e'].map(a=>profile('machine_max_speed_'+a,Infinity)),accCaps=['x','y','z','e'].map(a=>profile('machine_max_acceleration_'+a,Infinity));
 let state={feed:1200,factor:1,velocity:Infinity,accel:profile('default_acceleration',0),retractAccel:profile('machine_max_acceleration_retracting',0),caps,accCaps,jerk:['x','y','z','e'].map(a=>profile('machine_max_jerk_'+a,0)),scv:null,epoch:0},states=[],warnings=[],waits=[],settings=0;
 const warn=(line,command,reason)=>{if(warnings.length<64)warnings.push({line:line+1,command,reason});};
 for(let i=0;i<lines.length;i++){
  const line=lines[i].split(';')[0].replace(/\([^)]*\)/g,'').trim().toUpperCase();
  if(line){
   if(/^(?:G20|G93|G95)(?:\s|$)/.test(line))throw Error('Modo de unidades/avance no admitido en línea '+(i+1));
   const words={};for(const v of line.matchAll(/(?:^|\s)([A-Z])\s*(-?\d*\.?\d+)/g))words[v[1]]=+v[2];
   if(/^SET_VELOCITY_LIMIT(?:\s|$)/.test(line)){
    const w={};for(const v of line.matchAll(/([A-Z_]+)\s*=\s*(-?\d*\.?\d+)/g))w[v[1]]=+v[2];state={...state};
    if(w.ACCEL>0)state.accel=w.ACCEL;
    if(w.VELOCITY>0)state.velocity=w.VELOCITY;
    if(w.SQUARE_CORNER_VELOCITY>=0)state.scv=w.SQUARE_CORNER_VELOCITY;
    if(w.MINIMUM_CRUISE_RATIO>0||w.ACCEL_TO_DECEL>0)warn(i,'SET_VELOCITY_LIMIT','Firmware cruise/look-ahead policy not reproduced');settings++;
   }
   if(/^M204(?:\s|$)/.test(line)){state={...state,accel:words.S>0?words.S:words.P>0&&words.T>0?Math.min(words.P,words.T):words.P>0?words.P:words.T>0?words.T:state.accel,retractAccel:words.R>0?words.R:state.retractAccel};settings++;}
   if(/^M20[135](?:\s|$)/.test(line)){
    state={...state};const field=line.startsWith('M201')?'accCaps':line.startsWith('M203')?'caps':'jerk';state[field]=state[field].map((v,j)=>words['XYZE'[j]]>=0?words['XYZE'[j]]:v);if(words.J>0)warn(i,'M205 J','Junction-deviation policy not reproduced');settings++;
   }
   if(/^M220(?:\s|$)/.test(line)&&words.S>0)state={...state,factor:words.S/100};
   if(/^G0?[0123](?:\s|$)/.test(line)&&words.F>0)state={...state,feed:words.F};
   if(/^(?:M109|M190|M191)(?:\s|$)/.test(line)){waits.push({line:i+1,command:line.split(/\s/)[0],target:words.S??words.R??null,tool:words.T??null,seconds:null,reason:'Temperature-dependent wait; no measured execution time'});state={...state,epoch:state.epoch+1};}
   if(/^(?:M400|G0?4|T\d+)(?:\s|$)/.test(line))state={...state,epoch:state.epoch+1};
   if(/^(?:G10|G11|G28|G29|BED_MESH_CALIBRATE|QUAD_GANTRY_LEVEL|PRINT_START)(?:\s|$)/.test(line))warn(i,line.split(/\s/)[0],'Internal firmware operation has no explicit duration');
  }
  states[i]=state;
 }
 const groups=[];
 for(let i=0;i<model.moves.length;i++){
  const m=model.moves[i],last=groups.at(-1),kind=m.timingKind||'motion';
  if(kind==='motion'&&last?.kind===kind&&last.line===m.lineIndex){last.indices.push(i);continue;}
  groups.push({kind,line:m.lineIndex,indices:[i],state:states[m.lineIndex]||state});
 }
 for(const g of groups){
  const ms=g.indices.map(i=>model.moves[i]),first=ms[0],last=ms.at(-1);g.oldStart=first.start;g.oldEnd=last.end;
  if(g.kind!=='motion'){g.duration=g.oldEnd-g.oldStart;continue;}
  g.chord=ms.reduce((n,m)=>n+Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0),0);
  g.length=first.commandLength??g.chord;g.deltaE=ms.reduce((n,m)=>n+(m.deltaE||0),0);g.pureE=g.length===0;
  if(g.pureE)g.length=Math.abs(g.deltaE);
  const direction=m=>{const d=Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0);return d?[ (m.x1-m.x0)/d,(m.y1-m.y0)/d,(m.z1-m.z0)/d,g.deltaE/Math.max(g.length,1e-12)]:[0,0,0,Math.sign(g.deltaE)];};
  g.entryDir=direction(first);g.exitDir=direction(last);
  g.speed=Math.min(g.state.feed/60*g.state.factor,g.pureE?Infinity:g.state.velocity);g.accel=g.pureE?g.state.retractAccel||g.state.accel:g.state.accel;
  // Axis limits apply to actual commanded velocity, including extrusion ratio.
  const ratio=g.pureE?[0,0,0,1]:g.entryDir.map((v,j)=>j===3?Math.abs(g.deltaE)/g.length:Math.max(...ms.map(m=>{const d=Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0);return d?Math.abs([m.x1-m.x0,m.y1-m.y0,m.z1-m.z0][j])/d:0;})));
  for(let j=0;j<4;j++)if(ratio[j]>0){if(g.state.caps[j]>0)g.speed=Math.min(g.speed,g.state.caps[j]/ratio[j]);if(g.state.accCaps[j]>0)g.accel=g.accel>0?Math.min(g.accel,g.state.accCaps[j]/ratio[j]):g.state.accCaps[j]/ratio[j];}
  if(!g.accel){g.accel=Infinity;warn(g.line,'motion','No acceleration supplied; nominal feed only');}
  if(!(g.speed>0)&&g.length>0)throw Error('Velocidad inválida en línea '+(g.line+1));
 }
 const boundaries=new Float64Array(groups.length+1);
 for(let i=1;i<groups.length;i++){
  const a=groups[i-1],b=groups[i];if(a.kind!=='motion'||b.kind!=='motion'||a.pureE||b.pureE||a.state.epoch!==b.state.epoch)continue;
  let v=Math.min(a.speed,b.speed);for(let j=0;j<4;j++){const delta=Math.abs(a.exitDir[j]-b.entryDir[j]),limit=Math.min(a.state.jerk[j],b.state.jerk[j]);if(delta>1e-8&&limit>0)v=Math.min(v,limit/delta);}
  if(a.state.scv!=null&&b.state.scv!=null){const dot=Math.max(-1,Math.min(1,a.exitDir.slice(0,3).reduce((n,x,j)=>n+x*b.entryDir[j],0))),sin=Math.sqrt((1+dot)/2),scv=Math.min(a.state.scv,b.state.scv);if(sin<1-1e-10)v=Math.min(v,Math.sqrt(scv*scv*(Math.SQRT2-1)*sin/Math.max(1e-12,1-sin)));}
  else if(a.state.jerk.slice(0,3).every(v=>!v)&&a.exitDir.slice(0,3).some((v,j)=>Math.abs(v-b.entryDir[j])>1e-8))v=0;
  boundaries[i]=v;
 }
 for(let i=groups.length-1;i>=0;i--){const g=groups[i];if(g.kind==='motion'&&Number.isFinite(g.accel))boundaries[i]=Math.min(boundaries[i],Math.sqrt(boundaries[i+1]**2+2*g.accel*g.length));}
 for(let i=0;i<groups.length;i++){const g=groups[i];if(g.kind==='motion'&&Number.isFinite(g.accel))boundaries[i+1]=Math.min(boundaries[i+1],Math.sqrt(boundaries[i]**2+2*g.accel*g.length));}
 let clock=0;const profiles=[],fixed=[],lineTimes=new Map();
 const distanceTime=(p,d)=>{if(d<=0)return 0;if(!Number.isFinite(p.accel))return d/p.peak;if(d<=p.dAccel)return (Math.sqrt(p.v0*p.v0+2*p.accel*d)-p.v0)/p.accel;if(d<=p.dAccel+p.dCruise)return p.tAccel+(d-p.dAccel)/p.peak;const left=Math.max(0,p.length-d);return p.duration-(Math.sqrt(p.v1*p.v1+2*p.accel*left)-p.v1)/p.accel;};
 for(let k=0;k<groups.length;k++){
  const g=groups[k];if(!lineTimes.has(g.line))lineTimes.set(g.line,{start:clock,end:clock});g.start=clock;
  if(g.kind!=='motion'){
   const m=model.moves[g.indices[0]];m.start=clock;clock+=g.duration;m.end=clock;fixed.push({start:m.start,end:m.end});
  }else{
   const v0=boundaries[k],v1=boundaries[k+1],a=g.accel,D=g.length,peak=Number.isFinite(a)?Math.min(g.speed,Math.sqrt(Math.max(0,a*D+(v0*v0+v1*v1)/2))):g.speed;
   const dAccel=Number.isFinite(a)?Math.max(0,(peak*peak-v0*v0)/(2*a)):0,dDecel=Number.isFinite(a)?Math.max(0,(peak*peak-v1*v1)/(2*a)):0,dCruise=Math.max(0,D-dAccel-dDecel),tAccel=Number.isFinite(a)?Math.max(0,(peak-v0)/a):0,tDecel=Number.isFinite(a)?Math.max(0,(peak-v1)/a):0,tCruise=peak?dCruise/peak:0;
   const p={start:clock,length:D,accel:a,v0,v1,peak,dAccel,dCruise,tAccel,tCruise,duration:tAccel+tCruise+tDecel,line:g.line+1,feed:g.state.feed,speedFactor:g.state.factor};const index=profiles.push(p)-1;let offset=0;
   for(const i of g.indices){const m=model.moves[i],length=g.pureE?Math.abs(m.deltaE):Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0)*(g.chord?D/g.chord:1);m.start=clock+distanceTime(p,offset);m.end=clock+distanceTime(p,offset+length);m.motionProfile=index;m.motionOffset=offset;m.motionLength=length;offset+=length;}
   clock+=p.duration;
  }
  g.end=clock;lineTimes.get(g.line).end=clock;
 }
 const rows=[...lineTimes].sort((a,b)=>a[0]-b[0]),beforeLine=line=>{let lo=0,hi=rows.length;while(lo<hi){const mid=(lo+hi)>>1;if(rows[mid][0]<line)lo=mid+1;else hi=mid;}return lo?rows[lo-1][1].end:0;};
 for(const layer of model.layers)for(const s of layer.segments){const m=model.moves[s.timingMove];if(!m)throw Error('Segmento sin movimiento temporal');s.start=m.start;s.end=m.end;s.motionProfile=m.motionProfile;s.motionOffset=m.motionOffset;s.motionLength=m.motionLength;}
 for(const r of model.layerRanges){if(r){r.start=beforeLine(r.startLine);r.end=beforeLine(r.endLine);}}
 const macroRows=new Map();for(const g of groups)if(g.kind==='macro'){if(!macroRows.has(g.line))macroRows.set(g.line,[]);macroRows.get(g.line).push(g);}
 for(const c of model.toolChanges){const gs=macroRows.get(c.lineIndex)||[];if(gs.length){c.start=gs[0].start;c.end=gs.at(-1).end;const pickup=gs.find(g=>model.moves[g.indices[0]].pickupPause);if(pickup){c.pickupStart=pickup.start;c.pickupEnd=pickup.end;}}if(c.purgeEnd!=null)c.purgeEnd=null;}
 for(let i=0;i<model.layers.length;i++)if(!model.layerRanges[i]){const segs=model.layers[i].segments;model.layerRanges[i]={start:segs.reduce((n,s)=>Math.min(n,s.start),Infinity),end:segs.reduce((n,s)=>Math.max(n,s.end),0)};}
 for(const w of waits)w.time=beforeLine(w.line-1);
 model.duration=clock;model.fixedTiming=fixed;model.motionProfiles=profiles;model.commandTiming={version:1,commands:groups.length,settings,thermalWaits:waits,warnings,toolMacroTiming:'Profile/measured estimate; firmware T internals are not in the file',junctionTiming:'Explicit square-corner velocity or profile axis jerk; firmware look-ahead may differ',physicalSynchronizationVerified:false};return model;
}
function planCompactPrintTiming(model,text,existingLines=null){ const compact=!!model.moves.compactStore,optimized=!!model.moves.compactStore?.optimized,rows=compact?(typeof compactRows==='function'?compactRows:require('./packed_model.js').compactRows):null;
 const lines=existingLines||text.split(/\r?\n/),profile=(name,fallback)=>{const value=text.match(new RegExp('^\\s*;\\s*'+name+'\\s*=\\s*([\\d.]+)','im'));return value&&+value[1]>0?+value[1]:fallback;};
 const caps=['x','y','z','e'].map(a=>profile('machine_max_speed_'+a,Infinity)),accCaps=['x','y','z','e'].map(a=>profile('machine_max_acceleration_'+a,Infinity));
 let state={feed:1200,factor:1,velocity:Infinity,accel:profile('default_acceleration',0),retractAccel:profile('machine_max_acceleration_retracting',0),caps,accCaps,jerk:['x','y','z','e'].map(a=>profile('machine_max_jerk_'+a,0)),scv:null,epoch:0},states=[],warnings=[],waits=[],settings=0;
 const warn=(line,command,reason)=>{if(warnings.length<64)warnings.push({line:line+1,command,reason});};
 for(let i=0;i<lines.length;i++){
  if(compact&&i%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'timing',stage:'settings',line:i,total:lines.length}});
  const line=lines[i].split(';')[0].replace(/\([^)]*\)/g,'').trim().toUpperCase();
  if(line){
   if(/^(?:G20|G93|G95)(?:\s|$)/.test(line))throw Error('Modo de unidades/avance no admitido en línea '+(i+1));
   const words={};for(const v of line.matchAll(/(?:^|\s)([A-Z])\s*(-?\d*\.?\d+)/g))words[v[1]]=+v[2];
   if(/^SET_VELOCITY_LIMIT(?:\s|$)/.test(line)){
    const w={};for(const v of line.matchAll(/([A-Z_]+)\s*=\s*(-?\d*\.?\d+)/g))w[v[1]]=+v[2];state={...state};
    if(w.ACCEL>0)state.accel=w.ACCEL;
    if(w.VELOCITY>0)state.velocity=w.VELOCITY;
    if(w.SQUARE_CORNER_VELOCITY>=0)state.scv=w.SQUARE_CORNER_VELOCITY;
    if(w.MINIMUM_CRUISE_RATIO>0||w.ACCEL_TO_DECEL>0)warn(i,'SET_VELOCITY_LIMIT','Firmware cruise/look-ahead policy not reproduced');settings++;
   }
   if(/^M204(?:\s|$)/.test(line)){state={...state,accel:words.S>0?words.S:words.P>0&&words.T>0?Math.min(words.P,words.T):words.P>0?words.P:words.T>0?words.T:state.accel,retractAccel:words.R>0?words.R:state.retractAccel};settings++;}
   if(/^M20[135](?:\s|$)/.test(line)){
    state={...state};const field=line.startsWith('M201')?'accCaps':line.startsWith('M203')?'caps':'jerk';state[field]=state[field].map((v,j)=>words['XYZE'[j]]>=0?words['XYZE'[j]]:v);if(words.J>0)warn(i,'M205 J','Junction-deviation policy not reproduced');settings++;
   }
   if(/^M220(?:\s|$)/.test(line)&&words.S>0)state={...state,factor:words.S/100};
   if(/^G0?[0123](?:\s|$)/.test(line)&&words.F>0)state={...state,feed:words.F};
   if(/^(?:M109|M190|M191)(?:\s|$)/.test(line)){waits.push({line:i+1,command:line.split(/\s/)[0],target:words.S??words.R??null,tool:words.T??null,seconds:null,reason:'Temperature-dependent wait; no measured execution time'});state={...state,epoch:state.epoch+1};}
   if(/^(?:M400|G0?4|T\d+)(?:\s|$)/.test(line))state={...state,epoch:state.epoch+1};
   if(/^(?:G10|G11|G28|G29|BED_MESH_CALIBRATE|QUAD_GANTRY_LEVEL|PRINT_START)(?:\s|$)/.test(line))warn(i,line.split(/\s/)[0],'Internal firmware operation has no explicit duration');
  }
  if(!compact||states.at(-1)?.value!==state){if(compact)states.push({line:i,value:state});else states[i]=state;}
 }
 const stateAt=line=>{if(!compact)return states[line]||state;let lo=0,hi=states.length;while(lo<hi){const mid=(lo+hi)>>1;if(states[mid].line<=line)lo=mid+1;else hi=mid;}return states[Math.max(0,lo-1)]?.value||state;};
 const groups=compact?rows({indices:"range",state:"reference",entryDir:"vector4",exitDir:"vector4"},null,optimized):[];
 for(let i=0;i<model.moves.length;i++){
  if(compact&&i%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'timing',stage:'index',line:i,total:model.moves.length}});
  const m=model.moves[i],last=groups.at(-1),kind=m.timingKind||'motion';
  if(kind==='motion'&&last?.kind===kind&&last.line===m.lineIndex){last.indices.push(i);continue;}
  groups.push({kind,line:m.lineIndex,indices:[i],state:stateAt(m.lineIndex)});
 }
 let groupProgress=0;for(const g of groups){
  if(compact&&groupProgress++%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'groups',line:groupProgress,total:groups.length}});
  const ms=g.indices.map(i=>model.moves[i]),first=ms[0],last=ms.at(-1);if(!optimized||g.kind!=='motion'){g.oldStart=first.start;g.oldEnd=last.end;}
  if(g.kind!=='motion'){g.duration=g.oldEnd-g.oldStart;continue;}
  const chord=ms.reduce((n,m)=>n+Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0),0);if(!optimized||ms.length>1||first.commandLength!=null)g.chord=chord;
  g.length=first.commandLength??chord;g.deltaE=ms.reduce((n,m)=>n+(m.deltaE||0),0);g.pureE=g.length===0;
  if(g.pureE)g.length=Math.abs(g.deltaE);
  const direction=m=>{const d=Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0);return d?[ (m.x1-m.x0)/d,(m.y1-m.y0)/d,(m.z1-m.z0)/d,g.deltaE/Math.max(g.length,1e-12)]:[0,0,0,Math.sign(g.deltaE)];};
  const entryDir=direction(first);if(!optimized){g.entryDir=entryDir;g.exitDir=direction(last);}
  g.speed=Math.min(g.state.feed/60*g.state.factor,g.pureE?Infinity:g.state.velocity);g.accel=g.pureE?g.state.retractAccel||g.state.accel:g.state.accel;
  // Axis limits apply to actual commanded velocity, including extrusion ratio.
  const ratio=g.pureE?[0,0,0,1]:entryDir.map((v,j)=>j===3?Math.abs(g.deltaE)/g.length:Math.max(...ms.map(m=>{const d=Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0);return d?Math.abs([m.x1-m.x0,m.y1-m.y0,m.z1-m.z0][j])/d:0;})));
  for(let j=0;j<4;j++)if(ratio[j]>0){if(g.state.caps[j]>0)g.speed=Math.min(g.speed,g.state.caps[j]/ratio[j]);if(g.state.accCaps[j]>0)g.accel=g.accel>0?Math.min(g.accel,g.state.accCaps[j]/ratio[j]):g.state.accCaps[j]/ratio[j];}
  if(!g.accel){g.accel=Infinity;warn(g.line,'motion','No acceleration supplied; nominal feed only');}
  if(!(g.speed>0)&&g.length>0)throw Error('Velocidad inválida en línea '+(g.line+1));
 }
 const groupDir=(g,exit)=>{const m=model.moves[g.indices[exit?g.indices.length-1:0]],d=Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0);return d?[(m.x1-m.x0)/d,(m.y1-m.y0)/d,(m.z1-m.z0)/d,g.deltaE/Math.max(g.length,1e-12)]:[0,0,0,Math.sign(g.deltaE)];};
 const boundaries=new Float64Array(groups.length+1);
 for(let i=1;i<groups.length;i++){
  if(compact&&i%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'junctions',line:i,total:groups.length}});
  const a=groups[i-1],b=groups[i];if(a.kind!=='motion'||b.kind!=='motion'||a.pureE||b.pureE||a.state.epoch!==b.state.epoch)continue;
  const exit=optimized?groupDir(a,true):a.exitDir,entry=optimized?groupDir(b,false):b.entryDir;let v=Math.min(a.speed,b.speed);for(let j=0;j<4;j++){const delta=Math.abs(exit[j]-entry[j]),limit=Math.min(a.state.jerk[j],b.state.jerk[j]);if(delta>1e-8&&limit>0)v=Math.min(v,limit/delta);}
  if(a.state.scv!=null&&b.state.scv!=null){const dot=Math.max(-1,Math.min(1,exit.slice(0,3).reduce((n,x,j)=>n+x*entry[j],0))),sin=Math.sqrt((1+dot)/2),scv=Math.min(a.state.scv,b.state.scv);if(sin<1-1e-10)v=Math.min(v,Math.sqrt(scv*scv*(Math.SQRT2-1)*sin/Math.max(1e-12,1-sin)));}
  else if(a.state.jerk.slice(0,3).every(v=>!v)&&exit.slice(0,3).some((v,j)=>Math.abs(v-entry[j])>1e-8))v=0;
  boundaries[i]=v;
 }
 for(let i=groups.length-1;i>=0;i--){if(compact&&i%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'lookahead-backward',current:groups.length-i,total:groups.length}});const g=groups[i];if(g.kind==='motion'&&Number.isFinite(g.accel))boundaries[i]=Math.min(boundaries[i],Math.sqrt(boundaries[i+1]**2+2*g.accel*g.length));}
 for(let i=0;i<groups.length;i++){if(compact&&i%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'lookahead-forward',current:i,total:groups.length}});const g=groups[i];if(g.kind==='motion'&&Number.isFinite(g.accel))boundaries[i+1]=Math.min(boundaries[i+1],Math.sqrt(boundaries[i]**2+2*g.accel*g.length));}
 let clock=0;const profiles=compact?rows():[],fixed=[],lineTimes=compact?null:new Map();
 const distanceTime=(p,d)=>{if(d<=0)return 0;if(!Number.isFinite(p.accel))return d/p.peak;if(d<=p.dAccel)return (Math.sqrt(p.v0*p.v0+2*p.accel*d)-p.v0)/p.accel;if(d<=p.dAccel+p.dCruise)return p.tAccel+(d-p.dAccel)/p.peak;const left=Math.max(0,p.length-d);return p.duration-(Math.sqrt(p.v1*p.v1+2*p.accel*left)-p.v1)/p.accel;};
 for(let k=0;k<groups.length;k++){
  if(compact&&k%25000===0&&typeof importScripts==='function')postMessage({progress:{phase:'timing',stage:'apply',line:k,total:groups.length}});
  const g=groups[k];if(lineTimes&&!lineTimes.has(g.line))lineTimes.set(g.line,{start:clock,end:clock});if(!optimized||g.kind!=='motion')g.start=clock;
  if(g.kind!=='motion'){
   const m=model.moves[g.indices[0]];m.start=clock;clock+=g.duration;m.end=clock;fixed.push({start:m.start,end:m.end});
  }else{
   const v0=boundaries[k],v1=boundaries[k+1],a=g.accel,D=g.length,peak=Number.isFinite(a)?Math.min(g.speed,Math.sqrt(Math.max(0,a*D+(v0*v0+v1*v1)/2))):g.speed;
   const dAccel=Number.isFinite(a)?Math.max(0,(peak*peak-v0*v0)/(2*a)):0,dDecel=Number.isFinite(a)?Math.max(0,(peak*peak-v1*v1)/(2*a)):0,dCruise=Math.max(0,D-dAccel-dDecel),tAccel=Number.isFinite(a)?Math.max(0,(peak-v0)/a):0,tDecel=Number.isFinite(a)?Math.max(0,(peak-v1)/a):0,tCruise=peak?dCruise/peak:0;
   const p={start:clock,length:D,accel:a,v0,v1,peak,dAccel,dCruise,tAccel,tCruise,duration:tAccel+tCruise+tDecel,line:g.line+1,feed:g.state.feed,speedFactor:g.state.factor};const index=profiles.push(p)-1;let offset=0;
   for(const i of g.indices){const m=model.moves[i],length=g.pureE?Math.abs(m.deltaE):Math.hypot(m.x1-m.x0,m.y1-m.y0,m.z1-m.z0)*(g.chord?D/g.chord:1);m.start=clock+distanceTime(p,offset);m.end=clock+distanceTime(p,offset+length);m.motionProfile=index;m.motionOffset=offset;m.motionLength=length;offset+=length;}
   clock+=p.duration;
  }
  g.end=clock;if(lineTimes)lineTimes.get(g.line).end=clock;
  if(optimized&&((k+1)%8192===0||k===groups.length-1)){const block=Math.floor(k/8192);for(const [name,field] of Object.entries(groups.compactStore.fields))if(!['line','end','start','kind','indices'].includes(name))field.chunks[block]=null;}
 }
 const timeRows=compact?groups:[...lineTimes].sort((a,b)=>a[0]-b[0]),beforeLine=line=>{let lo=0,hi=timeRows.length;while(lo<hi){const mid=(lo+hi)>>1;if((compact?timeRows[mid].line:timeRows[mid][0])<line)lo=mid+1;else hi=mid;}return lo?(compact?timeRows[lo-1].end:timeRows[lo-1][1].end):0;};
 for(const layer of model.layers)for(const s of layer.segments){const m=model.moves[s.timingMove];if(!m)throw Error('Segmento sin movimiento temporal');s.start=m.start;s.end=m.end;s.motionProfile=m.motionProfile;s.motionOffset=m.motionOffset;s.motionLength=m.motionLength;}
 for(const r of model.layerRanges){if(r){r.start=beforeLine(r.startLine);r.end=beforeLine(r.endLine);}}
 const macroRows=new Map();for(const g of groups)if(g.kind==='macro'){if(!macroRows.has(g.line))macroRows.set(g.line,[]);macroRows.get(g.line).push(g);}
 for(const c of model.toolChanges){const gs=macroRows.get(c.lineIndex)||[];if(gs.length){c.start=gs[0].start;c.end=gs.at(-1).end;const pickup=gs.find(g=>model.moves[g.indices[0]].pickupPause);if(pickup){c.pickupStart=pickup.start;c.pickupEnd=pickup.end;}}if(c.purgeEnd!=null)c.purgeEnd=null;}
 for(let i=0;i<model.layers.length;i++)if(!model.layerRanges[i]){const segs=model.layers[i].segments;model.layerRanges[i]={start:segs.reduce((n,s)=>Math.min(n,s.start),Infinity),end:segs.reduce((n,s)=>Math.max(n,s.end),0)};}
 for(const w of waits)w.time=beforeLine(w.line-1);
 model.duration=clock;model.fixedTiming=fixed;model.motionProfiles=profiles;model.commandTiming={version:1,commands:groups.length,settings,thermalWaits:waits,warnings,toolMacroTiming:'Profile/measured estimate; firmware T internals are not in the file',junctionTiming:'Explicit square-corner velocity or profile axis jerk; firmware look-ahead may differ',physicalSynchronizationVerified:false};return model;
}
function printTimingFraction(model,move,time){
 if(time<=move.start)return 0;if(time>=move.end)return 1;
 const p=model.motionProfiles?.[move.motionProfile];if(!p||!(move.motionLength>0))return move.end>move.start?(time-move.start)/(move.end-move.start):1;
 const t=Math.max(0,Math.min(p.duration,time-p.start));let distance;
 if(!Number.isFinite(p.accel))distance=t*p.peak;
 else if(t<p.tAccel)distance=p.v0*t+.5*p.accel*t*t;
 else if(t<p.tAccel+p.tCruise)distance=p.dAccel+p.peak*(t-p.tAccel);
 else{const left=p.duration-t;distance=p.length-(p.v1*left+.5*p.accel*left*left);}
 return Math.max(0,Math.min(1,(distance-move.motionOffset)/move.motionLength));
}
// Start evidence for the shared non-Creator branch. A percentage can remain
// zero on early layers; it is not a preparation flag. No camera is required.
// Phase metadata only: the geometry, command order, waits and durations stay intact.
function buildPrintPhasePlan(model,text){
 const roles=new Uint8Array(model.moves.length),compact=!!model.moves.compactStore,lines=text.length>100000000?(typeof indexedGcodeLines==='function'?indexedGcodeLines:require('./packed_model.js').indexedGcodeLines)(text):text.split(/\r?\n/),context=compact?new Uint8Array(lines.length):[];let layer=false,role=0,markers=false;const commandContext=model.scene?.nativePositionMode==='moonraker-live-position',objectNames=new Set(),objectEvents=[];
 for(let i=0;i<lines.length;i++){
  const line=lines[i];
  const object=line.match(/^\s*EXCLUDE_OBJECT_DEFINE\s+NAME=(?:"([^"]+)"|(\S+))/i);if(commandContext&&object&&objectNames.size<4096)objectNames.add(object[1]||object[2]);
  const boundary=line.match(/^\s*EXCLUDE_OBJECT_(START|END)\b(?:.*?\bNAME=(?:"([^"]+)"|(\S+)))?/i);if(commandContext&&boundary)objectEvents.push({line:i,name:boundary[1].toUpperCase()==='START'?(boundary[2]||boundary[3]||null):null});
  if(/^\s*;(?:LAYER_CHANGE\s*$|LAYER:\s*-?\d+|layer\s+\d+)/i.test(line)){layer=true;markers=true;role=0;}
  const type=line.match(/^\s*;\s*(?:TYPE|FEATURE)\s*:\s*(.*)/i)?.[1]||'';
  if(/prime tower|wipe tower/i.test(type)||/^\s*;\s*WIPE_TOWER_START/i.test(line))role=2;
  else if(/^\s*;\s*WIPE_TOWER_END/i.test(line))role=0;
  else if(type)role=/custom|start|prime line|purge line|wipe line/i.test(type)?1:3;
  context[i]=compact?(role|(layer?4:0)):{layer,role};
 }
 const names=[...objectNames],objectIds=new Map();for(let i=0;i<names.length;i++){const key=names[i].toUpperCase();objectIds.set(key,objectIds.has(key)?0:i+1);}
 const objectIndices=commandContext?new Uint16Array(model.moves.length):null;let objectEvent=0,currentObject=0;
 let firstJob=null,firstObject=null,firstTower=null;
 for(let i=0;i<model.moves.length;i++){
  const m=model.moves[i],v=context[m.lineIndex],c=compact?{role:(v||0)&3,layer:!!((v||0)&4)}:v||{layer:false,role:0};
  while(objectEvent<objectEvents.length&&objectEvents[objectEvent].line<=m.lineIndex){const ev=objectEvents[objectEvent++];currentObject=ev.name?objectIds.get(ev.name.toUpperCase())||0:0;}if(objectIndices)objectIndices[i]=currentObject;
  const dep=m.extruding&&Math.hypot(m.x1-m.x0,m.y1-m.y0)>1e-6;
  const r=m.purge||c.role===2?2:c.role===1?1:c.layer||c.role===3?3:1;roles[i]=r;
  if(dep&&r!==1){if(firstJob==null)firstJob=i;if(r===2&&firstTower==null)firstTower=i;if(r===3&&firstObject==null)firstObject=i;}
 }
 const barriers=[];if(firstJob!=null)barriers.push({move:firstJob,time:model.moves[firstJob].start,line:model.moves[firstJob].lineIndex,role:roles[firstJob]===2?'tower':'object',code:roles[firstJob]});
 if(firstObject!=null&&firstObject!==firstJob)barriers.push({move:firstObject,time:model.moves[firstObject].start,line:model.moves[firstObject].lineIndex,role:'object',code:3});
 for(let i=0;i<barriers.length;i++){
  const b=barriers[i],range=(model.layerRanges||[]).find(v=>v&&v.start<=b.time&&v.end>b.time),nextChange=(model.toolChanges||[]).find(v=>v.lineIndex>b.line);
  let end=barriers[i+1]?.move!=null?barriers[i+1].move-1:model.moves.length-1;
  if(range){while(end>b.move&&model.moves[end].start>=range.end)end--;}
  if(nextChange){while(end>b.move&&model.moves[end].lineIndex>=nextChange.lineIndex)end--;}
  b.endMove=end;
 }
 const objectTime=firstObject==null?null:model.moves[firstObject].start;
 const stopLine=firstObject==null?lines.length:model.moves[firstObject].lineIndex+8;const startupCommands=lines.slice(0,stopLine).map((v,i)=>({line:i+1,command:v.split(';')[0].trim()})).filter(v=>/^(?:G\d|M\d|T\d)/i.test(v.command)).slice(0,128).map(v=>({...v,command:v.command.slice(0,300)}));
 const prefix=!commandContext||firstObject==null?'':lines.slice(0,model.moves[firstObject].lineIndex+1).join('\r\n')+'\r\n';
 let commandedEntryBytes=prefix?0:null;for(const ch of prefix){const n=ch.codePointAt(0);commandedEntryBytes+=n<=127?1:n<=2047?2:n<=65535?3:4;}
 return {schema:1,roles,barriers,startupCommands,...(commandContext?{objectNames:names,objectIndices,commandedEntryBytes}:{}),thermalOperations:buildThermalOperations(model,lines),prefixEnd:firstJob==null?null:model.moves[firstJob].start,objectStart:objectTime,towerStart:firstTower==null?null:model.moves[firstTower].start,source:markers?'file-layer-and-feature-markers':'file-feature-markers',classified:firstJob!=null,physicalSynchronizationVerified:false};
}
function filePlaybackPhase(model,time){
 if(!model.phasePlan?.classified)return 'unclassified-estimate';
 let lo=0,hi=model.moves.length-1;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<time)lo=mid+1;else hi=mid;}
 return model.phasePlan.roles[lo]===2?'tower':model.phasePlan.roles[lo]===3?'object':time<(model.phasePlan.objectStart??Infinity)?'initial-purge':'file-custom-operation';
}
function startupMatchWindow(task,model){
 const s=task.startupClock,b=model.phasePlan?.barriers?.[s?.done||0];
 if(!s||!b||s.waitingJoin||s.key!==task.commandClock?.key)return null;
 const previous=s.done?model.phasePlan.barriers[s.done-1]:null;
 return {from:previous?.time||0,to:b.time,fromMove:previous?.move||0,toMove:b.move-1};
}
function nativeStartupPlayback(task,model,raw,pose,base,proposed,now,active){
 const plan=model.phasePlan,c=task.commandClock;
 if(!plan||!model.scene?.shared||model.scene.creatorProfile)return null;
 if(model.scene.nativePositionMode!=='ad5x-detail-coordinate'&&!Array.isArray(raw?.position)&&!task.startupClock)return null;
 if(!plan.classified){task.startupPlayback={schema:1,key:c?.key||'',phase:'unclassified',held:false,objectStarted:null,reason:'file-phase-markers-unavailable'};return null;}
 const key=c?.key||raw?.filename||'';let s=task.startupClock;
 if(!s||s.key!==key||s.model!==model)s=task.startupClock={key,model,done:0,pair:null,stamp:null,pose:null,intervals:[],objectStarted:false,observedPreparation:false,events:[]};
 if(c?.prepared&&!c.started)s.observedPreparation=true;
 if(!active&&!c?.started&&!s.observedPreparation&&c?.layer>2){s.waitingJoin=true;task.startupPlayback={schema:1,key,phase:'joining',held:false,objectStarted:null,reason:'waiting-trusted-current-layer-anchor'};return null;}
 if(active&&!s.activated){s.activated=true;s.waitingJoin=false;if(!s.observedPreparation&&c?.reason!=='file-origin'&&c?.layer>2){s.done=plan.barriers.length;s.objectStarted=plan.objectStart!=null;s.lateJoin=true;s.events.push({stamp:raw.timestamp,reason:'validated-late-join',time:proposed});}}
 // The initial anchor already confirmed two unique positions after the prefix.
 if(active&&c?.reason==='native-first-layer-anchor'&&s.done===0&&c.startEvidence?.source==='two-native-first-layer-positions'){
  const b=plan.barriers[0];s.done=1;s.objectStarted=b?.role==='object';s.reason='confirmed-'+b?.role;s.pair=null;s.events=s.events.concat({stamp:c.nativeInitialAnchor.acceptedAt,reason:'initial-anchor-confirms-'+b?.role,time:proposed}).slice(-8);
 }
 const newer=pose&&(s.stamp==null||pose.timestamp>s.stamp);let release=null;
 if(!active)s.pair=null;
 if(newer){
  if(s.stamp!=null){const dt=pose.timestamp-s.stamp;if(dt>0&&dt<=15000)s.intervals=s.intervals.concat(dt).slice(-8);}
  const b=plan.barriers[s.done],previous=plan.barriers[s.done-1];
  if(active&&b){
   // A position still on any preceding phase cannot authorize a later phase.
   const prior=ad5xPathMatch(model,pose,b.time,{from:previous?.time||0,to:b.time,fromMove:previous?.move||0,toMove:b.move-1});
   const upper=b.endMove??model.moves.length-1;
   const match=ad5xPathMatch(model,pose,b.time,{from:b.time,to:model.duration,fromMove:b.move,toMove:upper,role:b.code,depositionOnly:true});
   const changed=s.pose&&Math.hypot(pose.x-s.pose.x,pose.y-s.pose.y,pose.z-s.pose.z)>.02;
   const p=s.pair,dt=p?(pose.timestamp-p.stamp)/1000:0,advance=p&&match.time!=null?match.time-p.time:0;
   const unique=raw.slotChanging!==true&&match.status==='matched'&&!['matched','ambiguous-path'].includes(prior.status);
   const coherent=unique&&changed&&p&&dt>0&&dt<=15&&advance>.02&&advance<=dt*1.75+2;
   if(coherent){
    const age=Math.max(0,Math.min(3.5,(now-pose.timestamp)/1000));s.done++;s.objectStarted=s.objectStarted||b.role==='object';
    const next=plan.barriers[s.done],time=Math.min(next?.time??model.duration,match.time+age);
    s.events=s.events.concat({stamp:pose.timestamp,reason:(pose.commanded?'two-commanded-positions-estimate-':'two-native-positions-confirm-')+b.role,time,line:model.moves[match.index].lineIndex}).slice(-8);s.pair=null;release={time,released:true,match};
   }else s.pair=unique?{stamp:pose.timestamp,time:match.time}:null;
   s.reason=match.status==='logical-tool-unconfirmed'?'logical-tool-unconfirmed':coherent?'confirmed-'+b.role:unique?'waiting-moving-position-pair':prior.status==='matched'||prior.status==='ambiguous-path'?'position-still-in-prior-phase':'phase-position-unconfirmed';
  }
  s.stamp=pose.timestamp;s.pose={x:pose.x,y:pose.y,z:pose.z};
 }
 const next=plan.barriers[s.done],held=!!(next&&active&&proposed>=next.time);
 const time=release?.time??(held?next.time:proposed);
 const sorted=[...s.intervals].sort((a,b)=>a-b),interval=sorted.length?sorted[Math.floor(sorted.length/2)]:null;
 const phase=!c?.started?'preparation':!s.done?'initial-purge':s.objectStarted?'object':'tower';
 task.startupPlayback={schema:1,key,phase,held,objectStarted:s.objectStarted,reason:s.reason||'waiting-phase-evidence',time,barrier:next?{...next}:null,events:[...s.events],sampleIntervalMs:interval,latestPositionStamp:s.stamp,lateJoin:!!s.lateJoin,classified:plan.classified,observationSource:pose?.source||null,physicalSynchronizationVerified:false};
 c.objectStarted=s.objectStarted;c.startupPhase=phase;c.playbackHeld=held;
 return release||held?{time,held,released:!!release,match:release?.match}:null;
}
// Optional first-layer anchor from two unique, ordered native positions.
// This is file-path evidence, not confirmation that filament was extruded.
function nativeFirstLayerAnchor(c,model,raw,r,now,fresh,valid,reheating){
 if(model.scene?.creatorProfile||model.scene?.nativePositionMode==='ad5x-detail-coordinate'||raw?.positionSource!=='creality.curPosition'||model.scene?.physicalHeads!==1)return null;
 if(c.started)return null;
 const xyz=raw.position,stamp=raw.positionObservedAt,range=model.layerRanges?.[0],barrier=model.phasePlan?.barriers?.[0];
 const eligible=fresh&&valid&&!reheating&&raw.status==='printing'&&raw.layer===1&&r.layer===1&&raw.elapsed>0&&Number.isFinite(stamp)&&now-stamp<=1500&&now>=stamp-1000&&Array.isArray(xyz)&&xyz.length===3&&xyz.every(Number.isFinite)&&range&&barrier&&barrier.time<range.end&&Math.abs(xyz[2]-model.layers[0].z)<=.08;
 let s=c.nativeInitialAnchor;if(!s)s=c.nativeInitialAnchor={stamp:null,pair:null,reason:'waiting-native-path'};
 if(!eligible){s.pair=null;s.reason='ineligible-native-position';return null;}
 if(s.stamp!=null&&stamp<=s.stamp)return null;
 s.stamp=stamp;const pose={x:xyz[0],y:xyz[1],z:xyz[2],timestamp:stamp};
 const match=ad5xPathMatch(model,pose,range.start,{from:Math.max(range.start,barrier.time),to:range.end,fromMove:barrier.move,toMove:barrier.endMove,depositionOnly:true});
 const prior=barrier.move>0?ad5xPathMatch(model,pose,0,{from:0,to:barrier.time,fromMove:0,toMove:barrier.move-1}):{status:'unavailable'};
 const unique=match.status==='matched'&&!['matched','ambiguous-path'].includes(prior.status),pair=s.pair,dt=pair?(stamp-pair.stamp)/1000:0,advance=pair?match.time-pair.time:0;
 const changed=pair&&Math.hypot(pose.x-pair.x,pose.y-pair.y,pose.z-pair.z)>.02;
 if(unique&&changed&&dt>0&&dt<=15&&advance>=.02&&advance<=dt*1.75+2){
  const time=Math.min(range.end-.000001,match.time+Math.max(0,(now-stamp)/1000));s.reason='two-native-first-layer-positions';s.acceptedAt=stamp;s.time=time;s.pair=null;return {time,stamp,source:s.reason,physicalSynchronizationVerified:false};
 }
 s.pair=unique?{stamp,time:match.time,x:pose.x,y:pose.y,z:pose.z}:null;s.reason=unique?'confirming-native-first-layer':match.status;return null;
}
function sharedPrintStartEvidence(c,raw,r,fresh,valid,reheating){
 if(c.started)return {allowed:true,source:'already-started'};
 const e=c.startEvidence||(c.startEvidence={stamp:null,elapsed:null,meters:null,layer:null,pending:null,allowed:false,source:'waiting-evidence'});
 if(!fresh||!valid){e.pending=null;e.allowed=false;return e;}
 if(raw.status!=='printing'||reheating){e.pending=null;e.allowed=false;if(raw.timestamp!==e.stamp){e.stamp=raw.timestamp;e.elapsed=raw.elapsed;e.meters=raw.cumulativeMeters;if(Number.isInteger(r.layer)&&r.layer>=1&&raw.layer===r.layer)e.layer=r.layer;}return e;}
 if(raw.timestamp===e.stamp)return e;
 const forward=Number.isFinite(raw.elapsed)&&Number.isFinite(e.elapsed)&&raw.elapsed>e.elapsed;
 const material=Number.isFinite(raw.cumulativeMeters)&&Number.isFinite(e.meters)&&raw.cumulativeMeters>e.meters+0.000001;
 const matchingLayer=Number.isInteger(r.layer)&&r.layer>=1&&raw.layer===r.layer;
 e.anchorLayer=null;
 if(forward&&material&&matchingLayer){e.allowed=true;e.source='filament-counter-advance';}
 else if(Number.isFinite(raw.progress)&&raw.progress>0&&raw.elapsed>0){e.allowed=true;e.source='positive-progress';}
 else if(e.pending&&forward&&matchingLayer&&r.layer>=e.pending.layer&&raw.timestamp-e.pending.stamp>=2500){e.allowed=true;e.anchorLayer=r.layer;e.source='confirmed-layer-advance';e.pending=null;}
 else if(forward&&matchingLayer&&e.layer>=1&&r.layer>e.layer){e.pending={layer:r.layer,stamp:raw.timestamp};}
 else if(!matchingLayer||e.pending&&r.layer<e.pending.layer)e.pending=null;
 e.stamp=raw.timestamp;e.elapsed=raw.elapsed;e.meters=raw.cumulativeMeters;e.layer=matchingLayer?r.layer:e.layer;
 return e;
}
// File metadata only. No timing, coordinates or printer commands are rewritten.
function buildThermalOperations(model,lines){
 const points=[];let selected=0;
 const before=line=>{let lo=0,hi=model.moves.length;while(lo<hi){const m=(lo+hi)>>1;if(model.moves[m].lineIndex<line)lo=m+1;else hi=m;}return lo?model.moves[lo-1].end:0;};
 for(let i=0;i<lines.length;i++){
  const code=lines[i].split(';')[0].trim().toUpperCase(),t=code.match(/^T(\d+)(?:\s|$)/);if(t)selected=+t[1];
  if(!/^M10[49](?:\s|$)/.test(code))continue;
  const word={};for(const m of code.matchAll(/(?:^|\s)([STR])\s*(-?\d*\.?\d+)/g))word[m[1]]=+m[2];
  if(!Number.isFinite(word.S??word.R))continue;
  points.push({line:i+1,command:code.split(/\s/)[0],tool:word.T??selected,target:word.S??word.R,cooling:word.R!=null,time:before(i)});
 }
 const waits=(model.commandTiming?.thermalWaits||[]).map(w=>({...w,...(w.command==='M109'?{tool:points.find(p=>p.line===w.line)?.tool??w.tool,cooling:!!points.find(p=>p.line===w.line)?.cooling}:{cooling:/\bR\s*[-\d.]/i.test(lines[w.line-1]||'')})}));
 const operations=(model.toolChanges||[]).map((change,index)=>{
  const line=change.lineIndex+1,next=model.toolChanges[index+1]?.lineIndex??lines.length;
  const cooldown=points.filter(p=>p.line<line&&p.line>line-12&&p.tool===change.from&&p.command==='M104'&&p.target<170).at(-1)||null;
  const heat=waits.find(w=>w.command==='M109'&&w.line>line&&w.line<=next&&w.tool===change.to)||null;
  let endLine=-1;for(let i=change.lineIndex+1;i<next;i++){if(/^\s*;\s*CP TOOLCHANGE END/i.test(lines[i])){endLine=i;break;}}
  return {index,line,from:change.from,to:change.to,start:change.start,end:change.end,cooldown,heat,purgeEnd:endLine>=0?before(endLine):null};
 });
 return {schema:1,waits,operations,source:'exact-file-thermal-commands',physicalSynchronizationVerified:false};
}
// Local evidence -> diagnosis -> permitted display assignment -> verification.
// This supervisor never changes a printer command or treats a spool as a head.
function headColorDistance(a,b){
 const chroma=c=>Math.max(...c)-Math.min(...c),hsv=c=>{const max=Math.max(...c),min=Math.min(...c),delta=max-min;let h=delta===0?0:max===c[0]?((c[1]-c[2])/delta)%6:max===c[1]?(c[2]-c[0])/delta+2:(c[0]-c[1])/delta+4;return {h:(h*60+360)%360,s:max?delta/max:0,v:max/255};};
 const x=hsv(a),y=hsv(b),xc=chroma(a)>=16&&x.s>=.18,yc=chroma(b)>=16&&y.s>=.18;
 // A dark chromatic blue must not become black simply because RGB is close.
 // Achromatic colours retain the prior luminance-sensitive distance.
 if(xc!==yc)return 400;
 if(!xc)return Math.hypot(...a.map((v,i)=>v-b[i]));
 const hue=Math.min(Math.abs(x.h-y.h),360-Math.abs(x.h-y.h));
 return Math.hypot(hue*2,(x.s-y.s)*50,(x.v-y.v)*35);
}
function nativeSelectedHead(raw,n){
 if(Number.isInteger(raw.activeTool)&&raw.activeTool>=0&&raw.activeTool<n&&!/unverified|estimate|config|not-reported/i.test(String(raw.activeToolSource||'')))return raw.activeTool;
 const c5p=raw.machineModel==='Creator 5 Pro'&&raw.nativeNotices?.detail?.pid===41&&raw.nozzleCount===n&&raw.slots?.length===n;
 return c5p&&Number.isInteger(raw.reportedSlot)&&raw.reportedSlot>=1&&raw.reportedSlot<=n?raw.reportedSlot-1:null;
}
function headAssignmentAgent(task,model,raw,now,jobKey=''){
 const n=model.scene?.physicalHeads;
 if(!task||!model.scene?.shared||!(n>1)||!raw||!Array.isArray(raw.slots)&&!Array.isArray(raw.headMaterials)&&!Array.isArray(raw.planned)&&!raw.toolHeadMap)return null;
 const key=jobKey+'|'+raw.filename,stamp=raw.timestamp,heads=(raw.thermals||[]).filter(h=>/cabezal|nozzle|extrud/i.test(h.name||''));
 const c5p=raw.machineModel==='Creator 5 Pro'&&raw.nativeNotices?.detail?.pid===41&&raw.nozzleCount===n&&raw.slots?.length===n;
 const materials=Array.isArray(raw.headMaterials)?raw.headMaterials.map(v=>({slot:v.head+1,color:v.color,material:v.material})):c5p?raw.slots:null;
 const palette=(model.tools||[]).map(tool=>({tool,color:model.scene.colors?.[tool]||(raw.planned||[]).find(v=>v.tool===tool)?.color}));
 const signature=JSON.stringify([n,palette,materials?.map(v=>[v.slot,v.color,v.material])]);
 let s=task.headAssignment;
 if(!s||s.key!==key||s.model!==model||s.signature!==signature)s=task.headAssignment={key,model,signature,map:{},confirmed:{},pending:null,events:[],phase:'observing',verified:false,revision:0};
 s.active=!!materials&&(raw.nozzleCount==null||raw.nozzleCount===n);
 s.physicalColors=materials?Array.from({length:n},(_,i)=>materials.find(v=>v.slot===i+1)?.color||null):null;
 const event=e=>{s.events=[...s.events,{stamp,...e}].slice(-48);};
 if(!Number.isFinite(stamp)||now-stamp>15000||now-stamp< -1000||!raw.ok||!['printing','paused','heating'].includes(raw.status)){s.phase='stale';s.verified=false;return s;}
 if(s.stamp!=null&&stamp<=s.stamp)return s;
 const gap=s.stamp!=null&&stamp-s.stamp>15000;s.stamp=stamp;if(gap){s.pending=null;s.phase='observation-gap';s.verified=false;}
 if(raw.telemetryProtocol==='moonraker'&&['klipper-config-literal-activate-extruder','afc-config-explicit-map','afc-published-lane-map'].includes(raw.toolHeadMapSource)){
  const entries=Object.entries(raw.toolHeadMap||{}),valid=entries.length>0&&entries.every(([t,p])=>/^\d+$/.test(t)&&+t<n&&Number.isInteger(p)&&p>=0&&p<n)&&new Set(entries.map(v=>v[1])).size===entries.length;
  if(valid){const map=Object.fromEntries(entries),changed=JSON.stringify(s.map)!==JSON.stringify(map);s.active=true;s.map=map;s.phase='native-tool-map';s.verified=nativeSelectedHead(raw,n)!=null;s.logical=entries.find(([,p])=>p===raw.activeTool)?.[0];s.logical=s.logical==null?null:+s.logical;s.observed=raw.activeTool;s.revision+=changed?1:0;s.confirmed=Object.fromEntries(entries.map(([t])=>[t,stamp]));return s;}
 }
 if(!s.active){s.phase='missing-head-material-binding';s.verified=false;return s;}
 const cursor=task.commandClock&&commandPlaybackCursor(model,task.commandClock.time),logical=task.commandClock?.thermalWait?.status==='waiting-head-assignment'?task.commandClock.thermalWait.tool:cursor?.tool;
 if(!Number.isInteger(logical)||logical<0||logical>=n){s.phase='waiting-command-phase';s.verified=false;return s;}
 if(cursor.kind==='macro'&&!task.commandClock?.thermalWait){const op=(model.toolChanges||[]).find(o=>task.commandClock.time>=o.start&&task.commandClock.time<=o.end);s.phase='tracking-change';s.verified=!!op&&s.map[op.from]!=null&&s.map[op.to]!=null;return s;}
 s.logical=logical;
 const rgb=c=>/^#[a-f0-9]{6}$/i.test(c||'')?[1,3,5].map(i=>parseInt(c.slice(i,i+2),16)):null;
 const color=rgb(palette.find(v=>v.tool===logical)?.color);
 const choices=color?materials.filter(v=>Number.isInteger(v.slot)&&v.slot>=1&&v.slot<=n&&rgb(v.color)).map(v=>({physical:v.slot-1,distance:headColorDistance(color,rgb(v.color))})).sort((a,b)=>a.distance-b.distance):[];
 // Colours propose a correspondence; repeated independent head/thermal data
 // must confirm it. Similar/duplicate colours never choose an arbitrary head.
 const proposed=choices[0]?.distance<=128&&(!choices[1]||choices[1].distance-choices[0].distance>=32)?choices[0].physical:null;
 s.proposed=proposed;s.colorCompared=!!color;s.colorCandidates=choices.map(v=>({physical:v.physical,distance:Math.round(v.distance)}));
 if(proposed==null){s.phase='ambiguous-colour';s.verified=false;s.pending=null;return s;}
 const hot=heads.map((h,i)=>({h,i})).filter(({h})=>Number.isFinite(h.target)&&h.target>=170&&Number.isFinite(h.actual)&&h.actual>=h.target-15&&h.actual<=h.target+25);
 const physical=hot.length===1?hot[0].i:null;
 const selection=nativeSelectedHead(raw,n);
 s.observed=physical;
 if(heads.length!==n||physical!==proposed||selection!==proposed){s.phase='contradictory-evidence';s.verified=false;s.pending=null;if(s.map[logical]!=null)event({reason:'head-phase-discrepancy',logical,expected:s.map[logical],observed:physical});return s;}
 if(Object.entries(s.map).some(([t,p])=>+t!==logical&&p===physical)){s.phase='assignment-collision';s.verified=false;s.pending=null;return s;}
 const old=s.pending;
 s.pending=old&&old.logical===logical&&old.physical===physical&&!gap?{...old,last:stamp,samples:old.samples+1}:{logical,physical,first:stamp,last:stamp,samples:1};
 if(s.pending.samples<2||stamp-s.pending.first<2500){s.phase='confirming-assignment';s.verified=false;return s;}
 if(s.map[logical]!==physical){s.map[logical]=physical;s.confirmed[logical]=stamp;s.revision++;s.phase='verifying-correction';s.verified=false;event({reason:'display-assignment-applied',logical,physical,action:'rebind-display-and-thermal-head',source:'colour-selector-and-single-hot-head'});return s;}
 if(stamp>s.confirmed[logical]){if(s.phase!=='verified')event({reason:'display-assignment-verified',logical,physical});s.phase='verified';s.verified=true;}
 return s;
}
function headAssignmentSnapshot(task){
 const s=task?.headAssignment;if(!s)return null;
 return {key:s.key,phase:s.phase,logical:s.logical??null,proposed:s.proposed??null,observed:s.observed??null,map:{...s.map},revision:s.revision,verified:s.verified,colorCompared:s.colorCompared,colourCandidates:s.colorCandidates,events:[...s.events],physicalSynchronizationVerified:false};
}
// Match native thermal changes independently of the estimated tool cursor.
// Only a unique, bounded sequence can recover phase; never measured XYZ.
function nativeThermalPhaseRecovery(task,model,raw,r,c,now,fresh,valid){
 const plan=model.phasePlan?.thermalOperations,n=model.scene?.physicalHeads;
 if(!model.scene?.shared||!(n>1)||!plan?.operations?.length)return null;
 const key=c.key;let s=task.thermalSequence;
 if(!fresh||!valid||!raw.ok||raw.status!=='printing'||!c.started||c.waiting||c.suspended){if(s?.key===key){s.pending=null;s.stable=null;s.edges=[];s.matched=null;s.reason='waiting-fresh-printing-evidence';}return null;}
 if(!Array.isArray(raw.slots)&&!Array.isArray(raw.headMaterials))return null;
 if(!s||s.key!==key||s.model!==model)s=task.thermalSequence={key,model,stamp:null,stable:null,pending:null,edges:[],events:[],matched:null};
 const event=v=>{s.events=s.events.concat({stamp:raw.timestamp,...v,physicalSynchronizationVerified:false}).slice(-32);};
 const reject=reason=>{s.pending=null;s.stable=null;s.edges=[];s.matched=null;s.reason=reason;return null;};
 if(Number.isInteger(raw.nativeNotices?.detail?.printLayer)&&raw.nativeNotices.detail.printLayer!==raw.layer)return reject('native-normalized-layer-conflict');
 if(s.stamp!=null&&raw.timestamp<=s.stamp)return null;
 const gap=s.stamp!=null&&raw.timestamp-s.stamp>15000,elapsedReset=Number.isFinite(s.elapsed)&&raw.elapsed<s.elapsed;s.stamp=raw.timestamp;s.elapsed=raw.elapsed;
 if(gap||elapsedReset){reject('observation-gap');event({reason:'thermal-sequence-reset'});}
 const heads=(raw.thermals||[]).filter(h=>/cabezal|nozzle|extrud/i.test(h.name||'')),hot=heads.map((h,i)=>({h,i})).filter(({h})=>Number.isFinite(h.target)&&h.target>=170),selected=nativeSelectedHead(raw,n),assignment=task.headAssignment;
 if(heads.length!==n||hot.length!==1||selected!==hot[0].i||raw.slotChanging===true)return reject('ambiguous-native-head-target');
 const materials=Array.isArray(raw.headMaterials)?raw.headMaterials.map(v=>({head:v.head,color:v.color})):raw.machineModel==='Creator 5 Pro'&&raw.nativeNotices?.detail?.pid===41&&raw.nozzleCount===n&&raw.slots?.length===n?raw.slots.map(v=>({head:v.slot-1,color:v.color})):null;
 const rgb=v=>/^#[a-f0-9]{6}$/i.test(v||'')?[1,3,5].map(i=>parseInt(v.slice(i,i+2),16)):null,map={},used=new Set();if(!materials)return reject('missing-head-materials');
 for(const tool of model.tools||[]){const color=rgb(model.scene.colors?.[tool]||(raw.planned||[]).find(v=>v.tool===tool)?.color);if(!color)return reject('missing-file-colour');
  const choices=materials.filter(v=>Number.isInteger(v.head)&&v.head>=0&&v.head<n&&rgb(v.color)).map(v=>({head:v.head,d:headColorDistance(color,rgb(v.color))})).sort((a,b)=>a.d-b.d);
  if(!choices.length||choices[0].d>128||choices[1]&&choices[1].d-choices[0].d<32||used.has(choices[0].head))return reject('ambiguous-head-correspondence');map[tool]=choices[0].head;used.add(choices[0].head);
 }
 const signature=JSON.stringify(map);if(s.signature&&s.signature!==signature)reject('head-materials-changed');s.signature=signature;
 const targets=heads.map(h=>h.target),physical=hot[0].i;
 if(s.stable?.physical===physical&&JSON.stringify(s.stable.targets)===JSON.stringify(targets)){s.pending=null;s.reason=s.matched!=null?'tracking-native-target-sequence':'observing-native-target-sequence';return null;}
 const pending=s.pending;if(!pending||pending.physical!==physical||JSON.stringify(pending.targets)!==JSON.stringify(targets)){s.pending={physical,targets,stamp:raw.timestamp,elapsed:raw.elapsed};return null;}
 if(!(raw.timestamp>pending.stamp&&raw.elapsed>pending.elapsed))return null;
 const prior=s.stable;s.stable={physical,targets,stamp:raw.timestamp};s.pending=null;if(!prior||prior.physical===physical)return null;
 const edge={from:prior.physical,to:physical,stamp:raw.timestamp,targets,priorTargets:prior.targets};s.edges=s.edges.concat(edge).slice(-3);
 if(s.edges.length<3){s.reason='waiting-native-target-sequence';return null;}
 const layer=r.layer,range=model.layerRanges?.[layer-1];if(!Number.isInteger(layer)||!range||raw.layer!==layer){s.reason='waiting-consistent-native-layer';return null;}
 // Never match an earlier layer or a distant repeated cycle. Only a conflicted
 // counter permits the immediately following layer in the candidate window.
 const low=range.start,high=task.layerValidation?.counterConflict?model.layerRanges[Math.min(model.layers.length-1,layer)]?.end:range.end,matches=[];
 for(let i=2;i<plan.operations.length;i++){const op=plan.operations[i];if(op.start<low||op.start>=high)continue;
  if(s.edges.every((e,j)=>{const o=plan.operations[i-2+j];return o.cooldown&&o.heat&&map[o.from]===e.from&&map[o.to]===e.to&&Math.abs(e.targets[e.from]-o.cooldown.target)<.5&&Math.abs(e.targets[e.to]-o.heat.target)<.5&&e.priorTargets[e.from]>=170;}))matches.push(i);
 }
 if(matches.length!==1){s.reason=matches.length?'ambiguous-file-target-sequence':'native-target-sequence-not-in-file-window';event({reason:s.reason,matches:matches.length,layer});return null;}
 const index=matches[0],op=plan.operations[index];if(s.matched!=null&&index<=s.matched){s.reason='non-forward-target-sequence';return null;}
 // Retain CURRENT pickup, temperature wait, travel and purge. Older changes
 // have been corroborated by the sequence, not silently skipped by a timer.
 const from=c.time;c.time=op.start;c.reason='native-thermal-sequence-reanchor';c.running=true;c.thermalHeld=false;c.thermalWait=null;
 const thermal=task.thermalExecution;if(thermal?.key===key&&thermal.model===model){thermal.active=null;thermal.uncertain=false;thermal.phaseUnconfirmed=false;thermal.index=plan.waits.findIndex(w=>w.time>=op.start-.000001);if(thermal.index<0)thermal.index=plan.waits.length;thermal.next=index+1;thermal.targets=targets.slice();thermal.stamp=raw.timestamp;}
 delete task.multiheadRecovery?.hold;s.matched=index;s.reason='native-thermal-sequence-reanchor';
 if(assignment?.key===key&&assignment.model===model){for(const o of plan.operations.slice(index-2,index+1)){assignment.map[o.from]=map[o.from];assignment.map[o.to]=map[o.to];assignment.confirmed[o.from]=raw.timestamp;assignment.confirmed[o.to]=raw.timestamp;}assignment.revision++;assignment.phase='tracking-change';assignment.verified=true;assignment.logical=op.to;assignment.observed=physical;}
 event({reason:s.reason,operation:index,layer,fileTimeBefore:from,fileTimeAfter:op.start,evidence:'three-consecutive-native-target-edges',adjustmentApplied:true});return {time:op.start,operation:index};
}

function thermalCommandPlayback(task,model,raw,c,time,now,fresh,valid){
 const plan=model.phasePlan?.thermalOperations;
 if(!plan||!model.scene?.shared||!(model.scene.physicalHeads>1))return null;
 const physicalHeads=(raw.thermals||[]).filter(v=>/cabezal|nozzle|extrud/i.test(v.name||'')),assignment=task.headAssignment?.key===c.key&&task.headAssignment.active!==false?task.headAssignment:null;
 const heads=physicalHeads.map((h,t)=>physicalHeads[assignment?.map[t]??t]);
 // Missing heads cannot be replaced by slots, a camera, or a hot neighbour.
 if(heads.length!==model.scene.physicalHeads||heads.some(h=>!Number.isFinite(h.actual)||!Number.isFinite(h.target))){const active=task.thermalExecution?.key===c.key&&task.thermalExecution?.active;return active?{time:active.time,held:true,reason:'waiting-command-temperature-data'}:null;}
 let s=task.thermalExecution;
 if(!s||s.key!==c.key||s.model!==model)s=task.thermalExecution={key:c.key,model,index:0,next:0,stamp:null,targets:null,active:null,events:[],started:false};
 const event=v=>s.events=(s.events||[]).concat({stamp:raw.timestamp,...v}).slice(-64);
 if(!fresh||!valid||raw.status!=='printing'||c.suspended){s.targets=null;return null;}
 if(s.stamp!=null&&raw.timestamp<s.stamp)return s.active?{time:s.active.time,held:true,reason:'thermal-wait-out-of-order'}:null;
 if(!c.started){if(raw.timestamp!==s.stamp){s.targets=heads.map(h=>h.target);s.stamp=raw.timestamp;}return null;}
 if(!s.started){
  s.started=true;
  // A late join has not observed older changes. Do not replay their waits.
  if(!['file-origin','native-prefix-timer'].includes(c.reason)&&time>0){
   while(s.index<plan.waits.length&&plan.waits[s.index].time<time)s.index++;
   while(s.next<plan.operations.length&&plan.operations[s.next].start<time)s.next++;
   s.lateJoin=true;event({reason:'unobserved-earlier-operations',beforeTime:time});
  }
 }
 if(s.stamp!=null&&raw.timestamp-s.stamp>15000){s.targets=null;s.uncertain=true;event({reason:'thermal-observation-gap'});}
 // A reconciled counter invalidates a late-join anchor obtained from a
 // contradicted high layer. Recover only a COARSE layer estimate; never claim
 // an executed line/XYZ or retain an impossible earlier thermal hold.
 const validation=task.layerValidation,range=model.layerRanges?.[validation?.layer-1];
 if(validation?.key===c.key&&validation.reason==='reconciled-repeated-native-layer'&&validation.lastStamp===raw.timestamp&&s.reconcileStamp!==raw.timestamp&&Number.isFinite(range?.start)&&time<range.start){
  event({reason:'counter-forward-anchor-rejected',fromTime:time,rejectedTime:range.start,layer:validation.layer,physicalSynchronizationVerified:false});
  s.reconcileStamp=raw.timestamp;s.uncertain=true;s.phaseUnconfirmed=true;
 }
 if(validation?.key===c.key&&validation.reason==='reconciled-repeated-native-layer'&&validation.lastStamp===raw.timestamp&&s.reconcileStamp!==raw.timestamp&&range&&Number.isFinite(range.start)&&Number.isFinite(range.end)&&time>range.end){
  event({reason:'coarse-layer-estimate-reanchor',fromTime:time,toTime:range.start,layer:validation.layer,physicalSynchronizationVerified:false});
  time=range.start;s.active=null;c.thermalWait=null;c.thermalHeld=false;s.uncertain=true;s.reconcileStamp=raw.timestamp;
  s.index=plan.waits.findIndex(w=>w.time>=time);if(s.index<0)s.index=plan.waits.length;
  s.next=plan.operations.findIndex(o=>o.start>=time);if(s.next<0)s.next=plan.operations.length;
 }
 const changed=raw.timestamp!==s.stamp;
 let op=plan.operations[s.next];
 // A missed observation never authorizes replaying an old repeated tool cycle.
 // Re-acquire only a unique two-head target edge inside the validated layer.
 if(changed&&s.uncertain&&!s.active&&s.targets&&range&&validation?.key===c.key&&validation.lastStamp===raw.timestamp&&validation.layer===raw.layer){
  const candidates=plan.operations.map((o,i)=>({o,i})).filter(({o})=>o.start>=range.start&&o.start<range.end&&o.cooldown&&o.heat&&heads[o.from]&&heads[o.to]&&s.targets[o.from]>=170&&Math.abs(heads[o.from].target-o.cooldown.target)<.5&&Math.abs(heads[o.to].target-o.heat.target)<.5&&s.targets[o.to]!==heads[o.to].target);
  if(candidates.length===1){s.next=candidates[0].i;op=candidates[0].o;s.uncertain=false;s.phaseUnconfirmed=false;event({reason:'reacquired-current-layer-target-edge',operation:op.index,layer:validation.layer,physicalSynchronizationVerified:false});}
 }
 if(changed&&!s.active&&!s.uncertain&&s.targets&&op?.cooldown&&heads[op.from]&&s.targets[op.from]>=170&&Math.abs(heads[op.from].target-op.cooldown.target)<.5){
  const heatSet=op.heat&&heads[op.to]?.target>=op.heat.target-.5&&s.targets[op.to]!==heads[op.to].target;
  s.uncertain=false;s.phaseUnconfirmed=false;
  const to=heatSet?op.heat.time:op.start;
  event({reason:'file-cooldown-target-transition',operation:op.index,line:op.cooldown.line,fromTime:time,toTime:to,headFrom:op.from,headTo:op.to,physicalSynchronizationVerified:false});
  time=to;s.active=null;s.index=plan.waits.findIndex(w=>w.time>=op.start-.000001);if(s.index<0)s.index=plan.waits.length;s.next++;
 }
 if(changed){s.targets=heads.map(h=>h.target);s.stamp=raw.timestamp;}
 // Execute temperature barriers at their real place in the command stream.
 // Unknown durations are measured as held wall time; no arbitrary seconds
 // are added, and release never catches up the discarded waiting interval.
 while(s.index<plan.waits.length){
  const w=plan.waits[s.index];if(w.time>time+.000001&&!s.active)break;
  if(raw.telemetryProtocol==='moonraker'&&w.target===0){s.active=null;s.index++;event({reason:'heater-off-no-temperature-wait',line:w.line});continue;}
  const selected=nativeSelectedHead(raw,model.scene.physicalHeads),selectedSensor=selected!=null?physicalHeads[selected]:null;
  const identityUnknown=!!assignment&&w.command==='M109'&&assignment.map[w.tool]==null;
  const selectedRequests=selectedSensor&&Math.abs(selectedSensor.target-w.target)<=.5;
  const sensor=w.command==='M109'?(identityUnknown?(selectedRequests?selectedSensor:null):heads[w.tool]):(raw.thermals||[]).find(h=>w.command==='M190'?/cama|bed|plat/i.test(h.name||''):/c.mara|chamber/i.test(h.name||''));
  const known=sensor&&Number.isFinite(w.target)&&Number.isFinite(sensor.actual)&&Number.isFinite(sensor.target),requested=known&&Math.abs(sensor.target-w.target)<=.5;
  const ready=known&&requested&&(w.cooling?Math.abs(sensor.actual-w.target)<=2:sensor.actual>=w.target-2);
  // The clock's predicted line is not evidence that M109 is executing.
  // Standby/different setpoints contradict that phase. Invalidate the assumed
  // wait, retain an explicitly unconfirmed estimate, and never call it complete.
  if(known&&!requested||identityUnknown&&!selectedRequests){
   // Identity/colour disagreement is not a measured heater wait. Keep it
   // explicit, but never stop the command clock indefinitely on that basis.
   if(identityUnknown)event({reason:'head-identity-not-a-temperature-barrier',line:w.line,logical:w.tool,selected});
   event({reason:s.active?'temperature-wait-phase-invalidated':'temperature-command-not-observed',line:w.line,target:w.target,reportedTarget:sensor?.target??null,actual:sensor?.actual??null,physicalSynchronizationVerified:false});
   if(s.active)time=s.active.time;
   s.active=null;c.thermalWait=null;s.index++;s.uncertain=true;s.phaseUnconfirmed=true;
   continue;
  }

  if(!ready){
   if(!s.active){s.active={line:w.line,time:w.time,tool:w.tool,target:w.target,startedStamp:raw.timestamp};event({reason:'temperature-wait-start',...s.active});}
   c.thermalWait={...s.active,actual:sensor?.actual??null,reportedTarget:sensor?.target??null,status:known?'waiting-temperature':'waiting-temperature-data'};
   return {time:w.time,held:true,reason:known?'waiting-command-temperature':'waiting-command-temperature-data'};
  }
  if(s.active){event({reason:'temperature-wait-complete',line:w.line,heldSeconds:Math.max(0,(raw.timestamp-s.active.startedStamp)/1000)});time=s.active.time;s.active=null;}
  s.index++;
 }
 c.thermalWait=null;
 return {time,held:false,reason:s.phaseUnconfirmed?'unconfirmed-command-phase':null};
}

// A Creator timer can run through the real prefix while printLayer remains0.
// Observe its origin and ready temperatures; never restart that prefix when a
// layer counter finally appears. This is timer evidence, not measured XYZ.
function creatorPrefixStart(c,model,raw,fresh,valid,newPoll,invalid,reheating){
 if(!model.scene?.creatorProfile||!model.phasePlan?.classified||!(model.phasePlan.prefixEnd>0)||c.started)return null;
 if(invalid||!fresh||!valid||raw.status!=='printing'||reheating){delete c.creatorPrefixEvidence;return null;}
 if(!newPoll)return null;
 const hot=(raw.thermals||[]).filter(v=>/cabezal|nozzle|extrud/i.test(v.name||'')&&v.target>=170);
 const beds=(raw.thermals||[]).filter(v=>/cama|bed|plat/i.test(v.name||'')&&v.target>0);
 const wait=model.commandTiming?.thermalWaits?.find(v=>v.target>=170),heads=(raw.thermals||[]).filter(v=>/cabezal|nozzle|extrud/i.test(v.name||''));
 const selected=Number.isInteger(wait?.tool)?heads[wait.tool]||heads.find(v=>new RegExp('T'+wait.tool+'(?:\\D|$)','i').test(v.name||'')):null;
 const ready=hot.length>0&&(selected?Number.isFinite(selected.actual)&&selected.actual>=wait.target-5:hot.every(v=>Number.isFinite(v.actual)&&Math.abs(v.actual-v.target)<=5))&&beds.every(v=>Number.isFinite(v.actual)&&v.actual>=v.target-5);
 if(!ready||!Number.isFinite(raw.elapsed)||raw.elapsed<=0){delete c.creatorPrefixEvidence;return null;}
 const e=c.creatorPrefixEvidence;
 if(e){
  if(raw.timestamp>e.stamp&&raw.elapsed>e.elapsed&&raw.timestamp-e.stamp<=15000){
   const time=Math.max(0,raw.elapsed-e.originElapsed);
   c.creatorPrefixEvidence={...e,accepted:true,acceptedAt:raw.timestamp,source:'native-timer-through-zero-layer',physicalSynchronizationVerified:false};
   return {time,reason:'native-prefix-timer'};
  }
  if(raw.elapsed<e.elapsed)delete c.creatorPrefixEvidence;
  return null;
 }
 if(c.prepared&&raw.layer===0&&raw.elapsed>c.lastElapsed){
  // Only retain a timer origin actually observed at zero. Joining a running
  // job or warming up for an unknown interval cannot establish file time0.
  const observedZero=c.lastElapsed===0&&raw.elapsed<=Math.max(1,(raw.timestamp-c.stamp)/1000+1);
  c.creatorPrefixEvidence={stamp:raw.timestamp,elapsed:raw.elapsed,originElapsed:observedZero?0:raw.elapsed,observedZero,accepted:false,source:'pending-native-prefix-timer',physicalSynchronizationVerified:false};
 }
 return null;
}
function commandPlaybackTime(task,model,raw,r,now,jobKey='',tick=now){
 if(!task||!raw||!r)return {time:task?.commandClock?.time||0,hideHead:true,reason:'missing-reading'};
 const progressOnly=!!(model.scene?.shared&&!model.scene.creatorProfile&&r.layers==null&&Number.isFinite(raw.progress)&&raw.progress>=0&&raw.progress<=100);
 const key=jobKey+'|'+raw.filename,fresh=Number.isFinite(raw.timestamp)&&now-raw.timestamp<=15000&&now>=raw.timestamp-1000,valid=r.layers===model.layers.length||progressOnly;
 let c=task.commandClock;
 if(!c||c.key!==key)c=task.commandClock={key,time:0,when:tick,stamp:raw.timestamp,lastElapsed:raw.elapsed,layer:r.layer,started:false,prepared:false,running:false,waiting:true,reason:'waiting-boundary',lastMotionStamp:raw.timestamp};
 headAssignmentAgent(task,model,raw,now,jobKey);
 if(raw.timestamp<c.stamp)return {time:c.time,hideHead:c.waiting,reason:'out-of-order-reading'};
 const gap=tick-c.when,reset=Number.isFinite(raw.elapsed)&&Number.isFinite(c.lastElapsed)&&raw.elapsed+5<c.lastElapsed,newPoll=raw.timestamp>c.stamp;
 const invalid=!fresh||!valid||gap<0||gap>15000||reset||c.started&&raw.elapsed===0;
 if(invalid){c.waiting=true;c.running=false;c.prepared=false;c.reason=!fresh?'stale-reading':reset?'elapsed-reset':'interrupted';}
 const targets=raw.thermals||[],hot=targets.filter(v=>/cabezal|nozzle|extrud/i.test(v.name||'')&&v.target>=170),reheating=hot.length>0&&hot.every(v=>Number.isFinite(v.actual)&&v.actual<v.target-10);
 const moved=newPoll&&Number.isFinite(raw.elapsed)&&Number.isFinite(c.lastElapsed)&&raw.elapsed>c.lastElapsed;
 if(moved)c.lastMotionStamp=raw.timestamp;
 // Shared non-Creator machines can report a provisional layer/elapsed while
 // preparing. A zero native print progress must not paint a complete layer.
 const sharedStart=model.scene?.shared&&!model.scene.creatorProfile?sharedPrintStartEvidence(c,raw,r,fresh,valid,reheating):null;
 const ad5xElapsedStart=model.scene?.nativePositionMode==='ad5x-detail-coordinate'&&c.prepared&&raw.status==='printing'&&raw.elapsed>0&&Number.isInteger(r.layer)&&r.layer>=1&&r.layer<=2&&!reheating;
 const trackedSequence=!!(model.phasePlan&&sharedStart);
 if(trackedSequence&&ad5xElapsedStart){Object.assign(sharedStart,{allowed:true,source:'native-elapsed-after-observed-preparation',scope:'file-sequence'});c.startEvidence=sharedStart;}
 const nativeAnchor=nativeFirstLayerAnchor(c,model,raw,r,now,fresh,valid,reheating);
 const beforeDeposition=sharedStart&&!sharedStart.allowed&&!ad5xElapsedStart&&!nativeAnchor;
 const creatorPrefix=creatorPrefixStart(c,model,raw,fresh,valid,newPoll,invalid,reheating);
 const preparation=fresh&&valid&&['printing','heating'].includes(raw.status)&&(raw.layer===0||raw.elapsed===0||progressOnly&&raw.progress===0);
 if(c.started&&['paused','heating'].includes(raw.status)){
  c.suspended=true;c.resumeElapsed=raw.elapsed;if(progressOnly)c.resumeProgress=raw.progress;c.running=false;c.reason=raw.status==='paused'?'paused':'resume-reheating';
 }
 else if(c.started&&c.suspended&&!invalid){
  const confirmed=raw.status==='printing'&&newPoll&&(Number.isFinite(raw.elapsed)&&Number.isFinite(c.resumeElapsed)&&raw.elapsed>c.resumeElapsed||progressOnly&&Number.isFinite(c.resumeProgress)&&raw.progress>c.resumeProgress)&&!reheating;
  if(confirmed){c.suspended=false;c.running=false;c.reason='resumed-motion';c.lastMotionStamp=raw.timestamp;}
  else{c.running=false;c.reason=reheating?'resume-reheating':'waiting-resume-motion';}
 }
 else if(nativeAnchor&&!invalid){c.time=nativeAnchor.time;c.started=true;c.waiting=false;c.prepared=false;c.reason='native-first-layer-anchor';c.startEvidence={...c.startEvidence,allowed:true,scope:'file-sequence',source:nativeAnchor.source,acceptedAt:nativeAnchor.stamp,physicalSynchronizationVerified:false};c.lastMotionStamp=raw.timestamp;}
 else if(creatorPrefix){c.time=Math.min(model.duration,creatorPrefix.time);c.started=true;c.waiting=false;c.prepared=false;c.reason=creatorPrefix.reason;c.startEvidence={allowed:true,scope:'file-sequence',source:creatorPrefix.reason,acceptedAt:raw.timestamp,physicalSynchronizationVerified:false};c.lastMotionStamp=raw.timestamp;}
 else if(!c.started&&preparation&&!invalid){c.prepared=true;c.time=0;c.reason='observed-preparation';}
 else if(!invalid&&c.waiting&&progressOnly&&raw.status==='printing'&&raw.progress>0&&!reheating){c.time=model.duration*raw.progress/100;c.started=true;c.waiting=false;c.prepared=false;c.reason='native-progress-estimate';c.estimateSource='native-progress-only';c.lastMotionStamp=raw.timestamp;}
 else if(!invalid&&c.waiting&&newPoll&&sharedStart?.anchorLayer){c.time=model.layerRanges[sharedStart.anchorLayer-1]?.start||0;c.started=true;c.waiting=false;c.prepared=false;c.reason='confirmed-layer-anchor';c.lastMotionStamp=raw.timestamp;}
 else if(!invalid&&c.prepared&&raw.status==='printing'&&raw.elapsed>0&&!beforeDeposition&&(!sharedStart||Number.isInteger(r.layer)&&r.layer>=1&&r.layer<=2)){c.time=trackedSequence?0:Math.min(raw.elapsed,Math.max(0,(raw.timestamp-c.stamp)/1000),3);c.started=true;c.waiting=false;c.prepared=false;c.reason='file-origin';c.lastMotionStamp=raw.timestamp;}
 else if(!invalid&&c.waiting&&newPoll&&raw.status==='printing'&&r.layer>=1&&c.layer>=1&&r.layer>c.layer&&!beforeDeposition){c.time=model.layerRanges[r.layer-1]?.start||0;c.started=true;c.waiting=false;c.reason='fresh-boundary-anchor';c.lastMotionStamp=raw.timestamp;}
 else if(!invalid&&!c.waiting&&c.running&&raw.status==='printing'){
  if(Number.isFinite(raw.elapsed)&&now-c.lastMotionStamp>6500){c.suspended=true;c.resumeElapsed=raw.elapsed;c.running=false;c.reason='waiting-counter-motion';}
  else{c.time=Math.min(model.duration,c.time+Math.max(0,gap)/1000);c.reason='command-sequence';}
 }
 if(c.creatorPrefixEvidence?.accepted&&raw.layer===0&&c.time>=model.phasePlan.prefixEnd){c.time=Math.max(0,model.phasePlan.prefixEnd-0.000001);c.reason='waiting-native-object-boundary';}
 if(trackedSequence&&c.started){c.startEvidence={...c.startEvidence,allowed:true,scope:'file-sequence',acceptedAt:c.startEvidence?.acceptedAt??raw.timestamp,source:c.startEvidence?.source==='waiting-evidence'?'confirmed-native-sequence':c.startEvidence?.source||sharedStart.source};}
 nativeThermalPhaseRecovery(task,model,raw,r,c,now,fresh,valid);
 const thermal=thermalCommandPlayback(task,model,raw,c,c.time,now,fresh,valid);if(thermal){c.time=thermal.time;c.thermalHeld=thermal.held;if(thermal.reason)c.reason=thermal.reason;}
 const sequence=task.thermalSequence,nextChange=sequence?.matched!=null?model.phasePlan?.thermalOperations?.operations[sequence.matched+1]:null;
 const phaseHeld=!!(sequence?.key===c.key&&nextChange&&!c.suspended&&!c.thermalHeld&&c.time>=nextChange.start);
 if(phaseHeld){c.time=Math.max(0,nextChange.start-.000001);c.reason='waiting-native-head-change';}
 const confirmedRange=model.layerRanges?.[r.layer-1];
 const layerHeld=!!(task.thermalSequence?.matched==null&&task.layerValidation?.counterConflict&&task.thermalExecution?.phaseUnconfirmed&&Number.isFinite(confirmedRange?.end)&&c.time>=confirmedRange.end-.00001);
 if(layerHeld){c.time=Math.max(confirmedRange.start,confirmedRange.end-.000001);c.reason='waiting-confirmed-layer-boundary';}
 c.when=tick;c.stamp=raw.timestamp;c.lastElapsed=raw.elapsed;c.layer=r.layer;c.running=!invalid&&!c.waiting&&!c.suspended&&!c.thermalHeld&&!layerHeld&&!phaseHeld&&raw.status==='printing';c.speedAdjustment=raw.speedAdjustmentPercent??100;
 return {time:c.time,hideHead:c.waiting||!fresh||!valid,reason:c.reason};
}
// Display adapter for the native XYZ actually present in AD5X /detail.
// It does not infer extrusion, rewrite telemetry or send printer commands.
function ad5xNativeHead(model,raw,now){
 if(model.scene?.nativePositionMode!=='ad5x-detail-coordinate'||!raw||!Number.isFinite(raw.timestamp)||now-raw.timestamp>15000||now<raw.timestamp-1000||!['printing','paused','heating'].includes(raw.status))return null;
 const xyz=raw.nativeNotices?.detail?.coordinate;
 if(!Array.isArray(xyz)||xyz.length!==3||!xyz.every(v=>typeof v==='number'&&Number.isFinite(v)))return null;
 const bed=model.scene.bed;if(!bed||xyz[0]<bed.minX-40||xyz[0]>bed.maxX+40||xyz[1]<bed.minY-40||xyz[1]>bed.maxY+40||xyz[2]<-5||xyz[2]>2000)return null;
 return {x:xyz[0],y:xyz[1],z:xyz[2],tool:0,extruding:false,measured:true,source:'ad5x-detail-coordinate',timestamp:raw.timestamp};
}
// Transport adapters supply normalized XYZ. The correction algorithm below is
// shared; camera availability and brand are not synchronization prerequisites.
// A queued G-code target is not an instantaneous physical position. It is an
// explicitly estimated observation channel, with independent object/file proof.
// File context identifies a LOGICAL tool, never a physical heater/head.
// Cache only derived object/layer context; no job or telemetry state persists.
const commandedObjectToolContexts=new WeakMap();
function commandedObjectLogicalTool(model,raw,objectIndex){
 const layer=raw.layer,range=model.layerRanges?.[layer-1],z=model.layers?.[layer-1]?.z;
 if(!Number.isInteger(layer)||layer<1||raw.layers!==model.layers?.length||!range||!Number.isFinite(z)||Math.abs(raw.commandedPosition[2]-z)>.08||!model.phasePlan?.objectIndices||!model.moves?.length)return null;
 let cache=commandedObjectToolContexts.get(model);if(!cache){cache=new Map();commandedObjectToolContexts.set(model,cache);}
 if(!cache.has(layer)){
  const tools=new Map();let lo=0,hi=model.moves.length;
  while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<range.start)lo=mid+1;else hi=mid;}
  for(let i=lo;i<model.moves.length&&model.moves[i].start<range.end;i++){
   const m=model.moves[i],object=model.phasePlan.objectIndices[i];
   if(!object||m.start<range.start||!m.extruding||m.purge||m.changing||!Number.isInteger(m.tool))continue;
   let row=tools.get(object);if(!row){row={tools:new Set(),segments:[],last:null};tools.set(object,row);}row.tools.add(m.tool);const dx=m.x1-m.x0,dy=m.y1-m.y0,dz=m.z1-m.z0,length=dx*dx+dy*dy+dz*dz;if(length>=.000001)row.segments.push({x:m.x0,y:m.y0,z:m.z0,dx,dy,dz,length,tool:m.tool,minX:Math.min(m.x0,m.x1),maxX:Math.max(m.x0,m.x1),minY:Math.min(m.y0,m.y1),maxY:Math.max(m.y0,m.y1)});
  }
  cache.set(layer,tools);if(cache.size>4)cache.delete(cache.keys().next().value);
 }
 const context=cache.get(layer).get(objectIndex);if(!context)return null;
 if(context.tools.size===1)return {tool:[...context.tools][0],source:'unique-file-object-layer-tool'};
 const xyz=raw.commandedPosition,last=context.last;
 if(last&&last.x===xyz[0]&&last.y===xyz[1]&&last.z===xyz[2])return last.result;
 // Only a uniquely closer logical-tool path can disambiguate multicolour in
 // one object/layer. Shared edges and coincident paths remain unresolved.
 const best=new Map();
 for(const m of context.segments){
  if(xyz[0]<m.minX-.08||xyz[0]>m.maxX+.08||xyz[1]<m.minY-.08||xyz[1]>m.maxY+.08)continue;
  const f=Math.max(0,Math.min(1,((xyz[0]-m.x)*m.dx+(xyz[1]-m.y)*m.dy+(xyz[2]-m.z)*m.dz)/m.length));
  const distance=Math.hypot(xyz[0]-m.x-f*m.dx,xyz[1]-m.y-f*m.dy,xyz[2]-m.z-f*m.dz);
  if(distance<=.08&&distance<(best.get(m.tool)??Infinity))best.set(m.tool,distance);
 }
 const candidates=[...best].sort((a,b)=>a[1]-b[1]);
 const result=candidates.length&&(!candidates[1]||candidates[1][1]>candidates[0][1]+.02)?{tool:candidates[0][0],source:'unique-file-object-layer-path-tool'}:null;
 context.last={x:xyz[0],y:xyz[1],z:xyz[2],result};return result;
}
function commandedGcodeHead(model,raw,now){
 if(model.scene?.nativePositionMode!=='moonraker-live-position'||!raw?.ok||raw.status!=='printing'||!Number.isFinite(raw.timestamp)||now-raw.timestamp>6000||now<raw.timestamp-1000)return null;
 const xyz=raw.commandedPosition,bed=model.scene.bed,plan=model.phasePlan;
 if(raw.commandedPositionSource!=='gcode_move.gcode_position'||raw.commandedPositionFrame!=='gcode'||!raw.filename||raw.commandedPositionFilename!==raw.filename||!Array.isArray(xyz)||xyz.length!==3||!xyz.every(Number.isFinite)||!bed||xyz[0]<bed.minX||xyz[0]>bed.maxX||xyz[1]<bed.minY||xyz[1]>bed.maxY||xyz[2]<0||xyz[2]>2000)return null;
 // filePosition is only a conservative parser-phase bound, NEVER a live cursor.
 if(!Number.isFinite(plan?.commandedEntryBytes)||!Number.isFinite(raw.filePosition)||raw.filePosition<plan.commandedEntryBytes||raw.commandedObjectSource!=='exclude_object.current_object'||typeof raw.commandedObject!=='string'||!Array.isArray(plan.objectNames)||plan.objectNames.filter(v=>v.toUpperCase()===raw.commandedObject.toUpperCase()).length!==1)return null;
 const map=['klipper-config-literal-activate-extruder','afc-config-explicit-map','afc-published-lane-map'].includes(raw.toolHeadMapSource)?raw.toolHeadMap:{};
 const logical=Object.entries(map||{}).find(([,p])=>p===raw.activeTool)?.[0],single=model.tools?.length===1&&!(model.toolChanges||[]).some(v=>v.to!==model.tools[0])?model.tools[0]:null;
 const objectIndex=plan.objectNames.findIndex(v=>v.toUpperCase()===raw.commandedObject.toUpperCase())+1;
 const contextTool=single==null&&logical==null?commandedObjectLogicalTool(model,raw,objectIndex):null;
 const tool=logical!=null?Number(logical):single??contextTool?.tool;
 if(!Number.isInteger(tool)||tool<0)return null;
 const shifted=[raw.gcodeOriginShift,raw.commandTransformDelta].some(v=>Array.isArray(v)&&v.length===3&&v.every(Number.isFinite)&&v.some(x=>Math.abs(x)>1e-6));
 // Preserve an already usable live channel with verified tool identity and no
 // reported frame shift. Otherwise keep the weaker target channel explicit.
 if(logical!=null&&!shifted)return null;
 return {x:xyz[0],y:xyz[1],z:xyz[2],tool,logicalTool:tool,objectIndex,logicalToolSource:logical!=null?'native-explicit-map':single!=null?'single-logical-tool-in-file':contextTool.source,toolConfirmed:false,extruding:false,measured:false,commanded:true,source:'reported-commanded-gcode',timestamp:raw.timestamp};
}
function nativePathHead(model,raw,now){
 const commanded=commandedGcodeHead(model,raw,now);if(commanded)return commanded;
 if(model.scene?.nativePositionMode==='ad5x-detail-coordinate')return ad5xNativeHead(model,raw,now);
 if(!model.scene?.shared||model.scene.creatorProfile&&model.scene.nativePositionMode!=='moonraker-live-position'||!raw||!Number.isFinite(raw.timestamp)||now-raw.timestamp>15000||now<raw.timestamp-1000||!['printing','paused','heating'].includes(raw.status))return null;
 const xyz=raw.position,bed=model.scene.bed;
 if(!Array.isArray(xyz)||xyz.length!==3||!xyz.every(v=>typeof v==='number'&&Number.isFinite(v))||!bed||xyz[0]<bed.minX-40||xyz[0]>bed.maxX+40||xyz[1]<bed.minY-40||xyz[1]>bed.maxY+40||xyz[2]<-5||xyz[2]>2000)return null;
 const tool=Number.isInteger(raw.activeTool)&&raw.activeTool>=0&&raw.activeTool<model.scene.physicalHeads?raw.activeTool:null;
 return {x:xyz[0],y:xyz[1],z:xyz[2],tool:tool??0,...(raw.telemetryProtocol==='moonraker'?{logicalTool:Object.entries(raw.toolHeadMap||{}).find(([,p])=>p===tool)?.[0]*1}:{}),toolConfirmed:tool!=null,extruding:false,measured:true,source:'normalized-native-position',timestamp:raw.timestamp};
}
function ad5xMoveTime(model,move,fraction){
 if(!model.commandTiming)return move.start+(move.end-move.start)*fraction;
 let lo=move.start,hi=move.end;for(let i=0;i<24;i++){const mid=(lo+hi)/2;if(printTimingFraction(model,move,mid)<fraction)lo=mid;else hi=mid;}return (lo+hi)/2;
}
function ad5xPathMatch(model,pose,predicted,scope='local'){
 if(model.scene?.nativePositionMode==='moonraker-live-position'&&model.scene.physicalHeads>1&&!Number.isInteger(pose?.logicalTool))return {status:'logical-tool-unconfirmed'};
 if(!pose||!model.moves?.length||!Number.isFinite(predicted))return {status:'unavailable'};
 const bounded=scope&&typeof scope==='object';
 const distances=model.layers.map(l=>Math.abs(l.z-pose.z)),nearest=Math.min(...distances);
 if(!bounded&&(!Number.isFinite(nearest)||nearest>.08))return {status:'height-not-matched'};
 const ranges=bounded?[{start:scope.from,end:scope.to}]:model.layerRanges.filter((v,i)=>v&&distances[i]<=nearest+.015),windowStart=bounded?scope.from:scope==='height-layer'?0:predicted-16,windowEnd=bounded?scope.to:scope==='height-layer'?model.duration:predicted+16,candidates=[];
 for(const range of ranges){
  const from=Math.max(range.start,windowStart),to=Math.min(range.end,windowEnd);if(from>to)continue;
  let lo=0,hi=model.moves.length;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<from)lo=mid+1;else hi=mid;}
  for(let i=lo;i<model.moves.length&&model.moves[i].start<=to;i++){
   if(bounded&&i>(scope.toMove??Infinity))break;
   const m=model.moves[i];if(pose.commanded&&model.phasePlan?.objectIndices?.[i]!==pose.objectIndex)continue;if(bounded&&(i<(scope.fromMove??0)||i>(scope.toMove??Infinity)||scope.role!=null&&model.phasePlan.roles[i]!==scope.role||scope.depositionOnly&&(!m.extruding||Math.hypot(m.x1-m.x0,m.y1-m.y0)<1e-6)))continue;if(m.changing||m.timingKind==='dwell'||m.end<=m.start||model.scene?.physicalHeads>1&&(pose.toolConfirmed||pose.commanded&&Number.isInteger(pose.logicalTool))&&m.tool!==(pose.logicalTool??pose.tool))continue;
   const dx=m.x1-m.x0,dy=m.y1-m.y0,dz=m.z1-m.z0,length=dx*dx+dy*dy+dz*dz;if(length<.000001)continue;
   const f=Math.max(0,Math.min(1,((pose.x-m.x0)*dx+(pose.y-m.y0)*dy+(pose.z-m.z0)*dz)/length));
   const d=Math.hypot(pose.x-m.x0-f*dx,pose.y-m.y0-f*dy,pose.z-m.z0-f*dz);if(d>.65)continue;
   const time=ad5xMoveTime(model,m,f);if(time>=from-.01&&time<=to+.01)candidates.push({time,d,index:i});
  }
 }
 if(!candidates.length)return {status:'position-not-matched'};
 candidates.sort((a,b)=>a.d-b.d||Math.abs(a.time-predicted)-Math.abs(b.time-predicted));const best=candidates[0];
 if(candidates.some(v=>v.d<=best.d+.12&&Math.abs(v.time-best.time)>1.25))return {status:'ambiguous-path',distance:best.d};
 return {status:'matched',time:best.time,distance:best.d,index:best.index};
}
// A single nozzle switches material, not physical heads. Firmware may execute
// unloading/loading/purge outside G-code G1 commands. No invented duration/path.
function singleNozzleChanges(model){
 const moves=model.moves||[],changes=[];
 for(const c of model.toolChanges||[]){
  if(!Number.isInteger(c.lineIndex))continue;
  let lo=0,hi=moves.length;while(lo<hi){const mid=(lo+hi)>>1;if(moves[mid].lineIndex<c.lineIndex)lo=mid+1;else hi=mid;}
  // Event.start from the initial parser is nominal; moves have been retimed.
  // Derive this barrier from command order in the approved timed move list.
  const time=lo<moves.length?moves[lo].start:lo?moves[lo-1].end:0;
  changes.push({line:c.lineIndex,from:c.from,to:c.to,time});
 }
 return changes.sort((a,b)=>a.line-b.line);
}
function singleNozzleFirmwarePlayback(task,model,raw,pose,base,proposed,now,active){
 if(!model.scene?.shared||model.scene.creatorProfile||model.scene.physicalHeads!==1){task.materialPlayback=null;task.materialClock=null;return null;}
 if(model.scene.nativePositionMode!=='ad5x-detail-coordinate'&&!Array.isArray(raw?.position)&&!task.materialClock)return null;
 const key=task.commandClock?.key||raw?.filename||'';
 let s=task.materialClock;
 if(!s||s.key!==key||s.model!==model){
  const changes=singleNozzleChanges(model);
  s=task.materialClock={key,model,changes,done:[],pending:null,events:[],stamp:null,lastTime:proposed};
  // Joining mid-print must not replay every earlier material change.
  s.done=changes.map((c,i)=>c.time<proposed-.001?i:null).filter(i=>i!=null);
 }
 if(task.commandClock?.prepared&&!task.commandClock.started)s.observedOrigin=true;
 if(active&&!s.activated){s.activated=true;if(!s.observedOrigin)s.done=s.changes.map((c,i)=>c.time<proposed-.001?i:null).filter(i=>i!=null);}
 const bed=model.scene.bed,outside=!!(pose&&bed&&(pose.x<bed.minX-1||pose.x>bed.maxX+1||pose.y<bed.minY-1||pose.y>bed.maxY+1));
 const newer=!!(pose&&(s.stamp==null||pose.timestamp>s.stamp));
 if(active&&!s.pending){
  const index=s.changes.findIndex((c,i)=>!s.done.includes(i)&&c.time<=proposed+.000001);
  // An unmodelled out-of-bed operation also needs a hold, even when firmware
  // uses an opaque command instead of a T token. Explicit file motion is exempt.
  let unknown=raw?.slotChanging===true;
  if(index<0&&outside&&newer){const m=ad5xPathMatch(model,pose,proposed);const stopped=s.outsidePose&&Math.hypot(pose.x-s.outsidePose.x,pose.y-s.outsidePose.y,pose.z-s.outsidePose.z)<.02;s.outsideStationary=stopped?(s.outsideStationary||0)+1:0;s.outsidePose=pose;unknown=unknown||m.status!=='matched'||s.outsideStationary>=2;}
  if(index>=0||unknown){
   const c=index>=0?s.changes[index]:null;
   s.pending={index,change:c,time:Math.max(0,c?c.time:s.lastTime),started:raw.timestamp,sawOutside:false,sawSlotChange:raw?.slotChanging===true,returnStamp:null,pair:null,phase:c?'waiting-material-operation':'firmware-operation',samples:0};
  }
 }
 const g=s.pending;
 if(!g){s.lastTime=proposed;if(newer)s.stamp=pose.timestamp;task.materialPlayback=null;return null;}
 if(!active)g.pair=null;
 let released=null;
 if(active&&newer){
  g.samples++;if(raw.slotChanging===true)g.sawSlotChange=true;
  if(outside){g.sawOutside=true;g.returnStamp=null;g.pair=null;g.phase='firmware-purge';}
  else{
   if(g.returnStamp==null)g.returnStamp=pose.timestamp;
   const age=Math.max(0,Math.min(3.5,(now-pose.timestamp)/1000));
   const expected=g.time+Math.max(0,(pose.timestamp-g.returnStamp)/1000);
   let match=ad5xPathMatch(model,pose,expected);
   if(match.status!=='matched')match=ad5xPathMatch(model,pose,expected,'height-layer');
   const move=match.status==='matched'?model.moves[match.index]:null;
   const after=!!move&&(!g.change||move.lineIndex>g.change.line)&&match.time>=g.time-.001;
   const station=raw.nativeNotices?.detail?.matlStationInfo;
   const loaded=raw.loadedSlot??station?.currentLoadSlot,selected=raw.displaySlot??station?.currentSlot;
   const expectedSlot=g.change?(Array.isArray(raw.planned)?raw.planned:[]).find(v=>v.tool===g.change.to&&Number.isInteger(v.slot))?.slot??(model.scene.nativePositionMode==='ad5x-detail-coordinate'?g.change.to+1:null):null;
   const wrongSlot=expectedSlot!=null&&(Number.isInteger(loaded)&&loaded!==expectedSlot||Number.isInteger(selected)&&selected!==expectedSlot);
   const slotReady=expectedSlot!=null&&loaded===expectedSlot&&selected===expectedSlot;
   const noMaterialTelemetry=!Number.isInteger(loaded)&&!Number.isInteger(selected)&&typeof raw.slotChanging!=='boolean';
   const uniqueWithoutSlot=noMaterialTelemetry&&after&&ad5xPathMatch(model,pose,expected,'height-layer').index===match.index;
   const operationFinished=raw.slotChanging!==true&&!wrongSlot&&(g.sawOutside||slotReady||g.sawSlotChange&&raw.slotChanging===false||uniqueWithoutSlot);
   const pair=g.pair,dt=pair?(pose.timestamp-pair.stamp)/1000:0,advance=pair?match.time-pair.time:0;
   const coherent=after&&operationFinished&&pair&&dt>0&&dt<=15&&advance>=.02&&advance<=dt*1.75+2;
   if(coherent){
    const time=Math.min(model.duration,Math.max(0,match.time+age));
    const event={reason:'native-material-operation-complete',startStamp:g.started,endStamp:pose.timestamp,observedSeconds:Math.max(0,(pose.timestamp-g.started)/1000),line:g.change?.line??null,from:g.change?.from??null,to:g.change?.to??null,fileTimeBefore:g.time,fileTimeAfter:time,sawOutside:g.sawOutside};
    s.events=s.events.concat(event).slice(-32);if(g.index>=0)s.done=[...new Set(s.done.concat(s.changes.map((c,i)=>c.line<=move.lineIndex?i:null).filter(i=>i!=null)))];s.pending=null;s.lastTime=time;released={time,held:false,released:true,match,event};
   }else{
    g.phase=after&&operationFinished?'confirming-return':'waiting-return-path';
    g.pair=after&&operationFinished?{stamp:pose.timestamp,time:match.time}:null;
   }
  }
  s.stamp=pose.timestamp;
 }
 const report=released?{...released,event:released.event}: {time:g.time,held:true,phase:g.phase,line:g.change?.line??null,from:g.change?.from??null,to:g.change?.to??null,started:g.started,sawOutside:g.sawOutside,pose:pose?{...pose,tool:0,extruding:false,filamentChange:true}:null};
 task.materialPlayback={...report,pose:report.pose?{...report.pose}:null,events:[...s.events]};
 return report;
}
// Native feedback is optional. The planner and approved Creator clock remain
// unchanged. Broad recovery is restricted to the measured Z layer, never ETA.
function ad5xContinuousTime(task,model,raw,result,pose,now,active){
 const key=task.commandClock?.key||raw?.filename||'',base=result.time;
 let s=task.ad5xSmooth;
 if(!s||s.key!==key||base+.05<s.lastBase)s=task.ad5xSmooth={key,offset:0,target:0,lastTime:base,lastBase:base,when:now,stamp:null,pose:null,matchStatus:'waiting-position-pair',events:[]};
 const tick=Number.isFinite(task.commandClock?.when)?task.commandClock.when:now,dt=s.whenTick==null?0:Math.max(0,Math.min(1,(tick-s.whenTick)/1000));
 const startup=nativeStartupPlayback(task,model,raw,pose,base,base+s.offset,now,active);
 const material=singleNozzleFirmwarePlayback(task,model,raw,pose,base,startup?.time??base+s.offset,now,active);
 if(startup&&!material){s.offset=startup.time-base;s.target=s.offset;s.lastTime=startup.time;s.lastBase=base;s.when=now;s.whenTick=tick;s.active=active;s.recovery=null;s.pose=null;s.anchorTime=null;s.anchorStamp=null;s.lastMatchedStamp=null;s.matchStatus=startup.held?'startup-phase-hold':'startup-phase-confirmed';if(startup.released){s.stamp=pose?.timestamp;s.pose=pose;s.anchorTime=startup.match.time;s.anchorStamp=pose?.timestamp;s.lastMatchedStamp=pose?.timestamp;}return startup.time;}
 if(material){
  s.offset=material.time-base;s.target=s.offset;s.lastTime=material.time;s.lastBase=base;s.when=now;s.whenTick=tick;s.active=active;s.recovery=null;s.pose=null;s.anchorTime=null;s.anchorStamp=null;s.lastMatchedStamp=null;
  s.matchStatus=material.held?'firmware-material-hold':'material-return-confirmed';
  if(material.released){s.stamp=pose?.timestamp;s.pose=pose;s.anchorTime=material.match.time;s.anchorStamp=pose?.timestamp;s.lastMatchedStamp=pose?.timestamp;}
  return material.time;
 }

 // A pause/stale interval breaks positional evidence. Resuming does not reuse
 // pre-pause XYZ pairs or count stationary time as movement.
 if(!active){s.recovery=null;s.anchorTime=null;s.anchorStamp=null;s.pose=null;s.lastMatchedStamp=null;s.matchStatus='inactive';}
 if(active&&pose&&(s.stamp==null||pose.timestamp>s.stamp)){
  const changed=s.pose&&Math.hypot(pose.x-s.pose.x,pose.y-s.pose.y,pose.z-s.pose.z)>.02,age=Math.max(0,Math.min(3.5,(now-pose.timestamp)/1000));
  if(changed){
   const predicted=base+s.offset-age;
   const phaseWindow=startupMatchWindow(task,model);
   let match=ad5xPathMatch(model,pose,predicted,phaseWindow||'local'),broad=false;
   if(match.status!=='matched'&&!phaseWindow){match=ad5xPathMatch(model,pose,predicted,'height-layer');broad=match.status==='matched';}
   s.matchStatus=match.status;s.searchScope=broad?'height-layer':'local';
   if(match.status==='matched'){
    const prior=broad?s.recovery:(s.anchorStamp==null?null:{stamp:s.anchorStamp,time:s.anchorTime});
    const nativeDelta=prior?(pose.timestamp-prior.stamp)/1000:null,advance=prior?match.time-prior.time:null;
    const coherent=nativeDelta>0&&nativeDelta<=15&&advance>=.02&&advance<=nativeDelta*1.75+2;
    if(broad){
     // Two distinct, unique XYZ matches on consecutive fresh polls must agree
     // in command order. A single point/crossing cannot teleport the cursor.
     if(coherent){
      const recovered=Math.max(0,Math.min(model.duration,match.time+age));
      const event={stamp:pose.timestamp,reason:'confirmed-native-path-reanchor',from:base+s.offset,to:recovered,errorSeconds:recovered-base-s.offset};
      s.events=(s.events||[]).concat(event).slice(-24);s.offset=recovered-base;s.target=s.offset;s.lastTime=recovered;s.recovery=null;s.matchStatus='reanchored';
     }else{s.recovery={stamp:pose.timestamp,time:match.time};s.matchStatus='confirming-native-recovery';}
    }else if(model.phasePlan&&prior==null){s.matchStatus='confirming-position-pair';s.anchorTime=match.time;s.anchorStamp=pose.timestamp;s.target=s.offset;}else if(prior&&nativeDelta!=null&&!coherent){s.matchStatus='incoherent-position-sequence';s.recovery=null;s.anchorTime=null;s.anchorStamp=null;}
    else{s.target=match.time+age-base;s.recovery=null;}
    if(!['confirming-native-recovery','confirming-position-pair','incoherent-position-sequence'].includes(s.matchStatus)){
     s.anchorTime=match.time;s.anchorStamp=pose.timestamp;s.lastMatchedStamp=pose.timestamp;s.distance=match.distance;s.confirmedErrorSeconds=match.time+age-base-s.offset;
    }
   }else s.recovery=null;
  }else{s.matchStatus=s.pose?'unchanged-native-position':'waiting-position-pair';s.recovery=null;}
  if(model.phasePlan&&!['matched','reanchored'].includes(s.matchStatus))s.target=s.offset;
  s.stamp=pose.timestamp;s.pose={x:pose.x,y:pose.y,z:pose.z};
 }
 // Small corrections remain continuous and monotonic. Offset is not capped
 // at16s: that cap made accumulated planner/firmware differences permanent.
 if(active)s.offset+=Math.max(-.35*dt,Math.min(.35*dt,s.target-s.offset));
 const startupLimit=startupMatchWindow(task,model)?.to??model.duration;
 const time=Math.min(startupLimit,active?Math.max(s.lastTime,Math.min(model.duration,Math.max(0,base+s.offset))):Math.min(model.duration,Math.max(0,base+s.offset)));
 s.when=now;s.whenTick=tick;s.lastBase=base;s.lastTime=time;s.active=active;
 return time;
}
function playbackSynchronizationHealth(task,model,raw,view,now){
 const c=task?.commandClock,s=task?.ad5xSmooth,time=view?.playback?.time;
 const key=c?.key||'',fresh=Number.isFinite(raw?.timestamp)&&now-raw.timestamp<=15000&&now>=raw.timestamp-1000;
 let status='estimated',reason='planned-command-timing';
 if(!Number.isFinite(time)){status='unbound';reason='no-bound-playback';}
 else if(!fresh){status='stale';reason='native-reading-expired';}
 else if(['paused','heating'].includes(raw?.status)||c?.suspended){status='held';reason=c?.reason||raw.status;}
 else if(view.playback.hideHead||!c?.started){status='waiting';reason=c?.reason||'waiting-start';}
 else if(c?.thermalHeld){status='held';reason=c.reason;}
 else if(c?.reason==='waiting-native-head-change'){status='thermal-unconfirmed';reason=c.reason;}
 else if(c?.reason==='unconfirmed-command-phase'){status='thermal-unconfirmed';reason=c.reason;}
 else if(c?.reason==='waiting-confirmed-layer-boundary'){status='thermal-unconfirmed';reason=c.reason;}
 else if(task?.startupPlayback?.held){status='startup';reason=task.startupPlayback.reason;}
 else if(task?.materialPlayback?.held){status='material-change';reason=task.materialPlayback.phase;}
 else if(s?.active&&s.key===key){
  if(s.matchStatus==='confirming-native-recovery'){status='recovering';reason=s.matchStatus;}
  else if(s.lastMatchedStamp!=null&&now-s.lastMatchedStamp<=8000&&(!model.phasePlan||['matched','reanchored','startup-phase-confirmed','material-return-confirmed'].includes(s.matchStatus))){status=Math.abs(s.target-s.offset)>2?'recovering':'native-path-consistent';reason=s.matchStatus;}
  else{status='unconfirmed';reason=s.matchStatus;}
 }
 if(view?.playback?.observationSource==='reported-commanded-gcode'&&['native-path-consistent','recovering','unconfirmed'].includes(status)){status='commanded-path-estimate';reason=s?.matchStatus||'reported-commanded-gcode';}
 const labels={'commanded-path-estimate':'Simulación estimada con posiciones programadas; no es posición física en tiempo real','thermal-unconfirmed':'Fase térmica sin confirmar · simulación estimada',startup:'Purga inicial / torre: esperando evidencia XYZ de la siguiente fase','material-change':'Cambio de material: recorrido retenido y posición XYZ reportada',estimated:'Sincronía estimada por G-code',unbound:'Sin archivo vinculado',stale:'Lectura vencida: sincronía sin confirmar',held:'Seguimiento detenido',waiting:'Esperando inicio/anclaje',recovering:'Recuperando sincronía con XYZ',unconfirmed:'Sincronía sin confirmar con XYZ','native-path-consistent':'Concordancia puntual con XYZ; movimiento entre consultas estimado'};
 const report={schema:1,observationSource:view?.playback?.observationSource||task?.ad5xNativeHead?.source||null,phase:c?.thermalHeld?'temperature-wait':c?.playbackPhase||filePlaybackPhase(model,time),baseClockTime:c?.time??null,startup:task?.startupPlayback||null,key,status,reason,label:status==='startup'&&reason==='logical-tool-unconfirmed'?'Recorrido retenido: falta correspondencia de herramientas o una referencia G-code comparable':labels[status],stamp:raw?.timestamp??null,time:Number.isFinite(time)?time:null,cursor:Number.isFinite(time)?commandPlaybackCursor(model,time):null,offsetSeconds:s?.key===key?s.offset:null,targetSeconds:s?.key===key?s.target:null,lastMatchedStamp:s?.key===key?s.lastMatchedStamp:null,reanchors:s?.key===key?[...(s.events||[])]:[],materialChange:task?.materialPlayback?{held:!!task.materialPlayback.held,phase:task.materialPlayback.phase||null,line:task.materialPlayback.line??null,from:task.materialPlayback.from??null,to:task.materialPlayback.to??null,started:task.materialPlayback.started??null,sawOutside:!!task.materialPlayback.sawOutside,lastEvent:task.materialClock?.events?.at(-1)||null}:null,physicalSynchronizationVerified:false};
 if(task)task.synchronizationHealth=report;
 return report;
}
// A cold session may join through two unique interpreter targets in the
// reported layer/object. This starts an ESTIMATE, never a physical clock.
function commandedJoinEstimate(task,model,raw,r,result,pose){
 const c=task?.commandClock,range=model.layerRanges?.[r?.layer-1];
 const phaseRecovery=!!(c?.started&&(c.waiting||task.startupPlayback?.held)&&task.startupPlayback&&!task.startupPlayback.objectStarted&&(['logical-tool-unconfirmed','phase-position-unconfirmed','waiting-moving-position-pair','waiting-phase-evidence'].includes(task.startupPlayback.reason)||task.commandedJoin?.key===c.key&&task.commandedJoin.model===model&&task.commandedJoin.phaseRecovery)&&range&&range.end>Math.max(model.phasePlan?.barriers?.[0]?.time??Infinity,model.phasePlan?.objectStart??Infinity));
 if(!c||c.started&&!phaseRecovery)return result;
 let s=task.commandedJoin;if(!s||s.key!==c.key||s.model!==model)s=task.commandedJoin={key:c.key,model,pair:null,stamp:null,reason:'waiting-commanded-reference'};
 if(phaseRecovery)s.phaseRecovery=true;
 const hot=(raw.thermals||[]).filter(h=>/cabezal|nozzle|extrud/i.test(h.name||'')&&h.target>=170);
 const eligible=pose?.commanded&&(c.waiting||phaseRecovery)&&!c.suspended&&!c.thermalHeld&&raw.slotChanging!==true&&!task.materialPlayback?.held&&raw.elapsed>0&&raw.progress>0&&r.layer===raw.layer&&r.layers===model.layers.length&&range&&!task.layerValidation?.counterConflict&&!(hot.length&&hot.every(h=>Number.isFinite(h.actual)&&h.actual<h.target-10))&&!['elapsed-reset','interrupted','out-of-order-reading'].includes(result.reason);
 if(!eligible){s.pair=null;s.reason='ineligible-commanded-reference';return result;}
 if(s.stamp!=null&&pose.timestamp<=s.stamp)return result;
 s.stamp=pose.timestamp;
 const match=ad5xPathMatch(model,pose,range.start,{from:range.start,to:range.end,depositionOnly:true});
 if(phaseRecovery&&match.status==='matched'&&(model.phasePlan.roles[match.index]!==3||match.time<model.phasePlan.objectStart)){s.pair=null;s.reason='waiting-object-phase-reference';return result;}
 const p=s.pair,dt=p?(pose.timestamp-p.stamp)/1000:0,advance=p&&match.time!=null?match.time-p.time:0;
 const changed=p&&Math.hypot(pose.x-p.x,pose.y-p.y,pose.z-p.z)>.02;
 if(match.status==='matched'&&p&&p.layer===r.layer&&changed&&dt>0&&dt<=15&&advance>.02&&advance<=dt*1.75+2){
  c.time=match.time;c.started=true;c.waiting=false;c.prepared=false;c.running=true;c.reason='commanded-reference-estimate';c.lastMotionStamp=pose.timestamp;
  c.startEvidence={allowed:true,scope:'interpreter-target-estimate',source:'two-commanded-gcode-positions',acceptedAt:pose.timestamp,physicalSynchronizationVerified:false};
  const barriers=model.phasePlan.barriers||[],done=barriers.filter(b=>b.move<=match.index).length;
  task.startupClock={key:c.key,model,done,pair:null,stamp:pose.timestamp,pose:{x:pose.x,y:pose.y,z:pose.z},intervals:[],activated:true,lateJoin:true,objectStarted:true,reason:'commanded-reference-join-estimate',events:[{stamp:pose.timestamp,reason:'two-commanded-targets-join-estimate',time:match.time,physicalSynchronizationVerified:false}]};
  task.commandedEstimate={key:c.key,model,targetTime:match.time,stamp:pose.timestamp};if(phaseRecovery){delete task.ad5xSmooth;delete task.commandedDisplay;c.reason='commanded-reference-recovery-estimate';}s.pair=null;s.reason=c.reason;
  return {...result,time:match.time,hideHead:false,reason:c.reason};
 }
 s.pair=match.status==='matched'?{stamp:pose.timestamp,time:match.time,layer:r.layer,x:pose.x,y:pose.y,z:pose.z}:null;s.reason=match.status;
 return result;
}
// Display the complete known G-code interval over successive render ticks.
// Accepted targets bound the estimate; they are never assigned as frame poses.
// This adds a visible playback buffer, not an estimate of physical execution lag.
function commandedContinuousDisplay(task,model,reference,proposed,active){
 const key=reference.key,tick=task.commandClock?.when;
 if(!Number.isFinite(tick)||!Number.isFinite(reference.targetTime))return proposed;
 let s=task.commandedDisplay;
 if(!s||s.key!==key||s.model!==model)s=task.commandedDisplay={key,model,time:Math.min(proposed,reference.targetTime),tick,stamp:reference.stamp,target:reference.targetTime,rate:0,samples:0,reason:'waiting-reference-interval'};
 const dt=Math.max(0,Math.min(.25,(tick-s.tick)/1000));s.tick=tick;
 if(!active){s.active=false;s.rate=0;s.reason='held';return s.time;}
 if(reference.stamp>s.stamp){
  const elapsed=(reference.stamp-s.stamp)/1000,advance=reference.targetTime-s.target;
  const coherent=elapsed>0&&elapsed<=15&&advance>.02&&advance<=elapsed*1.75+2;
  s.rate=coherent?Math.min(2.5,advance/elapsed):0;s.samples=coherent?s.samples+1:0;
  s.stamp=reference.stamp;s.target=Math.max(s.target,reference.targetTime);s.intervalSeconds=elapsed;
  s.reason=coherent?'buffered-gcode-interval':'waiting-coherent-reference-interval';
 }
 s.active=true;
 // At most a quarter-second render step after a delayed UI callback. A native
 // re-anchor cannot teleport this display cursor across pieces or travel moves.
 if(s.rate>0){const rate=Math.min(2.5,Math.max(s.rate,(s.target-s.time)/Math.max(.1,s.intervalSeconds||1)));s.time=Math.min(s.target,s.time+dt*rate);}
 s.time=Math.max(0,Math.min(model.duration,s.time));s.bufferedSeconds=Math.max(0,s.target-s.time);
 if(s.time>=s.target-.000001)s.reason='waiting-next-commanded-reference';
 return s.time;
}
function nativePathPlaybackView(task,model,raw,r,result,now){
 let pose=nativePathHead(model,raw,now);result=commandedJoinEstimate(task,model,raw,r,result,pose);const clock=task?.commandClock,prepared=clock?.prepared&&!clock.started;
 const key=clock?.key||raw?.filename||'';let commanded=task?.commandedEstimate;
 if(commanded&&(commanded.key!==key||commanded.model!==model)){delete task.commandedEstimate;commanded=null;}
 if(pose?.commanded&&!commanded)commanded=task.commandedEstimate={key,model,targetTime:null,stamp:null};
 // A missing target does not license switching back to an incomparable frame.
 if(commanded&&!pose?.commanded)pose=null;
 const held=['paused','waiting-resume-motion','waiting-counter-motion','resume-reheating'].includes(result.reason);
 const active=!!(clock?.started&&clock.running&&!clock.waiting&&!clock.suspended&&!result.hideHead&&!held&&!prepared);
 const baseTime=prepared?0:result.hideHead&&!clock?.started?(model.layerRanges?.[Math.max(0,(Number.isInteger(r?.layer)?r.layer:1)-1)]?.start||result.time):result.time;
 let time=active||task?.ad5xSmooth?ad5xContinuousTime(task,model,raw,{...result,time:baseTime},pose,now,active):baseTime;
 if(commanded){
  const smooth=task.ad5xSmooth;
  if(pose?.commanded&&smooth?.lastMatchedStamp===pose.timestamp&&Number.isFinite(smooth.anchorTime)&&!task?.startupPlayback?.held){commanded.targetTime=Math.max(commanded.targetTime??0,smooth.anchorTime);commanded.stamp=pose.timestamp;}
  if(Number.isFinite(commanded.targetTime))time=commandedContinuousDisplay(task,model,commanded,Math.min(time,commanded.targetTime),active&&!task.startupPlayback?.held&&!task.materialPlayback?.held);
 }
 const material=task?.materialPlayback?.held?task.materialPlayback:null,startup=task?.startupPlayback&&['preparation','initial-purge','tower'].includes(task.startupPlayback.phase)?task.startupPlayback:null;
 const count=prepared?0:commandPlaybackCount(model,time);
 if(model.phasePlan&&clock&&!model.scene.creatorProfile){clock.playbackTime=time;clock.playbackHeld=!!(material||startup?.held||held||result.hideHead);clock.playbackPhase=held?'paused':material?'material-change':prepared?'preparation':startup?startup.phase:filePlaybackPhase(model,time);}
 if(task)task.ad5xNativeHead=pose?{...pose,ageMs:Math.max(0,now-pose.timestamp),displaySource:startup?'native-startup-phase':material?'native-material-operation':active?'gcode-between-native-observations':'native-coordinate',motionPhase:task.ad5xSmooth?{status:task.ad5xSmooth.matchStatus,offsetSeconds:task.ad5xSmooth.offset,targetSeconds:task.ad5xSmooth.target,searchScope:task.ad5xSmooth.searchScope,lastMatchedStamp:task.ad5xSmooth.lastMatchedStamp,reanchors:task.ad5xSmooth.events||[],continuous:active}:null}:null;
 const view={nativeFeedbackApplied:true,count,playback:{time,hideHead:startup?!pose:material?!pose:active?false:pose?false:result.hideHead,...(startup&&pose?{pose:{...pose,startupTracking:true,extruding:false}}:material&&pose?{pose:material.pose}:!active&&pose?{pose}:{})},label:startup?(startup.phase==='preparation'?'Preparación':startup.phase==='tower'?'Torre de purga inicial':'Purga inicial')+' · XYZ reportados · pieza pendiente de confirmación':material?'Cambio de material · un cabezal físico T1 · XYZ reportados · '+(material.phase==='firmware-purge'?'purga fuera de la cama':'esperando confirmar regreso al recorrido')+' · G-code retenido':active?(model.scene?.nativePositionMode==='ad5x-detail-coordinate'?'AD5X':'Impresora')+' · recorrido continuo del G-code · capa simulada '+count+' / '+model.layers.length+' · capa nativa '+(raw?.layer??'—')+' · movimiento estimado entre lecturas XYZ':(pose?'Cabezal: XYZ nativos reportados · ':'')+(held?'Recorrido detenido · esperando reanudación efectiva':prepared?'Preparación observada · esperando inicio del recorrido':result.hideHead?'Esperando anclaje del recorrido; no se dibujan capas no confirmadas':'Recorrido de pieza estimado')};
 if(commanded){view.label='Simulación estimada con posiciones programadas; no es posición física en tiempo real';view.playback.observationSource='reported-commanded-gcode';view.playback.estimated=true;view.playback.commandedBufferedSeconds=task.commandedDisplay?.bufferedSeconds??null;view.playback.commandedDisplayReason=task.commandedDisplay?.reason??null;view.playback.commandedReferenceFresh=!!pose?.commanded;}
 return view;
}
function ad5xPlaybackView(task,model,raw,r,result,now){return nativePathPlaybackView(task,model,raw,r,result,now);}
function commandPlaybackCursor(model,time){let lo=0,hi=model.moves.length-1;while(lo<hi){const mid=(lo+hi)>>1;if(model.moves[mid].end<time)lo=mid+1;else hi=mid;}const m=model.moves[lo],p=model.motionProfiles?.[m?.motionProfile];return m?{line:m.lineIndex+1,kind:m.timingKind,tool:m.tool,start:m.start,end:m.end,programmedFeedMmMin:p?.feed??null,plannedPeakMmSec:p?.peak??null,source:'gcode-plan',macroEstimated:m.timingKind==='macro'}:null;}
function commandPlaybackCount(model,time){let lo=0,hi=model.layerRanges.length;while(lo<hi){const mid=(lo+hi)>>1;if(model.layerRanges[mid].end<=time)lo=mid+1;else hi=mid;}return Math.min(model.layers.length,lo+1);}
if(typeof module!=='undefined')module.exports={commandedObjectLogicalTool,commandedContinuousDisplay,commandedGcodeHead,nativeThermalPhaseRecovery,headAssignmentAgent,headAssignmentSnapshot,nativeFirstLayerAnchor,planCompactPrintTiming,planPrintTiming,buildThermalOperations,thermalCommandPlayback,buildPrintPhasePlan,filePlaybackPhase,nativeStartupPlayback,startupMatchWindow,printTimingFraction,sharedPrintStartEvidence,ad5xNativeHead,singleNozzleChanges,singleNozzleFirmwarePlayback,nativePathHead,nativePathPlaybackView,ad5xMoveTime,ad5xPathMatch,ad5xContinuousTime,ad5xPlaybackView,playbackSynchronizationHealth,commandPlaybackTime,commandPlaybackCount,commandPlaybackCursor};
