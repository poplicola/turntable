// Change the architecture across every night as one undoable edit.
// Keep the original project playable while a draft is disconnected.
const materials={'#':'Brick',W:'Glass',L:'Lamp',R:'Rose',V:'Carving','.':'Passage'};
let draft=null,brush='.',history=[],canBuild=false;
function scenery(rows){
 return rows.map(r=>r.replace(/[M!O^>v<]/g,'.'));
}
function assess(project){
 const floor=planFloor(project);
 for(const [i,w] of project.nights.entries()){
   try{solve(w,floor);audioKit.track(w)}
   catch(err){throw Error('Night '+(i+1)+' · '+err.message)}
 }
 return floor;
}
function paintCell(x,y){
 const rows=draft.nights[index].rows;
 if(x<0||x>8||y<0||y>8||rows[y][x]===brush)return;
 if(brush==='.'&&(!x||!y||x===8||y===8))return tell('Keep the outside closed.');
 const taken=draft.nights.findIndex(w=>!Object.hasOwn(materials,w.rows[y][x]));
 if(taken!==-1)return tell('Move the piece on night '+(taken+1)+' first. Gold dots mark pieces on other nights.');
 history.push(copy(draft));if(history.length>100)history.shift();
 for(const w of draft.nights)w.rows[y]=w.rows[y].slice(0,x)+brush+w.rows[y].slice(x+1);
 inspect();
}
function tell(message){$('check').textContent=message}
function inspect(){
 const n=scenery(draft.nights[index].rows).join('').split('.').length-1;
 $('space').textContent=n+' / 35 paths';
 $('revert').disabled=!history.length;
 canBuild=false;
 try{
   const floor=assess(draft);canBuild=true;
   tell('Every night has an exit. '+floor.frames.toLocaleString('en-US')+' views.');
 }catch(e){tell(e.message)}
 $('apply').disabled=!canBuild||!history.length;
 drawChart();
}
function locking(b){
 for(const el of document.querySelectorAll('header,.fields,main>section:first-child,#pieces,footer'))el.inert=b;
}
function editor(on){
 locking(on);$('pieces').hidden=on;$('walls').hidden=!on;
 $('map').classList.toggle('brush',on);
 history=[];draft=on?copy(game):null;
 if(on){refresh();inspect();$('brushes').firstElementChild.focus()}
 else{refresh();$('design').focus()}
}
function gridPoint(e){
 const r=$('map').getBoundingClientRect();
 return [Math.floor((e.clientX-r.left)*9/r.width),Math.floor((e.clientY-r.top)*9/r.height)];
}
function setupBrushes(){
 $('generate').onclick=()=>{
   const key=$('word').value.trim().toUpperCase();
   if(!key)return describe('Enter a word to choose a maze.');
   createMaze(key);
 };
 $('design').onclick=()=>editor(true);
 $('cancel').onclick=()=>editor(false);
 $('apply').onclick=()=>{
   if(!canBuild||!history.length)return;
   preserve();game=draft;editor(false);describe('New walls applied to all nights. Try the arrows or Guide.');
 };
 $('revert').onclick=()=>{if(history.length){draft=history.pop();inspect()}};
 for(const k of ['.','#','W','L','R','V']){
   const button=document.createElement('button');button.textContent=materials[k];
   button.setAttribute('aria-pressed',k===brush);
   button.onclick=()=>{
     brush=k;
     for(const b of $('brushes').children)b.setAttribute('aria-pressed',b===button);
   };
   $('brushes').append(button);
 }
 const map=$('map');
 map.onpointerdown=e=>{
   if(!draft||e.button!==0)return;
   map.setPointerCapture(e.pointerId);paintCell(...gridPoint(e));
 };
 map.onpointermove=e=>{
   if(draft&&map.hasPointerCapture(e.pointerId))paintCell(...gridPoint(e));
 };
}
function brickwork(g){
 const rows=(draft||game).nights[index].rows;
 for(let y=0;y<9;y++)for(let x=0;x<9;x++){
   const c=rows[y][x],l=x*36,t=y*36;
   const wall='#WLRV'.includes(c);
   if(wall){
     g.fillStyle='#222541';g.fillRect(l+1,t+1,34,34);
     g.fillStyle={W:'#72dadd',L:'#ffb65e',V:'#adb3ca',R:'#dc91ac','#':'#353859'}[c];
     g.textAlign='center';g.textBaseline='middle';g.font='bold 18px monospace';
     if(!draft)continue;
     if(c==='#'){g.fillRect(l+5,t+10,26,2);g.fillRect(l+5,t+22,26,2);g.fillRect(l+16,t+12,2,10)}
     else g.fillText({W:'◇',L:'✦',R:'✿',V:'≋'}[c],l+18,t+19);
   }else if(draft){
     g.fillStyle='#41486d';g.fillRect(l+1,t+1,34,34);
     if(draft.nights.some(w=>w.rows[y][x]!=='.')){
       g.fillStyle='#ffd987';g.beginPath();g.arc(l+18,t+18,5,0,Math.PI*2);g.fill();
     }
   }
 }
}

