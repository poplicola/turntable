// The input tape starts on the first emulated frame, including boot.
// A rewind point is a closure over this player's memory. Only button
// presses (never emulator snapshots or saves) can leave this page.
const bundled=/*demostart*//*demo*//*demoend*/;
const watch=document.getElementById('watchDemo'),meter=el('timeline');
const limit=300000;
let track=[],points=[],watching=false,startingRAM=null,jump=0,seeking=false,loadingDemo=false;
const seconds=n=>Math.floor(n*70224/4194304);
const time=n=>Math.floor(seconds(n)/60)+':'+String(seconds(n)%60).padStart(2,'0');
if(watch){
 watch.hidden=!bundled;
 watch.onclick=()=>{loadingDemo=bundled;launch.click()};
 const intro=document.getElementById('watchIntro');
 if(intro)intro.onclick=()=>{loadingDemo=intro.dataset.intro;launch.click()};
}
function steps(frame){
 el('scrub').hidden=!paused||!device;
 if(!paused||!device)return;
 el('frameAt').textContent='Frame '+frame;
 el('previous').disabled=seeking||frame<=10;
 el('following').disabled=seeking||frame>=track.length;
}
el('previous').onclick=()=>seek(count-1);
el('following').onclick=()=>seek(count+1);
function reading(){
 steps(count);
 meter.max=track.length;meter.value=count;
 el('time').textContent=time(count)+' / '+time(track.length);
 el('back').disabled=count<=10;
 el("sheet").disabled=seeking||count>limit;
 el('pilot').hidden=!watching;
 el('writeTape').disabled=el('saveDemo').disabled=!!startingRAM||count>limit||seeking;
 el('hint').textContent=startingRAM?'Rewind works here. To export a run, start without a save.':
   count>limit?'This run is too long to export. Start another run.':
   watching?'Press any game button to take over.':'Rewind to try a different move. Export includes buttons from boot to here.';
}
function begin(save,bits){
 ++jump;seeking=false;
 points=[];track=bits?Array.from(bits):[];
 watching=!!bits;startingRAM=save&&save.some(v=>v!==255)?save.slice():null;
 count=0;
}
function advance(mask){
 if(count%180===0&&count<=limit){
   points.push({frame:count,restore:device.checkpoint()});
   if(points.length>10)points.splice(1,1);
 }
 if(count<limit)track[count]=mask;
 count++;
 return device.step(mask);
}
function takeover(){
 if(!watching)return;
 dialog.scrollTop=0;
 watching=false;
 if(count<track.length)track.length=count;
 reading();
}
async function seek(target){
 if(!device||!dialog.open)return;
 clearFinished();
 const id=++jump;
 const to=Math.max(10,Math.min(track.length,target));
 pause();seeking=true;reading();veil('Rewinding…');
 try{
   const prior=points.filter(p=>p.frame<=to).at(-1);
   if(!prior)throw Error('Start a run first.');
   prior.restore();count=prior.frame;
   points=points.filter(p=>p.frame<count);
   while(count<to){
     const goal=Math.min(to,count+154);
     while(count<goal)advance(track[count]);
     if(count<to){
       veil('Finding '+time(to)+' · '+Math.round(100*count/to)+'%');
       await new Promise(requestAnimationFrame);
       if(id!==jump)return;
     }
   }
   watching=count<track.length;seeking=false;veil('');present();highlight(track[count-1]);reading();
 }catch(e){if(id===jump){seeking=false;veil('Could not rewind. '+e.message)}}
}
meter.oninput=()=>{if(!seeking){pause();steps(+meter.value)}};
meter.onchange=()=>seek(+meter.value);
el('back').onclick=()=>seek(count-179);
el('pilot').onclick=()=>{if(!seeking){takeover();resume()}};
async function digest(data){
 const hash=await crypto.subtle.digest('SHA-256',data);
 return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
}
function encode(bits){
 let raw='';
 for(let i=0;i<bits.length;i+=8192)raw+=String.fromCharCode(...bits.slice(i,i+8192));
 return btoa(raw);
}
el('writeTape').onclick=async()=>{
 if(startingRAM||seeking||count>limit)return;
 pause();
 const id=token,frames=count,buttons=encode(track.slice(0,count)),file=tag+' - Run.json';
 try{
   const sha256=await digest(bytes);
   if(id!==token)return;
   download(new Blob([JSON.stringify({format:'Turntable Run 1',sha256,frames,buttons})],{type:'application/json'}),file);
   status('Run includes your button presses. Keep the matching .gbc.');
 }catch(e){status('Could not save run. '+e.message)}
};
el('readTape').onclick=()=>{pause();el('tapeFile').click()};
el('tapeFile').onchange=async()=>{
 const file=el('tapeFile').files[0],session=token;
 el('tapeFile').value='';
 if(!file||!device)return;
 try{
   if(file.size>405000)throw Error('Choose a smaller run.');
   const doc=JSON.parse(await file.text());
   if(doc.format!=='Turntable Run 1'||typeof doc.buttons!=='string')throw Error('Choose a Turntable run.');
   if(doc.sha256!==await digest(bytes))throw Error('That run needs its original cartridge.');
   const bits=decode(doc.buttons);
   if(bits.length!==doc.frames||bits.length<10||bits.length>limit)throw Error('Bad length.');
   if(session!==token)return;
   start(null,bits);status('Loaded the saved run.');
 }catch(e){if(session===token)fileError('Could not play. '+e.message)}
};
el('saveDemo').onclick=()=>{if(!startingRAM&&!seeking&&count<=limit)savePage(encode(track.slice(0,count)))};

