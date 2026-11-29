import {icon} from './icons.js';
import {boot,$,reveal,stagger,go} from './core.js';
const me=await boot({auth:false});if(me)go('/dashboard');
$('#app').innerHTML=`<div class=hero><h1>${icon('logo')} BinDB</h1><p>Storage with your own page. Files and pastes are compressed, then encrypted under a per-user key, and streamed on the fly.</p>
<div class=row style="justify-content:center"><a class=btn href=/register>Get started</a><a class=btn2 href=/login style="padding:.45rem .9rem;border-radius:9px">Log in</a></div></div>
<div class=feats>${[['shield','Encrypted per user','AES-256-GCM with a key derived for each account.'],['bolt','Smart compression','Best of raw, zlib and lzma, plus dedup.'],['paste','Pastes as files','Write .paste files in the browser and share them.'],['play','Stream media','Range requests: seek video and audio instantly.'],['users','Friends & close friends','Private items for people you trust.'],['lock','Unlisted & protected','Link-only, or behind a password.']].map(([i,t,d])=>`<div class="feat reveal">${icon(i)}<h3>${t}</h3><small>${d}</small></div>`).join('')}</div>`;
stagger($('.feats'));reveal();
