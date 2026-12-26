// The score book is the Python composer's set of eight-bar parts. Expand it
// here so the page works offline. Only ordinary melody and cue fields leave
// the editor. Keep the selected track's clock, key, instruments and switches.
function suiteRow(t,i){
 const original=compile({music:t.setting},t),music=!!(original[0]&1);
 const options=typeof t.setting==='string'?{theme:t.setting}:clone(t.setting);
 const name=options.theme&&options.theme!=='auto'?options.theme:t.fallback;
 const written=!!(options.notes||Object.keys(options.cues||{}).length);
 const plan=kit.book[name],root=original[2]>>4;
 const base=25+(root<10?root:root-12);
 const degree=n=>base+plan.scale[(n%7+7)%7]+12*Math.floor(n/7);
 return {t,i,original,options,name,plan,degree,root,music,written,
         take:music?t.take%plan.lines.length:0,selected:music&&!written}
}
function phraseFor(row,call,style='answer',melody=true){
 if(!row.music)return row.t.setting;
 const {degree,plan,root,original,options,take}=row;
 const score=clone(options),note=n=>pitches[degree(n)];
 const line=plan.lines[take];
 if(melody)score.notes=Array.from(line,(token,i)=>{
  if(token==='-')return '-';
  if(/[1-9]/.test(token))return note(Number(token)-1);
  const offset=token===token.toUpperCase()?plan.roots[i>>3]:0;
  return note(call['abc'.indexOf(token.toLowerCase())]+offset)
 }).join(' ');
 if(style!=='keep'&&(original[0]&2)){
  const top=call.map(n=>note(n+7)),clear=[...call,call[2]===7?0:7].map(note);
  let pickup=top,hurt=plan.hit.map(n=>pitches[13+root+n]);
  if(style==='quick'){
   pickup=[top[0],top[2]===top[0]?note(7+(call[0]+4)%8):top[2]];
   hurt=[hurt[0],hurt.at(-1)]
  }else if(style==='ripple'){
   pickup=[note(call[0]),...top];
   hurt=[hurt[0],pitches[13+root+plan.hit[0]-1],hurt.at(-1)]
  }
  score.cues={pickup:pickup.join(' '),clear:clear.join(' '),hurt:hurt.join(' ')}
 }
 return score
}
function opening(row){
 if(!row.music)return null;
 const degrees=Array.from({length:9},(_,i)=>row.degree(i));
 const call=Array.from(row.original.slice(16,24)).filter(Boolean).slice(0,3).map(n=>degrees.indexOf(n));
 return call.length===3&&!call.includes(-1)?call:null
}
function openThemeEditor(){
 const panel=$('suite'),inputs=[0,1,2].map(i=>$('call'+i));
 let rows=[],sample,source,call,initial,history=[],listener=null,raf;
 const chosen=()=>rows.filter(r=>r.selected);
 const different=r=>r.after.some((v,i)=>v!==r.original[i]);
 const pending=()=>chosen().filter(different);
 const text=(n,one,many=one+'s')=>n+' '+(n===1?one:many);
 function ready(){
  // A later edit belongs to its author. Never roll it back with this group.
  return history.filter(h=>historyList[h.i].length===h.depth&&
    JSON.stringify(tracks[h.i].setting)===h.after)
 }
 function status(){
  $('themeOpen').disabled=!tracks.some(t=>!['off','effects'].includes(t.setting));
  const n=ready().length;
  $('themeReceipt').hidden=!n;
  $('themeResult').textContent='Theme applied to '+text(n,'track')+'. Choose '+
   (files.length>1?'Save all maps':'Save JSON copy')+' to keep it.';
  $('themeUndo').textContent='Undo '+text(n,'track')
 }
 $('themeUndo').onclick=()=>{
  for(const {i} of ready())writeScore(i,historyList[i].pop());
  history=[];$('original').checked=false;paint()
 };
 function stop(){
  cancelAnimationFrame(raf);
  if(listener){release(listener);listener=null}
  $('themePlay').textContent='Play';$('callPlay').textContent='Hear';
  $('tour').textContent='Hear one bar per track';
  for(const b of $('shape').children)b.classList.remove('active')
 }
 function describe(r){
  const key=pitches[r.degree(0)].slice(0,-1);
  return key+' '+r.plan.mode+' · '+display(r.name)+' · '+Math.round(1800/r.original[1])+' BPM'
 }
 function options(r){
  const active=$('themePart').value,labels=labelsFor(r.t);
  $('themePart').replaceChildren();
  for(const key of ['run','title','rush','duel','pickup','hurt','clear','ending']){
   if(key==='duel'&&sprint(r.t)||key in cues&&!(r.original[0]&2))continue;
   option($('themePart'),key,labels[key]||names[key])
  }
  if(Array.from($('themePart').options).some(o=>o.value===active))$('themePart').value=active
 }
 function preview(r,reveal=false){
  sample=r;
  for(const item of rows){
   item.box.classList.toggle('picked',item===r);
   item.button.setAttribute('aria-pressed',String(item===r))
  }
  if(reveal){
   const list=$('choices'),top=r.box.getBoundingClientRect().top-list.getBoundingClientRect().top;
   if(top<0||top+r.box.offsetHeight>list.clientHeight)
    list.scrollTop+=top-list.clientHeight/2
  }
  $('sampleName').textContent=r.t.title;
  const original=$('before').checked;
  $('sampleKey').textContent=describe(r)+(original?' · Current':$('withMelody').checked?' · Take '+(r.take+1):'');
  $('nextTake').disabled=original||!$('withMelody').checked;
  const score=original?r.original:r.after;
  $('shape').replaceChildren();
  for(const [i,n] of score.slice(16,80).entries()){
   const step=document.createElement('span');
   step.style.height=n?Math.min(100,20+Math.max(0,n-r.degree(0)+4)*3)+'%':'2px';
   if(n&&!original&&$('withMelody').checked&&/[abc]/i.test(r.plan.lines[r.take][i]))step.className='quote';
   $('shape').append(step)
  }
  options(r)
 }
 function summary(){
  const selected=chosen(),changes=pending(),overwriting=changes.filter(r=>r.written);
  $('trackTotal').textContent=selected.length+' / '+rows.length;
  $('tour').disabled=!selected.length;
  $('applyTheme').disabled=!changes.length;
  $('applyTheme').textContent=changes.length?'Apply to '+text(changes.length,'track'):'Apply theme';
  $('scope').textContent=!selected.length?'Choose at least one track.':
   !changes.length&&!$('withMelody').checked&&$('cueStyle').value==='keep'?'Check Write melody or choose new game cues.':
   !changes.length?'These tracks already sound the same.':
   overwriting.length?'This changes written parts on '+text(overwriting.length,'track')+'.':
   'Each track keeps its tempo and instruments.'
 }
 function refresh(){
  stop();
  $('before').checked=false;
  for(const r of rows)if(r.music){
   r.score=phraseFor(r,call,$('cueStyle').value,$('withMelody').checked);
   r.after=compile({music:r.score},r.t);
   r.caption.textContent=call.map(n=>pitches[r.degree(n)]).join('  ')+
    ' · '+display(r.name)+(r.written?' · Written':'')+(!(r.original[0]&2)?' · Music only':'')
  }
  for(const [i,input] of inputs.entries())input.value=call[i];
  const untouched=initial.every((n,i)=>n===call[i]);
  $('fromTrack').hidden=untouched;
  $('callHint').textContent=(untouched&&opening(source)?'From ':'In the key of ')+source.t.title+
   '. Each track fits the notes to its own key.';
  preview(sample);summary()
 }
 function drawRow(r){
  const box=r.box=document.createElement('div'),label=document.createElement('label');
  const checkbox=r.checkbox=document.createElement('input');
  checkbox.type='checkbox';checkbox.checked=r.selected;checkbox.disabled=!r.music;
  checkbox.setAttribute('aria-label','Apply to '+r.t.title);
  checkbox.onchange=()=>{stop();r.selected=checkbox.checked;summary()};
  label.append(checkbox);
  const button=r.button=document.createElement('button');
  button.textContent=r.t.title;button.disabled=!r.music;
  button.setAttribute('aria-label','Preview '+r.t.title);
  button.onclick=()=>{stop();preview(r)};
  const caption=r.caption=document.createElement('small');
  if(r.written)caption.className='written';
  if(!r.music)caption.textContent=r.original[0]?'Effects only':'Silent';
  button.append(caption);box.append(label,button);$('choices').append(box)
 }
 function selectAll(selected){
  stop();
  for(const r of rows)if(r.music)r.selected=r.checkbox.checked=selected;
  summary()
 }
 function open(){
  halt();stop();
  rows=tracks.map(suiteRow);source=sample=rows[index].music?rows[index]:rows.find(r=>r.music);
  if(!source)return;
  initial=opening(source)||[0,2,4];call=initial.slice();
  $('choices').replaceChildren();
  $('withMelody').checked=true;$('cueStyle').value='answer';
  $('themePart').replaceChildren();
  for(const input of inputs){
   input.replaceChildren();
   for(let n=0;n<=8;n++)option(input,n,pitches[source.degree(n)])
  }
  $('protect').textContent=(rows.some(r=>r.written)?'Written tracks start unchecked. ':'')+
   'Pick a title to preview it. Check the tracks you want to change.';
  for(const r of rows)drawRow(r);
  refresh();panel.showModal();panel.scrollTop=0;preview(source,true)
 }
 function commit(){
  const changes=pending();
  if(!changes.length)return;
  history=changes.map(r=>{
   const depth=historyList[r.i].push(clone(r.t.setting));
   writeScore(r.i,r.score);
   return {i:r.i,depth,after:JSON.stringify(r.score)}
  });
  stop();panel.close();
  choose(changes.includes(sample)?sample.i:changes[0].i)
 }
 async function listen(kind){
  const button=$(kind==='tour'?'tour':kind==='call'?'callPlay':'themePlay');
  const cancel=button.textContent==='Stop';
  stop();if(cancel)return;
  try{
   const route=kind==='tour'?chosen():[sample];
   if(kind==='tour')$('before').checked=false;
   const active=$('themePart').value;
   const part=kind==='tour'?'bar':kind==='call'?4:cues[active]??active;
   const takes=route.map(row=>{
    const d=$('before').checked?row.original:row.after;
    if(kind==='call'){
     const hook=source.original.slice();
     hook.set([...call.map(source.degree),0],4);
     return {row,pcm:previewScore(hook,4,false)}
    }
    return {row,pcm:previewScore(d,part,sprint(row.t)),frames:d[1]}
   });
   if(!ac)ac=new AudioContext();
   const node=listener=ac.createBufferSource();
   node.buffer=ac.createBuffer(1,takes.reduce((n,t)=>n+t.pcm.length,0),24000);
   let at=0;
   for(const t of takes){
    node.buffer.getChannelData(0).set(t.pcm,at);
    t.start=at;at+=t.pcm.length
   }
   node.connect(ac.destination);node.onended=()=>{if(listener===node)stop()};
   button.textContent='Stop';
   await ac.resume();if(listener!==node)return;
   const start=ac.currentTime;
   node.start();started.add(node);
   let pos=0,last=-1;
   function tick(){
    if(listener!==node)return;
    const now=(ac.currentTime-start)*24000;
    while(pos+1<takes.length&&now>=takes[pos+1].start)pos++;
    const t=takes[pos];
    if(sample!==t.row||last<0)preview(t.row,true);
    const i=Math.floor((now-t.start)/(400*t.frames));
    if(i!==last){
     for(const [j,b] of Array.from($('shape').children).entries())b.classList.toggle('active',j===i);
     last=i
    }
    raf=requestAnimationFrame(tick)
   }
   if(part==='bar'||part==='run')tick()
  }catch(e){stop();error(e)}
 }
 $('themeOpen').onclick=open;
 $('themeCancel').onclick=()=>panel.close();
 panel.onclose=stop;
 $('applyTheme').onclick=commit;
 $('includeAll').onclick=()=>selectAll(true);
 $('excludeAll').onclick=()=>selectAll(false);
 $('fromTrack').onclick=()=>{call=initial.slice();refresh();listen('call')};
 $('idea').onclick=()=>{
  const pos=kit.contours.findIndex(c=>c.every((n,i)=>n===call[i]));
  call=kit.contours[(pos+1)%kit.contours.length].slice();
  refresh();listen('call')
 };
 for(const [i,input] of inputs.entries())input.onchange=()=>{call[i]=Number(input.value);refresh();listen('call')};
 $('cueStyle').onchange=$('withMelody').onchange=refresh;
 $('nextTake').onclick=()=>{sample.take=(sample.take+1)%sample.plan.lines.length;refresh()};
 $('themePlay').onclick=()=>listen('sample');
 $('tour').onclick=()=>listen('tour');
 $('callPlay').onclick=()=>listen('call');
 $('before').onchange=$('themePart').onchange=()=>{
  const keep=$('themePlay').textContent==='Stop';stop();preview(sample);
  if(keep)listen('sample')
 };
 return status
}

