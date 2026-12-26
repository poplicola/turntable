// Movement state matches the cartridge. Every reachable state needs a way
// home, even after a detour, a backstep or a lantern call across a corridor.
const commands=kit.commands, headings=kit.headings;
function solve(level,floor=kit){
 const marks=floor.cells.map(([x,y])=>level.rows[y][x]);
 const list=chars=>marks.flatMap((c,i)=>chars.includes(c)?[i]:[]);
 const starts=list(headings),moths=list('M'),items=moths.concat(list('!')),gate=marks.indexOf('O');
 if(starts.length!==1||list('O').length!==1)throw Error('Choose a start and one door.');
 if(!moths.length)throw Error('Place at least one moth.');
 if(items.length>6)throw Error('Moths and briars share six spaces.');
 const goals=(1<<moths.length)-1,start=starts[0],face=headings.indexOf(marks[start]),all=(1<<items.length)-1;
 const bits=new Uint8Array(floor.cells.length);
 items.forEach((p,i)=>bits[p]=1<<i);
 const encode=(p,d,m)=>256*m+4*p+d;
 const decode=s=>({p:(s&255)>>2,d:s&3,m:s>>8});
 const initial=encode(start,face,all);
 const won=s=>((s&255)>>2)===gate&&!((s>>8)&goals);
 function target(p,d,m){
   for(let q=floor.adj[p][d];q!==255;q=floor.adj[q][d]){
     if(q===gate&&(m&goals))break;
     if(bits[q]&m)return bits[q];
   }
   return 0;
 }
 function options(s){
   if(won(s))return [];
   const {p,d,m}=decode(s),a=target(p,d,m);
   const neighbors=[];
   if(a)neighbors[1]=encode(p,d,m^a);
   for(const dir of [d,d^2]){
     const q=floor.adj[p][dir];
     if(q===255||(q===gate&&(m&goals))||(bits[q]&m&~goals))continue;
     neighbors[dir===d?2:5]=encode(q,d,m&~bits[q]);
   }
   neighbors[3]=encode(p,(d+3)%4,m);neighbors[4]=encode(p,(d+1)%4,m);
   return neighbors;
 }
 // Reverse breadth-first search from every valid exit state.
 const incoming=[],queue=[initial],out=[],victory=[];
 incoming[initial]=[];
 for(let j=0;j<queue.length;j++){
   const s=queue[j];
   if(won(s))victory.push(s);
   out[s]=options(s);
   out[s].forEach(n=>{
     if(!incoming[n]){incoming[n]=[];queue.push(n)}
     incoming[n].push(s);
   });
 }
 const dist=new Uint16Array(16384).fill(65535),guide=new Uint8Array(16384);
 victory.forEach(s=>dist[s]=0);
 for(let j=0;j<victory.length;j++){
   const s=victory[j];
   for(const n of incoming[s])if(dist[n]===65535){dist[n]=dist[s]+1;victory.push(n)}
 }
 if(dist[initial]===65535)throw Error('The locked door cuts off a moth. Try a dead end for the door.');
 if(victory.length!==queue.length)throw Error('A detour could trap the player. Move the door or a briar.');
 if(dist[initial]>255)throw Error('The route exceeds 255 moves.');
 for(const s of queue)if(dist[s])guide[s]=out[s].findIndex(n=>n!==undefined&&dist[n]+1===dist[s]);
 return {initial,start,face,all,goals,items,gate,bits,moths,decode,won,guide,options,target,dist,states:queue.length};
}
async function unzip(base64){
 const bytes=Uint8Array.from(atob(base64),c=>c.charCodeAt(0));
 const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new Uint8Array(await new Response(stream).arrayBuffer());
}
const pageAt=id=>kit.first+4096*id;
function indexAt(s){return (s&255)*kit.turn}
function sign(view,name){
 // Quantize only the top four tile rows. The lower eight retain the
 // texture, palette choices and visibility list of the opening view.
 const mask=signs[name.length-1].slice();
 for(let i=0;i<name.length;i++){
   const glyph=kit.letters[name[i]],left=81-6*name.length+12*i;
   for(let j=0;j<150;j++)if([17,22,23].includes(glyph[j]))mask[(9+Math.floor(j/10))*160+left+j%10]=glyph[j];
 }
 const result=view.slice();
 for(let k=0;k<80;k++){
   for(let j=0;j<64;j++){
     const x=j%8,y=j>>3,p=k*16+y*2,i=(8*(k/20|0)+y)*160+8*(k%20)+x;
     const v=((view[p]>>(7-x))&1)+2*((view[p+1]>>(7-x))&1)+4*view[3840+k];
     mask[i]=mask[i]===255?96+v:192+mask[i];
   }
 }
 packTiles(mask,result,80);
 return result;
}
async function cartridge(project,progress){
 const floor=planFloor(project);
 const routes=project.nights.map(level=>solve(level,floor));
 const rom=new Uint8Array(512*16384).fill(255),bytes=s=>new TextEncoder().encode(s);
 rom.set(original);
 await drawFloor(rom,floor,progress);
 const title=bytes(project.title);
 for(const at of [0x134,0x4000]){rom.fill(0,at,at+15);rom.set(title,at)}
 rom[0x4010]=project.nights.length;
 for(let i=0;i<project.nights.length;i++){
   const base=0x4300+i*256,bank=16384*(2+i),where=pageAt(kit.special+2*i);
   const level=project.nights[i],r=routes[i];
   rom.fill(0,base,base+256);
   rom.set([r.start,r.face,r.all,r.goals,r.moths.length,r.items.length,r.gate,r.dist[r.initial],...r.items],base);
   rom.set(bytes(level.name),base+16);
   rom.set(kit.palette[level.light],base+32);
   rom.set(audioKit.track(level),base+128);
   rom.set(r.guide,bank);
   const first=pageAt(indexAt(r.initial));
   rom.set(sign(rom.subarray(first,first+4096),project.title),where);
   rom.set(ends[level.light],where+4096);
 }
 let h=-25;for(let i=308;i<333;i++)h-=rom[i];
 rom[333]=h;rom[334]=rom[335]=0;
 let sum=0;for(let i=0;i<rom.length;i++)sum+=rom[i];rom[334]=sum>>8;rom[335]=sum;
 return rom;
}
