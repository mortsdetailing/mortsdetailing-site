/* Loaded on every page. (1) Shows a spinner when the server takes a moment to wake up.
   (2) Signs customers (and the admin) out after 30 minutes of inactivity, with a message. */
(function(){
'use strict';
var IDLE_MIN=30, WARN_MIN=29;
var SESSION='morts_session', ADMIN='morts_admin', LAST='morts_last';

/* ---------- styles ---------- */
var css=document.createElement('style');
css.textContent=
'.mspin{position:fixed;inset:0;z-index:99999;display:none;align-items:center;justify-content:center;flex-direction:column;background:rgba(8,22,60,.62);color:#fff;font-family:Arial,Helvetica,sans-serif;text-align:center;padding:20px}'+
'.mspin.on{display:flex}'+
'.mspin .ring{position:relative;width:76px;height:76px}'+
'.mspin .ring i{position:absolute;border-radius:50%;border:7px solid transparent}'+
'.mspin .ring i:nth-child(1){inset:0;border-color:rgba(255,255,255,.28);border-top-color:#4169e1;animation:msp 0.9s linear infinite}'+
'.mspin .ring i:nth-child(2){inset:13px;border-color:rgba(8,22,60,.55);border-bottom-color:#fff;animation:msp 1.3s linear infinite reverse}'+
'.mspin .ring i:nth-child(3){inset:28px;background:#fff;border:0}'+
'.mspin p{margin:20px 0 0;font-size:18px;font-weight:700}.mspin small{display:block;margin-top:6px;font-size:14px;opacity:.9;max-width:320px}'+
'@keyframes msp{to{transform:rotate(360deg)}}'+
'.mout{position:fixed;inset:0;z-index:100000;display:flex;align-items:center;justify-content:center;background:rgba(8,22,60,.7);padding:20px;font-family:Arial,Helvetica,sans-serif}'+
'.mout div{background:#fff;color:#0b1f4f;border-radius:14px;max-width:420px;padding:26px;text-align:center;box-shadow:0 10px 40px #0006}'+
'.mout h3{margin:0 0 10px;font-size:21px}.mout p{margin:0 0 18px;line-height:1.5;color:#44506f}'+
'.mout a,.mout button{display:inline-block;background:#4169e1;color:#fff;font:inherit;font-weight:700;padding:12px 26px;border:0;border-radius:8px;text-decoration:none;cursor:pointer}'+
'.mwarn{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99998;background:#b42318;color:#fff;font:700 15px Arial,Helvetica,sans-serif;padding:14px 20px;border-radius:10px;box-shadow:0 6px 24px #0005;max-width:92vw;text-align:center}';
document.head.appendChild(css);

/* ---------- spinner (only if a call takes longer than 0.6 s) ---------- */
var pending=0,showT=null,ov=null;
function build(){
  ov=document.createElement('div');ov.className='mspin';ov.setAttribute('role','status');ov.setAttribute('aria-live','polite');
  ov.innerHTML='<div class="ring"><i></i><i></i><i></i></div><p>One moment please</p>';
  document.body.appendChild(ov);
}
function show(){if(!document.body)return;if(!ov)build();ov.classList.add('on');
}
function hide(){clearTimeout(showT);showT=null;if(ov)ov.classList.remove('on')}
var realFetch=window.fetch;
if(realFetch){window.fetch=function(input,init){
  var url=typeof input==='string'?input:(input&&input.url)||'';
  var quiet=false;try{var h=init&&init.headers;quiet=!!(h&&(h['X-Quiet']||(h.get&&h.get('X-Quiet'))))}catch(e){}
  if(url.indexOf('/api/')===-1||quiet)return realFetch.apply(this,arguments);
  pending++;if(pending===1)showT=setTimeout(show,600);
  function done(){pending=Math.max(0,pending-1);if(pending===0)hide()}
  var self=this,args=arguments,method=((init&&init.method)||(input&&input.method)||'GET').toUpperCase();
  var tries=method==='GET'?3:0;   // reading is safe to repeat; saving/booking is never repeated automatically
  function attempt(n){
    return realFetch.apply(self,args).then(function(r){
      if(n<tries&&(r.status===500||r.status===502||r.status===503||r.status===504))return new Promise(function(res){setTimeout(res,1800)}).then(function(){return attempt(n+1)});
      return r;
    },function(err){
      if(n<tries)return new Promise(function(res){setTimeout(res,1800)}).then(function(){return attempt(n+1)});
      throw err;
    });
  }
  var p=attempt(0);
  p.then(done,done);return p};}

/* ---------- friendly message if a page could not load its data ---------- */
window.mortsLoadError=function(retry){
  var old=document.getElementById('mloaderr');if(old)old.remove();
  var d=document.createElement('div');d.id='mloaderr';d.setAttribute('role','alert');
  d.style.cssText='max-width:720px;margin:30px auto;padding:16px 18px;background:#fde4e2;border:1px solid #f4b4af;color:#b42318;font:700 16px Arial,Helvetica,sans-serif;border-radius:10px;text-align:center';
  d.appendChild(document.createTextNode("Can't load page, please try again. "));
  var b=document.createElement('button');b.type='button';b.textContent='Try again';
  b.style.cssText='margin-left:6px;background:#4169e1;color:#fff;border:0;border-radius:8px;padding:9px 18px;font:inherit;cursor:pointer';
  b.addEventListener('click',function(){d.remove();retry()});d.appendChild(b);
  var host=document.querySelector('main')||document.body;host.insertBefore(d,host.firstChild);
};

/* ---------- inactivity sign-out ---------- */
function get(k){try{return localStorage.getItem(k)||''}catch(e){return ''}}
function set(k,v){try{localStorage.setItem(k,v)}catch(e){}}
function del(k){try{localStorage.removeItem(k)}catch(e){}}
function signedIn(){return !!(get(SESSION)||get(ADMIN))}
var lastWrite=0,warn=null,expired=false;
function touch(){
  if(expired)return;var n=Date.now();
  if(n-lastWrite>4000&&signedIn()){lastWrite=n;set(LAST,String(n))}
  if(warn){warn.remove();warn=null}}
['click','keydown','touchstart','scroll','mousemove'].forEach(function(e){window.addEventListener(e,touch,{passive:true,capture:true})});

function expire(){
  if(expired)return;expired=true;
  var s=get(SESSION),a=get(ADMIN),wasAdminPage=location.pathname.replace(/\/$/,'')==='/admin'||location.pathname==='/admin.html';
  del(SESSION);del(ADMIN);del(LAST);
  try{if(s)realFetch('/api/logout',{method:'POST',headers:{'X-Session':s,'Content-Type':'application/json'},body:'{}'}).catch(function(){})}catch(e){}
  try{if(a)realFetch('/api/manage-bookings',{method:'POST',headers:{'X-Admin':a,'Content-Type':'application/json'},body:JSON.stringify({action:'logout'})}).catch(function(){})}catch(e){}
  if(warn){warn.remove();warn=null}
  var m=document.createElement('div');m.className='mout';m.setAttribute('role','alertdialog');m.setAttribute('aria-modal','true');
  var to=wasAdminPage?'/admin':'/account';
  m.innerHTML='<div><h3>You have been signed out</h3><p>For your security, you were signed out after '+IDLE_MIN+' minutes of inactivity. Please sign in again to continue.</p><a href="'+to+'">Sign in</a></div>';
  document.body.appendChild(m);
}
function check(){
  if(expired||!signedIn())return;
  var last=parseInt(get(LAST),10);
  if(!last){set(LAST,String(Date.now()));return}
  var idleMin=(Date.now()-last)/60000;
  if(idleMin>=IDLE_MIN){expire();return}
  if(idleMin>=WARN_MIN&&!warn&&document.body){
    warn=document.createElement('div');warn.className='mwarn';warn.setAttribute('role','alert');
    warn.textContent='You will be signed out in about a minute due to inactivity. Tap or click anywhere to stay signed in.';
    document.body.appendChild(warn)}
}
function start(){check();setInterval(check,15000)}
document.addEventListener('visibilitychange',function(){if(!document.hidden)check()});
window.addEventListener('focus',check);
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();

/* Installable app: registers the service worker and, on the home page, offers "Add to Home Screen". */
(function(){
if('serviceWorker' in navigator){window.addEventListener('load',function(){navigator.serviceWorker.register('/sw.js').catch(function(){})})}
var standalone=(window.matchMedia&&window.matchMedia('(display-mode: standalone)').matches)||window.navigator.standalone===true;
if(standalone)return;
var KEY='morts_install_hide';
/* Phones and tablets only. Dismissing hides it for this visit; it comes back on the next visit until the app is installed. */
var ua0=navigator.userAgent||'';
var mobile=/Android|iPhone|iPad|iPod/i.test(ua0)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
if(!mobile)return;
function hidden(){try{return sessionStorage.getItem(KEY)==='1'}catch(e){return false}}
function hide(bar){try{sessionStorage.setItem(KEY,'1')}catch(e){}bar.remove()}
var p=location.pathname.replace(/\/index\.html$/,'/');
if(p!=='/')return;
var deferred=null;
var ua=navigator.userAgent||'';
var ios=/iPhone|iPad|iPod/.test(ua)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
var safari=ios&&/Safari/.test(ua)&&!/CriOS|FxiOS|EdgiOS|OPiOS/.test(ua);
function bar(text,btnLabel,onBtn){
  if(hidden()||document.getElementById('mInstall'))return;
  var b=document.createElement('div');b.id='mInstall';b.setAttribute('role','region');b.setAttribute('aria-label','Install the app');
  b.style.cssText='position:fixed;left:10px;right:10px;bottom:10px;z-index:9000;background:#0b1f4f;color:#fff;border-radius:12px;padding:12px 14px;display:flex;align-items:center;gap:10px;box-shadow:0 8px 28px rgba(0,0,0,.4);font:600 15px/1.35 Barlow,system-ui,sans-serif;max-width:520px;margin:0 auto';
  var i=document.createElement('img');i.src='/icon-192.png';i.alt='';i.width=40;i.height=40;i.style.cssText='border-radius:9px;flex:none';
  var t=document.createElement('div');t.style.flex='1';t.textContent=text;
  b.appendChild(i);b.appendChild(t);
  if(btnLabel){var g=document.createElement('button');g.type='button';g.textContent=btnLabel;g.style.cssText='flex:none;background:#4169e1;color:#fff;border:0;border-radius:8px;padding:10px 14px;font:700 14px system-ui,sans-serif;cursor:pointer';g.addEventListener('click',function(){onBtn(b)});b.appendChild(g)}
  var x=document.createElement('button');x.type='button';x.setAttribute('aria-label','Dismiss');x.textContent='\u00d7';x.style.cssText='flex:none;background:none;border:0;color:#fff;font-size:26px;line-height:1;padding:0 4px;cursor:pointer';x.addEventListener('click',function(){hide(b)});b.appendChild(x);
  document.body.appendChild(b)}
window.addEventListener('beforeinstallprompt',function(e){e.preventDefault();deferred=e;
  setTimeout(function(){bar('Add MortsDetailing to your home screen for quick booking.','Install',function(b){deferred.prompt();deferred.userChoice.then(function(){deferred=null;b.remove()}).catch(function(){})})},4000)});
window.addEventListener('appinstalled',function(){var b=document.getElementById('mInstall');if(b)b.remove()});
if(safari){setTimeout(function(){bar('Add this site to your home screen: tap the Share button, then \u201cAdd to Home Screen\u201d.')},5000)}
})();


/* Site closed notice (maintenance mode), controlled from the Admin page. */
(function(){
if(/^\/admin/.test(location.pathname))return;
var KEY='morts_maint';
function adminIn(){try{return !!localStorage.getItem('morts_admin')}catch(e){return false}}
function show(msg){
  if(document.getElementById('mMaint'))return;
  var d=document.createElement('div');d.id='mMaint';
  if(adminIn()){
    d.style.cssText='position:fixed;left:0;right:0;top:0;z-index:100000;background:#b42318;color:#fff;text-align:center;padding:8px 12px;font:700 14px system-ui,sans-serif';
    d.innerHTML='Maintenance mode is ON. Visitors see a closed notice. <a href="/admin" style="color:#fff;text-decoration:underline">Turn it off in Admin</a>';
    document.body.appendChild(d);return}
  d.setAttribute('role','alert');
  d.style.cssText='position:fixed;inset:0;z-index:100000;background:radial-gradient(ellipse at 70% 20%,#1c3a9a 0%,#0b1f4f 45%,#07163a 100%);color:#fff;display:flex;align-items:center;justify-content:center;text-align:center;padding:24px;overflow:auto;font-family:Barlow,system-ui,sans-serif';
  var w=document.createElement('div');w.style.cssText='max-width:520px';
  var i=document.createElement('img');i.src='/logo.png';i.alt='MortsDetailing';i.style.cssText='width:min(300px,70%);height:auto;margin-bottom:18px';
  var h=document.createElement('h1');h.textContent="We'll be right back";h.style.cssText='font:800 clamp(30px,8vw,44px)/1.1 Barlow Condensed,system-ui,sans-serif;text-transform:uppercase;letter-spacing:.04em;margin:0 0 12px';
  var p=document.createElement('p');p.textContent=msg||'We are making improvements and will be back soon.';p.style.cssText='font-size:18px;line-height:1.5;color:#dbe4fb;margin:0 0 22px';
  var a=document.createElement('a');a.href='tel:+13852230877';a.textContent='Call (385) 223-0877';a.style.cssText='display:inline-block;background:#4169e1;color:#fff;text-decoration:none;font:700 18px system-ui,sans-serif;padding:14px 28px;border-radius:8px';
  w.appendChild(i);w.appendChild(h);w.appendChild(p);w.appendChild(a);d.appendChild(w);document.body.appendChild(d);
  document.documentElement.style.overflow='hidden'}
function apply(j){if(j&&j.maintenance)show(j.message);else{var d=document.getElementById('mMaint');if(d){d.remove();document.documentElement.style.overflow=''}}}
function run(){
  try{var c=JSON.parse(sessionStorage.getItem(KEY)||'null');if(c&&Date.now()-c.t<20000){apply(c.j);return}}catch(e){}
  fetch('/api/site-status',{headers:{'X-Quiet':'1'},cache:'no-store'}).then(function(r){return r.ok?r.json():null}).then(function(j){
    if(!j)return;try{sessionStorage.setItem(KEY,JSON.stringify({t:Date.now(),j:j}))}catch(e){}apply(j)}).catch(function(){})}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',run);else run();
})();
