const copy=o=>JSON.parse(JSON.stringify(o));
let project=copy(config.source),index=0,selected=0,run=0,delayed=0,playing=false;
const changes=[],base=Uint8Array.from(atob(config.rom),c=>c.charCodeAt(0)),enc=new TextEncoder();
const route=()=>project.routes[index],gate=()=>route().gates[selected];
const status=text=>$('message').textContent=text;
const stats=text=>$('stats').textContent=text;
function check(p){
 const fields=(o,keys)=>{if(!o||typeof o!=='object'||Array.isArray(o)||Object.keys(o).some(k=>!keys.includes(k)))throw Error('Unknown project field.')};
 const range=(n,a,b)=>{if(!Number.isInteger(n)||n<a||n>b)throw Error('Expected a number from '+a+' to '+b+'.')};
 const valid=(s,max)=>{if(typeof s!=='string'||s.trim()!==s||!/^[A-Z0-9 ]+$/.test(s)||s.length>max)throw Error('Use 1–'+max+' letters, digits or spaces.')};
 fields(p,['title','routes']);valid(p.title,15);
 if(!Array.isArray(p.routes))throw Error('Choose a Flightway project.');
 range(p.routes.length,1,6);
 for(const r of p.routes){
  fields(r,['name','light','need','speed','radius','gates','music','world']);valid(r.name,14);
  if(!config.lights.includes(r.light)||!Array.isArray(r.gates))throw Error('Check the sky and ring list.');
  range(r.gates.length,3,28);range(r.need,1,r.gates.length);range(r.speed,3,5);range(r.radius,10,16);
  for(const g of r.gates){
    fields(g,['x','height','bend']);range(g.x,-44,44);range(g.height,10,46);range(g.bend,-16,16);
  }
  if("world" in r)landscape.validate(r.world);
  if(mix(r).length!==128)throw Error('Invalid score.');
 }
}
function assemble(p){
 check(p);
 let rom=base.slice();
 for(const at of [308,0x4000]){
   rom.fill(0,at,at+15);rom.set(enc.encode(p.title),at);
 }
 rom[0x4010]=p.routes.length;rom.fill(255,0x4100,0x4700);
 p.routes.forEach((r,i)=>{
   const a=0x4100+256*i;
   rom.fill(0,a,a+256);
   rom.set(enc.encode(r.name),a);
   rom.set([r.gates.length,r.need,r.speed,config.lights.indexOf(r.light),r.radius],a+16);
   r.gates.forEach((g,j)=>rom.set([g.x,g.height,g.bend],a+32+3*j));
   rom.set(mix(r),a+128);
 });
 rom=landscape.pack(rom,p.routes);
 let h=-25;for(let i=308;i<333;i++)h-=rom[i];
 rom[333]=h;rom[334]=rom[335]=0;
 let sum=0;for(const b of rom)sum+=b;
 rom[334]=sum>>8;rom[335]=sum;
 return rom;
}
function remember(){
 changes.push([copy(project),index,selected]);if(changes.length>64)changes.shift();
 $('undo').disabled=false;
}
function edit(fn){
 remember();
 try{fn();check(project);refresh(true)}
 catch(e){[project,index,selected]=changes.pop();refresh();status(e.message)}
}
function ringPoint(i){
 const {x,height}=route().gates[i],canvas=$('plan');
 return [canvas.width/2+x*7,canvas.height/2-(height-28)*8];
}
function plot(){
 const canvas=$('plan'),g=canvas.getContext('2d'),w=canvas.width,h=canvas.height;
 const path=route().gates,point=ringPoint;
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
   g.beginPath();g.arc(u,v,22,0,7);g.fill();
   g.fillStyle='white';g.font='bold 25px monospace';g.textAlign='center';g.fillText(i+1,u,v+8);
 }
 g.lineWidth=5;g.strokeStyle='#ab3218';g.beginPath();g.arc(x,y,30,0,7);g.stroke();
}
const fields=[['x','Across',-44,44],['height','Altitude',10,46],['bend','Bank',-16,16],['radius','Ring width',10,16],['need','Rings needed',1,28]];
function object(k){return ['radius','need'].includes(k)?route():gate()}
function updateAxes(){
 for(const [k,label] of fields){
   if(k==='need')$(k).max=route().gates.length;
   $(k).value=object(k)[k];$(k+'Val').textContent=label+' · '+object(k)[k];
 }
 plot();
}
function setup(){
 setupLandscapes();
 for(const [k,title,min,max] of fields){
   const label=document.createElement('label'),slider=document.createElement('input'),val=document.createElement('span');
   val.id=k+'Val';slider.type='range';slider.id=k;slider.min=min;slider.max=max;
   label.append(val,slider);$('axes').append(label);
   let changed=false;
   slider.oninput=()=>{
     if(!changed)remember();
     changed=true;object(k)[k]=+slider.value;updateAxes();reshoot(true);
   };
   slider.onchange=()=>{changed=false};
 }
 const chart=$('plan');
 let drag=null;
 function cursor(e){
   const r=chart.getBoundingClientRect();
   return [(e.clientX-r.left)*chart.width/r.width,(e.clientY-r.top)*chart.height/r.height];
 }
 function place(e){
   if(!drag||drag.pointer!==e.pointerId||drag.target!==gate())return;
   const [u,v]=cursor(e);
   const x=Math.max(-44,Math.min(44,Math.round((u-drag.dx-chart.width/2)/7)));
   const height=Math.max(10,Math.min(46,28-Math.round((v-drag.dy-chart.height/2)/8)));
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
     if(!route().gates[i])continue;
     const [x,y]=ringPoint(i),distance=Math.hypot(u-x,v-y);
     if(distance<best&&distance<=(i===selected?33:26)){
       hit=i;dx=u-x;dy=v-y;best=distance;
     }
   }
   if(hit!==-1&&hit!==selected){selected=hit;refresh()}
   drag={pointer:e.pointerId,target:gate(),dx,dy,changed:false};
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
   if(k==='['||k===']'){selected=Math.max(0,Math.min(route().gates.length-1,selected+(k==='['?-1:1)));refresh();return}
   edit(()=>{if(k==='ArrowUp')g.height++;if(k==='ArrowDown')g.height--;if(k==='ArrowLeft')g.x--;if(k==='ArrowRight')g.x++});
 };
 $('route').onchange=()=>{index=+$('route').value;selected=0;refresh()};
 $('addRoute').onclick=()=>edit(()=>{
   const r=copy(route());project.routes.push(r);index=project.routes.length-1;r.name='ROUTE '+(index+1);selected=0;
 });
 $('cutRoute').onclick=()=>edit(()=>{project.routes.splice(index,1);index=Math.min(index,project.routes.length-1);selected=0});
 $('erase').onclick=()=>edit(()=>{
   const r=route();r.gates.splice(selected,1);r.need=Math.min(r.need,r.gates.length);selected=Math.min(selected,r.gates.length-1);
 });
 $('insert').onclick=()=>edit(()=>{
   const r=route(),from=gate(),to=r.gates[selected+1]||{x:0,height:28,bend:0},g={};
   for(const k of ['x','height','bend'])g[k]=Math.round((from[k]+to[k])/2);
   r.gates.splice(++selected,0,g);
 });
 $('shuffle').onclick=()=>edit(()=>{
   let x=0,y=28;
   for(const [i,g] of route().gates.entries()){
     const next=(n,step,lo,hi)=>Math.max(lo,Math.min(hi,n+Math.floor(Math.random()*(2*step+1))-step));
     g.x=x=next(x,i?34:14,-40,40);g.height=y=next(y,18,12,44);g.bend=next(0,15,-16,16);
   }
 });
 $('name').onchange=e=>edit(()=>project.title=e.target.value.trim().toUpperCase());
 $('label').onchange=e=>edit(()=>route().name=e.target.value.trim().toUpperCase());
 $('sky').onchange=e=>edit(()=>route().light=e.target.value);
 $('speed').onchange=e=>edit(()=>route().speed=+e.target.value);
 $('pace').onchange=()=>reshoot(true);
 for(const tune of ['','auto',...Object.keys(config.voices.music),'effects','off'])$('tune').add(new Option(tune?tune[0].toUpperCase()+tune.slice(1):'Original',tune));
 $('tune').onchange=e=>edit(()=>route().music=e.target.value||copy(config.source.routes[index%config.source.routes.length].music??'auto'));
 $('undo').onclick=()=>{if(changes.length){[project,index,selected]=changes.pop();refresh(true);status('Last change undone.')}};
 $('verify').onclick=()=>demo('verify');
 $('fly').onclick=()=>{if(!playing)demo('watch');else{stopFlight();stats('Stopped. Choose a ring or test the route again.')}};
 $('saveProject').onclick=()=>download(JSON.stringify(project,null,2)+'\n','.json','application/json');
 $('export').onclick=()=>download(assemble(project),'.gbc','application/octet-stream');
 $('loadProject').onclick=()=>$('import').click();
 $('import').onchange=async()=>{
   try{
    const f=$('import').files[0];if(!f)return;
    if(f.size>262144)throw Error('Choose a smaller Flightway project.');
    const p=JSON.parse(await f.text());check(p);
    edit(()=>{project=p;index=selected=0});status('Project opened.');
   }catch(err){status(err.message)}finally{$('import').value=''}
 };
 // A file:// history traversal can restore individual controls over a
 // newly loaded project. Keep the model and selection with this entry.
 // WebKit has left this history entry by pagehide. No dialog is requested.
 window.addEventListener('beforeunload',()=>{
   if(document.activeElement?.matches('input'))document.activeElement.blur();
   try{
     history.replaceState({flight:{project,index,selected,terrainTab,pace:$('pace').value}},'');
   }catch{} // The controls are repainted even if history storage is blocked.
 });
 window.addEventListener('pageshow',event=>{
   if(event.persisted)return; // The live editor and its undo stack survived.
   let pace='cruise',showTerrain=false;
   try{
     const saved=history.state?.flight;
     if(saved){
       check(saved.project);
       if(Number.isInteger(saved.index)&&Number.isInteger(saved.selected)&&
          saved.project.routes[saved.index]?.gates[saved.selected]){
         project=copy(saved.project);index=saved.index;selected=saved.selected;
         if(['cruise','fast','slow'].includes(saved.pace))pace=saved.pace;
         showTerrain=saved.terrainTab===true;
       }
     }
   }catch{} // Ignore an incompatible entry from an earlier editor.
   requestAnimationFrame(()=>{
     $('pace').value=pace;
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
 $('route').replaceChildren(...project.routes.map((r,i)=>new Option((i+1)+' · '+r.name,i)));
 $('route').value=index;$('sky').value=route().light;$('speed').value=route().speed;
 $('tune').value=typeof route().music==='object'?'':route().music??'auto';
 $('rings').replaceChildren(...route().gates.map((g,i)=>{
   const b=document.createElement('button');b.textContent=i+1;b.setAttribute('aria-pressed',i===selected);
   b.onclick=()=>{selected=i;refresh();$('rings').children[selected].focus({preventScroll:true})};
   return b;
 }));
 $('heading').textContent='Ring '+(selected+1)+' of '+route().gates.length;
 $('cutRoute').disabled=project.routes.length<=1;$('addRoute').disabled=project.routes.length>=6;
 $('erase').disabled=route().gates.length<=3;$('insert').disabled=route().gates.length>=28;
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
 if(clear){$('log').replaceChildren();status('')}
 stats(terrainTab && route().world ? 'Drawing the approach…' : 'Rendering ring '+(selected+1)+'…');
 delayed=setTimeout(()=>demo('frame'),100);
}
const nextFrame=()=>new Promise(r=>requestAnimationFrame(r));
async function demo(mode){
 stopFlight();
 const id=run,pace=$('pace').value,watch=mode==='watch',test=mode==='verify';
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
     let t=performance.now(),clock=t,frames=0,prev=0,count=0;
     const misses=[],paint=()=>{
       image.data.set(system.frame);ctx.putImageData(image,0,0);
       if(terrainTab)$('smallFlight').getContext('2d').putImageData(image,0,0);
     };
     while(read(0)===1){
       if(mode==='frame'&&read(4)===selected&&read(3)>=(terrainTab?86:166)){
          paint();stats('Approaching ring '+(selected+1)+' · '+pace+' · '+route().name);return;
       }
       system.step(pilot(read,pace));frames++;
       if(read(4)>prev){if(read(5)===count)misses.push(prev+1);prev=read(4);count=read(5)}
       if(frames>16000)throw Error('Flight took too long. Stop and try another pace.');
       if(watch)clock+=1000*70224/4194304;
       const now=performance.now();
       if(now-t>=16||(watch&&clock>now)){
         paint();
         stats(project.routes[which].name+' · '+count+' hits · '+prev+' of '+read(14)+' rings');
         do{await nextFrame();if(id!==run)return;t=performance.now()}while(watch&&t<clock);
         if(clock<t-100)clock=t;
       }
     }
     for(let j=0;j<12;j++)system.step(0);
     paint();
     if(read(0)===3)passed++;
     const text=project.routes[which].name+' · '+read(5)+' / '+read(14)+' hits'+(misses.length?' · missed '+misses.join(', '):' · clean run');
     stats(text);
     if(test){
       const row=document.createElement('button');row.textContent=text;
       if(misses.length)row.className='warn';
       row.onclick=()=>{index=which;selected=misses.length?misses[0]-1:0;refresh()};
       $('log').append(row);
     }
   }
   if(test)stats(passed+' of '+chosen.length+' routes cleared at '+pace+($('log').querySelector('.warn')?'. Tap a missed route to see where.':'. Tap a result to edit its route.'));
 }catch(e){if(id===run)stats('Could not run this flight. '+e.message)}
 finally{if(id===run)stopFlight()}
}
if(typeof document!=='undefined') setup();
