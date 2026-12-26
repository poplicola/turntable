'use strict';
const $=id=>document.getElementById(id),encoder=new TextEncoder(),count=kit.titles.length;
let story=structuredClone(kit.spec),titles=kit.titles.slice(),index=0,partner=0,chosen=null,busy=false;
const ignoreCase=s=>s.toUpperCase().trim();
const label=n=>(n?'B':'A')+' · '+story.partners[n];
const decode=x=>Uint8Array.from(atob(x),c=>c.charCodeAt(0));
function text(message,bad=false){$('msg').textContent=message;$('msg').className=bad?'bad':''}
function pack(){
 const b=new Uint8Array(kit.length);
 let i=0;
 const put=x=>{b[i++]=x};
 function words(w,n,where){
   if(typeof w!=='string'||w.trim()!==w||!/^[A-Z1-5 ]+$/.test(w)||w.length>n)throw Error(where+' needs 1–'+n+' letters, spaces or digits 1–5.');
   b.set(encoder.encode(w),i);i+=n+1;
 }
 function page(row,where){
   if(!Array.isArray(row)||row.length!==2)throw Error('Please check the lines for '+where);
   row.forEach(v=>words(v,20,where));
 }
 const pair=v=>Array.isArray(v)&&v.length===2;
 if(!pair(story.routes)||!pair(story.partners)||!Array.isArray(story.stops)||story.stops.length!==count||titles.length!==count)throw Error('Choose a matching campaign.');
 put(1);
 for(const order of story.routes){
   if(!Array.isArray(order)||order.length!==count||order[0]!==1||order.at(-1)!==count||order.some(v=>!Number.isInteger(v)||v<1||v>count)||new Set(order).size!==count)throw Error('Visit each island once, from 1 to '+count+'.');
   b.set(order.map(v=>v-1),i);i+=5;
 }
 for(const name of story.partners)words(name,8,'Guide');
 if(story.partners[0]===story.partners[1])throw Error('Give your guides different names.');
 page(story.hook,'Opening');
 const gifts=new Set();
 for(let k=0;k<count;k++){
   const stop=story.stops[k],where='Island '+(k+1);
   words(stop.npc,8,where+' resident');words(stop.gift,9,where+' gift');words(titles[k],16,where+' name');
   if(gifts.has(stop.gift))throw Error(where+' needs a different gift.');
   gifts.add(stop.gift);
   const foe=kit.enemies.indexOf(stop.enemy),actor=kit.actors.indexOf(stop.actor);
   if(foe<0||actor<0||foe&&!kit.allowed[k])throw Error('Check characters on '+where);
   put(foe);put(actor);
   for(const part of ['talk','thanks']){
     if(!pair(stop[part]))throw Error('Choose two conversations.');
     for(const lines of stop[part])page(lines,where+' '+part);
   }
 }
 return b;
}
function maps(){
 const result=structuredClone(kit.docs);
 titles.forEach((name,i)=>result[(i+1)+'.json'].title=name);
 result['quest/story.json']=story;
 return {format:'Turntable Story 1',maps:result};
}
async function makeROM(){
 const book=pack(),names=titles.slice();
 const stream=new Blob([decode(kit.rom)]).stream().pipeThrough(new DecompressionStream('gzip'));
 const rom=new Uint8Array(await new Response(stream).arrayBuffer());
 let stamp=kit.stamp;
 rom.set(book,kit.start);
 for(let i=0;i<names.length;i++){
   const s=encoder.encode(names[i]);
   stamp=stamp.replace('__NAME'+i+'__',names[i]);
   for(const pointer of [kit.record+i*2048,kit.atlas+i*17]){
      rom.fill(0,pointer,pointer+17);rom.set(s,pointer);
   }
   const variant=new Uint8Array(await crypto.subtle.digest('SHA-256',s))[0];
   for(const track of [i,10+i]){
     const buffer=decode(kit.tracks[track]);
     rom.set(buffer.subarray(variant*128,(variant+1)*128),kit.tunes+track*128);
   }
 }
 rom.fill(0,308,323);rom.set(encoder.encode(names[0]).slice(0,15),308);
 const id=await crypto.subtle.digest('SHA-256',await new Blob([stamp,book]).arrayBuffer());
 rom.set(new Uint8Array(id,0,8),kit.save);
 let hc=0;for(let i=308;i<333;i++)hc-=rom[i]+1;rom[333]=hc;
 rom[334]=rom[335]=0;
 let sum=0;for(const v of rom)sum+=v;rom[334]=sum>>8;rom[335]=sum;
 return rom;
}
function art(canvas,key){
 const c=canvas.getContext('2d');c.clearRect(0,0,16,16);
 (kit.art[key]||[]).forEach((row,y)=>Array.from(row).forEach((ch,x)=>{
  if(ch!=='.'){c.fillStyle=({'#':'#080f24','o':'#ff7355','+':'#ffe3aa','x':'#8ee5db'})[ch]||'#84e3b6';c.fillRect(x,y,1,1)}
 }));
}
function preview(){
 let ok=true;
 try{pack();text('Ready to play · '+count+' islands · Guide '+(partner?'B':'A')+' visits this island '+['first','second','third','fourth','last'][story.routes[partner].indexOf(index+1)]+'.')}
 catch(e){text(e.message,true);ok=false}
 for(const k of ['save','saveRom','launchROM'])if($(k))$(k).disabled=!ok||busy;
 const stop=story.stops[index];art($('face'),stop.actor);art($('foe'),stop.enemy);
 const g=$('speech').getContext('2d');
 g.fillStyle='#101729';g.fillRect(0,0,320,140);g.imageSmoothingEnabled=false;
 g.drawImage($('face'),14,10,48,48);g.font='bold 16px monospace';g.fillStyle='#ffcb74';g.fillText(stop.npc,76,27);
 g.fillStyle='#94ead5';g.fillText(label(partner),76,49);
 g.fillStyle='#fff6df';g.font='bold 20px monospace';
 stop.talk[partner].forEach((v,j)=>g.fillText(v,18,88+j*25));
 $('changes').textContent='Next gift · '+stop.gift+'   /   Route '+story.routes[partner].join(' → ');
 Array.from($('partners').children).forEach((b,i)=>b.textContent=label(i));
 Array.from($('islands').children).forEach((b,i)=>b.textContent=(i+1)+' · '+titles[i].trim().replace(/^THE +/i,'').split(' ')[0]);
}
function field(parent,title,obj,key,n,id){
 const label=document.createElement('label'),input=document.createElement('input');
 label.textContent=title;input.maxLength=n;input.value=obj[key];input.id=id;input.autocomplete='off';input.spellcheck=false;
 input.oninput=()=>{obj[key]=ignoreCase(input.value);preview()};
 input.onblur=()=>input.value=obj[key];
 label.append(input);$(parent).append(label);
}
function button(parent,name,fn,active=false,disabled=false){
 const b=document.createElement('button');b.textContent=name;b.onclick=fn;
 b.setAttribute('aria-pressed',String(active));b.disabled=disabled;parent.append(b);
}
function render(){
 for(const id of ['name','people','lines','orders','partners','names','hook','islands'])$(id).replaceChildren();
 const stop=story.stops[index];$('chapter').textContent='Island '+(index+1)+' of '+count+' · '+kit.stage[index]+' moves';
 titles.forEach((name,i)=>button($('islands'),name,()=>{index=i;render()},i===index));
 field('name','Island name'+(!index?' and game title':''),titles,index,16,'islandTitle');
 field('people','Resident',stop,'npc',8,'npc');field('people','Gift',stop,'gift',9,'gift');
 for(const key of ['actor','enemy']){
   const sel=$(key);sel.replaceChildren();
   for(const opt of key==='actor'?kit.actors:kit.enemies)sel.add(new Option(opt[0].toUpperCase()+opt.slice(1),opt));
   sel.value=stop[key];sel.disabled=key==='enemy'&&!kit.allowed[index];sel.onchange=()=>{stop[key]=sel.value;preview()};
 }
 for(const j of [0,1]){
   field('hook','Opening line '+(j+1),story.hook,j,20,'hook'+j);
   field('names','Guide '+(j?'B':'A'),story.partners,j,8,'guide'+j);
   const row=document.createElement('div');row.className='steps';
   const name=document.createElement('b');name.textContent=j?'B':'A';row.append(name);$('orders').append(row);
   const r=story.routes[j];
   r.forEach((k,i)=>button(row,k,()=>{
     if(chosen?.j===j){const other=chosen.i;[r[i],r[other]]=[r[other],r[i]];chosen=null}
     else chosen={j,i};
     render();
   },chosen?.j===j&&chosen.i===i,i===0||i===count-1||count<4));
   button($('partners'),label(j),()=>{partner=j;render()},partner===j);
 }
 for(const part of ['talk','thanks']){
   const div=document.createElement('div');div.className='grid';div.id=part;$('lines').append(div);
   for(let i=0;i<2;i++)field(part,(part==='talk'?'Meeting':'After the mission')+' · '+(i+1),stop[part][partner],i,20,part+i);
 }
 preview();
}
function saveFile(data,suffix){
 const url=URL.createObjectURL(new Blob([data]));const a=document.createElement('a');a.href=url;a.download=titles[0]+suffix;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000);
}
$('save').onclick=()=>saveFile(JSON.stringify(maps(),null,2)+String.fromCharCode(10),'.json');
$('saveRom').onclick=async()=>{
 busy=true;preview();
 try{saveFile(await makeROM(),'.gbc')}catch(e){text(e.message,true);return}
 finally{busy=false;for(const id of ['save','saveRom','launchROM'])$(id).disabled=false}
};
$('reset').onclick=()=>{
 if(!confirm('Restore the original story and discard unsaved changes?'))return;
 story=structuredClone(kit.spec);titles=kit.titles.slice();chosen=null;render();
};
$('open').onclick=()=>$('file').click();
$('file').onchange=async e=>{
 const f=e.target.files[0];e.target.value='';if(!f)return;
 const before=story,old=titles;
 try{
  if(f.size>1048576)throw Error('Choose a smaller project');
  const doc=JSON.parse(await f.text());
  if(doc.format!=='Turntable Story 1')throw Error('Choose a Storybook project.');
  story=doc.maps['quest/story.json'];titles=old.map((_,i)=>doc.maps[(i+1)+'.json'].title);
  pack();
  function fixed(obj){return JSON.stringify(obj,(_,v)=>v&&typeof v==='object'&&!Array.isArray(v)?Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]])):v)}
  if(fixed(doc.maps)!==fixed(maps().maps))throw Error('This story belongs to another set of maps. Open its original editor.');
  chosen=null;render();
 }catch(e){story=before;titles=old;text('Could not open. '+e.message,true)}
};
$('prev').onclick=()=>{index=(index+count-1)%count;render()};
$('next').onclick=()=>{index=(index+1)%count;render()};
render();
