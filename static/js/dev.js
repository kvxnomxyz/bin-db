import {icon} from './icons.js';
import {boot,$,api,esc,modal,ask,stagger,delegate,submit,toast} from './core.js';
const me=await boot({page:'dev'}),o=location.origin,app=$('#app');
async function load(){const [k,r]=await Promise.all([api('/keys'),api('/items')]),fs=r.items.filter(i=>i.kind=='folder');
 const sw=(f,a,on)=>`<div class=item data-id=${f.id}><span class=ico>${icon('folder','t-folder')}</span><span class=nm>${esc(f.name)}</span>${on?`<code>${a}</code>`:''}<input type=checkbox class=sw ${a.startsWith('/')?'data-cdn':'data-site'} ${on?'checked':''}></div>`;
 app.innerHTML=`<h2>Developer</h2>
 <div class=card><h3>${icon('key')} API keys</h3><form class=row id=nk><input name=label placeholder=Label style="flex:1"><button class=btn>${icon('key')} Create key</button></form><div class=row style="flex-wrap:wrap;margin-top:.7rem">${['read','write','upload','download','encrypt','decrypt','messages.read','messages.write','share'].map(x=>'<label><input type=checkbox name=scope value="'+x+'" checked> '+x+'</label>').join('')}</div>
 <div class=list id=kl style="margin-top:1rem">${k.map(x=>`<div class=item data-k=${x.id}><span class=nm>${esc(x.label)}</span><code>bdk_…${x.tail}</code><small class=muted>${esc(Array.isArray(x.scopes)?x.scopes.join(', '):(x.scopes||''))}</small><button data-rv>${icon('trash')} Revoke</button></div>`).join('')||'<p class=muted style="padding:1rem">No keys yet.</p>'}</div></div>
 <div class=card><h3>${icon('globe')} CDN folders <span class=pill>opt-in</span></h3><p class=muted>Enabled top-level folders are served as direct downloads at <code>${o}/${me.username}/cdn/&lt;folder&gt;/&lt;file&gt;</code>. They are public to anyone with the link and ignore visibility settings. Cryptor-encrypted files are never served.</p>
 <div class=list id=cl>${fs.map(f=>sw(f,`/${me.username}/cdn/${f.name}/…`,f.cdn)).join('')||'<p class=muted style="padding:1rem">Create a top-level folder first.</p>'}</div></div>
 <div class=card><h3>${icon('window')} Website <span class=pill>opt-in</span></h3><p class=muted>Turn one folder into a website at <code>${o}/${me.username}/site/</code>. Put an <code>index.html</code> in it. Pages run JavaScript in a sandbox (no access to your account, cookies or the BinDB API). PHP isn't supported: sites are static files only.</p>
 <div class=list id=sl>${fs.map(f=>sw(f,`/${me.username}/site/`,f.site)).join('')||'<p class=muted style="padding:1rem">Create a folder first.</p>'}</div></div>
 <div class=card><h3>${icon('terminal')} JS playground</h3><p class=muted>Runs locally in your browser inside a sandboxed frame. Nothing is sent to BinDB.</p><textarea id=js class=editor style="min-height:140px" spellcheck=false>console.log('hello', 2+2)</textarea>
 <p><button class=btn id=run>${icon('play')} Run</button></p><pre id=out style="min-height:60px"></pre><iframe id=sb sandbox="allow-scripts" hidden></iframe></div>
 <div class=card><h3>Usage</h3><pre>curl -H "Authorization: Bearer bdk_YOURKEY" ${o}/api/items
curl -H "Authorization: Bearer bdk_YOURKEY" -H "Content-Type: application/json" \\
  -d '{"name":"notes","content":"hello"}' ${o}/api/pastes
# stream/read: ${o}/raw/USERNAME/ITEM_ID  (Range supported)</pre></div>`;
 stagger($('#kl'));
 submit($('#nk'),async d=>{const scopes=[...$('#nk').querySelectorAll('[name=scope]:checked')].map(x=>x.value);const r=await api('/keys',{method:'POST',json:{label:d.label||'key',scopes}});modal(`<h3>Your new key</h3><p class=muted>Copy it now. It won't be shown again.</p><pre>${r.key}</pre>`);await load()});
 delegate($('#kl'),'[data-rv]',async b=>{await api('/keys/'+b.closest('.item').dataset.k,{method:'DELETE'});await load()});
 delegate(app,'#run',async()=>{const out=$('#out'),f=$('#sb');out.textContent='';const h=e=>{if(e.source===f.contentWindow&&e.data&&e.data.l!=null)out.textContent+=e.data.l+'\n'};addEventListener('message',h);
  f.srcdoc=`<script>const L=(...a)=>parent.postMessage({l:a.map(x=>typeof x=='object'?JSON.stringify(x):String(x)).join(' ')},'*');console.log=console.info=L;console.error=(...a)=>L('Error:',...a);onerror=m=>L('Error: '+m);<\/script><script>${$('#js').value.replace(/<\/script/gi,'<\\/script')}<\/script>`;await new Promise(r=>setTimeout(r,800));removeEventListener('message',h)});
 app.onchange=async e=>{const t=e.target,id=t.closest('.item')?.dataset.id;if(!id||!t.classList.contains('sw'))return;t.disabled=true;
  try{await api('/items/'+id,{method:'PATCH',json:t.dataset.cdn!=null?{cdn:t.checked}:{site:t.checked}});toast(t.checked?'Enabled':'Disabled')}catch(x){toast(x.message,1)}await load()}}
load();
