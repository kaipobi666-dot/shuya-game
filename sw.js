const CACHE='popo-shuya-v4.5';
const ASSETS=['./','./index.html','./manifest.json','./icon-192.png','./icon-512.png',
 './face.jpg','./face-pain.jpg','./face-blink.jpg','./face2.jpg','./face2-pain.jpg','./face2-blink.jpg',
 './teeth.jpg','./ear-canal.jpg','./nails-long.jpg','./soap.jpg','./paste-tube.jpg','./armpit.jpg',
 './cry1.mp3','./cry2.mp3','./cry3.mp3'];
self.addEventListener('install',e=>{
  e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).then(()=>self.skipWaiting()));
});
self.addEventListener('activate',e=>{
  e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim()));
});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  e.respondWith(
    fetch(e.request).then(r=>{
      const copy=r.clone();
      caches.open(CACHE).then(c=>c.put(e.request,copy));
      return r;
    }).catch(()=>caches.match(e.request))
  );
});
