import {icon,TAB_ICON} from './icons.js';export {icon};
export const $=(s,e=document)=>e.querySelector(s),$$=(s,e=document)=>[...e.querySelectorAll(s)],qs=new URLSearchParams(location.search);
export const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const fmt=n=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KB':n<1073741824?(n/1048576).toFixed(1)+' MB':(n/1073741824).toFixed(2)+' GB';
export const sleep=ms=>new Promise(r=>setTimeout(r,ms));
export const ico=i=>{const m=i.mime||'',n=i.name||'',k=i.kind=='folder'?'folder':m=='text/x-paste'?'paste':m=='application/x-bindb-page'?'layout':/^video/.test(m)?'video':/^audio/.test(m)?'audio':/^image/.test(m)?'image':/zip|tar|gzip|7z|rar/.test(m+n)?'archive':/json|javascript|xml|^text\//.test(m)||/\.(js|py|c|cpp|rs|go|sh|html|css)$/.test(n)?'code':'file';return icon(k,'t-'+k)};
export async function api(p,o={}){const r=await fetch('/api'+p,{credentials:'same-origin',method:o.method,body:o.json?JSON.stringify(o.json):o.body,headers:{...(o.json?{'Content-Type':'application/json'}:{}),...o.headers}});
 if(r.status==204)return{};let j={};try{j=await r.json()}catch{}if(!r.ok)throw new Error(j.error||r.statusText);return j}
export function toast(m,bad){const t=document.createElement('div');t.className='toast'+(bad?' bad':'');t.textContent=m;document.body.append(t);setTimeout(()=>{t.style.transition='.3s';t.style.opacity=0;setTimeout(()=>t.remove(),300)},3000)}
export function modal(html){const m=document.createElement('div');m.className='modal';m.innerHTML=`<div>${html}<p><button class=btn2 data-close>Close</button></p></div>`;
 m.onclick=e=>{if(e.target==m||e.target.dataset.close!=null){m.style.opacity=0;m.style.transition='.2s';setTimeout(()=>m.remove(),200)}};document.body.append(m);return m}
export const avatar=(n,c='av')=>{const a=AC[n],ok=a&&Date.now()-a.t<864e5;return `<img class="${c}" data-av="${n}" decoding=async src="${ok?a.d:'/img/'+n+'/avatar'}" onerror="this.outerHTML='<div class=&quot;${c} ph&quot;>${n[0].toUpperCase()}</div>'">`};
export const stagger=r=>{if(window.__st)return;[...r.children].forEach((c,i)=>c.style.setProperty('--i',Math.min(i,12)));r.classList.add('stag');clearTimeout(window.__stt);window.__stt=setTimeout(()=>window.__st=1,900)};
export const skeleton=(n=4)=>'<div class=list>'+'<div class="item sk"></div>'.repeat(n)+'</div>';
export const go=u=>{location.href=u};

/* Button -> spinning circle morph. Locks while running; keep:true keeps it locked after success. */
export async function spin(b,fn,o={}){
 if(b.dataset.locked||b.classList.contains('spin'))return;
 const w=b.offsetWidth,h=b.offsetHeight;b.style.width=w+'px';b.style.height=h+'px';b.classList.add('lock');if(b.disabled!==undefined)b.disabled=true;
 await new Promise(requestAnimationFrame);b.classList.add('spin');b.style.width=h+'px';
 const t=Date.now();let ok=false;try{await fn(b);ok=true}catch(e){toast(e.message,1)}
 await sleep(Math.max(0,(o.min??500)-(Date.now()-t)));
 b.classList.remove('spin');b.style.width=w+'px';
 if(ok&&o.keep){b.innerHTML=o.done||'✓ Done';b.dataset.locked=1;b.classList.add('locked');b.style.width=''}
 else{b.classList.remove('lock');if(b.disabled!==undefined)b.disabled=false}
 setTimeout(()=>{if(!b.dataset.locked)b.style.width='';b.style.height=''},400);return ok}
export const press=(b,fn,o)=>b&&b.addEventListener('click',e=>{e.preventDefault();spin(b,()=>fn(b,e),o)});
export const delegate=(root,sel,fn,o)=>root.addEventListener('click',e=>{const b=e.target.closest(sel);if(b&&root.contains(b)){e.preventDefault();spin(b,()=>fn(b,e),o)}});
export const submit=(f,fn,o)=>f.addEventListener('submit',e=>{e.preventDefault();spin(f.querySelector('button:not([type=button])'),()=>fn(Object.fromEntries(new FormData(f)),f),o)});

document.addEventListener('pointerdown',e=>{const b=e.target.closest('.btn,.btn2,button');if(!b||b.classList.contains('lock'))return;const r=b.getBoundingClientRect(),s=document.createElement('i');
 s.className='rip';s.style.cssText=`left:${e.clientX-r.left}px;top:${e.clientY-r.top}px`;b.append(s);setTimeout(()=>s.remove(),600)});
export function reveal(){const io=new IntersectionObserver(es=>es.forEach(x=>x.isIntersecting&&(x.target.classList.add('in'),io.unobserve(x.target))),{threshold:.15});$$('.reveal').forEach(e=>io.observe(e))}

export const ago=t=>{const s=Date.now()/1000-t;return s<60?'now':s<3600?Math.floor(s/60)+'m':s<86400?Math.floor(s/3600)+'h':Math.floor(s/86400)+'d'};
export const field=(n,l,o={})=>`<label class=fld>${o.area?`<textarea name=${n} placeholder=" " rows=${o.rows||3} ${o.max?`maxlength=${o.max}`:''}>${esc(o.v||'')}</textarea>`:`<input name=${n} type=${o.type||'text'} placeholder=" " autocomplete=${o.ac||'off'} ${o.req?'required':''} value="${esc(o.v||'')}">`}<span>${l}</span></label>`;
export async function chooseVis(v){if(v=='protected'){const p=prompt('Password for this item');return p?{vis:v,password:p}:null}return{vis:v}}
export const pageDoc=s=>`<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><style>${s.css||''}</style>${s.html||''}<script>${s.js||''}<\/script>`;
export const frame=s=>{const f=document.createElement('iframe');f.setAttribute('sandbox','allow-scripts allow-forms allow-modals allow-popups');f.className='pgframe';f.srcdoc=pageDoc(s);return f};
const MAIN=['dashboard','files','messages','communities','projects','friends'],ICN={dashboard:'dashboard',files:'folder',messages:'chat',communities:'hash',projects:'board',friends:'users',profile:'user',dev:'terminal',settings:'gear',admin:'shield',search:'search'},cap=t=>t[0].toUpperCase()+t.slice(1);
export async function boot({auth=true,page='',back:bk=true}={}){
 let me=null;try{me=await api('/me')}catch{}
 if(auth&&!me){location.replace('/login');await new Promise(()=>{})}
 const back=(bk&&!['dashboard','index'].includes(page))?`<a class=back href="${me?'/dashboard':'/'}">${icon('arrowleft')}<span>Home</span></a>`:'';
 const more=['profile','dev','settings',...(me?.is_admin?['admin']:[])];
 $('#nav').innerHTML=back+`<a class=logo href="/">${icon('logo')}<span>Bin<b>DB</b></span></a>`+(me?`<nav>${MAIN.map(t=>`<a href="/${t}" class="${t==page?'on':''}">${icon(ICN[t])}<span>${cap(t)}</span></a>`).join('')}</nav>
  <a class=ib href="/search" title=Search>${icon('search')}</a><details class=more><summary>${avatar(me.username)}</summary><div class=menu><a href="/${me.username}">${icon('user')} My page</a>${more.map(t=>`<a href="/${t}">${icon(ICN[t])} ${cap(t)}</a>`).join('')}<button id=th>${icon('sun')} Theme</button><button id=lo>${icon('logout')} Log out</button></div></details>`
  :`<nav></nav><a href="/login">Log in</a><a class=btn href="/register">Register</a>`);
 if(me)document.body.insertAdjacentHTML('beforeend',`<nav id=tabbar>${['dashboard','files','messages','projects','search'].map(t=>`<a href="/${t}" class="${t==page?'on':''}">${icon(ICN[t])}<span>${cap(t)}</span></a>`).join('')}</nav>`);
 $('#ft').innerHTML='<a href="/tos">Terms</a> · <a href="/privacy">Privacy</a> · BinDB';
 document.addEventListener('click',e=>{const m=$('.more');if(m&&!m.contains(e.target))m.open=false});
 press($('#lo'),async()=>{await api('/logout',{method:'POST'});go('/')});$('#th')&&($('#th').onclick=()=>setTheme(document.documentElement.dataset.theme=='light'?'dark':'light'));
 setTimeout(()=>document.body.classList.remove('fresh'),900);if(me)import('./toolbox.js');return me}

/* ---- theme, dialogs, transfers, avatar cache, image shrink ---- */
export const setTheme=t=>{document.documentElement.dataset.theme=t;localStorage.theme=t};
if(localStorage.nomo)document.documentElement.classList.add('nomo');
export function ask({title,text='',fields=[],ok='OK',danger=false}){return new Promise(res=>{const m=document.createElement('div');m.className='modal';
 m.innerHTML=`<div><form class=dlg><h3>${title}</h3>${text?`<p class=muted>${text}</p>`:''}${fields.map(f=>f.options?`<label class=fld><select name=${f.name}>${f.options.map(o=>`<option value="${o[0]}">${o[1]}</option>`).join('')}</select><span style="top:.3rem;font-size:.7rem;color:var(--ac2)">${f.label}</span></label>`:field(f.name,f.label,{type:f.type,v:f.value,req:f.req!==false})).join('')}<div class=row style="justify-content:flex-end;margin-top:1rem"><button type=button class=btn2 data-x>Cancel</button><button class="btn${danger?' danger':''}">${ok}</button></div></form></div>`;
 const done=v=>{m.style.opacity=0;setTimeout(()=>m.remove(),160);res(v)};
 m.onclick=e=>{if(e.target==m||e.target.dataset.x!=null)done(null)};m.onkeydown=e=>{if(e.key=='Escape')done(null)};
 m.querySelector('form').onsubmit=e=>{e.preventDefault();done(Object.fromEntries(new FormData(e.target)))};document.body.append(m);(m.querySelector('input,select')||m.querySelector('.btn')).focus()})}
export const T={list:(()=>{try{return JSON.parse(sessionStorage.tr||'[]').map(t=>t.state=='run'?{...t,state:'lost'}:t)}catch{return[]}})(),
 add(kind,name){const t={id:Math.random().toString(36).slice(2),kind,name,p:0,state:'run'};T.list.unshift(t);T.save();return t},
 set(t,p,s){t.p=p;if(s)t.state=s;T.save()},save(){sessionStorage.tr=JSON.stringify(T.list.slice(0,40));dispatchEvent(new Event('bin:tr'))}};
addEventListener('beforeunload',e=>{if(T.list.some(t=>t.state=='run'))e.preventDefault()});
const upSmall=(file,parent)=>new Promise((res,rej)=>{const t=T.add('upload',file.name),x=new XMLHttpRequest();x.open('POST',`/api/upload?name=${encodeURIComponent(file.name)}&parent=${parent||''}`);
 x.setRequestHeader('Content-Type',file.type||'application/octet-stream');x.upload.onprogress=e=>T.set(t,e.loaded/e.total*100);
 x.onload=()=>{let j={};try{j=JSON.parse(x.responseText)}catch{}if(x.status<300){T.set(t,100,'done');res(j)}else{T.set(t,t.p,'fail');rej(new Error(j.error||'upload failed'))}};x.onerror=()=>{T.set(t,t.p,'fail');rej(new Error('network error'))};x.send(file)});
const putChunk=(id,off,blob,cb)=>new Promise((res,rej)=>{const x=new XMLHttpRequest();x.open('PUT',`/api/upload/${id}?off=${off}`);x.upload.onprogress=e=>cb(e.loaded);
 x.onload=()=>{let j={};try{j=JSON.parse(x.responseText)}catch{}x.status<300?res(j):rej(new Error(j.error||'chunk failed'))};x.onerror=()=>rej(new Error('network error'));x.send(blob)});
/* Files over 32MB use resumable 8MB chunks; server quota is checked at finalization. */
export async function up(file,parent){if(file.size<=32<<20)return upSmall(file,parent);const t=T.add('upload',file.name);
 try{const i=await api('/upload/init',{method:'POST',json:{name:file.name,parent,size:file.size,mime:file.type}}),C=i.chunk;let off=0;
  while(off<file.size){const b=file.slice(off,off+C);let tries=0;for(;;){try{await putChunk(i.id,off,b,l=>T.set(t,(off+l)/file.size*100));break}catch(e){if(++tries>3)throw e;await sleep(800*tries)}}off+=b.size}
  const r=await api(`/upload/${i.id}/finish`,{method:'POST'});T.set(t,100,'done');return r}catch(e){T.set(t,t.p,'fail');throw e}}
export async function dl(url,name,o={}){const t=T.add('download',name);try{const r=await fetch(url,{credentials:'same-origin',...o});if(!r.ok){let j={};try{j=await r.json()}catch{}throw new Error(j.error||r.statusText)}
 const L=+r.headers.get('Content-Length')||0,rd=r.body.getReader(),ch=[];let n=0;for(;;){const {done,value}=await rd.read();if(done)break;ch.push(value);n+=value.length;if(L)T.set(t,n/L*100)}
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(ch));a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),4000);T.set(t,100,'done')}catch(e){T.set(t,t.p,'fail');throw e}}
export async function cryptor(action,ids,label,passphrase=''){const t=T.add(action,label);try{const r=await api('/cryptor',{method:'POST',json:{action,ids,passphrase}});T.set(t,100,'done');return r}catch(e){T.set(t,t.p,'fail');throw e}}
const AC=(()=>{try{return JSON.parse(localStorage.avc||'{}')}catch{return{}}})(),avs=()=>{try{localStorage.avc=JSON.stringify(AC)}catch{}};
export const clearAv=n=>{delete AC[n];avs()};
document.addEventListener('load',e=>{const i=e.target;if(i.tagName!='IMG'||!i.dataset.av||i.src.startsWith('data:'))return;try{const c=document.createElement('canvas'),s=Math.min(96,i.naturalWidth);c.width=c.height=s;c.getContext('2d').drawImage(i,0,0,s,s);AC[i.dataset.av]={d:c.toDataURL('image/webp',.8),t:Date.now()};avs()}catch{}},true);
export async function shrink(f,kind){const [w,h,q]=kind=='avatar'?[192,192,.85]:[1200,400,.8],b=await createImageBitmap(f),s=Math.max(w/b.width,h/b.height),c=document.createElement('canvas');c.width=w;c.height=h;
 c.getContext('2d').drawImage(b,(w-b.width*s)/2,(h-b.height*s)/2,b.width*s,b.height*s);return new Promise(r=>c.toBlob(r,'image/webp',q))}

