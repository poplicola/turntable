// One hex digit per captured frame. These are the four channel status
// bits in NR52, including the release of a note as it fades away.
function chipDisplay(panel,player){
 let frames='',animation,previous=-1;
 const title=document.createElement('small'),line=document.createElement('div');
 title.textContent='Sound chip activity';
 title.title='The emulator reports which channels are on. A note may already have faded.';
 line.style.cssText='display:grid;grid-template-columns:repeat(4,1fr);gap:6px;margin:5px 0';
 const lamps=['Pulse 1','Pulse 2','Wave','Noise'].map(name=>{
  const lamp=document.createElement('span');
  lamp.textContent=name;
  lamp.style.cssText='font:600 12px system-ui;text-align:center;padding:7px 0;border:1px solid;border-radius:5px';
  line.append(lamp);
  return lamp
 });
 panel.append(title,line);
 function update(){
  cancelAnimationFrame(animation);
  if(!frames)return;
  const frame=Math.floor(player.currentTime*60);
  const bits=parseInt(frames[frame]||'0',16);
  if(bits!==previous){
   previous=bits;
   lamps.forEach((lamp,i)=>{
    const on=!!(bits&(1<<i));
    lamp.dataset.on=String(on);
    lamp.setAttribute('aria-label',lamp.textContent+(on?' on':' off'));
    lamp.style.background=on?'var(--mint)':'transparent';
    lamp.style.color=on?'#09212a':'var(--dim)';
    lamp.style.borderColor=on?'var(--mint)':'var(--line)'
   })
  }
  if(!player.paused&&!player.ended)animation=requestAnimationFrame(update)
 }
 for(const event of ['playing','pause','seeked','ended','loadedmetadata'])player.addEventListener(event,update);
 return data=>{frames=data||'';panel.hidden=!frames;update()}
}
