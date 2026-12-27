// Observe native frame-boundary state. Inspection never writes game memory.
// The emulator exposes C500..C53F. Count repeated target phases to locate
// a winch hold without depending on private renderer or passenger memory.
function inspectionMoment(mode, selected, hover, terrain) {
 const thresholds={auto:terrain?86:166,landscape:86,approach:166,close:232};
 // The LCD image trails the observed CPU state by one refresh.
 const halfway=Math.ceil((hover||0)/2)+1;
 let previous=null,held=0;
 return read=>{
  const now={screen:read(0),target:read(4),phase:read(3)};
  held=now.screen===1&&now.target===selected&&now.phase>=240&&previous&&
       previous.screen===1&&previous.target===now.target&&previous.phase===now.phase ? held+1 : 0;
  previous=now;
  if(now.screen!==1||now.target!==selected)return false;
  return mode==='transfer' ? hover>=24&&held>=halfway : now.phase>=thresholds[mode];
 };
}
