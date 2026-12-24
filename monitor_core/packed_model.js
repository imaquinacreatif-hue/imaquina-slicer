/* Lossless worker transport for large models. Every move remains addressable.
   No path simplification, skipped layers or changed motion times. */
'use strict';
// Large files use append-only column blocks in the worker, before planning.
// Float64 retains the original numeric precision. No geometry is decimated.
function compactRows(policies={},stored=null,optimized=false){
 const block=8192,store=stored||{length:0,fields:{},block,...(optimized?{optimized:true}:{})};
 const field=(key,value)=>{
  let f=store.fields[key];if(f)return f;
  const type=policies[key]|| (value==null?'number':typeof value);
  if(!['number','boolean','string','range','reference','vector4'].includes(type))throw Error('Unsupported compact field: '+key);
  f=store.fields[key]={type,chunks:[],...(type==='string'?{dictionary:[],lookup:new Map()}: {})};return f;
 };
 const write=(i,key,value)=>{
  const f=field(key,value),b=Math.floor(i/block),j=i%block;
  if(store.optimized){
   const present=value===undefined?1:value===null?3:2;let c=f.chunks[b];
   const equal=(a,b)=>Object.is(a,b)||Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>Object.is(v,b[i]));
   if(!c){f.chunks[b]={uniform:true,value,mark:present,from:j,to:j};return;}
   if(c.uniform){
    if(c.mark===present&&equal(c.value,value)&&j>=c.from&&j<=c.to+1){c.to=Math.max(c.to,j);return;}
    const old=c;c=f.chunks[b]={present:new Uint8Array(block),data:f.type==='reference'?new Array(block):f.type==='string'?new Uint32Array(block):f.type==='boolean'?new Uint8Array(block):new Float64Array(block*(f.type==='range'?2:f.type==='vector4'?4:1))};
    for(let k=old.from;k<=old.to;k++)write(b*block+k,key,old.value);
   }
  }
  if(!f.chunks[b])f.chunks[b]={present:new Uint8Array(block),data:f.type==='reference'?new Array(block):f.type==='string'?new Uint32Array(block):f.type==='boolean'?new Uint8Array(block):new Float64Array(block*(f.type==='range'?2:f.type==='vector4'?4:1))};
  const c=f.chunks[b];c.present[j]=value===undefined?1:value===null?3:2;if(value==null)return;
  if(f.type==='string'){let code=f.lookup.get(value);if(code==null){code=f.dictionary.length;f.dictionary.push(value);f.lookup.set(value,code);}c.data[j]=code;}
  else if(f.type==='range'){if(!value.length)throw Error('Empty command group');c.data[j*2]=value[0];c.data[j*2+1]=value.length;}
  else if(f.type==='vector4')c.data.set(value,j*4);
  else c.data[j]=value;
 };
 const read=(b,j,key)=>{
  const f=store.fields[key],c=f?.chunks[b];if(c?.uniform){if(j<c.from||j>c.to)return undefined;if(f.type==='vector4')return [...c.value];if(f.type==='range'){const values=c.value,view=rowView(values.length,k=>values[k]);return new Proxy(view,{get:(t,k,r)=>k==='push'?index=>{if(index!==values[0]+values.length)throw Error('Non-contiguous command group');return values.push(index);}:Reflect.get(t,k,r)});}return c.value;}const p=c?.present[j];if(!p||p===1)return undefined;if(p===3)return null;
  if(f.type==='string')return f.dictionary[c.data[j]];
  if(f.type==='boolean')return !!c.data[j];
  if(f.type==='vector4')return Array.from(c.data.subarray(j*4,j*4+4));
  if(f.type==='range'){
   const first=c.data[j*2],length=c.data[j*2+1],range=rowView(length,k=>first+k);
   return new Proxy(range,{get(t,k,r){if(k==='push')return index=>{if(index!==first+c.data[j*2+1])throw Error('Non-contiguous command group');return ++c.data[j*2+1];};return Reflect.get(t,k,r);}});
  }
  return c.data[j];
 };
 const row=i=>{const b=Math.floor(i/block),j=i%block;return new Proxy({}, {get:(_,key)=>read(b,j,key),set:(_,key,value)=>{write(i,key,value);return true;},ownKeys:()=>Object.keys(store.fields).filter(k=>(store.fields[k].chunks[b]?.uniform?(j>=store.fields[k].chunks[b].from&&j<=store.fields[k].chunks[b].to):store.fields[k].chunks[b]?.present[j])),getOwnPropertyDescriptor:()=>({enumerable:true,configurable:true})});};
 const target=[];
 return new Proxy(target,{get(t,key,r){
  if(key==='compactStore')return store;
  if(key==='length')return store.length;
  if(key==='push')return (...values)=>{for(const value of values){const i=store.length++;for(const [k,v] of Object.entries(value))write(i,k,v);}return store.length;};
  if(typeof key==='string'&&/^(?:0|[1-9]\d*)$/.test(key))return +key<store.length?row(+key):undefined;
  return Reflect.get(t,key,r);
 },has:(t,k)=>typeof k==='string'&&/^(?:0|[1-9]\d*)$/.test(k)?+k<store.length:Reflect.has(t,k)});
}

