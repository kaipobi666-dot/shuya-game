const CACHE='popo-shuya-v8.05.4-errorlog';
const ASSETS=['./','./index.html','./manifest.json','./icon-180.png','./icon-192.png','./icon-512.png',
 './face.jpg','./face-pain.jpg','./face-blink.jpg','./face2.jpg','./face2-pain.jpg','./face2-blink.jpg',
 './teeth.jpg','./ear-canal.jpg','./nails-long.jpg','./soap.jpg','./paste-tube.jpg','./cry1.mp3','./cry2.mp3','./cry3.mp3','./about.html','./privacy.html','./terms.html','./contact.html','./three.min.js','./GLTFLoader.js','./head-uncle.glb','./head-handsome.glb','./assets/faces.bin','./assets/faces.json','./assets/tex-uncle.jpg','./assets/tex-young.jpg','./assets/tex-mid.jpg','./assets/tex-strawberry.jpg','./assets/voice/classic-clear.mp3','./assets/voice/classic-switch.mp3','./assets/voice/classic-tutorial.mp3','./assets/voice/gnm-clear.mp3','./assets/voice/gnm-switch.mp3','./assets/voice/gnm-tutorial.mp3'];
self.addEventListener('install',e=>{
  e.waitUntil((async()=>{
    const cache=await caches.open(CACHE);
    // Precache each file independently: one failure must not sink the batch.
    await Promise.all(ASSETS.map(async url=>{
      try{
        const res=await fetch(url,{cache:'reload'});
        if(res.status===200)await cache.put(url,res);
      }catch(err){/* skip this asset; network-first fetch will retry it live */}
    }));
    await self.skipWaiting();
  })());
});
self.addEventListener('activate',e=>{
  e.waitUntil(caches.keys()
    .then(ks=>Promise.all(ks.filter(k=>k!==CACHE).map(k=>caches.delete(k))))
    .then(()=>self.clients.claim()));
});
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  if(new URL(e.request.url).origin!==self.location.origin)return;
  // Network-first: always try live, fall back to cache when offline.
  e.respondWith((async()=>{
    try{
      const res=await fetch(e.request,(e.request.mode==='navigate'||/index\.html$/.test(new URL(e.request.url).pathname))?{cache:'no-store'}:undefined); /* v6.75 導覽繞快取強制新版 */
      if(res.status===200){
        try{
          const cache=await caches.open(CACHE);
          await cache.put(e.request,res.clone());
        }catch(err){/* caching is best-effort; still serve the response */}
      }
      return res;
    }catch(err){
      const cached=await caches.match(e.request);
      if(cached)return cached;
      if(e.request.mode==='navigate'){
        const shell=await caches.match('./index.html');
        if(shell)return shell;
      }
      throw err;
    }
  })());
});
