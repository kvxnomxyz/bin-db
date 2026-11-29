import {icon,VIS_ICON} from './icons.js';
import {frame,boot,$,api,esc,fmt,ico,avatar,stagger,delegate,submit,toast} from './core.js';
const me=await boot({auth:false}),app=$('#app');const [un,key]=location.pathname.split('/').filter(Boolean).map(decodeURIComponent);
const media=(i,pw)=>{const s=`/raw/${un}/${i.id}${pw?'?pw='+encodeURIComponent(pw):''}`,m=i.mime||'';return /^video/.test(m)?`<video src="${s}" controls autoplay></video>`:/^audio/.test(m)?`<audio src="${s}" controls autoplay></audio>`:/^image/.test(m)?`<div class=media><img src="${s}"></div>`:`<a class=btn href="${s}" download="${esc(i.name)}">Download ${esc(i.name)}</a>`};
async function load(){const pw=key&&sessionStorage['pw:'+key]||'';let r;
 try{r=await api(`/u/${un}${key?'/'+key:''}`,{headers:{'X-Item-Pw':pw}})}catch(e){app.innerHTML=`<div class=card><h2>Not found</h2><p class=muted>${esc(e.message)}</p></div>`;return}
 const rel=r.rel,btn=me&&rel!='self'?`<button class=btn id=fr>${{none:'Add friend',pending_out:'Request sent',pending_in:'Accept request',friends:'Friends'}[rel]}</button>`:'';let body='';
 if(r.locked)body=`<div class="card auth"><h3>${icon('lock')} ${esc(r.item.name)}</h3><form id=pf><input type=password name=p placeholder=Password required><button class=btn>Unlock</button></form></div>`;
 else{if(r.item){body+=`<p><a href="/${un}">@${un}</a>${(r.path||[]).map(p=>` / <a href="/${un}/${p.id}">${esc(p.name)}</a>`).join('')} / <b>${esc(r.item.name)}</b></p>`;
  if(r.item.crypt)body+=`<div class=card><h3>${icon('cryptor')} Encrypted with Cryptor</h3><p class=muted>The owner locked this file. It can't be played or downloaded.</p></div>`;
  else if(r.item.mime=='application/x-bindb-page'){const t=await fetch(`/raw/${un}/${r.item.id}${pw?'?pw='+encodeURIComponent(pw):''}`).then(x=>x.json()).catch(()=>({}));body+='<div id=pgh></div>';window.__pg=t}
  else if(r.item.mime=='text/x-paste'){const t=await fetch(`/raw/${un}/${r.item.id}${pw?'?pw='+encodeURIComponent(pw):''}`).then(x=>x.text());body+=`<div class="card paste"><div class=bar><b>${icon('paste','t-paste')} ${esc(r.item.name)}</b><span class=row><button class=btn2 id=cp>${icon('copy')} Copy</button><a class=btn2 href="/raw/${un}/${r.item.id}${pw?'?pw='+encodeURIComponent(pw):''}" target=_blank style="padding:.45rem .9rem;border-radius:9px">Raw</a></span></div><pre id=pt>${esc(t)}</pre></div>`}
  else if(r.item.kind=='file')body+=media(r.item,pw)}
  if(!r.item||r.item.kind=='folder')body+=`<div class=grid id=gr>${r.items.map(i=>`<a class=tile href="/${un}/${i.id}"><span class=ico>${ico(i)}</span>${esc(i.name)}${i.vis=='protected'||i.vis=='private'?` <span class=vi>${icon(VIS_ICON[i.vis])}</span>`:''}</a>`).join('')||'<p class=muted>Nothing here.</p>'}</div>`}
 app.innerHTML=`<div class=banner style="background-image:url(/img/${un}/banner)"></div><div class=prof>${avatar(un,'av big')}<div style="flex:1"><h1>@${esc(un)}</h1><p>${esc(r.user.bio)}</p></div>${btn}</div>${body}`;
 const g=$('#gr');if(g)stagger(g);if($('#pgh'))$('#pgh').replaceChildren(frame(window.__pg||{}));
 if($('#pf'))submit($('#pf'),async d=>{sessionStorage['pw:'+key]=d.p;await load()});
 if($('#cp'))delegate(app,'#cp',async()=>{await navigator.clipboard.writeText($('#pt').textContent);toast('Copied')});
 if($('#fr'))delegate(app,'#fr',async()=>{await api(rel=='friends'?'/friends/'+un:'/friends',{method:rel=='friends'?'DELETE':'POST',json:{username:un}});await load()})}
load();