function compactSegments(moves,indices=null){
 const data=indices||compactRows({},null,!!moves.compactStore?.optimized),length=()=>data.length;
 const rows=[];
 return new Proxy(rows,{get(t,key,r){
  if(key==='compactIndices')return data;
  if(key==='length')return length();
  if(key==='push')return segment=>data.push({index:segment.timingMove});
  if(typeof key==='string'&&/^(?:0|[1-9]\d*)$/.test(key)){
   if(+key>=length())return undefined;const timingMove=ArrayBuffer.isView(indices)?data[+key]:data[+key].index,m=moves[timingMove];
   return {timingMove,x0:m.x0,y0:m.y0,x1:m.x1,y1:m.y1,z:m.z1,tool:m.tool,start:m.start,end:m.end,...(m.motionProfile!==undefined?{motionProfile:m.motionProfile,motionOffset:m.motionOffset,motionLength:m.motionLength}:{})};
  }
  return Reflect.get(t,key,r);
 },has:(t,k)=>typeof k==='string'&&/^(?:0|[1-9]\d*)$/.test(k)?+k<length():Reflect.has(t,k)});
}

function compactLayerIndices(segments){const data=segments.compactIndices,out=new Uint32Array(data.length);for(let i=0;i<out.length;i++)out[i]=ArrayBuffer.isView(data)?data[i]:data[i].index;return out;}
function compactTransport(rows){
 const source=rows.compactStore;if(!source)throw Error('Missing compact storage');
 return {length:source.length,block:source.block,...(source.optimized?{optimized:true}:{}),fields:Object.fromEntries(Object.entries(source.fields).map(([k,f])=>{
  if(['range','reference','vector4'].includes(f.type))throw Error('Worker-only field cannot be transferred');
  return [k,{type:f.type,chunks:f.chunks,...(f.type==='string'?{dictionary:f.dictionary}:{})}];
 }))};
}
function packRows(rows){
 const types=new Map();for(const row of rows)for(const [key,value] of Object.entries(row)){if(!types.has(key))types.set(key,null);if(value==null)continue;const type=typeof value;if(!['number','boolean','string'].includes(type)||types.get(key)&&types.get(key)!==type)throw Error('Unsupported packed field');types.set(key,type);}
 const fields={};for(const [key,type] of types)fields[key]={type,present:new Uint8Array(rows.length),data:type==='string'?new Uint16Array(rows.length):type==='boolean'?new Uint8Array(rows.length):new Float64Array(rows.length),...(type==='string'?{dictionary:[''],lookup:new Map()}: {})};
 for(let i=0;i<rows.length;i++)for(const [key,value] of Object.entries(rows[i])){
  const field=fields[key];if(!field)continue;field.present[i]=value===undefined?1:value===null?3:2;if(value==null)continue;
  if(field.type==='string'){let code=field.lookup.get(value);if(code==null){code=field.dictionary.length;if(code>65535)throw Error('Packed dictionary limit');field.dictionary.push(value);field.lookup.set(value,code);}field.data[i]=code;}else field.data[i]=value;
 }
 for(const field of Object.values(fields))delete field.lookup;
 return {length:rows.length,fields};
}
function rowView(length,read){
 const array=[];array.length=length;const cache=new Map();
 return new Proxy(array,{get(target,key,receiver){if(typeof key==='string'&&/^(?:0|[1-9]\d*)$/.test(key)){const i=+key;if(i>=length)return undefined;if(cache.has(i))return cache.get(i);const row=read(i);if(cache.size>=128)cache.delete(cache.keys().next().value);cache.set(i,row);return row;}return Reflect.get(target,key,receiver);},has(target,key){if(typeof key==='string'&&/^(?:0|[1-9]\d*)$/.test(key))return +key<length;return Reflect.has(target,key);},set(){throw Error('Read-only toolpath');}});
}
function unpackRows(packed){return rowView(packed.length,i=>{const row={};for(const [key,f] of Object.entries(packed.fields)){if(f.present[i])row[key]=f.present[i]===1?undefined:f.present[i]===3?null:f.type==='string'?f.dictionary[f.data[i]]:f.type==='boolean'?!!f.data[i]:f.data[i];}return row;});}
function packPrintModel(model,minimum=200000){
 if(model.moves.compactStore)return {...model,layers:model.layers.map(l=>({...l,segments:compactLayerIndices(l.segments)})),moves:compactTransport(model.moves),motionProfiles:compactTransport(model.motionProfiles),packedVersion:2};
 if(model.moves.length<minimum)return model;
 const layers=model.layers.map(layer=>{const indices=new Uint32Array(layer.segments.length);for(let i=0;i<indices.length;i++){const index=layer.segments[i].timingMove;if(!Number.isInteger(index)||index<0||index>=model.moves.length)throw Error('Missing packed segment move');indices[i]=index;}return {...layer,segments:indices};});
 return {...model,layers,moves:packRows(model.moves),motionProfiles:packRows(model.motionProfiles),packedVersion:1};
}
function hydratePrintModel(model){
 if(model.packedVersion===2){model.moves=compactRows({},model.moves);model.motionProfiles=compactRows({},model.motionProfiles);for(const l of model.layers)l.segments=compactSegments(model.moves,l.segments);return model;}
 if(model.packedVersion!==1)return model;
 model.moves=unpackRows(model.moves);model.motionProfiles=unpackRows(model.motionProfiles);
 for(const layer of model.layers){const indices=layer.segments;layer.segments=rowView(indices.length,i=>{const timingMove=indices[i],m=model.moves[timingMove];return {timingMove,x0:m.x0,y0:m.y0,x1:m.x1,y1:m.y1,z:m.z1,tool:m.tool,start:m.start,end:m.end,motionProfile:m.motionProfile,motionOffset:m.motionOffset,motionLength:m.motionLength};});}
 return model;
}
function modelTransferBuffers(value,seen=new Set(),out=[]){if(!value||typeof value!=='object')return out;if(ArrayBuffer.isView(value)){if(!seen.has(value.buffer)){seen.add(value.buffer);out.push(value.buffer);}return out;}for(const child of Object.values(value))modelTransferBuffers(child,seen,out);return out;}
if(typeof module!=='undefined')module.exports={packPrintModel,hydratePrintModel,modelTransferBuffers,compactRows,compactSegments};

