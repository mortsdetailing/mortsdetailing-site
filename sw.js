/* MortsDetailing service worker. Keeps the site installable and shows an offline page.
   It never stores or serves pages from cache while you are online, and never touches /api. */
var V='morts-v1',OFFLINE='/offline.html';
self.addEventListener('install',function(e){
  e.waitUntil(caches.open(V).then(function(c){return c.addAll([OFFLINE,'/logo.png'])}).then(function(){return self.skipWaiting()}));
});
self.addEventListener('activate',function(e){
  e.waitUntil(caches.keys().then(function(ks){return Promise.all(ks.filter(function(k){return k!==V}).map(function(k){return caches.delete(k)}))}).then(function(){return self.clients.claim()}));
});
self.addEventListener('fetch',function(e){
  var r=e.request;
  if(r.method!=='GET'||r.mode!=='navigate')return;
  e.respondWith(fetch(r).catch(function(){return caches.match(OFFLINE)}));
});
