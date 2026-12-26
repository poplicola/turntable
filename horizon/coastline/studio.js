const copy=x=>JSON.parse(JSON.stringify(x));
let levels=copy(kit.maps.slice(0,2)),rom,isle=0,selected=-1,walk=-1,ink='x',clock,spin,painting=false;
const past=[],future=[];
const message=s=>$('message').textContent=s;
const fields=['title','line0','line1','line2','line3'];
const state=()=>({levels:copy(levels),isle});
function endWalk(){clearInterval(clock);walk=-1;$('walk').textContent='Watch route'}
function endSpin(){clearInterval(spin);spin=null;$('spin').textContent='Rotate'}
function remember(){
 if(past.length>=64)past.shift();
 past.push(state());future.length=0;
}
function tab(name){
 for(const id of ['path','tale','pixel','music']){
   $(id+'Box').hidden=id!==name;$(id).setAttribute('aria-pressed',name===id);
 }
}
let soundCtx,voice;
function stopSong(){
 if(voice){voice.onended=null;voice.stop();voice=null}
 $('listen').textContent='Play theme';
}
async function listen(part){
 const toggle=voice&&part==='field'&&$('listen').textContent==='Stop';
 stopSong();if(toggle)return;
 try{
   soundCtx??=new AudioContext();
   if(soundCtx.state==='suspended')await soundCtx.resume();
   const w=levels[isle],i=isle;
   const id=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(w.title)))[0];
   if(w!==levels[isle])return;
   const pcm=sound.previewScore(sound.track(w,i,id),part,false);
   const buffer=soundCtx.createBuffer(1,pcm.length,24000);
   buffer.copyToChannel(pcm,0);
   stopSong();voice=soundCtx.createBufferSource();voice.buffer=buffer;
   voice.connect(soundCtx.destination);voice.onended=()=>{voice=null;$('listen').textContent='Play theme'};
   voice.start();if(part==='field')$('listen').textContent='Stop';
 }catch(e){message('Preview unavailable. '+e.message)}
}
function score(choice,i){
 const [theme,tone,groove]=choice;
 const music=theme?{theme}:copy(kit.maps[i].music);
 if(tone)music.tone=tone;
 if(groove)music.groove=groove;
 return music;
}
function showSound(w,i){
 const m=w.music;
 $('tone').disabled=$('groove').disabled=typeof m==='string';
 const custom=$('theme').querySelector('[value="custom"]');
 custom.hidden=canonical(m)===canonical(kit.maps[i].music)||(
   m.theme&&Object.keys(m).every(k=>['theme','tone','groove'].includes(k))
 );
 $('theme').value=!custom.hidden?'custom':m.notes||m.frames||m.cues?'':m.theme;
 $('tone').value=m.tone||'';$('groove').value=m.groove||'';
}
function redraw(){
 stopSong();showSound(levels[isle],isle);
 const w=levels[isle];selected=-1;
 $('count').value=levels.length;$('objective').value=w.rule;
 $('task').textContent='Pick F or a key, then a green square. '+{
    gather:'Collect the diamonds and reach the flag.',
    sequence:'Get keys 1, 2 and 3 in order. The numbers follow map order.',
    ferry:'Bring each key to the flag before picking up the next.'
 }[w.rule];
 $('opening').hidden=!!isle;
 const cut=scene(levels[0]);$('movie').value=kit.profiles[5].movies.indexOf(cut);
 $('watch').disabled=!cut;
 $('isle').replaceChildren(...levels.map((v,i)=>new Option((i+1)+' · '+v.title,i)));
 $('isle').selectedIndex=isle;
 const lines=[w.title,...w.story.intro,...w.story.ending[0]];
 fields.forEach((id,i)=>$(id).value=lines[i]);
 $('undo').disabled=!past.length;$('redo').disabled=!future.length;
 paintScene();drawMap();paintArt();
}
function restore(from,to){
 if(!from.length)return;
 endWalk();to.push(state());({levels,isle}=from.pop());redraw();message('Change restored.');
}
function change(next,note){
 try{plan(next)}catch(e){message(e.message);return}
 remember();endWalk();levels[isle]=next;redraw();message(note);
}
function place(w,cells){
 const n=copy(w);n.map=cells.join('').match(/.{15}/g);
 const base=kit.maps[isle].map;
 if(n.map.join('')===base.join(''))delete n.backdrop;
 else n.backdrop=base;
 return n;
}
function pick(e,n){
 const r=e.currentTarget.getBoundingClientRect();
 const x=Math.floor((e.clientX-r.left)*n/r.width),y=Math.floor((e.clientY-r.top)*n/r.height);
 return x>=0&&x<n&&y>=0&&y<n?y*n+x:-1;
}
function point(n){
 if(n<0)return;
 const w=levels[isle],cells=[...w.map.join('')];
 if('@*'.includes(cells[n])){
   selected=selected===n?-1:n;drawMap();message(selected<0?'Selection cleared.':'Now choose a free grass or trail square.');return;
 }
 if(selected<0||!'.='.includes(cells[n])){message('Choose the fox or a key, then grass or trail.');return}
 const dest=cells[selected];
 cells[selected]='='.includes(kit.maps[isle].map.join('')[selected])?'=':'.';cells[n]=dest;
 change(place(w,cells),'New route checked.');
}
function shuffle(longer){
 const w=levels[isle],base=kit.maps[isle].map.join('');
 const cells=[...w.map.join('')].map((c,i)=>c==='*'?(base[i]==='='?'=':'.'):c);
 const slots=cells.flatMap((c,i)=>'.='.includes(c)?[i]:[]);
 let best=null,len=plan(w).path.length;
 for(let i=0;i<80;i++){
   const next=cells.slice();
   for(let j=0;j<3;j++){
     const k=j+Math.floor(Math.random()*(slots.length-j));
     [slots[j],slots[k]]=[slots[k],slots[j]];next[slots[j]]='*';
   }
   const n=place(w,next);
   try{
     const l=plan(n).path.length;
     if(!longer&&n.map.join('')!==w.map.join('')){best=n;break}
     if(l>len){best=n;len=l}
   }catch{}
 }
 if(best)change(best,longer?'New trail with '+(len-1)+' steps.':'Keys moved. The gate is reachable.');
 else message('No longer trail in this batch. Try moving the fox.');
}
function paintArt(){
 const art=levels[0].art[$('role').value],g=$('art').getContext('2d'),side=320/art.length;
 art.forEach((row,y)=>[...row].forEach((c,x)=>{
   g.fillStyle=colors[c];g.fillRect(x*side,y*side,side,side);
   g.strokeStyle='#32263930';g.strokeRect(x*side+.5,y*side+.5,side-1,side-1);
 }));
}
function dab(e){
 if(!painting)return;
 const id=$('role').value,rows=levels[0].art[id],width=rows.length,n=pick(e,width);
 if(n===-1)return;
 const data=[...rows.join('')];data[n]=ink;
 if(data.every(c=>c==='.')){message('Keep at least one visible pixel.');return}
 for(const w of levels)w.art[id]=data.join('').match(new RegExp('.{'+width+'}','g'));
 paintArt();paintScene();
}
function size(){return levels.length===2?'2 MiB':'4 MiB'}
function filesafe(){return levels[0].title.replaceAll(' ','-')}
function download(bytes,name,type){
 const a=document.createElement('a');
 a.href=URL.createObjectURL(new Blob([bytes],{type}));a.download=name;a.click();
 setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function checkImport(data){
 if(!Array.isArray(data)||data.length<2||data.length>5)throw Error();
 const result=data.map((w,i)=>{
   const v=copy(kit.maps[i]),grid=w.map.join(''),base=v.map.join('');
   const shape=s=>s.replace(/[.*=@]/g,'=');
   if(shape(grid)!==shape(base)||grid.split('@').length!==2||grid.split('*').length!==4)throw Error();
   v.map=grid.match(/.{15}/g);if(grid!==base)v.backdrop=kit.maps[i].map;
   if(!i&&scene(w))v.cinema=copy(w.cinema);
   if(!rules.includes(w.rule))throw Error();v.rule=w.rule;
   v.title=w.title;v.story={intro:w.story.intro,ending:[w.story.ending[0]]};
   for(const line of [v.title,...v.story.intro,...v.story.ending[0]]){
     if(typeof line!=='string'||!/^[A-Z1-5 ]{1,20}$/.test(line)||line!==line.trim())throw Error();
   }
   if(v.title.length>16||v.story.intro.length!==2||v.story.ending[0].length!==2)throw Error();
   for(const [role,width] of [['hero',16],['item',8]]){
     const rows=w.art[role];
     if(!Array.isArray(rows)||rows.length!==width||rows.some(r=>typeof r!=='string'||r.length!==width||!/^[.o+x]+$/.test(r))||!/[o+x]/.test(rows.join('')))throw Error();
     v.art[role]=rows;
   }
   const m=w.music;
   if(!m||!['object','string'].includes(typeof m)||Array.isArray(m))throw Error();
   v.music=copy(m);
   sound.track(v,i);
   if(canonical(w)!==canonical(v))throw Error();
   plan(v);return v;
 });
 if(result.some(v=>canonical(v.art)!==canonical(result[0].art)))throw Error();
 return result;
}
async function init(){
 setupFilm();setupTrial();
 document.querySelectorAll('button,input,select').forEach(e=>e.disabled=true);
 rom=await cartridgeBase(5);
 $('count').onchange=()=>{
   const count=+$('count').value;
   if(count<levels.length&&!confirm(levels.length-count===1?'Remove the last island? Undo restores it.':'Remove the last '+(levels.length-count)+' islands? Undo restores them.')){
      $('count').value=levels.length;return;
   }
   remember();endWalk();endSpin();
   while(levels.length<count){
     const extra=copy(kit.maps[levels.length]);
     extra.art=copy(levels[0].art);levels.push(extra);
   }
   levels.length=count;isle=count-1;
   redraw();message(count+' islands · '+size()+' · Editing '+levels[isle].title+'.');
 };
 for(const id of ['path','tale','pixel','music'])$(id).onclick=()=>tab(id);
 $('undo').onclick=()=>restore(past,future);$('redo').onclick=()=>restore(future,past);
 $('isle').onchange=()=>{endWalk();endSpin();isle=$('isle').selectedIndex;$('angle').value=0;redraw();message('Editing '+levels[isle].title+'.')};
 $('angle').oninput=()=>{endSpin();paintScene()};
 $('spin').onclick=()=>{
   if(spin){endSpin();return}
   $('spin').textContent='Stop';spin=setInterval(()=>{$('angle').value=(+$('angle').value+1)%128;paintScene()},33);
 };
 $('walk').onclick=()=>{
   if(walk>=0){endWalk();redraw();return}
   tab('path');const last=plan(levels[isle]).path.length-1;
   walk=0;$('walk').textContent='Stop route';paintScene();drawMap();
   clock=setInterval(()=>{walk++;paintScene();drawMap();if(walk===last){clearInterval(clock);$('walk').textContent='Back to start'}},200);
 };
 $('objective').onchange=()=>{
    const w=copy(levels[isle]);w.rule=$('objective').value;
    const intro={gather:['FIND THREE KEYS','THEN REACH THE GATE'],sequence:['KEYS IN ORDER','FOLLOW THE ARROW'],ferry:['ONE KEY AT A TIME','RETURN TO THE GATE']};
    const automatic=[kit.maps[isle].story.intro,...Object.values(intro)];
    if(automatic.some(lines=>canonical(lines)===canonical(w.story.intro)))w.story.intro=intro[w.rule];
    change(w,'New route checked. Check the opening instructions in Story.');
    $('objective').value=levels[isle].rule;
 };
 $('grid').onclick=e=>point(pick(e,15));
 $('shuffle').onclick=()=>shuffle(false);$('longer').onclick=()=>shuffle(true);
 for(const [i,id] of fields.entries()){
   $(id).onchange=()=>{
     const w=copy(levels[isle]),text=$(id).value.trim().toUpperCase();
     if(!/^[A-Z1-5 ]+$/.test(text)){
        redraw();message('Previous wording kept. Use letters, spaces or digits 1 to 5.');return;
     }
     if(!i)w.title=text;else if(i<=2)w.story.intro[i-1]=text;else w.story.ending[0][i-3]=text;
     change(w,'Text updated.');
   };
 }
 for(const [c,name] of [['x','Orange'],['o','Outline'],['+','Highlight'],['.','Erase']]){
   const b=document.createElement('button');b.style.background=colors[c];b.title=name;b.setAttribute('aria-label',name);
   b.setAttribute('aria-pressed',c===ink);b.onclick=()=>{ink=c;for(const a of $('colors').children)a.setAttribute('aria-pressed',a===b)};
   $('colors').append(b);
 }
 for(const [id,values] of [['theme',Object.keys(kit.audio.music)],['tone',kit.audio.tones],['groove',kit.audio.grooves]]){
    $(id).add(new Option('Original',''));
    for(const name of values)$(id).add(new Option(name[0].toUpperCase()+name.slice(1),name));
    if(id==='theme'){
      const custom=new Option('Custom score','custom');
      custom.hidden=true;$(id).add(custom);
    }
    $(id).onchange=()=>{
       const n=copy(levels[isle]);
       if(id==='theme')$('tone').value=$('groove').value='';
       if($('theme').value==='custom'){
         if(id==='theme')return;
         if($(id).value)n.music[id]=$(id).value;else delete n.music[id];
       }else n.music=score(['theme','tone','groove'].map(k=>$(k).value),isle);
       change(n,'Music updated for '+n.title+'.');
    };
 }
 $('listen').onclick=()=>listen('field');$('pickup').onclick=()=>listen(4);$('clear').onclick=()=>listen(8);
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stopSong()});
 $('role').onchange=paintArt;
 $('art').onpointerdown=e=>{remember();painting=true;$('art').setPointerCapture(e.pointerId);dab(e)};
 $('art').onpointermove=dab;
 $('art').onlostpointercapture=()=>{painting=false;redraw();message('Drawing updated on all '+levels.length+' islands.')};
 $('project').onclick=()=>download(JSON.stringify(levels,null,2)+'\n',filesafe()+'.json','application/json');
 $('save').onclick=async()=>{
   try{const name=filesafe();download(await makeRom(rom,copy(levels)),name+'.gbc','application/octet-stream');message('Requested '+name+'.gbc · '+size()+'. Keep your project too.')}
   catch(err){message('Could not export. '+err.message)}
 };
 $('open').onclick=()=>$('file').click();
 $('file').onchange=async()=>{
   const f=$('file').files[0];if(!f)return;
   try{
     if(f.size>262144)throw Error();
     const next=checkImport(JSON.parse(await f.text()));
     remember();endWalk();levels=next;isle=0;redraw();message('Project opened. Undo returns to your previous islands.');
   }catch{message('Choose a project saved in this version of Island Studio. Your changes are safe.')}
   finally{$('file').value=''}
 };
 document.querySelectorAll('button,input,select').forEach(e=>e.disabled=false);
 redraw();message('Two islands · 128 views each · 2 MiB');
}
init().catch(err=>message('Open this file in a recent browser. '+err.message));
