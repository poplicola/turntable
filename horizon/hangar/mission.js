// Both editors compile authored missions through this one validated flight plan.
// Rescue keeps raft/pad pairs in JSON; only the native cartridge uses gate slots.
const isRescue=p=>p?.mission==='rescue';
function flightPlan(p){
 const fields=(o,required,optional=[])=>{
  if(!o||typeof o!=='object'||Array.isArray(o)||required.some(k=>!(k in o))||
    Object.keys(o).some(k=>!required.includes(k)&&!optional.includes(k)))throw Error('Check the project fields: '+required.join(', ')+'.');
 };
 const range=(n,a,b)=>{if(!Number.isInteger(n)||n<a||n>b)throw Error('Expected a whole number from '+a+' to '+b+'.')};
 const valid=(s,max)=>{if(typeof s!=='string'||!/^[A-Z0-9](?:[A-Z0-9 ]*[A-Z0-9])?$/.test(s)||s.length>max)throw Error('Use 1–'+max+' capital letters, digits or spaces.')};
 const rescue=isRescue(p);
 fields(p,rescue?['title','routes','mission']:['title','routes']);valid(p.title,15);
 if(!Array.isArray(p.routes))throw Error('Choose a Flightway project.');
 range(p.routes.length,1,6);
 const tracks=p.routes.map(r=>{
  fields(r,rescue?['name','light','speed','radius','rescues']:['name','light','need','speed','radius','gates'],rescue?['music','world','hover']:['music','world']);
  valid(r.name,14);
  if(!config.lights.includes(r.light))throw Error('Choose sun, ember or moon.');
  range(r.speed,3,5);range(r.radius,10,16);
  let track=r;
  if(rescue){
   if('hover' in r){range(r.hover,0,90);if(r.hover!==0&&r.hover<24)throw Error('Winch hold must be off or 24–90 frames.')}
   if(!Array.isArray(r.rescues))throw Error('Give each route its rescue pairs.');
   range(r.rescues.length,2,14);
   const gates=[];
   for(const pair of r.rescues){
    fields(pair,['raft','pad']);
    for(const [key,lo,hi] of [['raft',10,16],['pad',28,46]]){
     const xy=pair[key];
     if(!Array.isArray(xy)||xy.length!==2)throw Error('Each '+key+' needs [across, altitude].');
     range(xy[0],-44,44);range(xy[1],lo,hi);
     gates.push({x:xy[0],height:xy[1],bend:Math.floor(xy[0]/4)});
    }
   }
   const {rescues,...rest}=r;track={...rest,gates,need:gates.length};
  }else{
   if(!Array.isArray(r.gates))throw Error('Check the ring list.');
   range(r.gates.length,3,28);range(r.need,1,r.gates.length);
   for(const g of r.gates){fields(g,['x','height','bend']);range(g.x,-44,44);range(g.height,10,46);range(g.bend,-16,16)}
  }
  if('world' in r)landscape.validate(r.world);
  if(mix(r).length!==128)throw Error('Invalid score.');
  return track;
 });
 return {title:p.title,routes:tracks};
}
function check(p){flightPlan(p)}
function assemble(p){
 const plan=flightPlan(p);
 let rom=isRescue(p)?Uint8Array.from(atob(config.rescueRom),c=>c.charCodeAt(0)):base.slice();
 for(const at of [308,0x4000]){rom.fill(0,at,at+15);rom.set(enc.encode(plan.title),at)}
 rom[0x4010]=plan.routes.length;rom.fill(255,0x4100,0x4700);
 plan.routes.forEach((r,i)=>{
  const a=0x4100+256*i;
  rom.fill(0,a,a+256);rom.set(enc.encode(r.name),a);
  rom.set([r.gates.length,r.need,r.speed,config.lights.indexOf(r.light),r.radius],a+16);
  if(isRescue(p))rom[a+25]=r.hover??0;
  r.gates.forEach((g,j)=>rom.set([g.x,g.height,g.bend],a+32+3*j));
  rom.set(mix(r),a+128);
 });
 rom=landscape.pack(rom,plan.routes);
 let h=-25;for(let i=308;i<333;i++)h-=rom[i];
 rom[333]=h;rom[334]=rom[335]=0;
 let sum=0;for(const b of rom)sum+=b;
 rom[334]=sum>>8;rom[335]=sum;
 return rom;
}
