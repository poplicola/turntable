// Mirror the cartridge's five rulesets. All directions are board-relative.
const cell=([x,z])=>x+7*z, point=n=>[n%7,Math.floor(n/7)];
const delta=[[0,-1],[1,0],[0,1],[-1,0],[1,-1],[1,1],[-1,1],[-1,-1]];
const dist=(a,b)=>Math.abs(a%7-b%7)+Math.abs(Math.floor(a/7)-Math.floor(b/7));
function neighbor(p,d) {
  let [x,z]=point(p);x+=delta[d][0];z+=delta[d][1];
  return x>=0&&z>=0&&x<7&&z<7?x+7*z:-1;
}
function board(mode,s){
  const ground=s.terrain.join(''),start=cell(s.start),end=cell(s.exit);
  const high=p=>Number(ground[p])||0;
  const land=p=>p>=0&&!['~','#'].includes(ground[p]);
  const walk=(p,d)=>{const q=neighbor(p,d);return land(q)&&Math.abs(high(p)-high(q))<=1?q:-1};
  const keys=(s.keys||[]).map(cell), guards=(s.guards||[]).map(g=>g.map(cell));
  const rings=s.rings||[],pads=(s.pads||[]).map(cell);
  const initial={p:start,t:0,items:0,units:(s.crates||s.enemies||[]).map(cell),life:(s.enemies||[]).map(()=>2),hp:3,heal:1};
  function won(st) {
    if(mode==='slide')return st.units.every(n=>pads.includes(n));
    if(st.p!==end)return false;
    if(mode==='vault')return st.items===(1<<keys.length)-1;
    if(mode==='flight')return st.items===rings.length;
    if(mode==='tactics')return st.life.every(x=>!x);
    return true;
  }
  function roll(p,dir,power){
    const path=[];
    while(power>0){
      const q=neighbor(p,dir),slope=high(q)-high(p);
      if(!land(q)||slope>1||power<1+slope)break;
      power-=1+slope;path.push(q);p=q;
      if(p===end&&power<=1)break;
    }
    return path;
  }
  function step(st,cmd,lose){
    let {p,t,items,units,life,hp,heal}=st,q=p;
    if(mode==='golf'){
      const track=roll(p,...cmd);
      if(!track.length)return null;
      q=track[track.length-1];
    }else if(cmd<4){
      q=mode==='flight'?neighbor(p,cmd):walk(p,cmd);
      if(q<0)return null;
    }
    if(mode==='vault'){
      const next=(t+1)%4;
      if(guards.some(g=>q===g[next]||(q===g[t]&&p===g[next]))){if(lose)lose('Caught by a guard');return null;}
      t=next;
      if(keys.includes(q))items|=1<<keys.indexOf(q);
    }else if(mode==='flight'){
      if(cmd===4)t^=1;
      if(!t&&['2','#'].includes(ground[q]))return null;
      if(items<rings.length&&cell(rings[items])===q&&rings[items][2]===t)items++;
    }else if(mode==='slide'&&units.includes(q)){
      let x=walk(q,cmd);
      if(x<0||units.includes(x))return null;
      while(ground[x]==='='&&!pads.includes(x)){
        const next=walk(x,cmd);
        if(next<0||units.includes(next))break;
        x=next;
      }
      units=units.map(n=>n===q?x:n);
    }else if(mode==='tactics'){
      life=life.slice();units=units.slice();
      const busy=x=>units.some((n,i)=>n===x&&life[i]);
      if(cmd===4){
        const i=units.findIndex((n,i)=>life[i]&&dist(n,p)===1);
        if(i<0)return null;
        life[i]--;
      }else if(cmd===5){
        if(!heal||hp===3)return null;
        heal=0;hp=3;
      }else if(busy(q))return null;
      for(let i=0;i<units.length;i++){
        if(!life[i])continue;
        const a=units[i],gap=dist(q,a);
        if(t){if(gap===1)hp--;}
        else if(gap>1)for(let d=0;d<4;d++){
          const n=walk(a,d);
          if(n>=0&&dist(n,q)<gap&&!busy(n)){units[i]=n;break;}
        }
      }
      if(hp<=0){if(lose)lose('Out of hearts');return null;}
      t^=1;
    }
    return {p:q,t,items,units,life,hp,heal};
  }
  const choices=mode==='golf'?Array.from({length:48},(_,i)=>[i%8,1+Math.floor(i/8)]):
    Array.from({length:{vault:5,flight:5,slide:4,tactics:6}[mode]},(_,i)=>i);
  // Match Board.battle_route. Walking to the arch and removing each enemy
  // heart cost separate turns. Their sum is a lower bound, even before healing.
  function battleRoute(id){
    const distance=Array(49).fill(s.limit+1),front=[end];
    distance[end]=0;
    for(const p of front)for(let d=0;d<4;d++){
      const q=walk(p,d);
      if(q>=0&&distance[q]>distance[p]+1){
        distance[q]=distance[p]+1;
        front.push(q);
      }
    }
    // One digit per button. Lexicographic ties preserve the exact route
    // shown by the cartridge, including when two shortest paths cross.
    const seen=new Set(),heap=[{state:initial,path:'',cost:0}];
    const earlier=(a,b)=>a.cost<b.cost||(a.cost===b.cost&&a.path<b.path);
    function push(node){
      let i=heap.length;
      while(i){
        const parent=(i-1)>>1;
        if(!earlier(node,heap[parent]))break;
        heap[i]=heap[parent];i=parent;
      }
      heap[i]=node;
    }
    function pop(){
      const top=heap[0],last=heap.pop();
      if(!heap.length)return top;
      let i=0;
      while(i*2+1<heap.length){
        let child=i*2+1;
        if(child+1<heap.length&&earlier(heap[child+1],heap[child]))child++;
        if(!earlier(heap[child],last))break;
        heap[i]=heap[child];i=child;
      }
      heap[i]=last;
      return top;
    }
    while(heap.length){
      const node=pop(),key=id(node.state);
      if(seen.has(key))continue;
      if(won(node.state))return Array.from(node.path,Number);
      if(seen.size>=200000)throw Error('Too many positions. Simplify this board.');
      seen.add(key);
      for(const cmd of choices){
        const state=step(node.state,cmd);
        if(!state)continue;
        const cost=node.path.length+1+distance[state.p]+state.life.reduce((a,b)=>a+b,0);
        if(cost<=s.limit&&!seen.has(id(state)))push({cost,state,path:node.path+cmd});
      }
    }
    return null;
  }
  function solve(){
    const id=v=>[v.p,v.t,v.items,...v.units,...v.life,v.hp,v.heal].join(',');
    if(mode==="tactics")return battleRoute(id);
    const queue=[{state:initial,depth:0}], seen=new Set([id(initial)]);
    for(let k=0;k<queue.length;k++){
      const node=queue[k];
      if(node.depth>=s.limit)break;
      for(const cmd of choices){
        const state=step(node.state,cmd);
        if(!state)continue;
        const key=id(state);
        if(seen.has(key))continue;
        const next={state,depth:node.depth+1,cmd,prev:node};
        if(won(state)){
          const result=[];
          for(let n=next;n.prev;n=n.prev)result.push(n.cmd);
          return result.reverse();
        }
        if(seen.size>200000)throw Error('Too many positions. Simplify this board.');
        seen.add(key);queue.push(next);
      }
    }
    return null;
  }
  return {start,end,initial,keys,guards,rings,pads,ground,land,roll,step,solve,won};
}
// Grade the original 28 RGB555 colors, preserving HUD and object colors.
const moods={
  original:[[16,16,16],[0,0,0]],
  dusk:[[18,13,13],[1,0,3]],
  daylight:[[16,17,14],[2,2,0]],
  nocturne:[[12,14,17],[0,0,3]],
  contrast:[[20,20,20],[-3,-3,-3]]
};
function stageColors(template,j,mood='original',bases={}){
  const start=0x9000+64*j;
  const raw=bases[j]||template.subarray(start,start+56);
  const [gain,bias]=moods[mood],colors=new Uint8Array(56);
  for(let i=0;i<56;i+=2){
    const c=raw[i]+256*raw[i+1];
    let out=0;
    for(let k=0;k<3;k++){
      const v=(c>>(5*k))&31;
      const value=((v*gain[k]+8)>>4)+bias[k];
      out|=Math.min(31,Math.max(0,value))<<(5*k);
    }
    colors[i]=out;colors[i+1]=out>>8;
  }
  return colors;
}
function cartridge(template,games,bases={},track=null){
  const rom=template.slice();
  const name=(n,len,s)=>{rom.fill(0,n,n+len);for(let i=0;i<Math.min(len,s.length);i++)rom[n+i]=s.charCodeAt(i)};
  name(308,15,games.length===1?games[0].title:'POCKET WORLDS');
  let j=0;
  for(const g of games)for(const [i,s] of g.stages.entries()){
    let n=0x8100+256*j;
    const route=board(g.mode,s).solve();
    if(!route)throw Error('No route for '+s.name);
    rom.set(stageColors(template,j,s.mood,bases),0x9000+64*j);
    const at=0x9c00+128*j++;
    rom.fill(0,at,at+128);
    rom.set([route.length,...route.map(d=>Array.isArray(d)?((d[1]<<3)|d[0]):d)],at);
    const units=s.keys||s.enemies||s.crates||[];
    rom.set([s.limit,cell(s.start),cell(s.exit)],n+4);
    rom.set(units.map(cell),n+9);
    if(s.rings)rom.set(s.rings.flatMap(r=>[cell(r),r[2]]),n+9);
    if(s.pads)rom.set(s.pads.map(cell),n+12);
    name(n+74,17,g.title);name(n+91,17,s.name);
    if(track)rom.set(track(g,s,i),n+128);
  }
  let sum=-25;
  for(let i=308;i<333;i++)sum-=rom[i];
  rom[333]=sum;
  rom[334]=rom[335]=0;sum=0;
  for(const x of rom)sum+=x;
  rom[334]=sum>>8;rom[335]=sum;
  return rom;
}
function copyMusic(from,to){
  if(Object.hasOwn(from,'music'))to.music=from.music;
  else delete to.music;
}
function mergeMusic(current,incoming){
  const merged=JSON.parse(JSON.stringify(current));
  merged.forEach((game,g)=>{
    copyMusic(incoming[g],game);
    game.stages.forEach((s,i)=>copyMusic(incoming[g].stages[i],s));
  });
  return merged;
}
function validateEdits(original,incoming,track=null){
  // Only fields patchable in this cartridge can be imported here. Compare
  // immutable values in full before applying anything to the live project.
  const ordered=value=>JSON.stringify(value,(key,v)=>{
    if(!v||typeof v!=='object'||Array.isArray(v))return v;
    return Object.fromEntries(Object.keys(v).sort().map(k=>[k,v[k]]));
  });
  const same=(a,b)=>ordered(a)===ordered(b);
  const check=(condition,message)=>{if(!condition)throw Error(message||'Choose a project with matching boards and terrain. For new terrain, rebuild with arcade.py.')};
  check(Array.isArray(incoming)&&incoming.length===original.length);
  const list=[];
  const expected=JSON.parse(JSON.stringify(original));
  for(let i=0;i<original.length;i++){
    const base=original[i],game=incoming[i];
    check(game&&Array.isArray(game.stages)&&game.stages.length===base.stages.length);
    check(typeof game.title==='string'&&/^[A-Z0-9 ]{1,16}$/.test(game.title)&&game.title.trim());
    expected[i].title=game.title;
    if(track){
      check(game.mode===base.mode);
      track(game); // Validate inherited music even when all stages override it.
      copyMusic(game,expected[i]);
    }
    for(let j=0;j<game.stages.length;j++){
      const s=game.stages[j],t=expected[i].stages[j];
      check(s&&typeof s.name==='string'&&/^[A-Z0-9 ]{1,16}$/.test(s.name)&&s.name.trim());
      if('mood' in s){
        check(typeof s.mood==='string'&&Object.hasOwn(moods,s.mood),'Unknown stage mood.');
        t.mood=s.mood;
      }else delete t.mood;
      check(Number.isInteger(s.limit)&&s.limit>=1&&s.limit<=99);
      const used=new Set();
      function visit(p,count){
        check(Array.isArray(p)&&p.length===count&&p.every(v=>Number.isInteger(v)&&v>=0&&v<7));
        check(count!==3||p[2]<2);
        check(!'~#'.includes(t.terrain[p[1]][p[0]])&&!used.has(cell(p)),'Place each piece on a separate clear tile.');
        used.add(cell(p));
      }
      visit(s.start,2);
      if(base.mode==='flight')check(t.terrain[s.start[1]][s.start[0]]!=='2','Start the plane on a low tile.');
      if(base.mode!=='slide')visit(s.exit,2);
      else check(s.pads&&same(s.exit,s.pads[0]));
      if(t.guards)check(!t.guards.some(g=>same(g[0],s.start)));
      for(const k of ['keys','rings','enemies','pads','crates'])if(t[k]){
        check(Array.isArray(s[k])&&t[k].length===s[k].length);
        s[k].forEach(p=>visit(p,k==='rings'?3:2));t[k]=s[k];
      }
      for(const k of ['name','limit','start','exit'])t[k]=s[k];
      if(track){track(game,s,j);copyMusic(s,t)}
      list.push(t);
    }
  }
  check(same(expected,incoming));
  return list;
}

