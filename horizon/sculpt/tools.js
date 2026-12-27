'use strict';
const $=id=>document.getElementById(id),chart=$('chart'),ctx=chart.getContext('2d'),screen=$('sketch'),g=screen.getContext('2d');
const vale=/*vale*/null;
const keys=['theme','title','terrain','hero','music','item','rule'];
const brushes=[['.','Land','#8ecd5b'],['+','Bridge','#d88a56'],['=','Trail','#f2bd64'],['~','Sea','#4193dc'],['^','Tree','#167966'],['H','Hut','#e57c5a'],['T','Tower','#ada3bf'],['@','Start','#ffea79'],['*','Pickup','#ffcccc'],['>','Goal','#ec745a'],['up','Raise','#c0ec73'],['dn','Lower','#4d9c67'],['fall','Waterfall','#a8f4f0']];
let grid,h,brush='.',old=[],later=[],cursor=112,paint=false,trail=true,exact=live,route=[],angle=13,lens=0,snapshot='',busy=false,epoch=0,timer,valid=false,previous=-1;
let stops=[null,null],picking=-1,waterfalls=[],retained={};
const fallEdges={north:[0,-1],east:[1,0],south:[0,1],west:[-1,0]};
function waterfallProblem(w){
 const falls=Object.hasOwn(w,'waterfalls')?w.waterfalls:[];
 if(!Array.isArray(falls)||falls.length>4)return 'Use up to four waterfalls.';
 if(falls.length&&w.terrain!=='highlands')return 'Waterfalls need Highlands terrain.';
 const used=new Set();
 for(const f of falls){
  if(!f||Object.keys(f).sort().join(',')!=='edge,x,z'||!Number.isInteger(f.x)||!Number.isInteger(f.z)||typeof f.edge!=='string'||!Object.hasOwn(fallEdges,f.edge))return 'Each waterfall needs x, z and a compass edge.';
  const {x,z}=f,[dx,dz]=fallEdges[f.edge],key=x+15*z;
  if(x<1||x>13||z<1||z>13||!'.=#'.includes(w.map[z][x])||Number(w.heights[z][x])<1||w.map[z+dz][x+dx]!=='~')return 'Place waterfalls on raised ground beside water. Paint ground to erase one.';
  if(used.has(key))return 'Use only one waterfall per square.';
  used.add(key);
 }
 return '';
}
function waterMotionProblem(w){
 if(!Object.hasOwn(w,'water_motion'))return '';
 if(w.water_motion!=='swell')return 'Choose Swell or the default ripples.';
 if(w.camera!=='perspective'||!['aerie','garden','glacier','tempest','caldera'].includes(w.scenery)||Object.hasOwn(w,'inkSets'))return 'Swell needs Aerie, Garden, Storm, Glacier or Volcano scenery.';
 return '';
}
function focusPoints(){
 const stars=grid.flatMap((c,i)=>c==='*'?[i]:[]);
 return stops.map((n,j)=>walk(n)?n:(stars[j]??grid.indexOf('>')));
}
function opening(){
 const mode=$('opening').value,movie={zoom:true,flight:$('travel').value==='fly'?0:null,shots:[],smooth:true,pocket:true,...(Object.hasOwn(retained,'orbit')?{orbit:retained.orbit}:{})};
 if(mode==='plain')return movie;
 function point(i,lens,frames,circle){
   const shot={x:i%15,z:Math.floor(i/15),lens,frames};
   if(circle)shot.circle=circle;
   movie.shots.push(shot);
 }
 const [a,b]=focusPoints();
 if(mode==='arrival'){point(grid.indexOf('@'),0,303,'swing-left')}
 else if(mode==='reveal'){point(a,0,257,'swing-left');point(b,0,305,'swing-right')}
 else if(mode==='spin')point(grid.indexOf('>'),0,257,'left');
 else point(grid.indexOf('>'),0,55);
 point(grid.indexOf('@'),2,mode==='arrival'?64:50);
 movie.dive=true;
 if($('light').value!=='day')movie.light=$('light').value;
 return movie;
}
function fox(wing){
 const art={...vale.art};
 if(!wing)delete art.wing;
 return {art,colors:vale.colors};
}
function buildMap(){
 const rows=a=>Array.from({length:15},(_,z)=>a.slice(15*z,15*z+15).join(''));
 const extras=Object.hasOwn(retained,'story')?{story:JSON.parse(JSON.stringify(retained.story))}:{};
 if(waterfalls.length)extras.waterfalls=waterfalls.map(f=>({...f}));
 if($('landmarks').value)extras.landmarks=$('landmarks').value;
 if($('waterMotion').value)extras.water_motion=$('waterMotion').value;
 if($('terrain').value==='highlands'&&$('shading').value)extras.shading=$('shading').value;
 if($('scenery').value)extras.scenery=$('scenery').value;
 if($('framing').value)extras.framing='sweep';
 if($('artSet').value==='vale'){
  Object.assign(extras,fox($('travel').value==='fly'));
  if(!Object.hasOwn(extras,'story')&&$('title').value.trim().toUpperCase()==='FAR VALE'&&grid.filter(c=>c==='*').length===4&&$('rule').value==='gather'){
    extras.story={intro:['CATCH FOUR STARS','LIGHT THE VALE'],ending:[['THE STARS ARE HOME','FAR VALE SHINES']]};
  }
 }
 return {...extras,...Object.fromEntries(keys.map(k=>[k,$(k).value])),title:$('title').value.trim().toUpperCase(),map:rows(grid),heights:rows(h),camera:'perspective',views:128,auto_walk:$('guideMode').value==='auto',reflections:true,cutaway:true,medal:$('travel').value==='fly'?'land':'shortest',cinema:opening()};
}
function restore(w){
 if(slot)w={...w,hero:chain[0].hero,item:chain[0].item,cinema:{flight:w.cinema?.flight??null,shots:[]}};
 retained={};
 if(Object.hasOwn(w,'story'))retained.story=JSON.parse(JSON.stringify(w.story));
 if(w.cinema&&Object.hasOwn(w.cinema,'orbit'))retained.orbit=w.cinema.orbit;
 grid=w.map.join('').split('');h=Array.from(w.heights.join(''),Number);
 waterfalls=(w.waterfalls||[]).map(f=>({...f}));
 for(const key of keys)$(key).value=w[key];
 $('artSet').value=(slot?chain[0]:w).art?'vale':'basic';
 $('travel').value=w.cinema?.flight===0?'fly':'walk';
 $('guideMode').value=w.auto_walk?'auto':'manual';
 $('shading').value=w.shading||'';
 $('landmarks').value=w.landmarks||'';
 $('waterMotion').value=w.water_motion||'';
 $('scenery').value=w.scenery||'';$('framing').value=w.framing||'';
 const shots=w.cinema?.shots||[];
 $('opening').value=shots.length>2?'reveal':shots[0]?.circle==='swing-left'?'arrival':shots[0]?.circle?'spin':shots.length?'swoop':'plain';
 $('light').value=w.cinema?.light||(shots.length?'day':'dawn');
 stops=shots.length>2?shots.slice(0,2).map(s=>s.z*15+s.x):[null,null];picking=-1;
 refresh();
}
function remember(prev){
 if(prev&&prev!==JSON.stringify(buildMap())){
  old.push(prev);if(old.length>100)old.shift();later=[];
 }
 $('undo').disabled=!old.length;$('redo').disabled=!later.length;
}
function swap(from,to){
 if(!from.length)return;
 to.push(JSON.stringify(buildMap()));restore(JSON.parse(from.pop()));
}
$('undo').onclick=()=>swap(old,later);$('redo').onclick=()=>swap(later,old);
function reset(blank=false){
 const prev=grid?JSON.stringify(buildMap()):null;
 const w={title:'WINDWARD',rule:'gather',theme:'meadow',item:'key',music:'auto',terrain:'highlands',hero:'scout'};
 const rows=Array.from({length:225},()=> '~'),heights=Array(225).fill(0);
 const put=(x,z,c,y=1)=>{const i=z*15+x;rows[i]=c;heights[i]=y};
 if(!blank){
   const point=put;
   const offset=0;
   for(let z=2;z<=12;z++)for(let x=2;x<=12;x++){
     const d=Math.min(Math.hypot(x-5,z-8),Math.hypot(x-9,z-5));
     if(d<=3.05+Math.sin(x+z*3+offset)*.35)point(x,z,'.',d<1.6?2:1);
   }
   for(let x=3;x<=10;x++)point(x,7,'=',1);
   for(let z=4;z<=9;z++)point(7,z,'=',1);
   for(const [x,z,c,y] of [[4,9,'@',1],[3,7,'*',1],[6,10,'*',1],[9,4,'*',2],[10,7,'>',1],[6,6,'T',1],[11,5,'T',1],[5,10,'T',1],[8,3,'^',2],[9,3,'^',2],[10,6,'H',2]])point(x,z,c,y);
 }else{put(6,7,'@');put(7,7,'*');put(8,7,'>')}
 const rowsOf=values=>Array.from({length:15},(_,i)=>values.slice(i*15,i*15+15).join(''));
 restore({...w,map:rowsOf(rows),heights:rowsOf(heights)});remember(prev);
}
function inside(i){return i>=15&&i<210&&i%15!==0&&i%15!==14}
const walk=i=>inside(i)&&'.=+*>@'.includes(grid[i]);
function solve(){
 route=[];
 const start=grid.indexOf('@'),goal=grid.indexOf('>'),stars=grid.flatMap((c,i)=>c==='*'?[i]:[]);
 if(start<0||goal<0||grid.lastIndexOf('@')!==start||grid.lastIndexOf('>')!==goal)return 'Place one start and one goal.';
 if(!stars.length||stars.length>5)return 'Place one to five pickups.';
 let anchors=new Set([0,1,2,3,4,5,52,108,172,116,112]);
 for(let i=0;i<225;i++)if(walk(i))anchors.add(i);
 if(anchors.size>175)return 'Replace '+(anchors.size-175)+' land tiles with scenery or sea.';
 const mode=$('rule').value,done=(1<<stars.length)-1;
 const queue=[[start,0,false,-1]],seen=new Set();
 for(let k=0;k<queue.length;k++){
   const [at,bits,held]=queue[k];
   if(at===goal&&bits===done){
     for(let i=k;i>=0;i=queue[i][3])route.unshift(queue[i][0]);
     return '';
   }
   for(const n of [at+1,at-1,at+15,at-15]){
     if(!walk(n)||Math.abs(h[at]-h[n])>1)continue;
     let b=bits,carry=held&&n!==goal;
     const j=stars.indexOf(n),flag=1<<j;
     if(j>=0&&!carry&&!(b&flag)&&(mode!=='sequence'||b===flag-1)){b|=flag;carry=mode==='ferry'}
     const code=n+b*256+(carry?8192:0);
     if(!seen.has(code)){seen.add(code);queue.push([n,b,carry,k])}
   }
 }
 return 'No complete route. Join the paths or lower a steep step.';
}
function colors(){
 switch($('theme').value){
 case 'ember':return ['#36243a','#b25146','#da7752','#eea468','#ffd088','#651e35'];
 case 'frost':return ['#195081','#5087b8','#77b2d2','#9fe4f5','#ebf8ff','#27638a'];
 default:return ['#18588d','#589e68','#7abb62','#99d760','#d2ef88','#307364'];
 }
}
function paintMap(){
 const col=colors(),edge='#19354b';
 ctx.textAlign='center';ctx.textBaseline='middle';
 for(let i=0;i<225;i++){
  const x=i%15*32,y=Math.floor(i/15)*32,c=grid[i];
  ctx.fillStyle=c==='~'?col[0]:c==='+'?'#ce794b':c==='='?'#efbc6e':col[1+h[i]];
  ctx.fillRect(x,y,32,32);
  ctx.fillStyle='rgba(0,0,50,.13)';ctx.fillRect(x,y+31,32,1);ctx.fillRect(x+31,y,1,32);
  if(c==='+'){ctx.fillStyle='#934425';for(let dy=3;dy<32;dy+=7)ctx.fillRect(x,y+dy,32,2)}
  if(c==='~'&&(i*31>>2)%5===1){ctx.fillStyle='#64b5db';ctx.fillRect(x+11,y+16,9,2)}
  if(c!=='~'&&h[i]){
    ctx.fillStyle=edge;ctx.font='bold 10px monospace';ctx.fillText(h[i],x+6,y+6);
  }
  if(c!=='~'&&grid[i+15]==='~'){ctx.fillStyle='#ffe5a4';ctx.fillRect(x,y+28,32,3)}
 }
 if(trail&&route.length){
   ctx.beginPath();ctx.strokeStyle='#19496c';ctx.lineWidth=4;
   for(const i of route)ctx.lineTo(i%15*32+16,Math.floor(i/15)*32+16);
   ctx.stroke();ctx.setLineDash([4,5]);ctx.lineWidth=2;ctx.strokeStyle='white';ctx.stroke();ctx.setLineDash([]);
 }
 for(const f of waterfalls){
  const x=f.x*32+16,y=f.z*32+16,[dx,dz]=fallEdges[f.edge];
  ctx.strokeStyle='#ecffff';ctx.lineWidth=5;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(x+dx*14,y+dz*14);ctx.stroke();
  ctx.fillStyle='#70dce8';ctx.fillRect(x+dx*13-3,y+dz*13-3,6,6);
 }
 let star=0;
 for(let i=0;i<225;i++){
  const x=i%15*32+16,y=Math.floor(i/15)*32+16,c=grid[i];
  const char=({'@':'S','>':'⚑','*':'★',H:'⌂',T:'♜','^':'♠'})[c];
  if(!char)continue;
  ctx.fillStyle=c==='^'?'#135741':c==='T'?'#54445f':'#122444';ctx.beginPath();ctx.arc(x,y,12,0,Math.PI*2);ctx.fill();
  ctx.fillStyle=c==='*'?'#ffcd56':c==='>'?'#ff9576':'#fffbe7';ctx.font='bold 18px system-ui';
  ctx.fillText(c==='*'&&$('rule').value==='sequence'?++star:char,x,y-1);
 }
 if($('opening').value==='reveal')focusPoints().forEach((i,j)=>{
   const u=i%15*32+17,v=Math.floor(i/15)*32;
   ctx.fillStyle='#fff2b6';ctx.fillRect(u,v,15,13);
   ctx.fillStyle='#11243b';ctx.font='bold 12px monospace';ctx.fillText(j?'B':'A',u+7,v+6);
 });
 ctx.strokeStyle='#fff8d8';ctx.lineWidth=2;ctx.strokeRect(cursor%15*32+1,Math.floor(cursor/15)*32+1,30,30);
 $('cell').textContent=(cursor%15)+', '+Math.floor(cursor/15)+' · Height '+h[cursor];
}
function sketch(){
 const col=colors(),rad=angle*Math.PI/64,co=Math.cos(rad),si=Math.sin(rad);
 const project=(x,z,y)=>{
  x-=7;z-=7;
  const d=x*si+z*co,r=x*co-z*si;
  const s=1/(1-(2-lens)*d*.008);
  return [Math.round(240+r*s*22),Math.round(177+s*(d*(10+3*lens)-y*(14-3*lens))),d];
 };
 const poly=(color,p)=>{g.fillStyle=color;g.beginPath();for(const [x,y] of p)g.lineTo(x,y);g.closePath();g.fill()};
 g.fillStyle=col[0];g.fillRect(0,0,480,320);
 g.fillStyle='#5293b1';for(let i=0;i<95;i++)g.fillRect((i*131)%480,(i*91)%320,5+(i%4)*4,2);
 const order=Array.from({length:225},(_,i)=>i).sort((a,b)=>project(a%15,Math.floor(a/15),0)[2]-project(b%15,Math.floor(b/15),0)[2]);
 for(const i of order){
  if(grid[i]==='~')continue;
  const y=h[i]+.35,x=i%15,z=Math.floor(i/15),c=grid[i];
  const face=height=>[[-.51,-.51],[.51,-.51],[.51,.51],[-.51,.51]].map(([a,b])=>project(x+a,z+b,height));
  const up=face(y),down=face(0);
  for(let j=0;j<4;j++){const k=(j+1)%4;poly(j%2?'#395371':col[5],[up[j],up[k],down[k],down[j]])}
  poly(c==='+'?'#d78c56':c==='='?'#efbb6b':col[1+h[i]],up);
  const [u,v]=project(x,z,y);
  if(c==='T'||c==='^'||c==='H'){
   if($('landmarks').value==='ruins'&&'HT'.includes(c)){
    if(c==='H'){
     g.fillStyle='#fff2bc';g.fillRect(u-10,v-20,6,20);g.fillRect(u+4,v-20,6,20);
     g.strokeStyle='#fff2bc';g.lineWidth=6;g.beginPath();g.arc(u,v-20,7,Math.PI,Math.PI*2);g.stroke();
     g.strokeStyle='#193a42';g.lineWidth=1;g.beginPath();g.arc(u,v-20,4,Math.PI,Math.PI*2);g.stroke();
    }else{
     g.fillStyle='#a4cd80';g.fillRect(u-8,v-30,16,30);g.fillStyle='#fff2bc';g.fillRect(u-8,v-30,6,30);
     g.fillStyle='#173f46';g.fillRect(u-10,v-30,20,3);g.fillRect(u-2,v-23,3,8);
     poly('#fff2bc',[[u-10,v-34],[u,v-39],[u+10,v-34],[u+10,v-30],[u-10,v-30]]);
    }
    continue
   }
   if(c==='T'){
    g.fillStyle='#625679';g.fillRect(u-7,v-29,14,29);
    g.fillStyle='#fffada';g.fillRect(u-3,v-24,6,6);
    poly('#ef6653',[[u-11,v-29],[u,v-40],[u+11,v-29]]);
    continue
   }
   const size=c==='^'?9:14;
   g.fillStyle=c==='H'?'#ffe8ae':'#433651';g.fillRect(u-(c==='H'?10:2),v-16,c==='H'?20:4,17);
   poly(c==='^'?'#115f48':c==='H'?'#ef6653':'#625679',[[u-size,v-8],[u,v-32],[u+size,v-8]]);
   if(c==='^'&&$('theme').value==='frost')poly('#fffada',[[u-6,v-22],[u,v-32],[u+6,v-22]]);
  }else if('@*>'.includes(c)){marker(u,v,c)}
  const fall=waterfalls.find(f=>f.x===x&&f.z===z);
  if(fall){
   const [dx,dz]=fallEdges[fall.edge],point=(a,d,height)=>project(x+dx*d-dz*a,z+dz*d+dx*a,height);
   poly('#6cbfd2',[point(-.35,.15,y),point(.35,.15,y),point(.35,.65,y),point(-.35,.65,y)]);
   poly('#b6fff4',[point(-.25,.65,y),point(.25,.65,y),point(.25,.78,0),point(-.25,.78,0)]);
   poly('#66d9e6',[point(.1,.65,y),point(.25,.65,y),point(.25,.78,0),point(.1,.78,0)]);
  }
 }
}
function marker(x,y,c){
 g.fillStyle='#081632';g.fillRect(x-9,y-21,18,21);
 g.fillStyle=c==='*'?'#ffcc61':c==='>'?'#f5876a':'#85f0ca';g.fillRect(x-7,y-19,14,15);
 g.fillStyle='#151a31';g.font='bold 13px monospace';g.textAlign='center';g.textBaseline='middle';g.fillText(c==='@'?'S':c,x,y-11);
}
async function send(cmd,body){
 const r=await fetch(cmd,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const result=await r.json();
 if(!r.ok)throw Error(result.error||'No preview');
 return result;
}
function preview(){
 const request=++epoch;
 clearTimeout(timer);sketch();
 for(const id of ['draw','rough'])$(id).setAttribute('aria-pressed',String((id==='draw')===exact));
 $('kind').textContent='Orbit sketch';$('mode').textContent='Turn the model to check the cliffs and paths.';
 if(!exact||!valid||busy)return;
 $('mode').textContent='Rendering the landscape…';
 timer=setTimeout(async()=>{
   try{
     const frame=await send('render',{world:buildMap(),angle,lens});
     const img=new Image();img.src='data:image/png;base64,'+frame.image;await img.decode();
     if(request!==epoch)return;
     const s=Math.min(480/img.width,320/img.height),dx=(480-img.width*s)/2;
     g.imageSmoothingEnabled=false;g.fillStyle='#0e1424';g.fillRect(0,0,480,320);
     g.drawImage(img,dx,0,img.width*s,img.height*s);
     for(const {x,y,cell} of frame.markers)marker(Math.round(dx+x*s),Math.round(y*s),grid[cell]);
     $('kind').textContent='Terrain render';$('mode').textContent='Before tile packing. Build to see the cartridge with sprites.';
   }catch(e){if(request===epoch)$('mode').textContent='Sketch only. '+e.message}
 },135);
}
function refresh(){
 $('shading').disabled=$('terrain').value!=='highlands';
 const tour=$('opening').value==='reveal';
 $('light').disabled=$('opening').value==='plain';
 $('focus').hidden=!tour;
 if(!tour)picking=-1;
 if(tour)focusPoints().forEach((i,j)=>{
  const btn=$('focus'+(j+1));
  btn.setAttribute('aria-pressed',String(j===picking));
  btn.textContent=(j?'B':'A')+' · '+(i%15)+', '+Math.floor(i/15);
 });
 $('instruction').textContent=picking<0?'Choose a stop, then tap a walkable square.':'Tap a path for camera '+(picking?'B':'A')+'.';
 const msg=waterMotionProblem(buildMap())||waterfallProblem(buildMap())||($('landmarks').value&&$('terrain').value!=='highlands'?'Stone ruins need Highlands terrain.':'')||solve()||(!/^[A-Z1-5 ]{1,16}$/.test(buildMap().title)?'Use letters A–Z, spaces and 1–5 for the name.':'');
 valid=!msg;$('info').dataset.bad=String(!valid);
 $('info').textContent=msg||((route.length-1)+' steps · '+grid.filter(c=>c==='*').length+' pickups · Route open');
 $('bake').disabled=!valid||busy;$('save').disabled=!valid;
 $('undo').disabled=!old.length;$('redo').disabled=!later.length;$('visit').hidden=true;
 if(!busy)$('status').textContent=live?'The live editor closes after one hour of inactivity. Save first.':'Save the map for Turntable. Use python3 start.py terrain-build Voyage.json -o Adventure for a quest.';
 tabs();paintMap();preview();
}
function stroke(i){
 if(!inside(i)||i===previous)return;
 previous=i;
 if(picking>=0){
   if(walk(i)){
     stops[picking]=i;picking=-1;paint=false;refresh();remember(snapshot);
   }
   return;
 }
 if(brush==='fall'){
  const x=i%15,z=Math.floor(i/15),edge=$('fallEdge').value;
  const next=waterfalls.filter(f=>f.x!==x||f.z!==z);next.push({x,z,edge});
  const issue=waterfallProblem({...buildMap(),waterfalls:next});
  if(issue){$('status').textContent=issue;return}
  waterfalls=next;
 }else if(['up','dn'].includes(brush)){
   if(grid[i]==='+')return;
   if(grid[i]==='~'&&brush==='up')grid[i]='.';
   if(grid[i]!=='~')h[i]=Math.max(0,Math.min(3,h[i]+(brush==='up'?1:-1)));
 }else{
   if('@>'.includes(brush)){const p=grid.indexOf(brush);if(p>=0)grid[p]='.'}
   if(brush==='~'||brush==='+')h[i]=0;else if(grid[i]==='~')h[i]=1;
   grid[i]=brush;waterfalls=waterfalls.filter(f=>f.x+15*f.z!==i);
 }
 refresh();
}
function locate(e){
 const rect=chart.getBoundingClientRect();
 const x=Math.floor((e.clientX-rect.left)*15/rect.width),z=Math.floor((e.clientY-rect.top)*15/rect.height);
 if(x<0||z<0||x>=15||z>=15)return;
 cursor=x+15*z;if(paint)stroke(cursor);paintMap();
}
chart.onpointerdown=e=>{if(e.button||busy)return;chart.setPointerCapture(e.pointerId);paint=true;previous=-1;snapshot=JSON.stringify(buildMap());locate(e)};
chart.onpointermove=locate;
chart.onpointerup=chart.onpointercancel=chart.onlostpointercapture=()=>{if(paint){paint=false;remember(snapshot)}};
chart.onkeydown=e=>{
 const dest=cursor+({ArrowUp:-15,ArrowDown:15,ArrowLeft:-1,ArrowRight:1}[e.key]||0);
 if(dest!==cursor){e.preventDefault();if(inside(dest)){cursor=dest;paintMap()}}
 if(e.code==='Space'&&!busy){e.preventDefault();const prev=JSON.stringify(buildMap());previous=-1;stroke(cursor);remember(prev)}
};
for(const [key,label,color] of brushes){
 const b=document.createElement('button'),icon=document.createElement('i');
 icon.style.background=color;b.append(icon,label);b.dataset.brush=key;
 b.setAttribute('aria-pressed',String(brush===key));
 b.onclick=()=>{picking=-1;refresh();brush=key;for(const button of $('brushes').children)button.setAttribute('aria-pressed',String(b===button))};
 $('brushes').append(b);
}
// Each plan is a connected trail. Expand it into coves, spurs and ridges.
// Raise in 1-tile steps. Props may block shortcuts but never the trail itself.
function archipelago(style,seed){
 let state=(seed^0x5ab62fd)>>>0;
 const random=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296};
 const next=n=>Math.floor(random()*n),pick=a=>a[next(a.length)];
 const plans=[
  {name:'Lagoon',shape:[[3,10],[2,5],[6,3],[11,4],[12,10],[7,12],[3,10]],stops:[1,3,5],end:4,width:1.85},
  {name:'Switchback',shape:[[2,12],[12,12],[12,8],[2,8],[2,3],[12,3]],stops:[1,3,4],end:5,width:1.42},
  {name:'Crossroads',shape:[[7,12],[7,7],[2,7],[7,7],[7,2],[7,7],[12,7]],stops:[1,2,4],end:6,width:2.45},
  {name:'Twin peaks',shape:[[2,5],[5,2],[7,6],[7,9],[10,12],[13,9],[11,6]],stops:[1,2,4,5],end:6,width:1.72},
  {name:'The reach',shape:[[2,11],[4,8],[2,3],[8,3],[8,8],[12,12],[12,5]],stops:[1,2,4,5],end:6,width:1.48}
 ];
 const plan=plans[style],turn=next(4),mirror=next(2);
 const transform=([x,z])=>{
   if(mirror)x=14-x;
   for(let i=0;i<turn;i++)[x,z]=[14-z,x];
   return [x,z];
 };
 const points=plan.shape.map(transform),index=([x,z])=>x+15*z,trail=new Set();
 let [x,z]=points[0];
 for(const [u,v] of points){
   trail.add(x+15*z);
   while(x!==u||z!==v){
     if(z===v||x!==u&&random()<Math.abs(u-x)/(Math.abs(u-x)+Math.abs(v-z)))x+=Math.sign(u-x);
     else z+=Math.sign(v-z);
     trail.add(x+15*z);
   }
 }
 const area=Array(225).fill('~'),height=Array(225).fill(0),hills=[points[1],points[points.length-2]];
 for(let i=16;i<209;i++)if(inside(i)){
   const dist=([x,z])=>Math.hypot(i%15-x,Math.floor(i/15)-z);
   const near=Math.min(...[...trail].map(t=>dist([t%15,Math.floor(t/15)])));
   if(near>plan.width+(random()-.46)*1.25)continue;
   const ridge=Math.min(...hills.map(dist));
   height[i]=1+Number(ridge<3.3)+Number(ridge<1.6);
   area[i]=trail.has(i)?'=':random()>.72?pick(['T','T','H','^']):'.';
 }
 area[index(points[0])]='@';area[index(points[plan.end])]='>';
 for(const n of plan.stops)area[index(points[n])]='*';
 const rows=a=>Array.from({length:15},(_,z)=>a.slice(15*z,15*z+15).join(''));
 return {title:plan.name.toUpperCase(),map:rows(area),heights:rows(height),rule:'gather',music:'auto',terrain:'highlands',theme:pick(['meadow','ember','frost']),hero:'scout',item:'key'};
}
function roll(style,seed){
 const prev=JSON.stringify(buildMap());
 const island=archipelago(style,seed);
 island.hero=$('hero').value;island.item=$('item').value;
 island.cinema=slot?{shots:[]}:{shots:[{},{}],light:'dawn'};
 restore(island);remember(prev);
}
$('roll').onclick=()=>{
 let seed=Number($('islandSeed').value);
 if(!Number.isInteger(seed)||seed<0||seed>65535){$('status').textContent='Enter a whole number from 0 to 65535.';return}
 roll(+$('form').value,seed);
};
$('new').onclick=()=>{
 const seed=crypto.getRandomValues(new Uint16Array(1))[0];
 $('form').value=seed%5;$('islandSeed').value=seed;roll(seed%5,seed);
};
$('clear').onclick=()=>reset(true);
$('route').onclick=()=>{trail=!trail;$('route').setAttribute('aria-pressed',String(trail));paintMap()};
$('rough').onclick=()=>{exact=false;preview()};$('draw').onclick=()=>{exact=true;preview()};
function dial(n){angle=(n+128)%128;$('dial').value=angle;preview()}
$('dial').oninput=e=>dial(+e.target.value);
$('left').onclick=()=>dial(angle-8);$('right').onclick=()=>dial(angle+8);
$('lens').onchange=e=>{lens=+e.target.value;preview()};
for(let i=0;i<2;i++)$('focus'+(i+1)).onclick=()=>{picking=picking===i?-1:i;refresh()};
for(const k of [...keys,'shading','landmarks','waterMotion','opening','light','scenery','guideMode','travel','framing','artSet']){$(k).onfocus=()=>snapshot=JSON.stringify(buildMap());$(k).oninput=refresh;$(k).onchange=()=>{remember(snapshot);snapshot=JSON.stringify(buildMap());refresh()}}
let slot=0,chain=[],historyByIsland=[];
const shared=['hero','item'];
function voyage(){
 const list=chain.slice();list[slot]=buildMap();
 for(let j=1;j<list.length;j++){
  let w=list[j]={...list[j]};
  if(list[0].art)Object.assign(w,fox(w.cinema?.flight===0));
  else{delete w.art;delete w.colors;delete w.story}
 }
 return {format:'Turntable Terrain 1',worlds:list.map((w,i)=>i?{...w,hero:list[0].hero,item:list[0].item,cinema:{zoom:true,flight:w.cinema?.flight??null,shots:[],smooth:true,pocket:true}}:w)};
}
function tabs(){
 const w=voyage().worlds,combo=$('islands');
 combo.replaceChildren(...w.map((o,i)=>new Option((i+1)+' · '+(o.title||'Untitled'),String(i))));
 combo.value=slot;
 $('addIsland').disabled=busy||!valid||w.length>=5;
 $('dropIsland').hidden=w.length===1;
 $('dropIsland').disabled=busy;
 $('islands').disabled=busy||(!valid&&w.length===1);
 $('save').textContent=w.length>1?'Save voyage':'Save map';
 $('artSet').disabled=$('opening').disabled=slot!==0;
 for(const k of shared)$(k).disabled=slot!==0||$('artSet').value==='vale';
 $('bake').textContent=w.length>1?'Build quest':'Build cartridge';
 $('second').hidden=$('story').hidden=true;
}
function selectIsland(i){
 slot=i;[old,later]=historyByIsland[i]||[[],[]];snapshot='';
 const w=chain[i];
 restore(i?{...w,hero:chain[0].hero,item:chain[0].item,cinema:{flight:w.cinema?.flight??null,shots:[]}}:w);
}
function store(){
 chain=voyage().worlds;historyByIsland[slot]=[old,later];
}
$('islands').onchange=e=>{
 if(!valid){e.target.value=slot;$('status').textContent='Finish the route before changing islands.';return}
 store();selectIsland(+e.target.value);
};
$('addIsland').onclick=()=>{
 if(!valid||busy||chain.length>=5)return;
 store();
 const w=chain[0];
 chain.push(w);selectIsland(chain.length-1);
 const seed=crypto.getRandomValues(new Uint16Array(1))[0];
 $('form').value=slot-1;$('islandSeed').value=seed;
 roll(slot-1,seed);$('opening').value='plain';
 $('rule').value=['gather','gather','sequence','gather','ferry'][slot];
 for(const k of shared)$(k).value=w[k];
 $('title').value=['','FERN BAY','RED CLIFF','SKY PORT','MOON KEEP'][slot];
 old=[];later=[];refresh();
 $('status').textContent='Island '+(slot+1)+' added. Paint here or open a saved map. Player and pickups follow island 1.';
};
$('dropIsland').onclick=()=>{
 if(busy||chain.length<2||!confirm('Remove this island and its edits?'))return;
 store();chain.splice(slot,1);historyByIsland.splice(slot,1);
 selectIsland(Math.min(slot,chain.length-1));
};
function checkMap(w){
 if(!w||typeof w!=='object'||Object.keys(w).some(k=>!Object.hasOwn(buildMap(),k)&&!['shading','scenery','framing','art','colors','story','waterfalls','landmarks','water_motion'].includes(k))||keys.some(k=>typeof w[k]!=='string'||(k!=='title'&&![...$(k).options].some(o=>o.value===w[k]))))throw Error();
 if(Object.hasOwn(w,'shading')&&(w.terrain!=='highlands'||!['fields','vista','strata'].includes(w.shading)))throw Error();
 if(!Array.isArray(w.map)||w.map.length!==15||!Array.isArray(w.heights)||w.heights.length!==15||w.map.some((r,i)=>typeof r!=='string'||!/^[@~T^H=>.*+]{15}$/.test(r)||((i===0||i===14)?r!=='~'.repeat(15):r[0]!=='~'||r[14]!=='~'))||w.heights.some(r=>typeof r!=='string'||!/^[0-3]{15}$/.test(r)))throw Error();
 if(waterMotionProblem(w)||waterfallProblem(w))throw Error();
 if(Object.hasOwn(w,'landmarks')&&(w.landmarks!=='ruins'||w.terrain!=='highlands'))throw Error();
 if(w.art&&JSON.stringify(w.art)!==JSON.stringify(fox(w.cinema?.flight===0).art))throw Error();
 const shots=w.cinema?.shots;
 if(!Array.isArray(shots)||shots.length>3||shots.some(s=>!Number.isInteger(s?.z)||!Number.isInteger(s?.x)))throw Error();
}
$('load').onclick=()=>$('file').click();
$('file').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f||busy)return;
 const prev=JSON.stringify(buildMap());
 try{
   if(f.size>65536)throw Error();
   const w=JSON.parse(await f.text());
   if(w.format==='Turntable Terrain 1'){
     if(!Array.isArray(w.worlds)||w.worlds.length<1||w.worlds.length>5)throw Error();
     w.worlds.forEach(checkMap);
     if(!confirm('Open this voyage and replace your current islands?'))return;
     chain=w.worlds;historyByIsland=[];selectIsland(0);return;
   }
   checkMap(w);
   if(slot)Object.assign(w,{hero:chain[0].hero,item:chain[0].item,cinema:{flight:w.cinema?.flight??null,shots:[]}});
   restore(w);remember(prev);
 }catch{$('status').textContent='Choose a JSON map or voyage saved from Terrain.'}
};
$('save').onclick=()=>{
 const doc=voyage(),many=doc.worlds.length>1;
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(many?doc:doc.worlds[0],null,2)+'\n'],{type:'application/json'}));a.download=many?'Voyage.json':'1.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
 $('status').textContent=many?'Keep the whole voyage. Build with python3 start.py terrain-build Voyage.json -o Adventure.':'Keep 1.json in its own maps folder. Reopen it here to keep painting.';
};
$('bake').onclick=async()=>{
 if(busy||!valid)return;
 const data=voyage();
 busy=true;tabs();++epoch;clearTimeout(timer);
 $('bake').disabled=true;$('visit').hidden=true;$('status').textContent='Drawing 128 angles and testing the route in PyBoy…';
 try{
   const result=await send('build',data);
   if(JSON.stringify(voyage())!==JSON.stringify(data))throw Error('The map changed. Build again for the latest edit.');
   $('visit').href=result.url;$('visit').hidden=false;
   for(const k of ['story','second'])if(result[k]){$(k).href=result[k];$(k).hidden=false}
   $('status').textContent=result.story?'Both guides cleared the voyage. Play either route or write the story.':'Route cleared. Open Play game to watch, take over or download the cartridge. '+result.sha256.slice(0,8);
 }catch(e){$('status').textContent='Build paused. '+e.message}
 finally{busy=false;$('islands').disabled=$('dropIsland').disabled=false;$('addIsland').disabled=!valid||chain.length>=5;$('bake').disabled=!valid;preview()}
};
$('close').onclick=async()=>{
 await send('close',{});
 exact=false;preview();$('story').hidden=$('second').hidden=$('bake').hidden=$('visit').hidden=$('modes').hidden=$('close').hidden=true;
 $('status').textContent='Session closed. You can still save a map.';
};
$('modes').hidden=$('close').hidden=$('bake').hidden=!live;
$('how').textContent=live?'Build cartridge checks the route and opens up a playable version. Click Play game, then Download .gbc to keep it. Save the map separately to keep editing.':'Save 1.json into an empty folder named maps beside start.py. Run python3 start.py build maps/1.json. For live rendering and building in the browser use python3 start.py sculpt.';
$('guide').open=!live;
reset(false);

/*initial*/
