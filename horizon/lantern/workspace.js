let game,original,ends={},signs,index=0,selected=-1,tool='move',proof,state,stepsTaken=0,animation=0,cover=false,voice,audioCtx;
const copy=x=>JSON.parse(JSON.stringify(x));
const stage=()=>game.nights[index];
const edits=[];
const notice=msg=>$('feedback').textContent=msg;
const describe=msg=>$('edit').textContent=msg;
function preserve(){
 if(edits.length>=48)edits.shift();
 edits.push([copy(game),index]);
}
function stopSound(){
 if(voice){voice.onended=null;voice.stop();voice=null}
 $('listen').textContent='Listen';
}
async function listen(){
 if(voice){stopSound();return}
 const level=stage();
 try{
   audioCtx??=new AudioContext();
   await audioCtx.resume();
   if(stage()!==level)return;
   const samples=audioKit.preview(audioKit.track(level),'field',false);
   const buf=audioCtx.createBuffer(1,samples.length,24000);buf.copyToChannel(samples,0);
   stopSound();voice=audioCtx.createBufferSource();voice.buffer=buf;voice.connect(audioCtx.destination);
   voice.onended=()=>{voice=null;$('listen').textContent='Listen'};
   voice.start();$('listen').textContent='Stop';
 }catch(err){notice('Could not start audio. '+err.message)}
}
function show(){
 const {m,p,d}=proof.decode(state);
 const count=proof.moths.filter(cell=>!(m&proof.bits[cell])).length;
 const target=proof.target(p,d,m);
 $('status').textContent=proof.won(state)?'Escaped in '+stepsTaken+' actions':count+' / '+proof.moths.length+' moths · '+['North','East','South','West'][d];
 $('call').textContent=!target?'A · Lamp':target&proof.goals?'A · Call':'A · Burn';
 $('tip').disabled=proof.won(state);
 $('cover').textContent=cover?'Back':'Show title';
 if(cover)paint(sign(view(indexAt(proof.initial)),game.title),state,0,true);
 else if(proof.won(state))paint(ends[stage().light],state,0,true);
 else paint(view(indexAt(state)),state,performance.now());
 drawChart();
}
function refresh(){
 cancelAnimationFrame(animation);animation=0;stopSound();selected=-1;cover=false;
 setFloor(game);proof=solve(stage());state=proof.initial;stepsTaken=0;
 $('title').value=game.title;$('name').value=stage().name;
 $('night').replaceChildren(...game.nights.map((w,i)=>new Option((i+1)+' · '+w.name,i)));
 $('night').selectedIndex=index;$('count').value=game.nights.length;
 $('light').value=stage().light;
 const music=stage().music;
 $('tune').value=typeof music==='string'?music:music===undefined?'auto':'';
 $('stats').textContent=proof.dist[state]+' actions · '+proof.states.toLocaleString('en-US')+' states';
 $('undo').disabled=!edits.length;
 show();
}
function act(id){
 if(!proof||animation||proof.won(state))return;
 cover=false;selected=-1;
 const next=proof.options(state)[id];
 if(next===undefined){
   show();$('status').textContent=id===1?'Face a moth or briar.':'Blocked. Try turning or using A.';return;
 }
 const path=sequence(state,id,next),start=performance.now();
 function frame(now){
   const i=Math.max(0,Math.floor((now-start)*.03));
   if(i>=path.length||matchMedia('(prefers-reduced-motion: reduce)').matches){
     animation=0;state=next;stepsTaken++;show();return;
   }
   paint(view(path[i]),state,now);animation=requestAnimationFrame(frame);
 }
 animation=requestAnimationFrame(frame);
}
function tile(rows,n){
 const [x,y]=kit.cells[n];return rows[y][x];
}
function put(rows,n,c){
 const [x,y]=kit.cells[n];rows[y]=rows[y].slice(0,x)+c+rows[y].slice(x+1);
}
function writeNight(next){
 try{solve(next);audioKit.track(next)}catch(e){describe(e.message);selected=-1;drawChart();return false}
 preserve();game.nights[index]=next;refresh();
 describe('Checked every reachable position. There is always a way out.');return true;
}
function edit(n){
 if(n<0)return;
 if(state!==proof.initial||animation||cover)refresh();
 const level=copy(stage()),rows=level.rows,here=tile(rows,n);
 if(tool==='move'&&selected<0){
   if(here==='.')return describe('Choose a piece to move first.');
   selected=n;drawChart();return describe('Choose an empty space. Select the same piece to cancel.');
 }
 if(tool==='move'&&selected===n){selected=-1;drawChart();return describe('Selection cleared.')}
 if(tool==='.'&&(here!=='M'&&here!=='!'))return describe('Erase works on moths and briars.');
 if(tool!=='.'&&here!=='.')return describe('Choose an empty space.');
 let piece=tool,from=selected;
 if(tool==='start'||tool==='O'){
   from=kit.cells.findIndex((_,i)=>(tool==='start'?headings:'O').includes(tile(rows,i)));
 }
 if(from>=0){piece=tile(rows,from);put(rows,from,'.')}
 put(rows,n,piece);
 writeNight(level);
}
function shuffle(){
 const level=copy(stage()),markers=kit.cells.map((_,i)=>tile(level.rows,i));
 for(let k=0;k<60;k++){
   for(let i=markers.length-1;i>0;i--){
     const j=Math.floor(Math.random()*(i+1));[markers[i],markers[j]]=[markers[j],markers[i]];
   }
   markers.forEach((v,i)=>put(level.rows,i,v));
   try{solve(level)}catch{continue}
   return writeNight(level);
 }
 describe('Could not find a safe layout. Your puzzle is unchanged.');
}
function nameOK(s){return typeof s==='string'&&s.trim()===s&&/^[A-Z0-9 ]{1,12}$/.test(s)}
function validProject(spec){
 if(!nameOK(spec.title)||!Array.isArray(spec.nights)||spec.nights.length<1||spec.nights.length>5)throw Error('Check the name and night count.');
 if(Object.keys(spec).some(k=>!['title','seed','nights'].includes(k))||
    spec.seed!==undefined&&typeof spec.seed!=='string'&&!Number.isSafeInteger(spec.seed))throw Error('Check the project settings.');
 for(const w of spec.nights){
   if(!nameOK(w.name)||!Object.hasOwn(lights,w.light)||Object.keys(w).some(k=>!['name','light','rows','music'].includes(k)))throw Error('Check each night name and light.');

 }
 assess(spec);return spec;
}
function save(data,name,type){
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data],{type}));a.download=name;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);notice('Requested '+name+'. Keep the JSON too if you want to edit again.');
}
function choose(button){
 for(const b of document.querySelectorAll('[data-tool]'))b.setAttribute('aria-pressed',b===button);
 selected=-1;tool=button.dataset.tool;drawChart();
 describe({move:'Select a piece, then a free space.',start:'Choose a free space for the player.',O:'Put the door at the end of a corridor. It stays locked until every moth is safe.',M:'Choose a free space. Moths and briars share six spaces.','!':'Choose a free space. Face the briar and press A to remove it.','.':'Choose a moth or briar to erase.'}[tool]);
}
async function init(){
 const controls=document.querySelectorAll('button, input, select');
 controls.forEach(b=>b.disabled=true);
 original=await unzip(kit.template);
 signs=await Promise.all(kit.signs.map(unzip));
 for(const k of Object.keys(kit.end))ends[k]=await unzip(kit.end[k]);
 await loadLens();setupBrushes();
 game=copy(kit.game);game.nights.length=kit.initialCount??3;
 for(let i=1;i<=5;i++)$('count').add(new Option(i,i));
 for(const k of Object.keys(lights))$('light').add(new Option(k.toUpperCase(),k));
 $('tune').add(new Option('Authored theme',''));
 for(const key of ['auto','effects','off'])$('tune').add(new Option(key==='effects'?'Effects only':key.toUpperCase(),key));
 for(const k of Object.keys(kit.sound.music))$('tune').add(new Option(k[0].toUpperCase()+k.slice(1),k));
 $('count').onchange=()=>{
   const n=+$('count').value;
   if(n<game.nights.length&&!confirm('Trim to '+n+' nights? Undo restores them.')){$('count').value=game.nights.length;return}
   preserve();
   while(n>game.nights.length){
     const source=kit.game.nights[game.nights.length]??game.nights.at(-1),w=copy(source);
     if(scenery(w.rows).join('')!==kit.background.join('')){
       const generated=hunt(w,kit.background,game.nights.length,randomizer(JSON.stringify(game)));
       w.rows=generated?generated.level.rows:stage().rows.slice();
     }
     game.nights.push(w);
   }
   game.nights.length=n;index=n-1;refresh();
 };
 for(const id of ['name','title'])$(id).onchange=()=>{
   const next=$(id).value.trim().toUpperCase();
   if(!nameOK(next)){refresh();notice('Previous name kept. Use letters A to Z, digits and spaces.');return}
   preserve();(id==='name'?stage():game)[id]=next;refresh();notice('Name updated.');
 };
 $('night').onchange=()=>{index=+$('night').value;refresh()};
 $('undo').onclick=()=>{if(edits.length){[game,index]=edits.pop();refresh();describe('Change undone.')}};
 $('again').onclick=()=>refresh();
 $('listen').onclick=listen;document.addEventListener('visibilitychange',()=>{if(document.hidden)stopSound()});
 $('light').onchange=()=>writeNight({...stage(),light:$('light').value});
 $('tune').onchange=()=>writeNight({...stage(),music:$('tune').value||copy(kit.game.nights[index]?.music??stage().music??"auto")});
 $('cover').onclick=()=>{if(!animation){cover=!cover;show()}};
 $('map').onclick=e=>{
   if(draft)return;
   const r=e.currentTarget.getBoundingClientRect(),x=Math.floor((e.clientX-r.left)*9/r.width),y=Math.floor((e.clientY-r.top)*9/r.height);
   edit(kit.cells.findIndex(([i,j])=>i===x&&j===y));
 };
 $('turn').onclick=()=>{
   const level=copy(stage()),p=proof.start;
   put(level.rows,p,headings[(proof.face+1)%4]);writeNight(level);
 };
 $('shuffle').onclick=shuffle;
 for(const b of document.querySelectorAll('[data-tool]'))b.onclick=()=>choose(b);
 for(const b of document.querySelectorAll('[data-id]'))b.onclick=()=>act(+b.dataset.id);
 $('tip').onclick=()=>act(proof.guide[state]);
 window.onkeydown=e=>{
   if(draft||$('building').open||e.altKey||e.metaKey||e.ctrlKey||['INPUT','SELECT'].includes(e.target.tagName))return;
   const id=['','a','arrowup','arrowleft','arrowright','arrowdown'].indexOf(e.key.toLowerCase());
   if(id>0){e.preventDefault();act(id)}
 };
 $('building').oncancel=e=>e.preventDefault();
 $('project').onclick=()=>save(JSON.stringify(game,null,2)+'\n',game.title+'.json','application/json');
 $('save').onclick=async()=>{
   try{
     const snapshot=copy(game);
     $('bar').value=0;$('progress').textContent='Checking every night…';
     $('building').showModal();
     save(await cartridge(snapshot,(done,total)=>{
       $('bar').max=total;$('bar').value=done;
       $('progress').textContent=done+' of '+total+' views';
     }),snapshot.title+'.gbc','application/octet-stream')}
   catch(e){notice('Could not export. '+e.message)}finally{$('building').close()}
 };
 $('open').onclick=()=>$('file').click();
 $('file').onchange=async()=>{
   try{
     const f=$('file').files[0];if(!f)return;
     if(f.size>131072)throw Error('Choose a project JSON file smaller than 128 KiB.');
     const data=validProject(JSON.parse(await f.text()));preserve();game=data;index=0;refresh();notice('Project opened.');
   }catch(e){notice(e.message)}finally{$('file').value=''}
 };
 controls.forEach(b=>b.disabled=false);
 refresh();choose(document.querySelector('[data-tool="move"]'));notice('Each night has a way out. Use Guide to follow one route.');
}
init().catch(e=>notice('Could not start Lantern. '+e.message));