// Move one piece at a time on already baked terrain. Every offered layout
// gets a fresh shortest path. Keep the player's margin for mistakes.
function* routeIdeas(mode,source,previous,preference,seed){
  if(!previous&&preference!=='new')return;
  const ground=source.terrain.join(''), blocked=new Set(), pieces=[];
  function register(key,i){
    const pos=cell(i==null?source[key]:source[key][i]);
    blocked.add(pos);pieces.push([key,i,pos]);
  }
  register('start');
  if(mode!=='slide')register('exit');
  for(const key of ['keys','enemies','pads','crates','rings']){
    (source[key]||[]).forEach((_,i)=>register(key,i));
  }
  const choices=[];
  for(const [key,i] of pieces)for(let p=0;p<49;p++){
    if(blocked.has(p)||'#~'.includes(ground[p]))continue;
    if(key==='start'&&((mode==='flight'&&ground[p]==='2')||(source.guards||[]).some(g=>cell(g[0])===p)))continue;
    choices.push([key,i,p]);
  }
  const margin=previous?Math.max(1,source.limit-previous.length):2;
  const before=JSON.stringify(previous);
  let state=seed>>>0;
  for(let n=0;n<48&&choices.length;n++){
    state=(Math.imul(state,1664525)+1013904223)>>>0;
    const [key,i,p]=choices.splice(state%choices.length,1)[0];
    const s=JSON.parse(JSON.stringify(source));
    if(i==null)s[key]=point(p);
    else {
      s[key][i]=point(p);
      if(key==='rings')s[key][i].push(source[key][i][2]);
      if(key==='pads'&&i===0)s.exit=point(p);
    }
    s.limit=Math.min(99,Math.max(12,source.limit+8));
    let route;
    try{route=board(mode,s).solve()}catch(e){yield null;continue}
    if(!route||!route.length||JSON.stringify(route)===before||
      (preference==='shorter'&&route.length>=previous.length)||
      (preference==='longer'&&route.length<=previous.length)||
      (preference==='new'&&route.length===1&&previous?.length>1)){yield null;continue}
    s.limit=Math.min(99,route.length+margin);
    yield {stage:s,route,key,i};
  }
}
