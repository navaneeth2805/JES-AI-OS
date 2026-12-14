'use strict';
const CACHE='jes-companion-shell-v1';const ASSETS=['index.html','companion.css','companion.js','manifest.webmanifest','icon-192.png','icon-512.png'].map(p=>new URL(p,self.registration.scope).href);
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS))));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('jes-companion-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{if(event.request.method!=='GET'||!ASSETS.includes(event.request.url))return;event.respondWith(fetch(event.request).catch(async()=>{const cached=await caches.match(event.request);return cached||Response.error();}));});
