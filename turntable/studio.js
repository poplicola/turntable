// In-page compiler. Editing a draft never replaces the last good cartridge
// until all the new bearings have been packed and validated.
let pages=kit?kit.pages.map(TTExport.base64):[]
let compiled=kit?TTExport.compile(world,kit.cores,pages):null
const sourceOf=d=>{
  const rows=a=>Array.from({length:15},(_,i)=>a.slice(i*15,i*15+15).join(''))
  return {...d,title:d.title.trim(),map:rows(d.map),heights:rows(d.heights)}
}

function refreshDownload(){
  if(!kit)return
  el('followHelp').hidden=!game.auto_walk
  text('size',compiled.length===524288?'512 KiB':(compiled.length/1048576)+' MiB')
  el('rom').title='Download '+slug(game.title)+'.gbc'
}
function makeCanvas(view){
  const c=document.createElement('canvas')
  c.width=256;c.height=224
  const context=c.getContext('2d'),frame=context.createImageData(256,224)
  const pixels=view.rgb
  for(let i=0,j=0;i<pixels.length;i+=3,j+=4){
    frame.data[j]=pixels[i];frame.data[j+1]=pixels[i+1];frame.data[j+2]=pixels[i+2];frame.data[j+3]=255
  }
  context.putImageData(frame,0,0)
  return c
}
function applyScene(fresh,newViews,newImages,newPages){
  const next=TTExport.compile(fresh,kit.cores,newPages)
  stop()
  views=newViews;images=newImages;world=fresh
  pages=newPages;compiled=next
  game=fromJson(world);total=views.length;quarter=total/4
  items=cells(game);start=game.map.indexOf('@');exit=game.map.indexOf('>')
  el('dial').max=total-1
  el('bars').replaceChildren()
  bars=views.map(makeBar)
  text('title',game.title);document.title=game.title+' · Turntable'
  text('subtitle',(game.camera||'orthographic')+' / '+total+' views / '+game.rule)
  refreshDownload()
  ready=true
  reset()
}
async function bake(){
  if(!kit||issue()||el('bake').disabled)return
  const fresh=sourceOf(draft),stamp=JSON.stringify(draft)
  stop()
  const newImages=[],newViews=[],newPages=[]
  const pal=TTTerrain.palettes(fresh)
  el('edit').inert=true;el('camera').disabled=true
  const status=el('progress')
  status.hidden=false
  try{
    for(let i=0;i<fresh.views;i++){
      if(i%4===0){
        text('progress','Drawing view '+(i+1)+' of '+fresh.views+'…')
        await new Promise(resolve=>setTimeout(resolve,0))
      }
      const {rgb,xy,actors}=TTTerrain.render(fresh,i)
      const rendered=TTPack.pack(rgb,xy,pal,i,actors)
      newPages.push(rendered.data)
      newImages.push(makeCanvas(rendered))
      newViews.push({actors:Array.from(actors),...rendered.stats,xy:Array.from({length:225},(_,k)=>[xy[2*k],xy[2*k+1]])})
    }
    if(stamp!==JSON.stringify(draft))throw Error('Your draft changed. Build again.')
    applyScene(fresh,newViews,newImages,newPages)
    draft=fromJson(fresh)
    text('progress','')
    workspace(false)
    window.scrollTo(0,0)
    el('rom').focus({preventScroll:true})
  }catch(err){
    text('progress','')
    text('problems',err.message)
  }finally{
    el('edit').inert=false;el('camera').disabled=false
    status.hidden=true
  }
}
if(kit){
  refreshDownload()
  el('rom').onclick=()=>!unbuilt()&&download(new Blob([compiled],{type:'application/octet-stream'}),slug(world.title)+'.gbc')
  el('bake').onclick=bake
  el('rombar').hidden=el('bake').hidden=el('starterbox').hidden=el('exchange').hidden=false
  el('cliOnly').hidden=true
  el('intro').textContent='Build to preview and download your ROM. Save JSON before closing to keep your map.'
  for(const [key,scene] of Object.entries(kit.examples)){
    const option=document.createElement('option')
    option.value=key;option.textContent=scene.title
    el('starter').append(option)
  }
  el('starter').onchange=e=>{
    const chosen=kit.examples[e.target.value]
    if(chosen){
      checkpoint();draft=fromJson(chosen);cursor=draft.map.indexOf('@');redraw()
      text('import-status','Example loaded. Undo to return to the previous draft.')
    }
    e.target.value=''
  }
}

