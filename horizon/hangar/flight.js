// A control policy, not a physics model. The native game handles inertia,
// collisions and scoring. Read the next visible target after each refresh.
function pilot(read,pace,rescue=false){
 const signed=n=>(n<<24)>>24;
 const vx=signed(read(30)),vy=signed(read(31));
 const dx=signed(read(10))-signed(read(1))-vx*.26;
 const dy=read(11)-read(2)-vy*.22;
 // Rescue controls are mission actions: hold B for the raft, then A
 // near the pad. Brake during the approach to leave time to climb.
 const action=rescue?((read(4)&1)&&read(3)>=210?1:2):(pace==='fast'?1:pace==='slow'?2:0);
 return action |
        (dx>1?16:dx< -1?32:0) |
        (dy>1?64:dy< -1?128:0);
}
function launchTrial(device,index){
 const {step,flight:read}=device;
 const hold=(key,n)=>{for(let i=0;i<n;i++)step(key)};
 hold(0,142);
 for(let i=0;i<index;i++){hold(16,4);hold(0,24)}
 if(read(7)!==index)throw Error('Could not select route '+(index+1));
 hold(1,4);hold(0,3);
 for(let i=0;i<60&&read(0)===0;i++)step(0);
 if(read(0)!==1)throw Error('Could not take off.');
}
