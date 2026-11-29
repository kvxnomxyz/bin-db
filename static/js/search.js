import {icon} from './icons.js';
import {boot,$,api,esc,ico,qs} from './core.js';
await boot({page:'search'});let t='all',tm;
$('#app').innerHTML=`<h2>Search</h2><label class=fld><input id=q placeholder=" " autocomplete=off value="${esc(qs.get('q')||'')}"><span>Users, communities, projects, public files…</span></label>
<p><span class=seg>${['all','users','comms','projects','items'].map(k=>`<button data-t=${k} class="${k==t?'on':''}">${k=='comms'?'communities':k}</button>`).join('')}</span></p><div class=card id=r><p class=muted>Type at least 2 characters.</p></div>`;
async function go(){const v=$('#q').value.trim();if(v.length<2){$('#r').innerHTML='<p class=muted>Type at least 2 characters.</p>';return}const r=await api(`/search?q=${encodeURIComponent(v)}&t=${t}`);
 const sec=(h,a)=>a.length?`<h4>${h}</h4>${a.join('')}`:'';
 $('#r').innerHTML=sec('Users',r.users.map(u=>`<a class=res href="/${u.username}">${icon('user')} @${esc(u.username)}<small>${esc(u.bio||'')}</small></a>`))+sec('Communities',r.comms.map(c=>`<a class=res href="/communities?c=${c.slug}">${icon('hash')} ${esc(c.name)}<small>${esc(c.about||'')}</small></a>`))+sec('Projects',r.projects.map(p=>`<a class=res href="/projects?id=${p.id}">${icon('board')} ${esc(p.name)}<small>${esc(p.about||'')}</small></a>`))+sec('Files',r.items.map(i=>`<a class=res href="/${i.user}/${i.id}">${ico(i)} ${esc(i.name)}<small>@${esc(i.user)}</small></a>`))||'<p class=muted>No results.</p>'}
$('#q').oninput=()=>{clearTimeout(tm);tm=setTimeout(go,250)};$('#app').onclick=e=>{const b=e.target.closest('[data-t]');if(b){t=b.dataset.t;document.querySelectorAll('[data-t]').forEach(x=>x.classList.toggle('on',x==b));go()}};$('#q').focus();go();
