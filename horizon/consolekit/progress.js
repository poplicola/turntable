// Manual local checkpoints never silently replace a save or follow a replay.
// Key by the exact ROM. The game's native SRAM, not a CPU snapshot, is stored.
let libraryKey=null;
function saveHint(msg){el('localInfo').textContent=msg}
function slots(){
 const value=localStorage.getItem(libraryKey);
 if(!value)return [];
 const rows=JSON.parse(value);
 if(!Array.isArray(rows)||rows.length>3||rows.some(r=>typeof r.bytes!=='string'||typeof r.check!=='string'||!Number.isFinite(r.time)))throw Error('Bad record');
 return rows;
}
function showSlots(){
 const list=el('localList');list.replaceChildren();
 for(const row of slots()){
   const b=document.createElement('button');
   b.type='button';b.textContent='Load '+new Date(row.time).toLocaleString();
   b.onclick=async()=>{
     const running=device;
     if(!running||seeking)return;
     pause();
     try{
       const save=decode(row.bytes);
       if(save.length!==running.ram.length||await digest(save)!==row.check)throw Error('Invalid save');
       if(running!==device)return;
       if(confirm('Restart with this checkpoint? Any unsaved progress will be lost.'))start(save);
     }catch{saveHint('This copy did not pass its integrity check. Try another checkpoint.')}
   };
   list.appendChild(b);
 }
}
async function openLibrary(){
 const game=device;
 el('localSaves').hidden=true;libraryKey=null;
 if(!game.ram.length)return;
 try{
  const key='turntable:ram:1:'+await digest(bytes);
  if(game!==device)return;
  libraryKey=key;showSlots();
  saveHint('Keep up to three checkpoints in this browser. Download a .sav to move to another device or keep a permanent copy.');
  el('localSaves').hidden=false;
 }catch{if(game===device)libraryKey=null}
}
el('storeLocal').onclick=async()=>{
 const game=device;
 if(!game||!libraryKey||seeking)return;
 const bytes=game.ram.slice();
 if(bytes.every(v=>v===255))return saveHint('No progress yet. Save in the game first.');
 try{
  const check=await digest(bytes);
  if(game!==device)return;
  const list=slots();
  if(list.some(x=>x.check===check))return saveHint('That checkpoint is already here.');
  if(list.length===3&&!confirm('Replace the oldest of your three local checkpoints?'))return;
  const entry={time:Date.now(),bytes:encode(bytes),check};
  localStorage.setItem(libraryKey,JSON.stringify([entry,...list.slice(0,2)]));
  if(slots()[0]?.check!==check)throw Error('Readback failed');
  showSlots();saveHint('Cartridge progress saved here. Download a .sav for a permanent copy.');
 }catch{saveHint('Browser storage unavailable. Download a .sav with Save progress instead.')}
};