// Build a spanning tree through sixteen chambers, then add shortcuts.
// The seed only chooses candidates. Export keeps the exact walls and pieces.
function randomizer(text){
 let bits=2166136261;
 for(const c of text)bits=Math.imul(bits^c.codePointAt(0),16777619);
 if(!bits)bits=1;
 return n=>{bits^=bits<<13;bits^=bits>>>17;bits^=bits<<5;return Math.floor((bits>>>0)*n/4294967296)};
}
function architecture(pick){
 const grid=Array.from({length:9},()=>Array.from({length:9},()=>'VVVWLR'[pick(6)]));
 const branch=[[1+2*pick(4),1+2*pick(4)]];
 while(branch.length){
   const [x,y]=branch[branch.length-1];grid[y][x]='.';
   const exits=[[0,1],[0,-1],[1,0],[-1,0]].filter(([a,b])=>{
     const nx=x+2*a,ny=y+2*b;
     return nx>0&&nx<8&&ny>0&&ny<8&&grid[ny][nx]!=='.';
   });
   if(!exits.length){branch.pop();continue}
   const [dx,dy]=exits[pick(exits.length)];
   grid[y+dy][x+dx]='.';branch.push([x+dx*2,y+dy*2]);
 }
 const walls=[];
 for(let y=1;y<=7;y++)for(let x=1;x<=7;x++)if((x+y)%2&&grid[y][x]!=='.')walls.push([x,y]);
 for(let j=pick(4);j>0;j--){
   const [[x,y]]=walls.splice(pick(walls.length),1);grid[y][x]='.';
 }
 return grid.map(row=>row.join(''));
}
function hunt(w,rows,i,pick,previous=0){
 const floor=planFloor({nights:[{rows}]}),{cells,adj}=floor;
 const ends=adj.flatMap((links,k)=>links.filter(n=>n!==255).length===1?[k]:[]);
 if(cells.length<5||!ends.length)return null;
 const starts=[];
 adj.forEach((links,k)=>links.forEach((n,d)=>{
   if(n===255)return;
   const far=adj[n][d];
   if(far!==255)starts.push([k,d,far]);
 }));
 if(!starts.length)return null;
 let best=null,merit=Infinity;
 for(let trial=0;trial<16;trial++){
   const [start,facing,first]=starts[pick(starts.length)],exit=ends[pick(ends.length)];
   if(exit===first||exit===start)continue;
   const layout=Array.from(rows,row=>[...row]);
   const mark=(k,c)=>{const [x,y]=cells[k];layout[y][x]=c};
   mark(start,headings[facing]);mark(first,'M');mark(exit,'O');
   const free=adj.flatMap((_,k)=>[exit,start,first,adj[start][facing]].includes(k)?[]:[k]);
   const pieces=['M','MM!','MMM!','MMM!!','MMM!!'][i];
   for(const c of pieces)if(free.length)mark(free.splice(pick(free.length),1)[0],c);
   const level={...w,rows:layout.map(line=>line.join(''))};
   let route;
   try{route=solve(level,floor)}catch{continue}
   const moves=route.dist[route.initial],target=12+6*i;
   const score=Math.abs(moves-target)+(moves<=previous?100:0);
   if(score<merit){best={level,moves};merit=score}
   if(merit<3)break;
 }
 return best;
}
function createMaze(key){
 const pick=randomizer(key);
 for(let trial=0;trial<8;trial++){
   const rows=architecture(pick),next=copy(game),lengths=[];
   for(let i=0;i<next.nights.length;i++){
     const last=lengths.at(-1)??0;
     const candidate=hunt(next.nights[i],rows,i,pick,last);
     if(!candidate||candidate.moves<=last)break;
     lengths.push(candidate.moves);next.nights[i]=candidate.level;
   }
   if(lengths.length===next.nights.length){
     assess(next);preserve();next.seed=key;game=next;index=0;refresh();
     describe('Shortest route per night · '+lengths.join(' → ')+'. Undo restores your previous maze.');
     return;
   }
 }
 describe('No rising sequence found. Try another word. Your maze is unchanged.');
}
