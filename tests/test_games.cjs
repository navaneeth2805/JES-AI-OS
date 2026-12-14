'use strict';
const assert=require('node:assert/strict');
for(const kind of ['collect','maze']){
 const engine=require('../templates/'+kind+'/game.js');const start=engine.initial();assert.equal(engine.move(start,'left'),start);assert.equal(engine.move(start,'up'),start);
 const queue=[start],seen=new Set();let winner;
 while(queue.length){const s=queue.shift(),key=JSON.stringify([s.position,s.stars]);if(seen.has(key))continue;seen.add(key);if(s.won){winner=s;break;}for(const d of ['up','down','left','right']){const n=engine.move(s,d);if(n!==s)queue.push(n);}}
 assert.ok(winner,kind+' must be solvable');assert.equal(engine.move(winner,'up'),winner);assert.deepEqual(engine.initial().position,[0,0]);console.log(kind+' game logic: solvable in '+winner.moves+' moves; boundaries/reset passed');
}
