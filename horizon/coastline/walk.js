// Match orbit128/world.py's shortest walk and islands.itinerary. A node
// stores the location, three keys (bits 0–2) and a carried key (bit 3).
const rules=['gather','sequence','ferry'];
const steps=[1,15,-1,-15];
function plan(w){
 const cells=w.map.join(''),height=[...w.heights.join('')].map(Number);
 const keys=Array.from(cells,(v,i)=>v==='*'?i:-1).filter(n=>n>=0);
 const home=cells.indexOf('@'),gate=cells.indexOf('>');
 const open=(a,b)=>'.=+@*>'.includes(cells[b])&&Math.abs(height[a]-height[b])<=1;
 const queue=[home],prev=new Map([[home,null]]);
 for(let i=0;i<queue.length;i++){
   let state=queue[i],at=state%225,bag=Math.floor(state/225),held=bag&7;
   if(at===gate&&held===7){
     const path=[],found=[];
     for(;state!==null;state=prev.get(state)){
       path.push(state%225);found.push(Math.floor(state/225)&7);
     }
     path.reverse();found.reverse();
     const goals=path.filter((_,i)=>i&&found[i]!==found[i-1]);
     goals.push(gate);
     if(path.length>255)throw Error('The walk is too long for a medal. Bring the keys closer.');
     return {path,found,goals,home,gate,hints:goals.map(directions),keys};
   }
   for(const d of steps){
     const n=at+d;
     if(!open(at,n))continue;
     const k=keys.indexOf(n);
     let flags=n===gate?held:bag;
     if(k>=0&&!(flags&8)&&!(held&(1<<k))&&(w.rule!=='sequence'||held===(1<<k)-1)){
       flags|=(1<<k)|(w.rule==='ferry'?8:0);
     }
     const next=n+225*flags;
     if(!prev.has(next)){prev.set(next,state);queue.push(next)}
   }
 }
 throw Error('Move the pieces closer to a connected trail.');
 function directions(goal){
   const visited=new Set([goal]),todo=[goal],h=new Uint8Array(57);
   for(let j=0;j<todo.length;j++)for(let k=0;k<4;k++){
     const a=todo[j],b=a-steps[k];
     if(!open(a,b)||visited.has(b))continue;
     h[b>>2]|=k<<((b%4)*2);todo.push(b);visited.add(b);
   }
   for(let i=0;i<225;i++)if(!visited.has(i)||i===goal)h[i>>2]|=3<<((i%4)*2);
   return h;
 }
}
function canonical(x){
 if(Array.isArray(x))return '['+x.map(canonical).join(',')+']';
 if(x!==null&&typeof x==='object')return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';
 return JSON.stringify(x);
}
async function makeRom(source,levels){
 const count=levels.length,info=kit.profiles[count];
 const rom=count===5?source.slice():await cartridgeBase(count),enc=new TextEncoder();
 await installMovie(rom,levels[0],count);
 function text(at,len,s){rom.fill(0,at,at+len);rom.set(enc.encode(s.slice(0,len)),at)}
 for(const [i,w] of levels.entries()){
   const {path,goals,home,hints}=plan(w);
   const p=rom.length-3*16384+i*2048;
   rom[p+9]=rules.indexOf(w.rule);rom[p+13]=home;
   text(p+16,17,w.title);
   text(info.atlas+17*i,17,w.title);
   rom.set(goals.slice(0,3),p+33);
   hints.forEach((h,j)=>rom.set(h,p+263+57*j));
   rom[p+1235]=path.length-1;
   const cells=w.map.join('');
   text(p+1570,225,cells);
   for(let k=0;k<225;k++){
      if(cells[k]==='*')rom[p+992+k]=1;
      else if(kit.maps[i].map.join('')[k]==='*')rom[p+992+k]=2;
   }
   if(i===0)rom.set(rom.subarray(p+992,p+1217),info.opening);
   const id=new Uint8Array(await crypto.subtle.digest('SHA-256',enc.encode(w.title)))[0];
   rom.set(sound.track(w,i,id),info.sounds+128*i);
   const sky=Uint8Array.from(atob(kit.sky),ch=>ch.charCodeAt(0));
   // Flight inherits silence and effects settings even with its own theme.
   let flight=sky.slice(id*128,id*128+128);
   if(w.music==='off')flight.fill(0);
   else if(w.music==='effects'){flight.set(kit.audio.music.thermals);flight[0]=2}
   else if(w.music?.sfx===false)flight[0]=1;
   rom.set(flight,info.sounds+128*(10+i));
   for(const [page,lines] of [[0,w.story.intro],[6,w.story.ending[0]]]){
     lines.forEach((s,k)=>text(p+613+page*42+k*21,21,s));
   }
 }
 text(info.art,256,levels[0].art.hero.join(''));
 text(info.art+256,64,levels[0].art.item.join(''));
 const identity=levels.map(w=>canonical({...w,music:'off'})).join('');
 const digest=await crypto.subtle.digest('SHA-256',enc.encode(identity));
 rom.set(new Uint8Array(digest,0,8),info.save);
 text(308,15,levels[0].title);
 let h=-25;
 for(let i=308;i<333;i++)h-=rom[i];
 rom[333]=h;rom[334]=rom[335]=0;
 let sum=0;for(const b of rom)sum+=b;
 rom[334]=sum>>>8;rom[335]=sum;
 return rom;
}
