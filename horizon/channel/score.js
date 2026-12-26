const presets=kit.music, songNames=Object.keys(presets);
function note(s){
 if(s==='-')return 0;
 if(typeof s!=='string'||!/^[A-G]#?[3-6]$/.test(s)||/^[EB]#/.test(s))throw Error('Use notes C3 to B6, sharps or a dash.');
 return 1+(Number(s.at(-1))-2)*12+'C D EF G A B'.indexOf(s[0])+Number(s.includes('#'));
}
function phrase(text,cue=false){
 if(typeof text!=='string')throw Error('Use spaces between notes.');
 const list=text.trim().split(/\s+/);
 if(cue?(list.length>4||list.includes('-')):![8,16,32,64].includes(list.length))throw Error(cue?'Use 1 to 4 notes.':'Use 8, 16, 32 or 64 notes.');
 return list.map(note);
}
function compile(c,auto=null){
 const spec=c.music===undefined?'auto':c.music,raw=typeof spec==='string'?{theme:spec}:spec;
 if(!raw||Array.isArray(raw)||typeof raw!=='object'||!Object.keys(raw).length||Object.keys(raw).some(k=>!['theme','frames','transpose','notes','cues','sfx','tone','groove','variation'].includes(k)))throw Error('Invalid sound options.');
 const name=raw.theme===undefined?'auto':raw.theme;
 if(typeof spec==='string'&&name==='off')return new Uint8Array(128);
 const effects=typeof spec==='string'&&name==='effects';
 const fallback=auto?auto.fallback:kit.lights[c.light];
 const key=(name==='auto'||effects)?fallback:name;
 const seeded=auto&&name==='auto';
 if(typeof key!=='string'||!Object.hasOwn(presets,key))throw Error('Choose a soundtrack.');
 const d=new Uint8Array(seeded?auto.preset:presets[key]);
 if(effects)d[0]=2;
 if('sfx' in raw){
  if(typeof raw.sfx!=='boolean')throw Error('Check the effects switch.');
  if(!raw.sfx)d[0]=1;
 }
 if('tone' in raw){
  const id=kit.tones.indexOf(raw.tone);
  if(id<0)throw Error('Choose a lead sound.');
  d[2]=(d[2]&~12)|(id<<2);
 }
 if('groove' in raw){
  const id=kit.grooves.indexOf(raw.groove);
  if(id<0)throw Error('Choose a drum pattern.');
  d[3]=(d[3]&~14)|(id<<1);
 }
 if('variation' in raw){
  if(typeof raw.variation!=='boolean')throw Error('Check the variation switch.');
  if(!raw.variation)d[3]|=16;
 }
 if('frames' in raw){
  if(!Number.isInteger(raw.frames)||raw.frames<8||raw.frames>28)throw Error('Use 8 to 28 frames.');
  d[1]=raw.frames;
 }
 if('transpose' in raw){
  const shift=raw.transpose;
  if(!Number.isInteger(shift)||shift<-5||shift>5)throw Error('Choose a shift from -5 to 5.');
  const root=kit.roots[key]+(seeded?auto.variant%3:0);
  d[2]=(d[2]&15)|(((12+root+shift)%12)<<4);
  for(let i=4;i<128;i++)if(d[i])d[i]+=shift+(i>=80&&i<112&&root+shift<0?12:0);
 }
 if('notes' in raw){
  const notes=phrase(raw.notes);
  for(let i=0;i<64;i++)d[i+16]=notes[i%notes.length];
 }
 if('cues' in raw){
  if(!raw.cues||typeof raw.cues!=='object'||Array.isArray(raw.cues))throw Error('Invalid cues.');
  for(const [k,v] of Object.entries(raw.cues)){
   const pos=4+4*['pickup','clear','hurt'].indexOf(k);
   if(!pos)throw Error('Unknown cue.');
   d.fill(0,pos,pos+4);d.set(phrase(v,true),pos);
  }
 }
 return d;
}
function validMusic(c){try{compile(c);return true}catch{return false}}
// The offline preview reads the cartridge's own note, instrument and drum tables.
// This is a musical sketch. The real APU mix is in the build's Listen.html.
function previewScore(d,part,race=true,solo=-1,bar=0){
 const {pitches,waves,timbres,beats,win,ending,intro}=kit.parts;
 const tempo=d[1],tone=(d[2]>>2)&3,groove=(d[3]>>1)&7,root=(d[2]>>4)+1;
 const rate=24000,samples=rate/60,channels=[[],[],[],[]];
 const pulse=(channel,at,n,duty,env)=>{if(n)channels[channel].push({at,n,duty,env})};
 const bass=(at,n,length)=>{if(n)channels[2].push({at,n,length})};
 const drum=(at,hit,env=[0,0x41,0x31,0x21,0x31][hit])=>{if(hit)channels[3].push({at,n:hit,env})};
 let seconds;
 if(part==='pitch'){
  pulse(1,0,d[16],timbres[tone*3],timbres[tone*3+1]);
  seconds=.65;
 }else if(typeof part==='number'){
  for(let i=0;i<4;i++)pulse(0,i*(part===8?9:5),d[part+i],128,part===8?0x86:0x72);
  seconds=1.3;
 }else if(['win','ending'].includes(part)||(part==='title'&&!race)){
  const overture=part==='title',final=part==='ending',sprint=final&&race;
  const line=overture?intro:sprint?ending:win;
  const span=overture?tempo:sprint?7:9,steps=(overture||final)?line.length:8;
  const third=(d[3]&32)?3:4;
  const notes=[0,root+24,root+24+third,root+31,root+36,root+36+third,root+24,root+31,root+36];
  const call=Array.from(d.slice(16,24)).filter(Boolean).slice(0,3);
  call.forEach((n,i)=>notes[i+6]=n);
  for(let i=0;i<steps;i++){
   const t=i*span;
   if(!overture&&i<4&&(d[0]&2))pulse(0,i*9,d[8+i],128,0x86);
   if(sprint&&i===10){
    bass(t,root,23);pulse(0,t,root+31,128,0x56);pulse(1,t,root+36,128,0x86);
    if(groove!==4)drum(t,2,0x42);
    break;
   }
   if(!(i&3))bass(t,root+((i&4)?7:0),span*3);
   pulse(1,t,notes[line[i]],overture?128:64,overture?0x56:0x65);
  }
  seconds=steps*span/60+.26;
 }else{
  const phase=(d[3]&16)?0:({repeat:1,bridge:2,fill:3}[part]||0);
  const battle=part==='duel',fast=battle||part==='rush';
  const swift=fast||(d[3]&1),title=part==='title';
  const goal=fast?tempo-(tempo>>2):tempo;
  let clock=0,pace=tempo;
  const loop=part==='bar',first=loop?bar*8:0,stop=loop?first+8:64;
  for(let i=first;i<stop;i++){
   if(pace>goal)pace--;
   const t=clock,lead=d[16+i],answer=d[112+(i>>2)];
   clock+=pace;
   const width=battle?64:phase===2&&(i&8)?(d[2]&3)*64:timbres[tone*3];
   pulse(1,t,battle&&lead>24?lead-12:lead,width,timbres[tone*3+1+(i&1)]-(title?16:0));
   if(!(i&1)){
    let n=d[80+(i>>1)];
    if(battle&&n>12)n-=12;
    if(n)bass(t,n+(phase===3&&((i&6)===6)?12:0),swift?pace+(pace>>1):2*pace);
   }
   if(phase===2&&i<16){
    if(!lead&&i)pulse(0,t,d[15+i],128,0x33);
    continue;
   }
   if(i%4===3||(!lead&&!swift&&!(i&1)))pulse(0,t,answer,128,title?0x35:0x43);
   else if((phase&1)&&i%4===1)pulse(0,t,answer+12,128,0x32);
   if(groove===4)continue;
   if(title){
    if(i%4===0)drum(t,1,0x31);
    else if(i%4===2)drum(t,2,0x21);
   }else{
    const hit=phase&&(i&31)===31?(phase===3?4:2):beats[16*(battle?1:groove)+(i&15)];
    drum(t,hit,battle&&hit===1?0x61:undefined);
   }
  }
  seconds=clock/60+(loop?0:.26);
 }
 const signal=new Float32Array(Math.ceil(seconds*rate));
 const wave=waves.slice(16*tone,16*tone+16).flatMap(x=>[x>>4,x&15]);
 for(let channel=0;channel<4;channel++){
  if(solo!==-1&&solo!==channel)continue;
  const seq=channels[channel];
  seq.forEach(({at,n,duty,env,length},index)=>{
   const start=at*samples,end=Math.min(signal.length,index+1<seq.length?seq[index+1].at*samples:Infinity);
   let cycles=0,noise=32767;
   const hz=channel===3?[0,819.2,6553.6,43690.67,3276.8][n]:131072/(2048-pitches[n]);
   const cutoff=channel===2?length*samples:Math.ceil((env&7)*(env>>4)*rate/64);
   const dutyCycle=[.125,.25,.5,.75][duty>>6]||.5;
   for(let j=0;j<cutoff&&j+start<end;j++){
    const amplitude=channel===2?1:(env>>4)-Math.floor(j*64/(rate*(env&7)));
    cycles+=hz/rate;
    let x;
    if(channel===3){
     while(cycles>=1){noise=(noise>>1)|(((noise^(noise>>1))&1)<<14);cycles--}
     x=(noise&1)?1:-1;
    }else{
     cycles-=Math.floor(cycles);
     x=channel===2?wave[Math.floor(cycles*32)]-7.5:(cycles<dutyCycle?2:0)-2*dutyCycle;
    }
    signal[start+j]+=x*amplitude*.013;
   }
  });
 }
 const fade=Math.min(240,signal.length>>1);
 for(let i=0;i<fade;i++){signal[i]*=i/fade;signal[signal.length-i-1]*=i/fade}
 return signal
}
