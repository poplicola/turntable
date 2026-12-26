// Read a standard pad only while a cartridge is in the foreground.
// Require a neutral sample after opening, resuming or changing controllers,
// so an old held direction cannot take a replay away from the viewer.
let padIndex=-1, previousMask=0, armed=false;
function disarm(){
 for(let bit=0;bit<8;bit++)active.delete('pad'+bit);
 padIndex=-1;previousMask=0;armed=false;
}
function pollPad(){
 if(!navigator.getGamepads||!dialog.open||paused||seeking)return;
 let controller;
 try{
   const pads=Array.from(navigator.getGamepads());
   controller=pads.find(p=>p?.connected&&p.mapping==='standard'&&p.index===padIndex)
            ||pads.find(p=>p?.connected&&p.mapping==='standard');
 }catch{return disarm()}
 if(!controller){if(padIndex!==-1)disarm();return}
 if(padIndex!==controller.index){disarm();padIndex=controller.index}
 const down=n=>!!controller.buttons[n]?.pressed;
 const x=controller.axes[0]||0,y=controller.axes[1]||0;
 const left=down(14)||x<-.55,right=down(15)||x>.55,up=down(12)||y<-.55,bottom=down(13)||y>.55;
 const states=[down(1)||down(3),down(0)||down(2),down(8),down(9),
   right&&!left,left&&!right,up&&!bottom,bottom&&!up];
 const mask=states.reduce((m,b,i)=>m|(Number(b)<<i),0);
 if(!armed){armed=mask===0;return}
 if(mask===previousMask)return;
 for(let n=0;n<8;n++)if((mask^previousMask)&(1<<n)){
   if(mask&(1<<n))press('pad'+n,n);else release('pad'+n);
 }
 previousMask=mask;
}
