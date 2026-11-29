import {icon,VIS_ICON} from './icons.js';
import {boot,$,api,qs,esc,fmt,ico,toast,modal,ask,stagger,skeleton,press,spin,delegate,sleep,up,dl,cryptor} from './core.js';
const me=await boot({page:'files',back:!qs.get('d')}),app=$('#app');let cwd=qs.get('d')||null,items=[],sel=new Set(),favs=new Set();
const href=i=>i.kind=='folder'?`href="/files?d=${i.id}"`:i.mime=='text/x-paste'?`href="/edit?id=${i.id}"`:i.mime=='application/x-bindb-page'?`href="/studio?id=${i.id}"`:'href=# data-o';
const row=i=>`<div class=item data-id=${i.id}><input type=checkbox data-sel ${sel.has(i.id)?'checked':''}><span class=ico>${ico(i)}</span><a class=nm ${href(i)}>${esc(i.name)}</a>
<small class=muted>${i.kind=='file'?fmt(i.size)+(i.stored<i.size&&!i.crypt?' → '+fmt(i.stored):''):''}</small>${i.crypt?`<span class="vi t-archive" title="Encrypted with Cryptor">${icon('cryptor')}</span>`:''}
${i.vis=='protected'?`<button class=vi data-pw title="Change password">${icon('lock')}</button>`:`<span class=vi title="${i.vis}">${icon(VIS_ICON[i.vis])}</span>`}
<select class=sel data-v>${['public','protected','private','unlisted'].map(v=>`<option ${v==i.vis?'selected':''}>${v}</option>`).join('')}</select>
<button data-f title=Favorite class="${favs.has(i.id)?'on':''}">${icon('star')}</button><button data-s title="Copy link">${icon('link')}</button><button data-c title="Cryptor: encrypt / decrypt">${icon('cryptor')}</button><button data-share title="Share">${icon('share')}</button><button data-r title=Rename>${icon('edit')}</button><button data-d title=Delete>${icon('trash')}</button></div>`;
const media=i=>{const s=`/raw/${me.username}/${i.id}`,m=i.mime||'';return /^video/.test(m)?`<video src="${s}" controls autoplay></video>`:/^audio/.test(m)?`<audio src="${s}" controls autoplay></audio>`:/^image/.test(m)?`<div class=media><img src="${s}"></div>`:`<a class=btn href="${s}?dl=1" download="${esc(i.name)}">Download</a>`};
async function cdlg(ids){
 const r=await ask({title:'Cryptor',text:'Cryptor uses your account encryption key. Encrypted files cannot be streamed or downloaded until decrypted. CDN folders cannot be processed by Cryptor.',fields:[{name:'action',label:'Action',options:[['encrypt','Encrypt'],['decrypt','Decrypt']]},{name:'passphrase',label:'Legacy passphrase (only for older encrypted files)',type:'password',req:false}],ok:'Run'});
 if(!r)return;const x=await cryptor(r.action,ids,r.action+' '+ids.length+' item(s)',r.passphrase||'');toast(x.done+' done'+(x.failed?', '+x.failed+' could not be decrypted':'')+(x.skipped?', '+x.skipped+' skipped':''),x.failed&&!x.done);sel.clear();await load()
}
async function pwdlg(id){const r=await ask({title:'Change password',text:'New password for this protected item.',fields:[{name:'password',label:'New password',type:'password'}],ok:'Save'});if(!r)return;await api('/items/'+id,{method:'PATCH',json:{vis:'protected',password:r.password}});toast('Password updated')}
function bulk(){const b=$('#bulk');b.hidden=!sel.size;$('#bn').textContent=sel.size+' selected'}
async function load(){app.innerHTML=skeleton(5);const [r,m,f]=await Promise.all([api('/items'+(cwd?'?parent='+cwd:'')),api('/me'),api('/favs')]);items=r.items;favs=new Set(f.filter(x=>x.owner==me.username).map(x=>x.item));sel=new Set([...sel].filter(i=>items.some(x=>x.id==i)));
 app.innerHTML=`<div class=head><h2>Files</h2><div class=row><button class=btn2 id=nf>${icon('folderplus')} Folder</button><a class=btn2 href="/edit${cwd?'?parent='+cwd:''}">${icon('paste')} Paste</a><a class=btn2 href="/studio${cwd?'?parent='+cwd:''}">${icon('layout')} Page</a><button class=btn id=ub>${icon('upload')} Upload</button><input id=up type=file multiple hidden></div></div>
 <div class=crumbs>${cwd?`<a href="/files${r.path.length>1?"?d="+r.path[r.path.length-2].id:""}">..</a> / `:""}<a href="/files">Home</a>${r.path.map(p=>` / <a href="/files?d=${p.id}">${esc(p.name)}</a>`).join('')}</div>
 <div class=quota><div style="width:0"></div></div><small>${fmt(m.used)} of ${fmt(m.quota)} used</small>
 <div id=bulk class="card row" hidden style="margin:.8rem 0;padding:.6rem .9rem"><b id=bn></b><span style="flex:1"></span><button class=btn2 data-bz>${icon('archive')} Download zip</button><button class=btn2 data-bc>${icon('cryptor')} Cryptor</button><button class="btn2" data-bd>${icon('trash')} Delete</button><button class=btn2 data-bx>${icon('x')}</button></div>
 <div id=drop class=list style="margin-top:.8rem">${items.map(row).join('')||'<p class=muted style="padding:1rem">Empty. Drop files here, or create a paste or page.</p>'}</div>
 <div class=leg style="margin-top:.8rem"><span>${icon('globe')} public</span><span>${icon('lock')} protected: click the lock to change the password</span><span>${icon('link')} unlisted</span><span>${icon('users')} private: you + close friends</span></div>`;
 stagger($('#drop'));bulk();requestAnimationFrame(()=>requestAnimationFrame(()=>$('.quota div').style.width=Math.min(100,m.used/m.quota*100)+'%'));
 const bg=fs=>{(async()=>{for(const f of fs){try{await up(f,cwd)}catch(e){toast(e.message,1)}}toast('Uploads finished');load()})()};
 $('#ub').onclick=()=>$('#up').click();$('#up').onchange=e=>{bg([...e.target.files]);toast('Uploading in the background (see Toolbox)')};
 const dz=$('#drop');dz.ondragover=e=>{e.preventDefault();dz.classList.add('over')};dz.ondragleave=()=>dz.classList.remove('over');dz.ondrop=e=>{e.preventDefault();dz.classList.remove('over');bg([...e.dataTransfer.files])};
 press($('#nf'),async()=>{const r=await ask({title:'New folder',fields:[{name:'name',label:'Folder name'}],ok:'Create'});if(r){await api('/items',{method:'POST',json:{name:r.name,parent:cwd}});await load()}});
 const id=b=>b.closest('.item').dataset.id,it=b=>items.find(x=>x.id==id(b));
 delegate(dz,'[data-s]',async b=>{await navigator.clipboard.writeText(`${location.origin}/${me.username}/${id(b)}`);toast('Link copied')});
 delegate(dz,'[data-f]',async b=>{const i=it(b),on=favs.has(i.id);await api(on?`/favs/${me.username}/${i.id}`:'/favs',{method:on?'DELETE':'POST',json:{owner:me.username,item:i.id,name:i.name}});on?favs.delete(i.id):favs.add(i.id);b.classList.toggle('on',!on)});
 delegate(dz,'[data-c]',b=>cdlg([id(b)]));delegate(dz,'[data-share]',async b=>{const r=await ask({title:'Cloud share',text:'Access lets the recipient view the original file without using their storage. Send copies it onto their disk after they accept.',fields:[{name:'username',label:'Recipient username'},{name:'mode',label:'Share mode',options:[['access','Access (no copy)'],['send','Send (copy to recipient)']]}],ok:'Send request'});if(r){await api('/shares',{method:'POST',json:{item:id(b),username:r.username,mode:r.mode}});toast('Share request sent')}});delegate(dz,'[data-pw]',b=>pwdlg(id(b)));
 delegate(dz,'[data-r]',async b=>{const r=await ask({title:'Rename',fields:[{name:'name',label:'Name',value:it(b).name}],ok:'Rename'});if(r){await api('/items/'+id(b),{method:'PATCH',json:{name:r.name}});await load()}});
 const del=async ids=>{const r=await ask({title:`Delete ${ids.length>1?ids.length+' items':'this item'}?`,text:'This can\'t be undone.',ok:'Delete',danger:true});if(!r)return;for(const i of ids)await api('/items/'+i,{method:'DELETE'});sel.clear();await load()};
 delegate(dz,'[data-d]',b=>del([id(b)]));
 delegate($('#bulk'),'[data-bz]',async()=>{await dl('/api/zip','bindb-files.zip',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ids:[...sel]})})});
 delegate($('#bulk'),'[data-bc]',()=>cdlg([...sel]));delegate($('#bulk'),'[data-bd]',()=>del([...sel]));$('#bulk').onclick=e=>{if(e.target.closest('[data-bx]')){sel.clear();$$('[data-sel]').forEach(c=>c.checked=false);bulk()}};
 dz.onclick=e=>{const o=e.target.closest('[data-o]');if(!o)return;e.preventDefault();const i=it(o);if(i.crypt)return toast('Encrypted with Cryptor. Decrypt it first.',1);const m=modal(`<h3>${esc(i.name)}</h3>${media(i)}`),v=m?.querySelector('video,audio');if(v)dispatchEvent(new CustomEvent('bin:media',{detail:{el:v,title:i.name}}))};
 dz.onchange=async e=>{const s=e.target;if(s.matches('[data-sel]')){const i=id(s);s.checked?sel.add(i):sel.delete(i);return bulk()}if(!s.matches('[data-v]'))return;const v=s.value,j={vis:v};
  if(v=='protected'){const r=await ask({title:'Protect with a password',fields:[{name:'password',label:'Password',type:'password'}],ok:'Protect'});if(!r){await load();return}j.password=r.password}
  s.disabled=true;try{await api('/items/'+id(s),{method:'PATCH',json:j});toast('Now '+v)}catch(x){toast(x.message,1)}await load()}}
const $$=(s)=>[...document.querySelectorAll(s)];
load();
