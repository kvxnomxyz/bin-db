import {icon} from './icons.js';
import {boot,$,api,qs,esc,toast,spin,ask,frame} from './core.js';
const me=await boot({page:'files'});let id=qs.get('id'),parent=qs.get('parent')||null,vis='private',pw=null,dirty=false,tab='html',S={html:'<h1>Hello</h1>\n<p>Edit me.</p>',css:'body{font-family:system-ui;padding:2rem}',js:''},name='untitled';
if(id){const d=await api(`/items/${id}/content`).catch(e=>(toast(e.message,1),null));if(!d){$('#app').innerHTML='<div class=card><h2>Page not found</h2></div>';throw 0}name=d.name.replace(/\.page$/,'');vis=d.vis;try{S={html:'',css:'',js:'',...JSON.parse(d.content)}}catch{}}
$('#app').innerHTML=`<div class=head><h2>${icon('layout','t-paste')} Page studio</h2><div class=row><span id=st class=muted></span><button class=btn id=sv>${icon('check')} Save</button></div></div>
<div class=card><div class=row><input id=nm value="${esc(name)}" placeholder="Name" style="flex:1;min-width:160px"><select id=vs class=sel>${['public','protected','private','unlisted'].map(v=>`<option ${v==vis?'selected':''}>${v}</option>`).join('')}</select></div>
<p class=muted>HTML, CSS and JavaScript run locally in a sandbox in the viewer's browser: no access to accounts, cookies or the BinDB API. PHP isn't supported.</p></div>
<div class=studio><div><span class=seg>${['html','css','js'].map(k=>`<button data-k=${k} class="${k==tab?'on':''}">${k.toUpperCase()}</button>`).join('')}</span><textarea id=tx spellcheck=false></textarea></div><div id=pv></div></div>`;
const tx=$('#tx'),mark=x=>{dirty=x;$('#st').innerHTML=x?'<span class=dirty>● Unsaved</span>':`<span class=saved>${icon('check','ck')} Saved</span>`};let t;
const prev=()=>{$('#pv').replaceChildren(frame(S))};tx.value=S[tab];prev();if(id)mark(false);
tx.oninput=()=>{S[tab]=tx.value;mark(true);clearTimeout(t);t=setTimeout(prev,400)};$('#nm').oninput=()=>mark(true);
tx.onkeydown=e=>{if(e.key=='Tab'){e.preventDefault();tx.setRangeText('  ',tx.selectionStart,tx.selectionEnd,'end');tx.oninput()}};
document.querySelector('.seg').onclick=e=>{const b=e.target.closest('[data-k]');if(!b)return;tab=b.dataset.k;tx.value=S[tab];document.querySelectorAll('[data-k]').forEach(x=>x.classList.toggle('on',x==b))};
const save=()=>spin($('#sv'),async()=>{const n=$('#nm').value.trim()||'untitled',c=JSON.stringify(S);
 if(!id){const r=await api('/pastes',{method:'POST',json:{kind:'page',name:n,content:c,parent,vis,password:pw}});id=r.id;history.replaceState(null,'','/studio?id='+id)}
 else{await api(`/items/${id}/content`,{method:'PUT',json:{content:c}});await api('/items/'+id,{method:'PATCH',json:{name:n.replace(/(\.page)?$/,'.page')}})}mark(false)});
$('#sv').onclick=save;addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key=='s'){e.preventDefault();save()}});addEventListener('beforeunload',e=>{if(dirty)e.preventDefault()});
$('#vs').onchange=async e=>{const v=e.target.value,prevv=vis;let pass=null;if(v=='protected'){const r=await ask({title:'Protect with a password',fields:[{name:'password',label:'Password',type:'password'}],ok:'Protect'});if(!r){e.target.value=prevv;return}pass=r.password}
 if(!id){vis=v;pw=pass;return toast('Applies when you save')}e.target.disabled=true;try{await api('/items/'+id,{method:'PATCH',json:{vis:v,...(pass?{password:pass}:{})}});vis=v;toast('Now '+v)}catch(x){toast(x.message,1);e.target.value=prevv}e.target.disabled=false};
