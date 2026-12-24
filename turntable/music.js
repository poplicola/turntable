// This editor is embedded in the offline HTML. The score passed to the preview
// is exactly the record written to bank zero. Playback is a chip approximation.
function musicIssue(w){
  try{TTExport.score(w,songbook)}
  catch(error){return error.message}
}
function drawMusic(){
  stopMusic()
  const custom=typeof draft.music==='object',preset=custom?'custom':draft.music||''
  el('music').value=preset
  el('compose').hidden=!custom
  if(custom){
    el('backing').value=draft.music.backing||'coast'
    el('notes').value=draft.music.notes.join(' ')
  }
  const title=el('music').selectedOptions[0].text
  text('musicSummary',preset?title:draft.theme==='orbit'?'Orbit':'Coast')
  el('listenHelp').hidden=preset==='off'
  checkMusic()
}
function checkMusic(){
  const problem=musicIssue(draft)
  text('musicError',problem||'')
  const count=draft.music?.notes?.length||0
  text('noteCount',count+(count===1?' step':' steps'))
  el('audition').disabled=!!problem||draft.music==='off'
}
el('music').onchange=e=>{
  checkpoint()
  const value=e.target.value
  if(value==='custom'){
    const backing=draft.music==='off'?'coast':draft.music||(draft.theme==='orbit'?'orbit':'coast')
    const notes=songbook.songs[backing].slice(9,25).map(n=>songbook.notes[n])
    draft.music={backing,notes}
  }else if(value)draft.music=value
  else delete draft.music
  redraw()
}
el('backing').onchange=e=>{
  checkpoint()
  draft.music.backing=e.target.value
  redraw()
}
el('notes').oninput=e=>{
  if(!typing)checkpoint()
  typing=true
  stopMusic()
  const raw=e.target.value.trim().toUpperCase()
  draft.music.notes=raw?raw.split(/\s+/):[]
  checkMusic()
  feedback()
}
el('notes').onblur=()=>{typing=false}

function renderLoop(score,rate){
  // The square channel retriggers on notes. Rests preserve the last
  // envelope. Wave-channel bass plays every second step, hats in between.
  const pitch=[0,1253,1517,1650,1714,1750,1783,1825,1849,1881,1547,1602,1673,1694,1798,1860,1871,1899,1915]
  const samples=rate*score[8]/59.7275
  const data=new Float32Array(Math.round(64*samples))
  let pulse=0,wave=0,noise=1,phase=0,amp=0,interval=0,decay=0
  for(let step=0;step<64;step++){
    const n=score[9+step],odd=step&1,j=73+(step&30)
    if(odd){phase=0;noise=0x7fff}
    if(n){
      interval=131072/(2048-pitch[n])/rate
      pulse=0
      amp=odd?4:6
      decay=64/(rate*(odd?3:5))
    }
    const bass=65536/(2048-score[j]-256*score[j+1])/rate
    const begin=Math.round(step*samples),end=Math.round((step+1)*samples)
    for(let i=begin;i<end;i++){
      pulse=(pulse+interval)%1
      wave=(wave+bass)%1
      let value=(pulse<0.5?1:-1)*Math.ceil(amp)+(Math.abs(wave*4-2)-1)*7
      amp=Math.max(0,amp-decay)
      if(odd&&i-begin<rate/32){
        // Noise uses a 15-bit shift register clocked by NR43.
        phase+=(step&2?8192:65536)/rate
        while(phase>=1){
          noise=(noise>>>1)|(((noise^(noise>>>1))&1)<<14)
          phase--
        }
        value+=(noise&1?1:-1)*(i-begin<rate/64?2:1)
      }
      data[i]=value*.018*Math.min(1,i/120,(data.length-1-i)/480)
    }
  }
  return data
}
let listening=null
function stopMusic(){
  if(!listening)return
  const context=listening
  listening=null
  context.close().catch(()=>{})
  text('audition','Listen')
}
el('audition').onclick=async()=>{
  if(listening){stopMusic();return}
  let context=null
  try{
    context=listening=new AudioContext()
    text('audition','Stop')
    text('musicError','')
    await context.resume()
    if(context!==listening)return
    const data=renderLoop(TTExport.score(draft,songbook),context.sampleRate)
    const source=context.createBufferSource()
    source.buffer=context.createBuffer(1,data.length,context.sampleRate)
    source.buffer.getChannelData(0).set(data)
    source.connect(context.destination)
    source.onended=()=>{if(listening===context)stopMusic()}
    source.start()
  }catch{
    if(context!==listening)return
    stopMusic()
    text('musicError','Audio preview unavailable. Play the ROM in an emulator to hear the music.')
  }
}
el('soundtrack').ontoggle=()=>{if(!el('soundtrack').open)stopMusic()}
document.addEventListener('visibilitychange',()=>{if(document.hidden)stopMusic()})
window.addEventListener('pagehide',stopMusic)
document.addEventListener('keydown',e=>{if(e.key==='Escape')stopMusic()})
for(const id of ['openPreview','paste','prompt','bake','load']){
  el(id).addEventListener('click',stopMusic)
}
