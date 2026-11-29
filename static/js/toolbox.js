import {icon} from './icons.js';
import {$,$$,api,esc,T,ago,setTheme,toast} from './core.js';
const TABS=[['tr','upload','Transfers'],['hi','history','History'],['qs','sliders','Quick settings'],['se','search','Search'],['fv','star','Favorites'],['np','audio','Now playing']];
const KI={upload:'upload',download:'download',encrypt:'cryptor',decrypt:'cryptor'},HI={upload:'upload',edit:'edit',delete:'trash',download:'download',export:'download',import:'upload',encrypt:'cryptor',decrypt:'cryptor',rekey:'key'};
const el=document.createElement('div');el.className='tb';let tab=sessionStorage.tbt||'tr',sub='all',media=null,tm;
el.innerHTML=`<div class=tb-panel hidden><div class=tb-tabs>${TABS.map(([k,i,t])=>`<button data-t=${k} title="${t}">${icon(i)}</button>`).join('')}</div><div class=tb-body></div></div><button class=tb-fab title=Toolbox>${icon('toolbox')}<b class=badge hidden>0</b></button>`;
document.body.append(el);const P=$('.tb-panel',el),B=$('.tb-body',el),BD=$('.badge',el);
const views={
 tr(){const L=T.list.filter(t=>sub=='all'||t.kind==sub);return `<div class=seg>${['all','upload','download','encrypt','decrypt'].map(k=>`<button data-sub=${k} class="${k==sub?'on':''}">${k}</button>`).join('')}</div>`+(L.map(t=>`<div class=tr><span>${icon(KI[t.kind]||'file')}</span><div><div class=nm>${esc(t.name)}</div><div class=bar2><i style="width:${t.p}%"></i></div></div><small class=${t.state}>${t.state=='run'?Math.round(t.p)+'%':t.state}</small></div>`).join('')||'<p class=muted>No transfers yet. Uploads, downloads and Cryptor jobs show up here.</p>')+'<p><button class=btn2 data-clr>Clear finished</button></p>'},
 async hi(){const h=await api('/history');return h.map(x=>`<div class=tr><span>${icon(HI[x.kind]||'history')}</span><div class=nm>${esc(x.text)}</div><small class=muted>${ago(x.ts)}</small></div>`).join('')||'<p class=muted>Nothing yet.</p>'},
 qs(){return `<label class=row><input type=checkbox class=sw id=qt ${document.documentElement.dataset.theme=='light'?'checked':''}> Light theme</label><p><label class=row><input type=checkbox class=sw id=qm ${localStorage.nomo?'checked':''}> Reduce motion</label></p><p><a href=/settings>All settings →</a></p>`},
 se(){return `<label class=fld><input id=q placeholder=" " autocomplete=off><span>Search users, items, projects…</span></label><div id=qr></div><p><a href=/search>Advanced search →</a></p>`},
 async fv(){const f=await api('/favs');return f.map(x=>`<div class=tr><span>${icon('star')}</span><a class=nm href="/${x.owner}/${x.item}">${esc(x.name)}</a><button data-uf="${x.owner}/${x.item}">${icon('x')}</button></div>`).join('')||'<p class=muted>Star files to pin them here.</p>'},
 np(){const m=media;if(!m||!m.el.isConnected)return '<p class=muted>Nothing playing. Open a video or audio file.</p>';return `<div class=tr><span>${icon(m.el.tagName=='VIDEO'?'video':'audio')}</span><div class=nm>${esc(m.title)}</div><button data-pp>${icon(m.el.paused?'play':'pause')}</button></div><input type=range id=sk min=0 max=1000 value=${m.el.duration?m.el.currentTime/m.el.duration*1000:0}>`}};
async function render(){clearTimeout(tm);B.innerHTML=await views[tab]();$$('[data-t]',el).forEach(b=>b.classList.toggle('on',b.dataset.t==tab));
 const q=$('#q',B);if(q){let t;q.oninput=()=>{clearTimeout(t);t=setTimeout(async()=>{const v=q.value.trim();if(v.length<2){$('#qr',B).innerHTML='';return}const r=await api('/search?q='+encodeURIComponent(v));
  $('#qr',B).innerHTML=[...r.users.map(u=>`<a class=res href="/${u.username||u.name}">${icon('user')} @${esc(u.username||u.name)}</a>`),...(r.comms||[]).map(c=>`<a class=res href="/communities?c=${c.slug}">${icon('hash')} ${esc(c.name)}</a>`),...(r.projects||[]).map(p=>`<a class=res href="/projects?id=${p.id}">${icon('board')} ${esc(p.name)}</a>`),...r.items.map(i=>`<a class=res href="/${i.user||i.owner}/${i.id}">${icon(i.kind=='folder'?'folder':'file')} ${esc(i.name)}<small>${esc(i.user||i.owner)}</small></a>`)].join('')||'<p class=muted>No results.</p>'},250)};q.focus()}
 if(tab=='np'&&media&&media.el.isConnected)tm=setTimeout(()=>{if(tab=='np'&&!P.hidden)render()},1000)}
const badge=()=>{const n=T.list.filter(t=>t.state=='run').length;BD.hidden=!n;BD.textContent=n};
$('.tb-fab',el).onclick=()=>{P.hidden=!P.hidden;sessionStorage.tbo=P.hidden?'':'1';if(!P.hidden)render()};
el.onclick=async e=>{const t=e.target.closest('[data-t]');if(t){tab=t.dataset.t;sessionStorage.tbt=tab;return render()}
 const s=e.target.closest('[data-sub]');if(s){sub=s.dataset.sub;return render()}
 if(e.target.closest('[data-clr]')){T.list=T.list.filter(t=>t.state=='run');T.save();render()}
 const u=e.target.closest('[data-uf]');if(u){await api('/favs/'+u.dataset.uf,{method:'DELETE'});render()}
 if(e.target.closest('[data-pp]')){media.el.paused?media.el.play():media.el.pause();render()}};
el.onchange=e=>{if(e.target.id=='qt')setTheme(e.target.checked?'light':'dark');if(e.target.id=='qm'){e.target.checked?localStorage.nomo=1:localStorage.removeItem('nomo');document.documentElement.classList.toggle('nomo',e.target.checked)}};
el.oninput=e=>{if(e.target.id=='sk'&&media?.el.duration)media.el.currentTime=e.target.value/1000*media.el.duration};
addEventListener('bin:tr',()=>{badge();if(tab=='tr'&&!P.hidden)render()});addEventListener('bin:media',e=>{media=e.detail;sessionStorage.tbt=tab='np';P.hidden=false;render()});
badge();if(sessionStorage.tbo=='1'){P.hidden=false;render()}
