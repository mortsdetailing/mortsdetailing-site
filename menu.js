(function(){
var dd=document.querySelector('.dd');if(!dd)return;
var btn=dd.querySelector('.ddbtn'),menu=dd.querySelector('.ddmenu'),link=document.getElementById('ddIn');
var KEY='morts_session';
function tok(){try{return localStorage.getItem(KEY)||''}catch(e){return ''}}
function open(o){dd.classList.toggle('open',o);btn.setAttribute('aria-expanded',o?'true':'false')}
btn.addEventListener('click',function(e){e.stopPropagation();open(!dd.classList.contains('open'))});
document.addEventListener('click',function(e){if(!dd.contains(e.target))open(false)});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){open(false);btn.focus()}});
if(/^\/(account|profile)\/?$/.test(location.pathname))btn.classList.add('on');
if(tok()&&link){
  var b=document.createElement('button');b.type='button';b.setAttribute('role','menuitem');b.textContent='Sign out';
  b.addEventListener('click',function(){
    var h={'Content-Type':'application/json','X-Session':tok()};
    fetch('/api/logout',{method:'POST',headers:h,body:'{}'}).catch(function(){}).then(function(){
      try{localStorage.removeItem(KEY)}catch(e){}
      location.href='/account';
    });
  });
  link.parentNode.replaceChild(b,link);
}
})();
