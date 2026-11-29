import {boot,$,api,submit,go} from './core.js';
const reg=location.pathname=='/register',me=await boot({auth:false});if(me)go('/dashboard');
$('#app').innerHTML=`<div class="card auth"><h2>${reg?'Create your account':'Welcome back'}</h2><form id=f><input name=username placeholder=Username autocomplete=username required>
<input name=password type=password placeholder=Password autocomplete=${reg?'new':'current'}-password required>${reg?'<label class=row><input type=checkbox name=tos style="width:auto" required><small>I accept the <a href=/tos target=_blank>Terms</a> and <a href=/privacy target=_blank>Privacy Policy</a></small></label>':''}
<button class=btn style="width:100%">${reg?'Create account':'Log in'}</button></form><p class=muted><small>${reg?'Have an account? <a href=/login>Log in</a>':'New here? <a href=/register>Register</a>'}</small></p></div>`;
submit($('#f'),async d=>{d.tos=!!d.tos;await api(reg?'/register':'/login',{method:'POST',json:d});go('/dashboard')},{keep:true,done:'✓'});
