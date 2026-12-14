"use strict";
const KIND='collect';
const walls=KIND==='maze'?[[2,0],[2,1],[2,2],[2,3],[2,4],[2,5],[5,2],[5,3],[5,4],[5,5],[5,6],[5,7]]:[];
const initialStars=KIND==='collect'?[[1,3],[3,1],[4,5],[7,2],[7,7]]:[];
const same=(a,b)=>a[0]===b[0]&&a[1]===b[1];
function initial(){return {position:[0,0],stars:initialStars.map(a=>a.slice()),moves:0,won:false};}
function move(s,d){const offset={up:[0,-1],down:[0,1],left:[-1,0],right:[1,0]}[d];if(!Array.isArray(offset)||s.won)return s;const p=[s.position[0]+offset[0],s.position[1]+offset[1]];if(p.some(x=>x<0||x>7)||walls.some(w=>same(w,p)))return s;const stars=s.stars.filter(a=>!same(a,p));return {position:p,stars,moves:s.moves+1,won:KIND==='collect'?stars.length===0:same(p,[7,7])};}
if(typeof module!=='undefined')module.exports={initial,move,walls,KIND};
if(typeof document!=='undefined'){
let state=initial();const canvas=document.getElementById('board'),c=canvas.getContext('2d');
function tile(p,color){c.fillStyle=color;c.fillRect(p[0]*50+3,p[1]*50+3,44,44);}
function draw(){c.fillStyle='#19213b';c.fillRect(0,0,400,400);for(let y=0;y<8;y++)for(let x=0;x<8;x++)tile([x,y],'#283253');walls.forEach(p=>tile(p,'#7c86a4'));state.stars.forEach(p=>tile(p,'#f9c94d'));if(KIND==='maze')tile([7,7],'#38bb8b');tile(state.position,'#9d8cff');document.getElementById('status').textContent=state.won?'You win! Moves: '+state.moves:'Moves: '+state.moves+(KIND==='collect'?' · Stars left: '+state.stars.length:'');}
function step(d){state=move(state,d);draw();}document.querySelectorAll('[data-move]').forEach(b=>b.onclick=()=>step(b.dataset.move));document.getElementById('reset').onclick=()=>{state=initial();draw();};document.addEventListener('keydown',e=>{const d={ArrowUp:'up',ArrowDown:'down',ArrowLeft:'left',ArrowRight:'right'}[e.key];if(d){e.preventDefault();step(d);}});draw();}