// Read the recent controller history against the ROM. Always restore the
// running instance before handing back control, even after a drawing error.
el('sheet').onclick=()=>{
 if(!device||seeking||count>limit||!points.length)return;
 pause();veil('');
 const snap=device.checkpoint(),end=count,identity=tag;
 const first=Math.max(Math.min(end,28),end-358),prior=points.filter(p=>p.frame<first).at(-1);
 if(!prior)return;
 const sheet=document.createElement('canvas');sheet.width=1040;sheet.height=1144;
 const g=sheet.getContext('2d'),tile=document.createElement('canvas');tile.width=160;tile.height=144;
 const t=tile.getContext('2d'),pic=t.createImageData(160,144);
 g.imageSmoothingEnabled=false;
 g.fillStyle='#101528';g.fillRect(0,0,1040,1144);
 g.fillStyle='#ffcb75';g.font='bold 23px monospace';g.fillText(identity+'   /   '+end+' frames',20,37);
 g.fillStyle='#b9cbdc';g.font='16px monospace';g.fillText('Held buttons and video from the cartridge. Newest at bottom right.',20,66);
 try{
   prior.restore();
   let n=prior.frame;
   for(let i=0;i<9;i++){
     const target=first+Math.round((end-first)*i/8);
     while(n<target)device.step(track[n++]);
     pic.data.set(device.frame);t.putImageData(pic,0,0);
     const x=20+i%3*340,y=86+Math.floor(i/3)*350;
     g.drawImage(tile,x,y,320,288);
     g.fillStyle='#8aebca';g.font='bold 16px monospace';g.fillText('FRAME '+target+'    '+time(target),x,y+310);
     const names=['A','B','Select','Start','Right','Left','Up','Down'].filter((_,k)=>track[target-1]&(1<<k));
     g.fillStyle='#fff3cd';g.font='15px monospace';g.fillText(names.join(' + ')||'No buttons',x,y+331,318);
   }
   sheet.toBlob(blob=>{if(blob)download(blob,identity+' - Frames '+end+'.png')});
   status('Nine frames from the last six seconds. Save the run too for playable feedback.');
 }catch(err){status('Could not draw the playtest. '+err.message)}
 finally{snap();present()}
};
