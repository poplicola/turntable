// Sound is opt-in. All pitches and instruments come from this cartridge and
// the same offline chip approximation as the score editor.
const BoardSound=(()=>{
  const kit=/*DATA*/;
  /*PLAYER*/
  function track(game,stage={},i=0){
    const music=Object.hasOwn(stage,'music')?stage.music:game.music;
    try{return compile({music},kit.auto[game.mode][stage.variation??i])}
    catch(error){throw Error((stage.name||game.title)+' · '+error.message)}
  }
  const names=['','start','pickup','hurt','clear','fail','click','lift','drop','ping','fire','hit','boost','foam','buzz','step','alert'];
  const aliases={reward:2,ouch:3,tink:6,rise:7,dive:8,bell:9,shoot:10,strike:11,smash:12,bump:14,walk:15};
  const rate=24000;
  let ctx,master,music,fx,score,part;
  function level(node,target,seconds){
    const at=ctx.currentTime;
    node.gain.cancelScheduledValues(at);
    node.gain.setValueAtTime(node.gain.value,at);
    node.gain.linearRampToValueAtTime(target,at+seconds)
  }
  async function enable(){
    try{
      if(!ctx||ctx.state==='closed'){
        ctx=new AudioContext();
        master=ctx.createGain();
        master.gain.value=document.hidden?0:1;
        master.connect(ctx.destination)
      }
      if(ctx.state!=='running')await ctx.resume();
      return ctx.state==='running'
    }catch{return false}
  }
  function fade(voice){
    if(!voice)return;
    level(voice.gain,0,.016);
    voice.node.stop(ctx.currentTime+.02)
  }
  function start(pcm,loop,volume){
    const node=ctx.createBufferSource(),gain=ctx.createGain();
    node.buffer=ctx.createBuffer(1,pcm.length,rate);
    node.buffer.getChannelData(0).set(pcm);
    node.loop=loop;
    node.connect(gain);gain.connect(master);
    node.onended=()=>{
      node.disconnect();gain.disconnect();
      if(music?.node===node)music=null;
      if(fx?.node===node)fx=null
    };
    gain.gain.value=volume;
    node.start();
    return {node,gain}
  }
  function stop(){
    fade(music);fade(fx);
    music=fx=score=part=null
  }
  function cue(id){
    if(!(score?.[0]&2)||document.hidden)return;
    if(typeof id==='string')id=Object.hasOwn(aliases,id)?aliases[id]:names.indexOf(id);
    if(!Number.isInteger(id)||id<1||id>16)return;
    const quiet=id===13||id===15;
    if((quiet||id===6)&&fx)return;
    const pos=id===4?8:id===3||id===14?12:4;
    const d=score.slice();
    if(![2,3,4,9,14].includes(id))d.set(kit.calls.slice(4*id,4*id+4),pos);
    const pcm=previewScore(d,pos,false);
    // A short noise hit for footsteps, spray, launch or impact. The C
    // driver uses a separate noise channel for the same events.
    if(quiet||[3,7,10,12,14].includes(id)){
      const span=quiet?860:1750;
      let bits=32767;
      for(let i=0;i<span;i++){
        if(i%(quiet?14:6)===0)bits=(bits>>1)|(((bits^(bits>>1))&1)<<14);
        pcm[i]+=((bits&1)?1:-1)*(1-i/span)*(quiet?.024:.058)
      }
    }
    fade(fx);
    let end=pcm.length;
    while(end&&pcm[end-1]===0)end--;
    fx=end?start(pcm.subarray(0,end),false,id===6?.5:1):null
  }
  function play(bytes,mode,request='run'){
    if(!ctx||ctx.state==='closed')return;
    if(request==='run')request=mode==='flight'?'rush':mode==='tactics'?'duel':'run';
    if(bytes?.length!==128||!bytes[0]||request==='pause'){stop();return}
    if(part===request&&music&&score.every((n,i)=>bytes[i]===n))return;
    stop();
    score=new Uint8Array(bytes);
    if(score[1]<8||score[1]>28||score.subarray(4).some(n=>n>60)){stop();return}
    part=request;
    if(part==='loss'){cue(5);return}
    if(!(score[0]&1)){
      if(part==='win'||part==='ending')cue(4);
      return
    }
    if(part==='win'||part==='ending'||part==='title'){
      music=start(previewScore(score,part,false),false,.9);
      return
    }
    // Remove the editor's release padding so the next downbeat is exactly
    // on time. Tiny ramps suppress clicks at the ends of each phrase.
    const passes=part==='run'&&!(score[3]&16)?['run','repeat','bridge','fill']:[part];
    const clips=passes.map(name=>{
      const raw=previewScore(score,name,false);
      const clip=raw.subarray(0,Math.round((raw.length-rate*.26)/400)*400);
      for(let i=0;i<120;i++)clip[clip.length-i-1]*=i/120;
      return clip
    });
    const pcm=new Float32Array(clips.reduce((n,c)=>n+c.length,0));
    let offset=0;
    for(const clip of clips){pcm.set(clip,offset);offset+=clip.length}
    music=start(pcm,true,.86)
  }
  document.addEventListener('visibilitychange',()=>{
    if(!master)return;
    level(master,document.hidden?0:1,.035)
  });
  window.addEventListener('pagehide',stop);
  return {enable,play,cue,stop,track}
})();
