(function(){
var wrap=document.querySelector('header .wrap'),nav=wrap&&wrap.querySelector('nav');
if(!nav)return;
var mb=document.createElement('button');mb.type='button';mb.className='mnav';mb.setAttribute('aria-label','Menu');mb.setAttribute('aria-expanded','false');
mb.innerHTML='<span></span><span></span><span></span>';
nav.classList.add('hasm');wrap.insertBefore(mb,nav);
mb.addEventListener('click',function(e){e.stopPropagation();var o=!nav.classList.contains('show');nav.classList.toggle('show',o);mb.classList.toggle('on',o);mb.setAttribute('aria-expanded',o?'true':'false')});
})();
(function(){
var dds=[].slice.call(document.querySelectorAll('.dd'));if(!dds.length)return;
var KEY='morts_session';
function tok(){try{return localStorage.getItem(KEY)||''}catch(e){return ''}}
function setOpen(dd,o){dd.classList.toggle('open',o);dd.querySelector('.ddbtn').setAttribute('aria-expanded',o?'true':'false')}
function closeAll(except){dds.forEach(function(d){if(d!==except)setOpen(d,false)})}
var path=location.pathname.replace(/\/$/,'');
dds.forEach(function(dd){
  var btn=dd.querySelector('.ddbtn');
  btn.addEventListener('click',function(e){e.stopPropagation();closeAll(dd);setOpen(dd,!dd.classList.contains('open'))});
  var base=dd.getAttribute('data-base');
  var bases=[base].concat((dd.getAttribute('data-also')||'').split(',')).filter(Boolean);
  bases.forEach(function(b){if(path===b||path.indexOf(b+'/')===0)btn.classList.add('on')});
});
document.addEventListener('click',function(e){dds.forEach(function(d){if(!d.contains(e.target))setOpen(d,false)})});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){closeAll(null)}});
var link=document.getElementById('ddIn');
if(tok()&&link){
  var b=document.createElement('button');b.type='button';b.setAttribute('role','menuitem');b.textContent='Sign out';
  b.addEventListener('click',function(){
    fetch('/api/logout',{method:'POST',headers:{'Content-Type':'application/json','X-Session':tok()},body:'{}'}).catch(function(){}).then(function(){
      try{localStorage.removeItem(KEY)}catch(e){}
      location.href='/account';
    });
  });
  link.parentNode.replaceChild(b,link);
  fetch('/api/me',{headers:{'X-Session':tok(),'X-Quiet':'1'}}).then(function(r){return r.ok?r.json():null}).then(function(d){
    if(d&&d.isAdmin){var a=document.createElement('a');a.setAttribute('role','menuitem');a.href='/admin';a.textContent='Admin';b.parentNode.insertBefore(a,b)}
  }).catch(function(){});
}
})();
