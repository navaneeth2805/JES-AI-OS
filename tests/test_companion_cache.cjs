'use strict';
const assert=require('node:assert/strict'),vm=require('node:vm'),fs=require('node:fs');
const handlers={},stored=[];let requested=0;
const scope='https://jes.example.org/static/companion/';
const ctx={URL,Promise,Response,self:{registration:{scope},addEventListener:(name,fn)=>handlers[name]=fn,clients:{claim:()=>Promise.resolve()}},caches:{open:async()=>({addAll:async urls=>stored.push(...urls)}),keys:async()=>[],match:async()=>new Response('cached shell')},fetch:async()=>{requested++;throw new Error('offline')}};
vm.runInNewContext(fs.readFileSync('static/companion/sw.js','utf8'),ctx);
(async()=>{let task;handlers.install({waitUntil:p=>task=p});await task;assert.equal(stored.length,6);assert.ok(stored.every(u=>u.startsWith(scope)));let p;const invoke=(url,method='GET')=>{p=null;handlers.fetch({request:{url,method},respondWith:v=>p=v});return p;};assert.equal(invoke('https://jes.example.org/api/chats'),null);assert.equal(invoke('https://jes.example.org/api/platform/me'),null);assert.equal(invoke(scope+'index.html','POST'),null);assert.equal(invoke('https://jes.example.org/account'),null);assert.equal(await (await invoke(scope+'index.html')).text(),'cached shell');assert.equal(requested,1);console.log('Companion cache: shell-only allowlist and offline fallback passed');})().catch(e=>{console.error(e);process.exitCode=1;});