function indexedGcodeLines(text){
 const blocks=[],size=65536;let count=0;const add=n=>{if(count%size===0)blocks.push(new Uint32Array(size));blocks[Math.floor(count/size)][count%size]=n;count++;};add(0);
 for(let at=text.indexOf('\n');at>=0;at=text.indexOf('\n',at+1))add(at+1);
 const offset=i=>blocks[Math.floor(i/size)][i%size],get=i=>{const from=offset(i),end=i+1<count?offset(i+1)-1:text.length;return text.slice(from,end>from&&text.charCodeAt(end-1)===13?end-1:end);};
 const target=[];
 return new Proxy(target,{get:(a,k)=>k==='length'?count:k==='entries'?function*(){for(let i=0;i<count;i++)yield [i,get(i)];}:k==='slice'?(from=0,to=count)=>Array.from({length:Math.max(0,Math.min(count,to)-from)},(_,i)=>get(from+i)):k==='findIndex'?fn=>{for(let i=0;i<count;i++)if(fn(get(i),i))return i;return -1;}:typeof k==='string'&&/^(?:0|[1-9]\d*)$/.test(k)?(+k<count?get(+k):undefined):Reflect.get(a,k),has:(a,k)=>typeof k==='string'&&/^\d+$/.test(k)?+k<count:Reflect.has(a,k)});
}
if(typeof module!=='undefined')module.exports.indexedGcodeLines=indexedGcodeLines;
