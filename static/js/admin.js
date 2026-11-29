import {boot,$,api,fmt,toast,stagger,delegate,skeleton} from './core.js';
await boot({page:'admin'});
async function load(){$('#app').innerHTML=skeleton(4);let u;try{u=await api('/admin/users')}catch(e){$('#app').innerHTML='<div class=card><h2>Admins only</h2></div>';return}
 $('#app').innerHTML=`<h2>Admin</h2><div class=card style="overflow:auto"><table id=ut><tr><th>User<th>Used<th>Quota (MB)<th>Admin<th>Banned<th></tr>${u.map(x=>`<tr data-u=${x.id}><td><a href="/${x.username}">@${x.username}</a><td>${fmt(x.used)}<td><input type=number data-f=quota value=${Math.round(x.quota/1048576)}><td><input type=checkbox data-f=is_admin ${x.admin?'checked':''}><td><input type=checkbox data-f=banned ${x.banned?'checked':''}><td><button class=danger data-del>Delete</button></tr>`).join('')}</table></div>`;
 $('#ut').onchange=async e=>{const f=e.target.dataset.f;if(!f)return;e.target.disabled=true;try{await api('/admin/users/'+e.target.closest('tr').dataset.u,{method:'PATCH',json:{[f]:f=='quota'?e.target.value*1048576:e.target.checked}});toast('Saved')}catch(x){toast(x.message,1)}e.target.disabled=false};
 delegate($('#ut'),'[data-del]',async b=>{if(!confirm('Delete user and all data?'))throw new Error('Cancelled');await api('/admin/users/'+b.closest('tr').dataset.u,{method:'DELETE'});await load()})}
load();
