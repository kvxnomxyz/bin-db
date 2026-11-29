import {icon} from './icons.js';
import {boot,$,api,esc,stagger,skeleton,delegate,submit,toast} from './core.js';
await boot({page:'friends'});const app=$('#app');
async function load(){app.innerHTML=skeleton(3);const f=await api('/friends'),now=Date.now()/1000;
 app.innerHTML=`<h2>Friends</h2><form class=row id=af><input name=username placeholder="Add by username" style="flex:1" required><button class=btn>${icon('plus')} Send request</button></form><div class=list id=fl style="margin-top:1rem">
 ${f.map(x=>{const h=Math.ceil((x.since+172800-now)/3600);return`<div class=item data-n=${x.username}><a class=nm href="/${x.username}">@${x.username}</a>${x.status=='pending'?(x.incoming?'<button class=btn data-a>Accept</button>':'<small class=muted>pending</small>'):`<label class=row><input type=checkbox data-cl style="width:auto" ${x.close?'checked':''} ${h>0?'disabled':''}> close friend${h>0?` <small class=muted>(in ${h}h)</small>`:''}</label>`}<button data-x title=Remove>${icon('x')}</button></div>`}).join('')||'<p class=muted style="padding:1rem">No friends yet.</p>'}</div>
 <p><small class=muted>Close friends can open your <b>private</b> items. Unlocks after 48h of friendship.</small></p>`;stagger($('#fl'));
 submit($('#af'),async d=>{await api('/friends',{method:'POST',json:d});await load()});
 const n=b=>b.closest('.item').dataset.n;
 delegate($('#fl'),'[data-a]',async b=>{await api(`/friends/${n(b)}/accept`,{method:'POST'});await load()});
 delegate($('#fl'),'[data-x]',async b=>{await api('/friends/'+n(b),{method:'DELETE'});await load()});
 $('#fl').onchange=async e=>{if(!e.target.matches('[data-cl]'))return;e.target.disabled=true;try{await api(`/friends/${n(e.target)}/close`,{method:'POST',json:{on:e.target.checked}})}catch(x){toast(x.message,1);e.target.checked=!e.target.checked}e.target.disabled=false}}
load();