// Store the small text files directly in an offline ZIP. Never flatten day,
// night and sky maps that share a filename. No browser filesystem access.
function mapArchive(files,companions){
 const encode=s=>new TextEncoder().encode(s);
 const words=(...ns)=>new Uint8Array(ns.flatMap(n=>[n,n>>>8]));
 const ints=(...ns)=>new Uint8Array(ns.flatMap(n=>[n,n>>>8,n>>>16,n>>>24]));
 const docs=files.map(f=>({label:f.label,text:JSON.stringify(f.data,null,2)+'\n'})).concat(companions);
 const blocks=[],directory=[];
 let offset=0;
 for(const {label,text} of docs){
  if(label.split('/').some(p=>!p||p==='.'||p==='..'||/[\\:\0]/.test(p)))throw Error('Choose a simple map filename.');
  const name=encode('maps/'+label),data=encode(text);
  let crc=-1;
  for(const b of data){
   crc^=b;
   for(let i=0;i<8;i++)crc=(crc>>>1)^((crc&1)?0xedb88320:0)
  }
  // 2.0 reader, UTF-8, stored, midnight on 1 Jan 1980.
  const common=[words(20,0x800,0,0,33),ints(~crc,data.length,data.length),words(name.length,0)];
  blocks.push(ints(0x04034b50),...common,name,data);
  directory.push(ints(0x02014b50),words(20),...common,words(0,0,0),ints(0,offset),name);
  offset+=30+name.length+data.length
 }
 const size=directory.reduce((n,p)=>n+p.length,0);
 return new Blob([...blocks,...directory,ints(0x06054b50),words(0,0,docs.length,docs.length),
  ints(size,offset),words(0)],{type:'application/zip'})
}
function setUpArchive(){
 $('saveMaps').hidden=files.length<2;
 $('saveMaps').onclick=()=>{
  try{
   download(mapArchive(files,kit.companions),'maps.zip');
   if(kit.example){
     $('where').textContent='These are the full '+kit.example.name+' example maps with your score. Unzip into a new folder. Use Save music only if you already have a remix.';
     $('command').textContent='';$('saved').hidden=false;return
   }
   $('where').textContent='Unzip into a fresh folder. If your project has a brief.json, keep a copy beside the maps folder.';
   $('command').textContent='python3 start.py build maps';$('saved').hidden=false
  }catch(e){error(e)}
 };
}
