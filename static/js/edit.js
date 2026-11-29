import {icon} from './icons.js';
import {boot,$,api,qs,esc,toast,press,spin,ask,choose,go} from './core.js';
const me=await boot({page:'files',back:false});let id=qs.get('id'),parent=qs.get('parent')||null,dirty=false,vis='private',pw=null;
const d=id?await api(`/items/${id}/content`).catch(e=>(toast(e.message,1),null)):{name:'untitled.paste',content:'',vis:'private'};
if(!d){$('#app').innerHTML='<div class=card><h2>Paste not found</h2></div>';throw 0}vis=d.vis;
$('#app').innerHTML=`<div class=head><div class=row><button class=btn2 id=back>${icon('arrowleft')} Back</button><h2>${icon('paste','t-paste')} Paste</h2></div><div class=row><span id=st class=muted></span><button class=btn id=sv>${icon('check')} Save</button></div></div>
<div class=card><div class=row><input id=nm value="${esc(d.name.replace(/\.paste$/,''))}" placeholder="Name" style="flex:1;min-width:160px"><select id=vs class=sel>${['public','protected','private','unlisted'].map(v=>`<option ${v==vis?'selected':''}>${v}</option>`).join('')}</select>
<button class=btn2 id=pwb title="Change password">${icon('lock')}</button><button class=btn2 id=cp>${icon('link')} Link</button><a class=btn2 id=rw target=_blank>${icon('code')} Raw</a></div>
<p><textarea id=tx class=editor spellcheck=false placeholder="Write something…">${esc(d.content)}</textarea></p><small class=muted id=ct></small></div>`;
const tx=$('#tx'),st=$('#st'),count=()=>$('#ct').textContent=`${tx.value.length} chars · ${new Blob([tx.value]).size} bytes`;
const mark=x=>{dirty=x;st.innerHTML=x?'<span class=dirty>● Unsaved</span>':`<span class=saved>${icon('check','ck')} Saved</span>`};
const fix=()=>{$('#rw').style.display=$('#cp').style.display=id?'':'none';$('#pwb').style.display=vis=='protected'?'':'none';if(id)$('#rw').href=`/raw/${me.username}/${id}`};
const askPw=async t=>{const r=await ask({title:t,text:'Readers will need this password to open the paste.',fields:[{name:'password',label:'Password',type:'password'}],ok:'Set password'});return r&&r.password};
tx.oninput=()=>{count();mark(true)};$('#nm').oninput=()=>mark(true);count();fix();if(id)mark(false);
tx.onkeydown=e=>{if(e.key=='Tab'){e.preventDefault();tx.setRangeText('  ',tx.selectionStart,tx.selectionEnd,'end');tx.oninput()}};
const save=()=>spin($('#sv'),async()=>{const name=$('#nm').value.trim()||'untitled';
 if(!id){const r=await api('/pastes',{method:'POST',json:{name,content:tx.value,parent,vis,password:pw}});id=r.id;history.replaceState(null,'','/edit?id='+id)}
 else{await api(`/items/${id}/content`,{method:'PUT',json:{content:tx.value}});await api('/items/'+id,{method:'PATCH',json:{name:name.replace(/(\.paste)?$/,'.paste')}})}fix();mark(false)});
$('#sv').onclick=save;
$('#back').onclick=async()=>{if(dirty){const r=await choose({title:'Unsaved changes',text:'Save your changes before leaving?',buttons:[['cancel','Cancel'],['discard','Discard','btn2 danger'],['save','Save','btn']]});if(r==='cancel'||!r)return;if(r==='save'){try{await save()}catch(x){toast(x.message,1);return}}}go('/files'+(parent?'?d='+parent:''))};addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key=='s'){e.preventDefault();save()}});addEventListener('beforeunload',e=>{if(dirty)e.preventDefault()});
press($('#cp'),async()=>{await navigator.clipboard.writeText(`${location.origin}/${me.username}/${id}`);toast('Link copied')});
$('#pwb').onclick=async()=>{const p=await askPw('Change password');if(!p)return;if(!id){pw=p;return toast('Password will apply when you save')}await api('/items/'+id,{method:'PATCH',json:{vis:'protected',password:p}});toast('Password updated')};
$('#vs').onchange=async e=>{const v=e.target.value,prev=vis;let pass=null;
 if(v=='protected'){pass=await askPw('Protect with a password');if(!pass){e.target.value=prev;return}}
 if(!id){vis=v;pw=pass;fix();return toast(v=='protected'?'Password set. It applies when you save.':'Visibility set. It applies when you save.')}
 e.target.disabled=true;try{await api('/items/'+id,{method:'PATCH',json:{vis:v,...(pass?{password:pass}:{})}});vis=v;fix();toast('Now '+v)}catch(x){toast(x.message,1);e.target.value=prev}e.target.disabled=false};
