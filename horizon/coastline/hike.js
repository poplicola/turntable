// Interactive preview of walking-only Highlands levels. Input directions follow
// the screen; terrain and pickups stay at their original compass positions.
function hike(w){
 const route=plan(w),cells=w.map.join(''),heights=[...w.heights.join('')].map(Number);
 const bridges=new Map(w.bridges.map(b=>[b.z*15+b.x,b.bearing]));
 const s={pos:route.home,heading:0,flags:0,count:0,steps:0,won:false,hint:'',carry:false};
 function turn(d){
   if(s.won)return;
   if(bridges.has(s.pos)){s.hint='Step off the bridge to turn.';return}
   s.heading=(s.heading+d+4)%4;s.hint='Facing '+['north','east','south','west'][s.heading]+'.';
 }
 function move(d){
   if(s.won)return;
   const to=s.pos+steps[(d+4-s.heading)%4];
   if(!'.=+@*>'.includes(cells[to])||Math.abs(heights[to]-heights[s.pos])>1){
     s.hint='No path here.';return;
   }
   if(bridges.has(to)&&bridges.get(to)!==s.heading){
     s.hint='Bridge closed. '+['','Turn right.','Turn twice.','Turn left.'][(bridges.get(to)+4-s.heading)%4];return;
   }
   s.steps++;s.pos=to;s.hint='';
   if(s.pos===route.gate){
     s.carry=false;s.won=s.flags===7;
     s.hint=s.won?w.story.ending[0].join(' · '):'Find the remaining keys.';
   }
   const k=route.keys.indexOf(s.pos);
   if(k>=0&&!(s.flags&(1<<k))){
     if(s.carry)s.hint='Deliver the key first.';
     else if(w.rule==='sequence'&&s.flags!==(1<<k)-1)s.hint='Find key '+(s.count+1)+' first.';
     else{
       s.flags|=1<<k;s.count++;s.carry=w.rule==='ferry';
       s.hint=s.carry||s.count===3?'Back to the gate.':'Key '+s.count+' collected.';
     }
   }
 }
 function next(){
   if(s.won)return null;
   const i=s.carry?3:route.goals.findIndex(c=>c===route.gate||!(s.flags&(1<<route.keys.indexOf(c))));
   const axis=(route.hints[i][s.pos>>2]>>((s.pos&3)*2))&3;
   const bridge=bridges.get(s.pos+steps[axis]);
   if(bridge!==undefined&&bridge!==s.heading)return (bridge+4-s.heading)%4===3?'q':'e';
   return ['right','down','left','up'][(axis+s.heading)%4];
 }
 return {s,route,turn,move,next};
}
let demo,animation;
function drawTrial(angle){
 const w=levels[isle],s=demo.s;
 drawLevel($('trial'),w,demo.route,s.pos,s.flags,angle??s.heading*32);
 $('tally').textContent=s.count+' / 3 keys · '+s.steps+' steps';
 $('guide').textContent=(s.hint||w.story.intro.join(' · '))
   .replace('B RIGHT FOR A BRIDGE','E TO TURN RIGHT AT THE BRIDGE')
   .replace('B LEFT FOR A BRIDGE','Q TO TURN LEFT AT THE BRIDGE');
 $('tipMove').disabled=s.won;
 $('again').textContent=s.won&&isle<levels.length-1?'Next island':'Restart';
}
function act(action){
 if(animation||!demo||demo.s.won)return;
 const s=demo.s;
 if(action==='q'||action==='e'){
   const from=s.heading,d=action==='e'?1:-1;
   demo.turn(d);
   if(from===s.heading||matchMedia('(prefers-reduced-motion: reduce)').matches){drawTrial();return}
   const start=performance.now();
   function frame(now){
     const n=Math.max(0,Math.min(32,Math.round((now-start)*60/1000)));
     drawTrial((32*from+d*n+128)%128);
     animation=n<32?requestAnimationFrame(frame):0;
   }
   animation=requestAnimationFrame(frame);
 }else{
   const d=['right','down','left','up'].indexOf(action);
   if(d<0)return;
   const count=s.count;
   demo.move(d);drawTrial();
   if($('soundOn').checked&&(s.won||count<s.count))listen(s.won?8:4);
 }
}
function setupTrial(){
 function reset(){
   cancelAnimationFrame(animation);animation=0;
   demo=hike(levels[isle]);$('playing').textContent=levels[isle].title;
   demo.s.hint=levels[isle].story.intro.join(' · ');drawTrial();
 }
 $('try').onclick=()=>{
   endWalk();endSpin();stopMovie();redraw();reset();$('play').showModal();$('done').focus();
 };
 $('again').onclick=()=>{
   if(demo.s.won&&isle<levels.length-1){isle++;redraw()}
   reset();
 };
 $('done').onclick=()=>$('play').close();
 $('play').onclose=()=>{cancelAnimationFrame(animation);animation=0;demo=null;stopSong();redraw()};
 $('tipMove').onclick=()=>act(demo.next());
 $('play').onkeydown=e=>{
   if(e.metaKey||e.altKey||e.ctrlKey)return;
   const key=e.key.toLowerCase();
   if(!['arrowleft','arrowright','arrowup','arrowdown','q','e'].includes(key))return;
   e.preventDefault();if(!e.repeat||!['q','e'].includes(key))act(key.replace('arrow',''));
 };
 for(const b of document.querySelectorAll('[data-key]'))b.onclick=()=>act(b.dataset.key);
}
