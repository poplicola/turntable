const copy=o=>JSON.parse(JSON.stringify(o));
let project=copy(config.source),index=0,selected=0,run=0,delayed=0,playing=false;
const scoreOrigins=p=>p.routes.map(r=>({present:'music' in r,value:copy(r.music??null)}));
let originalScores=scoreOrigins(project);
function setScore(value){
 if(value)route().music=value;
 else if(originalScores[index].present)route().music=copy(originalScores[index].value);
 else delete route().music;
}
const changes=[],base=Uint8Array.from(atob(config.rom),c=>c.charCodeAt(0)),enc=new TextEncoder();
const route=()=>project.routes[index];
// Accessors keep every edit in the authored raft/pad arrays, including landscape fitting.
function targets(r=route()){
 if(!isRescue(project))return r.gates;
 return r.rescues.flatMap(pair=>['raft','pad'].map(key=>({
   get x(){return pair[key][0]},set x(v){pair[key][0]=v},
   get height(){return pair[key][1]},set height(v){pair[key][1]=v},
   get bend(){return Math.floor(pair[key][0]/4)},set bend(v){}
 })));
}
const gate=()=>targets()[selected];
// Drag ownership follows the authored point, even when accessors are recreated.
const targetIdentity=()=>isRescue(project)?route().rescues[Math.floor(selected/2)][selected%2?'pad':'raft']:route().gates[selected];
const targetLabel=(i=selected)=>isRescue(project)?'Pilot '+(Math.floor(i/2)+1)+' · '+(i%2?'drop-off':'pickup'):'Ring '+(i+1);
const altitudeBounds=(i=selected)=>isRescue(project)?(i%2?[28,46]:[10,16]):[10,46];
function changeMission(mission){
 if((mission==='rescue')===isRescue(project))return;
 edit(()=>{
  if(mission==='rescue'){
   project.routes.forEach(r=>{
    const old=r.gates,n=Math.max(2,Math.ceil(old.length/2));
    r.rescues=Array.from({length:n},(_,i)=>{
     const a=old[Math.min(i*2,old.length-1)],b=old[Math.min(i*2+1,old.length-1)];
     return {raft:[a.x,Math.max(10,Math.min(16,a.height))],pad:[b.x,Math.max(28,Math.min(46,b.height))]};
    });delete r.gates;delete r.need;
   });project.mission='rescue';
  }else{
   project.routes.forEach(r=>{r.gates=targets(r).map(g=>({x:g.x,height:g.height,bend:g.bend}));r.need=r.gates.length;delete r.rescues;delete r.hover});
   delete project.mission;
  }
  selected=0;
 });
 status(mission==='rescue'?'Converted all routes to paired pickups and drop-offs. Altitudes now fit the rafts and landing pads. Undo restores your previous mission.':'Converted all routes to rings. Undo restores your rescue mission.');
}
const status=text=>$('message').textContent=text;
const stats=text=>$('stats').textContent=text;
function remember(){
 changes.push([copy(project),index,selected,copy(originalScores)]);if(changes.length>64)changes.shift();
 $('undo').disabled=false;
}
function edit(fn){
 remember();
 try{fn();check(project);refresh(true)}
 catch(e){[project,index,selected,originalScores]=changes.pop();refresh();status(e.message)}
}
function ringPoint(i){
 const {x,height}=targets()[i],canvas=$('plan');
 return [canvas.width/2+x*7,canvas.height/2-(height-28)*8];
}
function plot(){
 const canvas=$('plan'),g=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
 const path=targets(),point=ringPoint;
 const [x,y]=point(selected);
 g.fillStyle='#e2ebe6';g.fillRect(0,0,w,h);
 g.lineWidth=2;g.strokeStyle='#c4d5d0';g.beginPath();
 for(let j=-4;j<=4;j++){g.moveTo(w/2+j*70,0);g.lineTo(w/2+j*70,h)}
 for(let j=-2;j<=2;j++){g.moveTo(0,h/2+j*64);g.lineTo(w,h/2+j*64)}
 g.stroke();g.strokeStyle='#98afae';g.beginPath();g.moveTo(0,h/2);g.lineTo(w,h/2);g.moveTo(w/2,0);g.lineTo(w/2,h);g.stroke();
 g.fillStyle='#496567';g.font='bold 21px monospace';g.textAlign='left';
 g.fillText('HIGH',10,28);g.fillText('LOW',10,h-12);
 g.setLineDash([12,8]);g.lineWidth=4;g.strokeStyle='#1f6866';g.beginPath();
 const near=Math.max(0,selected-1),far=Math.min(selected+1,path.length-1);
 for(let i=near;i<=far;i++)g.lineTo(...point(i));
 g.stroke();g.setLineDash([]);
 for(const i of [selected-1,selected+1,selected]){
   if(!path[i])continue;
   const [u,v]=point(i);
   g.fillStyle=i===selected?'#ab3218':'#1f6966';
   g.beginPath();if(isRescue(project)&&i%2)g.rect(u-22,v-22,44,44);else g.arc(u,v,22,0,7);g.fill();
   g.fillStyle='white';g.font='bold 25px monospace';g.textAlign='center';g.fillText(isRescue(project)?Math.floor(i/2)+1:i+1,u,v+8);
 }
 g.lineWidth=5;g.strokeStyle='#ab3218';g.beginPath();if(isRescue(project)&&selected%2)g.rect(x-30,y-30,60,60);else g.arc(x,y,30,0,7);g.stroke();
}
function refreshMission(){
 const rescue=isRescue(project),noun=rescue?'pilot':'ring';
 $('mission').value=rescue?'rescue':'race';
 $('pace').parentElement.hidden=rescue;
 $('hoverControls').hidden=!rescue;
 const transfer=rescue&&route().hover>=24;
 $('inspectMoment').querySelector('[value=transfer]').disabled=!transfer;
 if(!transfer&&$('inspectMoment').value==='transfer')$('inspectMoment').value='auto';
 $('inspectTip').textContent=transfer?'Inspect the selected target, including the passenger halfway through its lift. Save a native 160 × 144 PNG, then watch the route to judge motion.':'Inspect the selected target through the native test pilot. Mid-transfer is available on winch rescue routes. A still frame does not test the whole route.';
 $('hoverEnabled').checked=!!route().hover;
 $('hoverFrames').disabled=!route().hover;
 $('hoverFrames').value=route().hover||48;
 $('hoverValue').textContent=(route().hover||48)+' frames';
 $('ringTab').textContent=rescue?'Rescues':'Rings';
 $('rings').classList.toggle('rescue',rescue);
 $('insert').textContent='Add '+noun;$('erase').textContent='Remove '+noun;
 $('missionTip').textContent=rescue?'Hold B at the low raft to pick up a pilot, then hold A at the high pad to drop them off. Switching mission converts every route; Undo restores it.':'Fly through rings to reach the route goal. Switching to Rescue pairs these positions into pickups and drop-offs; Undo restores the route.';
 $('planTip').textContent=rescue?'Select a pilot’s pickup or drop-off. Drag it, tap an empty spot or use the arrow keys to move it. Each pilot has two targets.':'Tap a ring to select it. Drag it or tap an empty spot to move it. The dotted line shows neighboring rings.';
 $('axisTip').textContent=rescue?'Pickups stay near the water; drop-offs stay above it. Rescue width sets the margin for both targets.':'Bank changes how the valley curves. Ring width sets the margin for a hit.';
 $('plan').setAttribute('aria-label',rescue?'Rescue target position. Use arrows to move it and brackets to select pickup or drop-off.':'Ring position. Use arrows to move it and brackets to select its neighbors.');
 $('fitRiver').textContent=rescue?'Fit rescues to river':'Fit rings to river';
 $('fitRiverTip').textContent=rescue?'Moves every pickup and drop-off over the river. Heights stay put.':'Moves every ring and aims the camera into each turn. Heights stay put.';
 $('riverTip').textContent=rescue?'Draw from left to right. The river repeats. Gold markers show pickups and drop-offs.':'Draw from left to right. The river repeats. Gold circles mark the rings.';
 $('anotherView').textContent=$('nextSample').textContent=rescue?'Next target':'Next ring';
 $('testTip').textContent=rescue?'The test pilot holds B at each raft and A at each pad. Winch routes hold position until the lift finishes. A missed target gets another approach; three misses end the route. Move targets closer together or lower the speed, then test again.':'The test pilot presses the buttons in the game. A miss can mean the next ring is too far away at that speed. Try bringing it closer or flying slower.';
}
const fields=[['x','Across',-44,44],['height','Altitude',10,46],['bend','Bank',-16,16],['radius','Ring width',10,16],['need','Rings needed',1,28]];
function object(k){return ['radius','need'].includes(k)?route():gate()}
function updateAxes(){
 for(const [k,label] of fields){
   const rescue=isRescue(project);
   $(k).parentElement.hidden=rescue&&['bend','need'].includes(k);
   if(k==='need')$(k).max=targets().length;
   if(k==='height')[$(k).min,$(k).max]=altitudeBounds();
   $(k).value=object(k)[k]??0;$(k+'Val').textContent=(rescue&&k==='radius'?'Rescue width':label)+' · '+(object(k)[k]??0);
 }
 plot();
}
function setup(){
 setupLandscapes();
 $('inspectMoment').onchange=()=>reshoot(true);
 $('saveFrame').onclick=()=>{
  const a=document.createElement('a');a.href=$('native').toDataURL('image/png');
  a.download=$('native').dataset.capture+'.png';a.click();
  status('Requested '+a.download+'. This is a native emulator frame.');
 };
 $('hoverEnabled').onchange=()=>edit(()=>{if($('hoverEnabled').checked)route().hover=+$('hoverFrames').value;else delete route().hover});
 $('hoverFrames').onchange=()=>{if(route().hover!==+$('hoverFrames').value)edit(()=>{route().hover=+$('hoverFrames').value})};
 $('hoverFrames').oninput=()=>$('hoverValue').textContent=$('hoverFrames').value+' frames';
 for(const [k,title,min,max] of fields){
   const label=document.createElement('label'),slider=document.createElement('input'),val=document.createElement('span');
   val.id=k+'Val';slider.type='range';slider.id=k;slider.min=min;slider.max=max;
   label.append(val,slider);$('axes').append(label);
   let changed=false;
   slider.oninput=()=>{
     if(!changed)remember();
     changed=true;object(k)[k]=+slider.value;updateAxes();reshoot(true);
   };
   slider.onchange=slider.onblur=()=>{changed=false};
 }
 const chart=$('plan');
 let drag=null;
 function cursor(e){
   const r=chart.getBoundingClientRect();
   return [(e.clientX-r.left)*chart.width/r.width,(e.clientY-r.top)*chart.height/r.height];
 }
 function place(e){
   if(!drag||drag.pointer!==e.pointerId||drag.target!==targetIdentity())return;
   const [u,v]=cursor(e);
   const x=Math.max(-44,Math.min(44,Math.round((u-drag.dx-chart.width/2)/7)));
   const [lo,hi]=altitudeBounds();
   const height=Math.max(lo,Math.min(hi,28-Math.round((v-drag.dy-chart.height/2)/8)));
   if(x===gate().x&&height===gate().height)return;
   if(!drag.changed){remember();drag.changed=true}
   Object.assign(gate(),{x,height});
   updateAxes();reshoot(true);
 }
 chart.onpointerdown=e=>{
   if(e.button!==0||drag)return;
   const [u,v]=cursor(e);
   let hit=-1,dx=0,dy=0,best=Infinity;
   // Nearest visible centre wins. In an exact tie prefer the topmost dot.
   for(const i of [selected,selected+1,selected-1]){
     if(!targets()[i])continue;
     const [x,y]=ringPoint(i),distance=Math.hypot(u-x,v-y);
     if(distance<best&&distance<=(i===selected?33:26)){
       hit=i;dx=u-x;dy=v-y;best=distance;
     }
   }
   if(hit!==-1&&hit!==selected){selected=hit;refresh()}
   drag={pointer:e.pointerId,target:targetIdentity(),dx,dy,changed:false};
   chart.setPointerCapture(e.pointerId);
   if(hit===-1)place(e);
 };
 chart.onpointermove=place;
 chart.onpointerup=chart.onpointercancel=chart.onlostpointercapture=e=>{
   if(drag?.pointer===e.pointerId)drag=null;
 };
 chart.onkeydown=e=>{
   const g=gate(),k=e.key;
   if(!['ArrowUp','ArrowDown','ArrowLeft','ArrowRight','[',']'].includes(k))return;
   e.preventDefault();
   if(k==='['||k===']'){selected=Math.max(0,Math.min(targets().length-1,selected+(k==='['?-1:1)));refresh();return}
   const [lo,hi]=altitudeBounds(),x=Math.max(-44,Math.min(44,g.x+(k==='ArrowRight'?1:k==='ArrowLeft'?-1:0))),height=Math.max(lo,Math.min(hi,g.height+(k==='ArrowUp'?1:k==='ArrowDown'?-1:0)));
   if(x!==g.x||height!==g.height)edit(()=>{g.x=x;g.height=height});
 };
 $('mission').onchange=e=>changeMission(e.target.value);
 $('route').onchange=()=>{index=+$('route').value;selected=0;refresh()};
 $('addRoute').onclick=()=>edit(()=>{
   const r=copy(route());originalScores.push(copy(originalScores[index]));project.routes.push(r);index=project.routes.length-1;r.name='ROUTE '+(index+1);selected=0;
 });
 $('cutRoute').onclick=()=>edit(()=>{project.routes.splice(index,1);originalScores.splice(index,1);index=Math.min(index,project.routes.length-1);selected=0});
 $('erase').onclick=()=>edit(()=>{
   const r=route();if(isRescue(project)){r.rescues.splice(Math.floor(selected/2),1);selected=Math.min(selected,targets().length-1)}
   else {r.gates.splice(selected,1);r.need=Math.min(r.need,r.gates.length);selected=Math.min(selected,r.gates.length-1)}
 });
 $('insert').onclick=()=>edit(()=>{
   const r=route();
   if(isRescue(project)){const pair=copy(r.rescues[Math.floor(selected/2)]);r.rescues.splice(Math.floor(selected/2)+1,0,pair);selected=(Math.floor(selected/2)+1)*2;return}
   const from=gate(),to=r.gates[selected+1]||{x:0,height:28,bend:0},g={};
   for(const k of ['x','height','bend'])g[k]=Math.round((from[k]+to[k])/2);
   r.gates.splice(++selected,0,g);
 });
 $('shuffle').onclick=()=>edit(()=>{
   let x=0,y=28;
   for(const [i,g] of targets().entries()){
     const next=(n,step,lo,hi)=>Math.max(lo,Math.min(hi,n+Math.floor(Math.random()*(2*step+1))-step));
     g.x=x=next(x,i?34:14,-40,40);const [lo,hi]=altitudeBounds(i);g.height=y=next(y,18,lo,hi);g.bend=next(0,15,-16,16);
   }
 });
 $('name').onchange=e=>edit(()=>project.title=e.target.value.trim().toUpperCase());
 $('label').onchange=e=>edit(()=>route().name=e.target.value.trim().toUpperCase());
 $('sky').onchange=e=>edit(()=>route().light=e.target.value);
 $('speed').onchange=e=>edit(()=>route().speed=+e.target.value);
 $('pace').onchange=()=>reshoot(true);
 for(const tune of ['','auto',...Object.keys(config.voices.music),'effects','off'])$('tune').add(new Option(tune?tune[0].toUpperCase()+tune.slice(1):'Original',tune));
 $('tune').onchange=e=>edit(()=>setScore(e.target.value));
 $('undo').onclick=()=>{if(changes.length){[project,index,selected,originalScores]=changes.pop();refresh(true);status('Last change undone.')}};
 $('verify').onclick=()=>demo('verify');
 $('fly').onclick=()=>{if(!playing)demo('watch');else{stopFlight();stats('Stopped. Choose a target or test the route again.')}};
 $('saveProject').onclick=()=>download(JSON.stringify(project,null,2)+'\n','.json','application/json');
 $('export').onclick=()=>download(assemble(project),'.gbc','application/octet-stream');
 $('loadProject').onclick=()=>$('import').click();
 $('import').onchange=async()=>{
   try{
    const f=$('import').files[0];if(!f)return;
    if(f.size>262144)throw Error('Choose a smaller Flightway project.');
    const p=JSON.parse(await f.text());check(p);
    edit(()=>{project=p;originalScores=scoreOrigins(p);index=selected=0});status('Project opened.');
   }catch(err){status(err.message)}finally{$('import').value=''}
 };
 // A file:// history traversal can restore individual controls over a
 // newly loaded project. Keep the model and selection with this entry.
 // WebKit has left this history entry by pagehide. No dialog is requested.
 window.addEventListener('beforeunload',()=>{
   if(document.activeElement?.matches('input'))document.activeElement.blur();
   try{
     history.replaceState({flight:{project,index,selected,originalScores,terrainTab,pace:$('pace').value,inspectMoment:$('inspectMoment').value}},'');
   }catch{} // The controls are repainted even if history storage is blocked.
 });
 window.addEventListener('pageshow',event=>{
   if(event.persisted)return; // The live editor and its undo stack survived.
   let pace='cruise',showTerrain=false,inspectMoment='auto';
   try{
     const saved=history.state?.flight;
     if(saved){
       check(saved.project);
       if(Number.isInteger(saved.index)&&Number.isInteger(saved.selected)&&
          saved.project.routes[saved.index] && saved.selected>=0 && saved.selected<(saved.project.mission==='rescue'?saved.project.routes[saved.index].rescues.length*2:saved.project.routes[saved.index].gates.length)){
         project=copy(saved.project);index=saved.index;selected=saved.selected;
         originalScores=scoreOrigins(project);
         if(Array.isArray(saved.originalScores)&&saved.originalScores.length===project.routes.length){
           const origins=copy(saved.originalScores);
           const valid=origins.every((score,i)=>score&&typeof score.present==='boolean'&&(!score.present||mix({...project.routes[i],music:score.value}).length===128));
           if(valid)originalScores=origins;
         }
         if(['cruise','fast','slow'].includes(saved.pace))pace=saved.pace;
         showTerrain=saved.terrainTab===true;
         if(['auto','landscape','approach','close','transfer'].includes(saved.inspectMoment))inspectMoment=saved.inspectMoment;
       }
     }
   }catch{} // Ignore an incompatible entry from an earlier editor.
   requestAnimationFrame(()=>{
     $('pace').value=pace;$('inspectMoment').value=inspectMoment;
     if(showTerrain)$('worldTab').click();else refresh();
   });
 });
 refresh();
}
function download(data,ext,type){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type}));a.download=project.title+ext;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);
 status('Requested '+a.download+'. Save JSON if you plan to make changes.');
}
function refresh(clear=false){
 $('name').value=project.title;$('label').value=route().name;
 refreshMission();
 $('route').replaceChildren(...project.routes.map((r,i)=>new Option((i+1)+' · '+r.name,i)));
 $('route').value=index;$('sky').value=route().light;$('speed').value=route().speed;
 $('tune').value=typeof route().music==='object'?'':route().music??'auto';
 $('rings').replaceChildren(...targets().map((g,i)=>{
   const b=document.createElement('button');b.textContent=isRescue(project)?(Math.floor(i/2)+1)+(i%2?' · A':' · B'):i+1;b.setAttribute('aria-label',targetLabel(i));b.setAttribute('aria-pressed',i===selected);
   b.onclick=()=>{selected=i;refresh();$('rings').children[selected].focus({preventScroll:true})};
   return b;
 }));
 $('heading').textContent=isRescue(project)?'Pilot '+(Math.floor(selected/2)+1)+' of '+route().rescues.length+' · '+(selected%2?'drop-off · A':'pickup · B'):targetLabel()+' of '+targets().length;
 $('cutRoute').disabled=project.routes.length<=1;$('addRoute').disabled=project.routes.length>=6;
 $('erase').disabled=targets().length<=(isRescue(project)?4:3);$('insert').disabled=targets().length>=28;
 $('undo').disabled=!changes.length;
 drawLandscape();
 updateAxes();reshoot(clear);
}
function stopFlight(){
 ++run;clearTimeout(delayed);playing=false;$('fly').textContent='Watch route';
 $('verify').disabled=false;
}
function reshoot(clear){
 stopFlight();
 $('saveFrame').disabled=true;
 if(clear){$('log').replaceChildren();status('')}
 stats(terrainTab && route().world ? 'Drawing the approach…' : 'Rendering '+targetLabel().toLowerCase()+'…');
 delayed=setTimeout(()=>demo('frame'),100);
}
const nextFrame=()=>new Promise(r=>requestAnimationFrame(r));
async function demo(mode){
 stopFlight();
 const id=run,pace=$('pace').value,watch=mode==='watch',test=mode==='verify';
 const inspect=$('inspectMoment').value;
 $('saveFrame').disabled=true;
 try{
   if(project.routes.some(r=>r.world)){
      await landscape.prepare(base,project.routes,()=>id===run);
      if(id!==run)return;
   }
   const rom=assemble(project),ctx=$('native').getContext('2d'),image=ctx.createImageData(160,144);
   if(test){$('log').replaceChildren();$('verify').disabled=true}
   if(watch||test){playing=true;$('fly').textContent='Stop'}
   const chosen=test?project.routes.map((_,i)=>i):[index];
   let passed=0;
   for(const which of chosen){
     const system=await window.testPilot(rom);
     if(run!==id)return;
     launchTrial(system,which);
     const read=system.flight;
     const reached=inspectionMoment(inspect,selected,project.routes[which].hover,terrainTab);
     let t=performance.now(),clock=t,frames=0,prev=0,count=0,tries=0;
     const misses=[],paint=()=>{
       image.data.set(system.frame);ctx.putImageData(image,0,0);
       if(terrainTab)$('smallFlight').getContext('2d').putImageData(image,0,0);
     };
     while(read(0)===1){
       if(mode==='frame'&&reached(read)){
          paint();
          const caption=inspect==='auto'?'Approaching':{landscape:'Landscape view of',approach:'Approaching',close:'Close view of',transfer:'Mid-transfer at'}[inspect];
          stats(caption+' '+targetLabel().toLowerCase()+(isRescue(project)?'':' · '+pace)+' · '+route().name);
          $('native').dataset.capture=project.title+' - '+route().name+' - '+(selected+1)+' - '+inspect;
          $('native').dataset.inspection=JSON.stringify({route:which,target:selected,moment:inspect,phase:read(3),frame:frames});
          $('saveFrame').disabled=false;return;
       }
       if(mode==='frame'&&read(4)>selected){paint();stats('The test pilot passed '+targetLabel().toLowerCase()+' without reaching this moment. Watch the route or choose an earlier view.');return;}
       system.step(pilot(read,pace,isRescue(project)));frames++;
       if(isRescue(project)&&read(9)>tries){if(!misses.includes(read(4)+1))misses.push(read(4)+1);tries=read(9)}
       if(read(4)>prev){if(!isRescue(project)&&read(5)===count)misses.push(prev+1);prev=read(4);count=read(5)}
       if(frames>16000)throw Error('Flight took too long. Stop and try another pace.');
       if(watch)clock+=1000*70224/4194304;
       const now=performance.now();
       if(now-t>=16||(watch&&clock>now)){
         paint();
         stats(project.routes[which].name+' · '+(isRescue(project)?Math.floor(count/2)+' pilots safe':count+' hits')+' · '+prev+' of '+read(14)+(isRescue(project)?' targets':' rings'));
         do{await nextFrame();if(id!==run)return;t=performance.now()}while(watch&&t<clock);
         if(clock<t-100)clock=t;
       }
     }
     for(let j=0;j<12;j++)system.step(0);
     paint();
     if(read(0)===3)passed++;
     const text=project.routes[which].name+' · '+(isRescue(project)?Math.floor(read(5)/2):read(5))+' / '+(isRescue(project)?read(14)/2:read(14))+(isRescue(project)?' pilots rescued':' hits')+(misses.length?' · missed '+misses.map(i=>isRescue(project)?targetLabel(i-1):i).join(', '):read(0)===3?' · clean run':' · route failed');
     stats(text);
     if(test){
       const row=document.createElement('button');row.textContent=text;
       if(misses.length||read(0)!==3)row.className='warn';
       row.onclick=()=>{index=which;selected=misses.length?misses[0]-1:0;refresh()};
       $('log').append(row);
     }
   }
   if(test)stats(passed+' of '+chosen.length+' routes cleared'+(isRescue(project)?'':' at '+pace)+($('log').querySelector('.warn')?'. Tap a missed route to see where.':'. Tap a result to edit its route.'));
 }catch(e){if(id===run)stats('Could not run this flight. '+e.message)}
 finally{if(id===run)stopFlight()}
}
if(typeof document!=='undefined') setup();
