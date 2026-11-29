import {icon} from './icons.js';
import {shrink,clearAv,boot,$,$$,api,esc,avatar,spin,press,toast} from './core.js';
const me=await boot({page:'profile'});
$('#app').innerHTML=`<h2>Profile</h2><div class=banner id=bn style="background-image:url(/img/${me.username}/banner?${Date.now()})"></div><div class=prof>${avatar(me.username,'av big')}<div><h1>@${me.username}</h1><a href="/${me.username}">View public page →</a></div></div>
<div class=card><div class=row><label class=btn2 style="padding:.45rem .9rem;border-radius:9px;cursor:pointer">${icon('user')} Change avatar<input type=file accept="image/*" hidden data-im=avatar></label><label class=btn2 style="padding:.45rem .9rem;border-radius:9px;cursor:pointer">${icon('image')} Change banner<input type=file accept="image/*" hidden data-im=banner></label></div>
<p><textarea id=bio rows=4 maxlength=500 placeholder="Your bio">${esc(me.bio)}</textarea></p><button class=btn id=sb>${icon('check')} Save bio</button></div>`;
$$('[data-im]').forEach(i=>i.onchange=()=>{const f=i.files[0];if(f)spin(i.parentElement,async()=>{const b=await shrink(f,i.dataset.im);await api('/me/'+i.dataset.im,{method:'PUT',body:b,headers:{'Content-Type':'image/webp'}});clearAv(me.username);if(i.dataset.im=='banner')$('#bn').style.backgroundImage=`url(/img/${me.username}/banner?${Date.now()})`;else $$('.av').forEach(a=>a.src=`/img/${me.username}/avatar?${Date.now()}`);toast('Updated')})});
press($('#sb'),async()=>{await api('/me',{method:'PATCH',json:{bio:$('#bio').value}});toast('Saved')});
