const reelBlocks=new Map();
async function unpack(data){
 const stream=new Blob([Uint8Array.from(atob(data),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'));
 return new Uint8Array(await new Response(stream).arrayBuffer());
}
async function block(index){
 if(!reelBlocks.has(index))reelBlocks.set(index,unpack(kit.pages[index]));
 return reelBlocks.get(index);
}
async function cartridgeBase(count){
 const order=kit.profiles[count].blocks,output=new Uint8Array(order.length*8192);
 await Promise.all(order.map(async(index,i)=>output.set(await block(index),8192*i)));
 return output;
}
function scene(w,count=5){
 const match=kit.profiles[count].movies.find(s=>canonical(s.cinema)===canonical(w.cinema));
 if(!match&&canonical(w.cinema)!==canonical(kit.maps[0].cinema))throw Error('Unknown opening.');
 return match;
}
async function installMovie(output,w,count=5){
 const cut=scene(w,count);
 if(!cut)return;
 await Promise.all(cut.patches.map(async ([at,index])=>{
   output.set(await block(index),at);
 }));
 const end=cut.ends[w.map.join('').indexOf('@')];
 output.set(Uint8Array.from(atob(end),c=>c.charCodeAt(0)),cut.start+3*cut.frames-144);
}
function projectFrame(blob,x,y,inks){
 const frame=new ImageData(160,128);
 for(let i=0;i<20480;i++){
   const xx=x+i%160,yy=y+Math.floor(i/160),k=(yy>>3)*32+(xx>>3);
   const p=3840+k,props=blob[p+896];
   const off=(blob[p]^128)*16+2*((yy&7)^(props&64?7:0)),b=(xx&7)^(props&32?0:7);
   const col=(props&7)*4+(blob[off]>>b&1)+2*(blob[off+1]>>b&1);
   const rgb=inks[col*2]+256*inks[col*2+1];
   frame.data[4*i]=(rgb&31)*8;frame.data[4*i+1]=(rgb>>5&31)*8;frame.data[4*i+2]=(rgb>>10&31)*8;frame.data[4*i+3]=255;
 }
 return frame;
}
let take=0,showing=false;
function stopMovie(){
 ++take;showing=false;$('watch').textContent='Play opening';
}
async function playMovie(){
 if(showing){stopMovie();paintScene();return}
 const w=levels[0],cut=scene(w);if(!cut)return;
 endSpin();endWalk();isle=0;redraw();
 showing=true;
 const id=++take;
 $('watch').textContent='Stop opening';
 const output=rom.slice(),lenses={};
 await installMovie(output,w);
 await Promise.all(Object.entries(cut.lenses).map(async ([k,v])=>lenses[k]=await unpack(v)));
 const ctx=$('view').getContext('2d'),began=performance.now();
 function frame(now){
   if(id!==take)return;
   const elapsed=Math.max(0,Math.floor((now-began)*.06));
   if(elapsed>=cut.frames){stopMovie();paintScene();return}
   const p=cut.start+elapsed*3,x=output[p+1],y=output[p+2];
   const code=output[p]+((x&128)<<1)+((y&128)<<2);
   const light=253*16384+10240,day=253*16384+1506;
   const at=output[light]===0x71?light+1+Math.min(15,Math.floor(16*elapsed/cut.frames))*56:day;
   const inks=output.subarray(at,at+64);
   const img=code>=512?camera(output,0,code-520,plan(w).home,[x&127,y&127],inks).frame:projectFrame(lenses[code],x&127,y&127,inks);
   ctx.putImageData(img,0,0);
   requestAnimationFrame(frame);
 }
 requestAnimationFrame(frame);
}
function setupFilm(){
 kit.profiles[5].movies.forEach((c,i)=>$('movie').add(new Option(c.label,i)));
 $('movie').onchange=()=>{
   const c=kit.profiles[5].movies[+$('movie').value];
   const next=copy(levels[0]);
   next.cinema=copy(c?c.cinema:kit.maps[0].cinema);
   change(next,c?'Opening added. Press Start to skip it in the game.':'The player starts on foot.');
   if(c)playMovie();
 };
 $('watch').onclick=playMovie;
}
