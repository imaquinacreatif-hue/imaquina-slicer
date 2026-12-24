'use strict';
// 032: idiomas del Laminador (español, inglés y francés). El texto fuente es el español; el catálogo (idiomas.json) da las
// traducciones. {a}, {b}… son valores variables. Los nombres de archivos, impresoras y perfiles no se traducen.
window.ImaquinaI18n=(()=>{
 const LANGS=['es','en','fr'];let language=LANGS.includes(document.documentElement.lang)?document.documentElement.lang:'es',catalog={},ready=false;
 let templates=[];const reverse=new Map(),memo=new Map(),texts=new WeakMap(),attrs=new WeakMap(),ATTRS=['title','placeholder','aria-label','data-tip','alt'];
 const SKIP='script,style,textarea,[data-no-translate],[data-user-content],[contenteditable="true"]';
 const norm=s=>s.replace(/\s+/g,' ').trim();
 function compile(){templates=[];reverse.clear();memo.clear();
  for(const [source,values] of Object.entries(catalog)){
   if(/\{[a-z]\d*\}/.test(source)){const names=[],parts=source.split(/(\{[a-z]\d*\})/);const regex=new RegExp('^'+parts.map(p=>/^\{[a-z]\d*\}$/.test(p)?(names.push(p),'([\\s\\S]+?)'):p.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('')+'$');templates.push({source,names,regex,head:parts[0],tail:parts.at(-1),size:source.replace(/\{[a-z]\d*\}/g,'').length})}
   else for(const l of ['en','fr'])if(values[l]&&!reverse.has(values[l]))reverse.set(values[l],source)}
  templates.sort((a,b)=>b.size-a.size)}
 function find(key,depth){
  const direct=catalog[key];if(direct)return direct[language]||key;
  const back=reverse.get(key);if(back)return catalog[back][language]||key;
  for(const e of templates){if(e.head&&!key.startsWith(e.head)||e.tail&&!key.endsWith(e.tail))continue;const m=e.regex.exec(key);if(!m)continue;let out=catalog[e.source][language]||e.source;const used=Object.fromEntries(e.names.map((n,i)=>[n,depth<4?resolve(m[i+1],depth+1):m[i+1]]));return out.replace(/\{[a-z]\d*\}/g,n=>used[n]??n)}
  return null}
 function resolve(text,depth=0){const key=norm(text);if(!key||!/[A-Za-zÁ-ú]{2}/.test(key))return text;const whole=find(key,depth);if(whole!==null)return text.replace(text.trim(),()=>whole);
  if(depth>4)return text;
  for(const sep of [/(\s·\s)/,/(\n+)/,/((?<=[.!?:])\s)/,/(\s—\s)/]){const pieces=text.trim().split(sep);if(pieces.length<2)continue;let hit=false;const out=pieces.map((p,i)=>{if(i%2)return p;const r=resolve(p,depth+1);if(r!==p)hit=true;return r}).join('');if(hit)return text.replace(text.trim(),()=>out)}
  return text}
 function t(text){if(language==='es'||typeof text!=='string'||!text)return text;let v=memo.get(text);if(v===undefined){v=resolve(text);if(text.length<4000){memo.set(text,v);if(memo.size>6000)memo.delete(memo.keys().next().value)}}return v}
 const skipped=n=>Boolean((n.nodeType===1?n:n.parentElement)?.closest(SKIP));
 function node(n){let old=texts.get(n);if(!old&&language==='es')return;if(old&&n.nodeValue===old.out&&old.lang===language)return;const source=old&&n.nodeValue===old.out?old.source:n.nodeValue,out=t(source);if(out!==n.nodeValue)n.nodeValue=out;if(out!==source||old)texts.set(n,{source,out,lang:language})}
 function attributes(el){for(const a of ATTRS){if(!el.hasAttribute?.(a))continue;const cur=el.getAttribute(a);let s=attrs.get(el);const old=s?.[a];if(!old&&language==='es')continue;const source=old&&cur===old.out?old.source:cur,out=t(source);if(!s){s={};attrs.set(el,s)}s[a]={source,out};if(out!==cur)el.setAttribute(a,out)}}
 function apply(root=document.body){if(!root||skipped(root))return;if(root.nodeType===3){node(root);return}if(root.nodeType!==1)return;attributes(root);
  const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT|NodeFilter.SHOW_ELEMENT,{acceptNode:n=>n.nodeType===1?(n.matches(SKIP)?NodeFilter.FILTER_REJECT:NodeFilter.FILTER_ACCEPT):NodeFilter.FILTER_ACCEPT});
  for(let n=w.nextNode();n;n=w.nextNode())n.nodeType===3?node(n):attributes(n)}
 let pending=new Set(),frame=0;const options={childList:true,subtree:true,characterData:true,attributes:true,attributeFilter:ATTRS};
 function flush(){frame=0;const list=[...pending];pending=new Set();for(const n of list)if(n.isConnected)n.nodeType===1&&list.includes(n.parentNode)?0:apply(n)}
 const observer=new MutationObserver(records=>{if(!ready||language==='es'&&!touched)return;for(const r of records){if(r.type==='childList')r.addedNodes.forEach(n=>pending.add(n));else if(r.type==='attributes'){if(!skipped(r.target))attributes(r.target)}else pending.add(r.target)}if(pending.size){if(document.hidden)flush();else if(!frame)frame=requestAnimationFrame(flush)}});
 let touched=false;
 function set(lang){if(!LANGS.includes(lang)||lang===language&&ready)return;language=lang;if(lang!=='es')touched=true;memo.clear();document.documentElement.lang=lang;apply(document.body);apply(document.querySelector('title'));dispatchEvent(new CustomEvent('imaquina-idioma',{detail:lang}))}
 for(const name of ['alert','confirm','prompt']){const native=window[name].bind(window);window[name]=(m,...r)=>native(t(m),...r)}
 for(const name of ['fillText','measureText']){const native=CanvasRenderingContext2D.prototype[name];CanvasRenderingContext2D.prototype[name]=function(text,...r){return native.call(this,t(text),...r)}}
 // Sin destello en español al abrir en otro idioma.
 if(language!=='es'){touched=true;document.documentElement.style.visibility='hidden';setTimeout(()=>document.documentElement.style.visibility='',2500)}
 const loaded=fetch('/slicer/idiomas.json?v='+(document.currentScript?.src.split('v=')[1]||''),{cache:'no-store'}).then(r=>r.json()).then(c=>{catalog=c;compile()}).catch(()=>{}).then(()=>{ready=true;const go=()=>{observer.observe(document.documentElement,options);if(language!=='es'){apply(document.body);apply(document.querySelector('title'))}document.documentElement.style.visibility=''};document.body?go():addEventListener('DOMContentLoaded',go)});
 return {t,set,apply,loaded,LANGS,NAMES:{es:'Español',en:'English',fr:'Français'},get language(){return language},missing:()=>{const out=new Set(),w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);for(let n=w.nextNode();n;n=w.nextNode())if(!skipped(n)&&n.nodeValue.trim()&&n.parentElement.offsetParent!==null)out.add(norm(n.nodeValue));return [...out]}};
})();