export function choose({title,text,buttons}){return new Promise(res=>{const m=document.createElement('div');m.className='modal';
 m.innerHTML=`<div><div class=dlg><h3>${title}</h3><p class=muted>${text}</p><div class=row style="justify-content:flex-end;margin-top:1rem">${buttons.map(([k,l,c])=>`<button class="${c||'btn2'}" data-k=${k}>${l}</button>`).join('')}</div></div></div>`;
 const done=v=>{m.remove();res(v)};m.onclick=e=>{const b=e.target.closest('[data-k]');if(b)done(b.dataset.k);else if(e.target==m)done('cancel')};document.body.append(m)})}
/* Back button with a Save / Discard / Cancel prompt when there are unsaved changes */
export function guardBack({dirty,save,dest,label='Back'}){const b=document.querySelector('.back');if(!b)return;b.href=dest();const sp=b.querySelector('span');if(sp)sp.textContent=label;
 b.addEventListener('click',async e=>{if(!dirty())return;e.preventDefault();const r=await choose({title:'Unsaved changes',text:'Do you want to save your changes before leaving?',buttons:[['cancel','Cancel'],['discard','Discard','btn2 danger'],['save','Save','btn']]});
  if(r=='cancel')return;if(r=='save'){try{await save()}catch(x){toast(x.message,1);return}}window.__nowarn=1;location.href=dest()},true)}
