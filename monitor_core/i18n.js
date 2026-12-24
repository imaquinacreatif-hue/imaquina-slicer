'use strict';
const I18n=(()=>{
 let language='en',catalog={},observer,applying=false,scheduled=false;const originals=new WeakMap(),attributes=new WeakMap();
 let templates=[],reverse=new Map();const memo=new Map();let hits=0,misses=0,skipped=0;
 function template(source){
  const names=[],parts=source.split(/(\{[A-Za-z][A-Za-z0-9]*\})/g);
  const pattern=parts.map(part=>/^\{/.test(part)?(names.push(part.slice(1,-1)),'([\\s\\S]+?)'):part.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('');
  return {names,regex:new RegExp('^'+pattern+'$')};
 }
 function compile(){
  templates=[];reverse=new Map();memo.clear();
  for(const [source,values] of Object.entries(catalog)){
   if(source.includes('{')){for(const lang of ['es','en','fr']){const value=lang==='es'?source:values[lang];if(value)templates.push({source,...template(value)});}}
   else for(const value of Object.values(values))if(typeof value==='string')reverse.set(value,source);
  }
 }
 function translateUnit(text){
  const clean=text.trim();let source=catalog[clean]?clean:reverse.get(clean);
  if(source)return text.replace(clean,language==='es'?source:catalog[source]?.[language]||source);
  for(const entry of templates){const match=clean.match(entry.regex);if(!match)continue;const values=Object.fromEntries(entry.names.map((name,i)=>[name,match[i+1]])),target=language==='es'?entry.source:catalog[entry.source]?.[language]||entry.source;return text.replace(clean,target.replace(/\{([A-Za-z][A-Za-z0-9]*)\}/g,(_,name)=>values[name]===undefined?'{'+name+'}':['reason','speed','status','step'].includes(name)?translateUnit(values[name]):values[name]));}
  return text;
 }
 function translateText(text){
  if(typeof text!=='string')return text;
  const clean=text.trim();
  if(catalog[clean]||reverse.has(clean))return translateUnit(text);
  if(text.includes(' · '))return text.split(' · ').map(translateUnit).join(' · ');
  return translateUnit(text);
 }
 function t(text){
  if(typeof text!=='string')return text;
  if(memo.has(text)){hits++;return memo.get(text);}
  misses++;const result=translateText(text);
  if(text.length<=2048){memo.set(text,result);if(memo.size>2048)memo.delete(memo.keys().next().value);}
  return result;
 }
 function apply(root=document.body){
  if(applying||!root)return;applying=true;observer?.disconnect();
  try{
   const walk=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
   for(let node=walk.nextNode();node;node=walk.nextNode()){
    if(node.parentElement?.closest('script,style,textarea,[data-user-content],[data-no-translate]'))continue;
    let old=originals.get(node);if(old&&old.language===language&&node.nodeValue===old.translated){skipped++;continue;}if(!old||node.nodeValue!==old.translated)old={source:node.nodeValue};
    const translated=t(old.source);if(node.nodeValue!==translated)node.nodeValue=translated;originals.set(node,{source:old.source,translated,language});
   }
   for(const el of root.querySelectorAll('[placeholder],[title],[aria-label]'))for(const attr of ['placeholder','title','aria-label'])if(el.hasAttribute(attr)){
    let saved=attributes.get(el);if(!saved){saved={};attributes.set(el,saved);}const current=el.getAttribute(attr),old=saved[attr],source=old&&current===old.translated?old.source:current,translated=old&&old.language===language&&current===old.translated?current:t(source);if(current!==translated)el.setAttribute(attr,translated);saved[attr]={source,translated,language};
   }
  }finally{applying=false;observer?.observe(document.body,{childList:true,subtree:true,characterData:true});}
 }
 function set(lang){if(!['es','en','fr'].includes(lang))return;language=lang;memo.clear();document.documentElement.lang=lang;apply();if(typeof models!=='undefined')for(const task of models.values())delete task.paintKey;}
 async function init(){
  catalog=await (await fetch('/translations.json',{cache:'no-store'})).json();compile();
  observer=new MutationObserver(()=>{if(!applying&&!scheduled){scheduled=true;requestAnimationFrame(()=>{scheduled=false;apply();});}});observer.observe(document.body,{childList:true,subtree:true,characterData:true});
  set(window.MONITOR_PREFERENCES?.language||navigator.language?.split('-')[0]||'en');
 }
 const originalConfirm=window.confirm.bind(window),originalAlert=window.alert.bind(window);
 window.confirm=message=>originalConfirm(t(message));window.alert=message=>originalAlert(t(message));
 const fill=CanvasRenderingContext2D.prototype.fillText;CanvasRenderingContext2D.prototype.fillText=function(message,...args){return fill.call(this,t(message),...args);};
 init().catch(()=>{});
 return {t,set,stats:()=>({cached:memo.size,hits,misses,skipped,maxEntries:2048}),get language(){return language;}};
})();
