(()=>{
'use strict';
/*device*/
const wasmPayload='/*core*/',sourcePayload='/*source*/';
const gameScript=document.currentScript.textContent,wrapper=/*wrapper*/;
const createROM=/*startGame*//*creator*//*endGame*/;
const standalone=document.getElementById('downloadCartridge');
function cartridgeTitle(rom){
 return String.fromCharCode(...rom.slice(308,323)).replace(/[^A-Z0-9 ._-]/gi,'').trim()||'Turntable';
}
if(standalone)standalone.onclick=async()=>{
 const rom=await createROM(),name=cartridgeTitle(rom).replace(/^[ .]+|[ .]+$/g,'');
 download(rom,(name||'Game')+'.gbc');
};
const decode=text=>Uint8Array.from(atob(text),c=>c.charCodeAt(0));
if(document.getElementById('native')&&!standalone){
 window.testPilot=async rom=>{
   core??=await WebAssembly.compile(decode(wasmPayload));
   return machine(core,rom);
 };
}
const launch=document.getElementById('launchROM');
const host=document.createElement('div'),ui=host.attachShadow({mode:'open'});
host.id='turntablePlayer';document.body.appendChild(host);
ui.innerHTML=/*ui*/;
const el=k=>ui.getElementById(k),dialog=ui.querySelector('dialog');
const canvas=el('screen'),ctx=canvas.getContext('2d',{alpha:false});
const data=ctx.createImageData(160,144);
const keys={KeyX:0,KeyA:0,KeyZ:1,KeyB:1,ShiftLeft:2,ShiftRight:2,Enter:3,ArrowRight:4,ArrowLeft:5,ArrowUp:6,ArrowDown:7};
const buttons=Array.from(ui.querySelectorAll('[data-bit]'));
const active=new Map(),taps=new Map();
let audio,output,core,device,bytes,tag,paused=true,muted=false,tick=0,token=0,next=0,clock=0,count=0;
/*timeline*/
function present(){
 data.data.set(device.frame);ctx.putImageData(data,0,0);
}
function download(value,name){
 const a=document.createElement('a');a.href=URL.createObjectURL(value instanceof Blob?value:new Blob([value]));
 a.download=name;ui.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function status(text){el('message').textContent=text}
function fileError(text){
 status(text);
 el('message').scrollIntoView({block:'nearest'});
}
const finished='End of the run. Resume to keep playing.';
function clearFinished(){
 if(el('message').textContent===finished)status('');
}
function veil(text){
 el('veil').textContent=text;el('veil').hidden=!text;
}
function held(){
 let bits=0;
 for(const n of active.values())bits|=1<<n;
 for(const [n,until] of taps){
   if(count<until)bits|=1<<n;else taps.delete(n);
 }
 return bits;
}
function highlight(bits=watching&&count?track[count-1]:held()){
 for(const b of buttons){
   const v=String(!!(bits&(1<<b.dataset.bit)));
   if(b.getAttribute('aria-pressed')!==v)b.setAttribute('aria-pressed',v);
 }
}
function sound(){
 try{
   if(!audio){
     audio=new AudioContext({latencyHint:'interactive'});
     output=audio.createGain();output.connect(audio.destination);
   }
   output.gain.value=muted?0:.7;
   if(audio.state!=='running')audio.resume().catch(()=>status('Press a game button to enable sound.'));
 }catch{status('Audio unavailable. You can still play.')}
}
function queue(n){
 if(!n||muted||!audio||audio.state!=='running')return;
 const now=audio.currentTime;
 if(next<now||next>now+.16)next=now+.04;
 const block=audio.createBuffer(2,n,48000);
 for(let j=0;j<2;j++){
   const samples=block.getChannelData(j);
   for(let i=0;i<n;i++)samples[i]=device.audio[i*2+j]/32768;
 }
 const src=audio.createBufferSource();src.buffer=block;src.connect(output);src.start(next);next+=n/48000;
}
/*controller*/
/*progress*/
function frame(now){
 if(paused)return;
 pollPad();
 const interval=1000*70224/4194304;
 if(!clock||now-clock>6*interval)clock=now;
 let drawn=false;
 try{
   while(now>=clock){
     const mask=watching?track[count]:held();
     queue(advance(mask));clock+=interval;drawn=true;
     if(watching&&count>=track.length){
       watching=false;pause();present();highlight(mask);reading();veil('');status(finished);
       return;
     }
   }
   if(drawn){present();highlight();reading()}
   tick=requestAnimationFrame(frame);
 }catch(err){pause();veil('Emulation stopped. '+err.message)}
}
function pause(){
 cancelAnimationFrame(tick);paused=true;disarm();active.clear();taps.clear();highlight();
 if(output)output.gain.value=0;
 el('pause').textContent='Resume';
 if(device)steps(count);
 if(device)veil('Paused');
}
function resume(){
 if(!device||!paused||seeking)return;
 clearFinished();sound();paused=false;clock=0;next=0;veil('');
 el('scrub').hidden=true;
 el('pause').textContent='Pause';canvas.focus({preventScroll:true});
 tick=requestAnimationFrame(frame);
}
function start(save,bits){
 const booted=machine(core,bytes,save);
 pause();dialog.scrollTop=0;device=booted;
 begin(save,bits);openLibrary();el('battery').hidden=!device.ram.length;
 for(const b of ui.querySelectorAll('button'))b.disabled=false;
 // Skip only the blank boot frames. The game still receives each tick.
 for(let i=0;i<10;i++)advance(bits?bits[i]:0);
 if(track.length<=count)watching=false;
 status('');present();reading();resume();
}
launch.addEventListener('click',async()=>{
 const session=++token,demo=loadingDemo;loadingDemo=false;
 status('');veil('Preparing your cartridge…');
 ctx.clearRect(0,0,160,144);
 el('battery').hidden=true;el('title').textContent='Game Boy Color';
 for(const b of ui.querySelectorAll('button'))b.disabled=!['close','source'].includes(b.id);
 dialog.showModal();dialog.scrollTop=0;sound();
 try{
   core??=await WebAssembly.compile(decode(wasmPayload));
   if(session!==token)return;
   const rom=await createROM();
   if(session!==token)return;
   bytes=rom;
   tag=cartridgeTitle(rom);
   el('title').textContent=tag;
   start(null,demo?decode(demo):null);
 }catch(err){veil('Could not play. '+err.message)}
});
el('close').onclick=()=>dialog.close();
dialog.onclose=()=>{
 token++;pause();begin(null,null);device=null;bytes=null;
 if(audio){audio.close().catch(()=>{});audio=output=null}
};
el('mute').onclick=()=>{
 muted=!muted;el('mute').textContent=muted?'Sound on':'Mute';
 if(!paused)sound();
};
el('pause').onclick=()=>paused?resume():pause();
el('reset').onclick=()=>{if(device)start(device.ram.slice())};
el('snapshot').onclick=()=>{const name=tag+'-'+count+'.png';canvas.toBlob(b=>{if(b)download(b,name)})};
el('share').parentElement.hidden=!!standalone;
el('share').onclick=()=>savePage(null);
async function savePage(run){
 const title=tag, rom=bytes, session=token;
 pause();
 try{
   const stream=new Blob([rom]).stream().pipeThrough(new CompressionStream('gzip'));
   const gz=new Uint8Array(await new Response(stream).arrayBuffer());
   let raw='';
   for(let i=0;i<gz.length;i+=8192)raw+=String.fromCharCode(...gz.subarray(i,i+8192));
   const factory="async()=>new Uint8Array(await new Response(new Blob([decode('"+btoa(raw)+"')]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer())";
   const begin='/*startGame*/',end='/*endGame*/';
   let src=gameScript.slice(0,gameScript.indexOf(begin)+begin.length)+factory+gameScript.slice(gameScript.indexOf(end));
   if(session!==token)return;
   const ds='/*demostart*/',de='/*demoend*/';
   src=src.slice(0,src.indexOf(ds)+ds.length)+JSON.stringify(run)+src.slice(src.indexOf(de));
   let page=wrapper.replaceAll('{{name}}',title).replace('/*gamecode*/',()=>src);
   if(String.fromCharCode(...rom.slice(0x4028,0x4030))==='RESCUE01')
     page=page.replace('id="rescueHelp" hidden','id="rescueHelp"');
   download(new Blob([page],{type:'text/html'}),title+(run?' - Replay.html':' - Play.html'));
   status('Requested the playable page. Open the HTML in a browser to test it.');
 }catch(err){status('Could not save the page. '+err.message)}
};
el('source').onclick=()=>download(decode(sourcePayload),'Turntable-player-source.zip');
el('save').onclick=()=>{
 if(device?.ram.length){download(device.ram.slice(),tag+'.sav');status('Requested '+tag+'.sav. Save in the game first.')}
};
el('load').onclick=()=>{pause();el('file').click()};
el('file').onchange=async()=>{
 const current=device,f=el('file').files[0];el('file').value='';
 if(!current||!f)return;
 if(f.size!==current.ram.length)return status('Choose the matching '+current.ram.length+' byte save for '+tag+'.');
 try{
   const data=new Uint8Array(await f.arrayBuffer());
   if(current!==device)return;
   start(data);status('Restarted with '+f.name+'.');
 }catch(err){fileError('Save did not load. '+err.message)}
};
function press(key,n,frames=3){
 if(!device||seeking)return;
 takeover();
 if(paused)resume();
 if(audio?.state==='suspended')sound();
 active.set(key,n);taps.set(n,count+frames);highlight();
}
function release(key){active.delete(key);highlight()}
for(const b of buttons){
 b.oncontextmenu=e=>e.preventDefault();
 b.onpointerdown=e=>{
   if(e.button!==0)return;
   e.preventDefault();b.setPointerCapture(e.pointerId);press(e.pointerId,+b.dataset.bit);
 };
 b.onlostpointercapture=e=>release(e.pointerId);
 b.onpointerup=b.onpointercancel=e=>release(e.pointerId);
 b.onclick=e=>{if(!e.detail){press(b,+b.dataset.bit);setTimeout(()=>release(b),100)}};
}
// Pointer tools shouldn't steal Start or Pause from the game. Leave
// keyboard activation alone so Tab users can operate the same controls.
dialog.addEventListener('click',e=>{
 if(e.detail&&device&&dialog.open&&['mute','snapshot','pause'].includes(e.target.id))
   canvas.focus({preventScroll:true});
});
function key(e){
 if(!dialog.open||!device||e.metaKey||e.ctrlKey||e.altKey)return;
 if(e.code==='Escape'||ui.activeElement===meter&&e.code.startsWith('Arrow'))return;
 if((e.code==='Enter'||e.code==='Space')&&['BUTTON','SUMMARY'].includes(ui.activeElement?.tagName)){
   if(e.type==='keyup'&&active.has(e.code))release(e.code);
   return;
 }
 if(!Object.hasOwn(keys,e.code)&&e.code!=='Space')return;
 e.stopImmediatePropagation();e.preventDefault();
 if(e.code==='Space'){if(!e.repeat&&e.type==='keydown')paused?resume():pause();return}
 if(e.type==='keydown'){if(!e.repeat)press(e.code,keys[e.code])}
 else release(e.code);
}
window.addEventListener('keydown',key,true);window.addEventListener('keyup',key,true);
function leave(){if(dialog.open&&device)pause()}
document.addEventListener('visibilitychange',()=>{if(document.hidden)leave()});
window.addEventListener('blur',leave);
})();