const aiPrompt=`Design an original playable island for Turntable on Game Boy Color. Return just one JSON object, no commentary. Use only these fields.
- title: 1–16 uppercase ASCII letters, spaces or digits, trimmed.
- map: exactly 15 strings of exactly 15 characters. The outermost rows and columns must be all ~ water. Use . grass, = trail, + bridge, ^ pine, # rock, T tower, H house, exactly one @ start, one > exit and 1–5 * pickups.
- Only . = + @ * > are walkable. Connect the start, all pickups and the exit with horizontal or vertical steps. Check row lengths and reachability before replying.
- theme: meadow, ember, frost or orbit. hero: scout, mage, bot or astronaut. item: gem, star or key. rule: gather, sequence (row order) or ferry (one at a time to the gate).
- Set camera to "perspective". Sculpt a ridge with terraces, a # summit on level 3 and a low crossing. Keep the starting view clear.
- Optional views: 16, 32 or 64. Optional auto_walk: boolean. Include heights: 15 strings of 15 digits each from 0 to 3. Water and bridges are always 0 and steps may change by at most one level.
- Optional story object: intro is a page, signals is an array of up to one page per pickup in collection order, ending is an array of up to 3 pages. Each page is an array of two lines. Use 1–20 characters per line, uppercase A–Z, spaces or digits 1–5 only.
- Optional frequency: up to 5 letters from N E S W, for example WNES. The player tunes these headings at the gate.
- Optional bridges: an array like [{"x":4,"z":5,"bearing":1}]. Use only on + cells, with zero-based column x and row z. Bearing is the number of right quarter turns from the start, from 0 through 3. Separate rotating bridges with a landing.
- Optional colors: object with any of grass, water, path, roof, tree, rock as keys and #rrggbb strings as values.
My island idea: `
function transfer(copy,content=aiPrompt){
  const field=el('transferText')
  text('transferTitle',copy?'Copy AI prompt':'Paste JSON')
  text('transferHint',copy?'Copy this prompt into your AI chat and add your island idea. Bring the JSON back here.':'Paste a Turntable map or a JSON code block. Loading it replaces the draft. You can undo this.')
  text('transferError','')
  text('applyTransfer',copy?'Done':'Load map')
  field.readOnly=copy
  if(copy)field.value=content
  else field.value=''
  el('transfer').showModal()
  field.focus()
  if(copy)field.select()
}
el('blank').onclick=()=>{
  checkpoint()
  draft={...draft,frequency:'',story:{},bridges:[],camera:'perspective',title:'NEW ISLAND',map:Array(225).fill('~'),heights:Array(225).fill('0')}
  levels=false;brush='.';cursor=112
  redraw()
  text('import-status','Paint land, then place a start, a pickup and an exit. Undo restores your map.')
}
el('prompt').onclick=async()=>{
  const remix=el('remix').checked
  const content=remix?aiPrompt.slice(0,aiPrompt.lastIndexOf('My island idea'))+
    'Revise the map below. Preserve details I haven’t asked you to change. Fix any map errors.\n'+
    JSON.stringify(sourceOf(draft),null,2)+'\nMy changes: ':aiPrompt
  el('remix').checked=false
  try{
    await navigator.clipboard.writeText(content)
    text('import-status',(remix?'Prompt and map copied. ':'Prompt copied without the map. ')+'Paste into your chat, add your idea, then use Paste JSON here.')
  }catch{transfer(true,content)}
}
el('paste').onclick=()=>transfer(false)
el('cancelTransfer').onclick=()=>el('transfer').close()
el('applyTransfer').onclick=()=>{
  const field=el('transferText')
  if(field.readOnly){el('transfer').close();return}
  try{
    if(new Blob([field.value]).size>65536)throw Error('World JSON must be at most 64 KiB.')
    const raw=field.value.trim()
    const block=raw.match(/^```(?:json)?\s*([\s\S]*?)\s*```$/i)
    const next=parseDraft(block?block[1]:raw)
    checkpoint();draft=next;cursor=next.map.indexOf('@')
    el('transfer').close()
    redraw()
    text('import-status','Map loaded. Undo to return to your previous draft.')
  }catch(error){
    text('transferError',error instanceof SyntaxError?'Check the JSON syntax. Paste just the map or one JSON code block.':error.message)
  }
}
