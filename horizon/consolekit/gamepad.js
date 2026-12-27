// Both seats feed one unmodified cartridge. Store gamepad indices, not stale
// Gamepad objects. A disconnect never transfers a held key to the other seat.
const seats=[null,null];
let split=false, swapped=false;
function dropSeat(i,forget){
 const slot=seats[i];
 if(!slot)return;
 for(let n=0;n<8;n++)active.delete('pad'+(i?'B':'')+n);
 slot.mask=0;
 slot.armed=false;
 if(forget)seats[i]=null;
}
function disarm(){
 dropSeat(0,false);dropSeat(1,false);
}
function crewLabel(){
 const name=el('title').textContent;
 const roles=/MOTH|ABBEY/i.test(name)?['Walker','Keeper']:/WIND|ATLAS|AIRLIFT|ALPINE|CASCADE|FLIGHT/i.test(name)?['Pilot','Engineer']:['Move','Act'];
 const which=i=>seats[i]?'Pad '+(seats[i].id+1):'Keyboard';
 const a=Number(swapped),b=1-a;
 const label=roles[0]+' · '+which(a)+' · Arrows / Enter    |    '+roles[1]+' · '+which(b)+' · X / Z / Shift';
 if(el('crewRoles').textContent!==label)el('crewRoles').textContent=label;
}
function crewChange(){
 disarm();taps.clear();
 el('crew').setAttribute('aria-pressed',String(split));
 el('crew').textContent=split?'2P on':'2 players';
 el('crewBox').hidden=!split;
 if(!split){seats[0]=seats[1]=null;swapped=false}
 crewLabel();canvas.focus({preventScroll:true});
}
el('crew').onclick=()=>{split=!split;crewChange()};
el('swapSeats').onclick=()=>{swapped=!swapped;crewChange()};
function pollPad(){
 if(!dialog.open||paused||seeking)return;
 let pads=[];
 try{
   if(navigator.getGamepads)pads=Array.from(navigator.getGamepads()).filter(p=>p?.connected&&p.mapping==='standard');
 }catch{pads=[]}
 const count=split?2:1;
 for(let i=0;i<count;i++){
   const slot=seats[i];
   if(slot&&!pads.some(p=>p.index===slot.id&&p.id===slot.name))dropSeat(i,true);
 }
 for(let i=0;i<count;i++){
   const slot=seats[i];
   const p=slot?pads.find(p=>p.index===slot.id):pads.find(p=>!seats.some(s=>s&&s.id===p.index));
   if(!p)continue;
   const state=seats[i]??={id:p.index,name:p.id,armed:false,mask:0};
   const down=n=>!!p.buttons[n]?.pressed;
   const x=p.axes[0]||0,y=p.axes[1]||0;
   const left=down(14)||x<-.55,right=down(15)||x>.55,up=down(12)||y<-.55,bottom=down(13)||y>.55;
   const states=[down(1)||down(3),down(0)||down(2),down(8),down(9),
     right&&!left,left&&!right,up&&!bottom,bottom&&!up];
   const raw=states.reduce((m,b,n)=>m|(Number(b)<<n),0);
   if(!state.armed){state.armed=raw===0;continue}
   const mask=raw&(!split?255:i===Number(swapped)?0xf8:7);
   if(mask===state.mask)continue;
   for(let n=0;n<8;n++)if((mask^state.mask)&(1<<n)){
     const key='pad'+(i?'B':'')+n;
     if(mask&(1<<n))press(key,n,1);else release(key);
   }
   state.mask=mask;
 }
 if(split)crewLabel();
}
