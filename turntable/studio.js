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
function packTerrain(fresh,pal,angle,lens){
  const {rgb,xy,actors}=TTTerrain.render(fresh,angle,lens)
  const parity=Number.isInteger(lens)?angle:lens*4
  return {xy,actors,rendered:TTPack.pack(rgb,xy,pal,parity,actors)}
}
function packView(fresh,pal,angle,lens){
  const {xy,actors,rendered}=packTerrain(fresh,pal,angle,lens)
  const frame={actors:Array.from(actors),...rendered.stats,xy:Array.from({length:225},(_,k)=>[xy[2*k],xy[2*k+1]])}
  return {data:rendered.data,image:makeCanvas(rendered),frame}
}
// Pack only the north-facing images and the heights used in circular shots.
// Keep the previous ROM and any in-progress route intact on cancel or error.
const reel=el('reel'),dial=el('reelDial'),preview=el('reelPlay')
let previewRequest=0,previewToken=0
function pausePreview(){
  cancelAnimationFrame(previewRequest)
  previewRequest=0
  text('reelPlay',dial.value===dial.max?'Replay':'Play')
}
function cancelPreview(){
  ++previewToken
  pausePreview()
  preview.onclick=dial.oninput=null
}
reel.onclose=cancelPreview
el('reelDone').onclick=()=>reel.close()
document.addEventListener('visibilitychange',()=>{if(document.hidden&&reel.open)pausePreview()})
el('openPreview').onclick=async()=>{
  if(!kit||issue()||!draft.cinema?.shots.length)return
  cancelPreview()
  const run=previewToken,w=draft,fresh=sourceOf(w),pal=TTTerrain.palettes(fresh)
  const frames=[],pictures=[],data=[]
  dial.disabled=preview.disabled=true
  dial.value=0
  text('reelTime','')
  text('reelPlay','Play')
  text('reelNotice','Preparing camera…')
  el('reelScreen').getContext('2d').clearRect(0,0,160,144)
  reel.showModal()
  try{
    const circles=new Set(fresh.cinema.shots.filter(s=>s.circle).map(s=>s.lens))
    if(fresh.cinema.orbit)circles.add(2)
    const count=9+circles.size*(fresh.views-1)
    let packed=0
    for(const [i,[angle,depth]] of TTExport.lenses(fresh).entries()){
      if(angle!==0&&!circles.has(depth))continue
      if(packed++%4===0){
        text('reelNotice','Preparing view '+packed+' of '+count+'…')
        await new Promise(resolve=>setTimeout(resolve,0))
      }
      if(run!==previewToken||!reel.open)return
      const view=packView(fresh,pal,angle,depth)
      pictures[i]=view.image;frames[i]=view.frame;data[i]=view.data
    }
    const track=TTExport.track(fresh,data),last=track.length/3-1
    function paintFrame(frame){
      showFrame(el('reelScreen'),w,track,frame,frames,pictures)
      dial.value=frame
      text('reelTime',((frame+1)/rate).toFixed(1)+'s')
      let remaining=frame,index=0
      for(const shot of w.cinema.shots){
        if(remaining<shot.frames)break
        remaining-=shot.frames
        ++index
      }
      const count=w.cinema.shots.length
      text('reelNotice',(index===count?'Return to start':'Shot '+(index+1)+' of '+count)+' · Frame '+(frame+1)+' of '+(last+1))
    }
    function play(){
      if(previewRequest){pausePreview();return}
      const first=+dial.value===last?0:+dial.value,start=performance.now()
      function tick(now){
        const frame=clamp(first+Math.floor((now-start)*rate/1000),first,last)
        paintFrame(frame)
        if(frame===last)pausePreview()
        else previewRequest=requestAnimationFrame(tick)
      }
      text('reelPlay','Pause')
      tick(start)
    }
    dial.max=last
    dial.disabled=preview.disabled=false
    dial.oninput=()=>{pausePreview();paintFrame(+dial.value)}
    preview.onclick=play
    play()
  }catch(err){text('reelNotice',err.message)}
}

function applyScene(fresh,newViews,newImages,newPages){
  const next=TTExport.compile(fresh,kit.cores,newPages)
  stop()
  views=newViews;images=newImages;world=fresh
  pages=newPages;compiled=next
  film=TTExport.track(world,pages)
  game=fromJson(world);total=world.views;quarter=total/4
  items=cells(game);start=game.map.indexOf('@');exit=game.map.indexOf('>')
  el('dial').max=total-1
  el('bars').replaceChildren()
  barLens=0;bars=views.slice(0,total).map(makeBar)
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
  el('edit').inert=true;el('camera').disabled=el('newProject').disabled=true
  const status=el('progress')
  status.hidden=false
  try{
    const poses=TTExport.lenses(fresh)
    for(const [i,[angle,depth]] of poses.entries()){
      if(i%4===0){
        text('progress','Drawing view '+(i+1)+' of '+poses.length+'…')
        await new Promise(resolve=>setTimeout(resolve,0))
      }
      const view=packView(fresh,pal,angle,depth)
      newPages.push(view.data);newImages.push(view.image);newViews.push(view.frame)
    }
    if(stamp!==JSON.stringify(draft))throw Error('Your draft changed. Build again.')
    applyScene(fresh,newViews,newImages,newPages)
    draft=fromJson(fresh)
    text('progress','')
    workspace(false)
    window.scrollTo(0,0)
    el(hasOpening()?'opening':'rom').focus({preventScroll:true})
  }catch(err){
    text('progress','')
    text('problems',err.message)
  }finally{
    el('edit').inert=false;el('camera').disabled=el('newProject').disabled=false
    status.hidden=true
  }
}
let readPrize
if(kit){
  refreshDownload()
  el('rom').onclick=()=>!unbuilt()&&download(new Blob([compiled],{type:'application/octet-stream'}),slug(world.title)+'.gbc')
  el('bake').onclick=bake
  el('rombar').hidden=el('bake').hidden=el('starterbox').hidden=el('exchange').hidden=false
  el('cliOnly').hidden=true
  el('intro').textContent='Build to play and download your ROM. Save JSON before closing to keep your edits.'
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

// Match postcards.read_png. RGB555 conversion precedes the four-color
// check so an exact 160 × 112 source packs identically in either editor.
function pngPostcard(rgba){
  const blocks=[],groups=new Map(),palettes=[]
  for(let y=0;y<14;y++)for(let x=0;x<20;x++){
    const block=[]
    for(let j=0;j<64;j++){
      const at=4*((8*y+(j>>3))*160+8*x+(j&7))
      if(rgba[at+3]!==255)throw Error('Use an opaque PNG.')
      block.push(((rgba[at]<<16)|(rgba[at+1]<<8)|rgba[at+2])&0xf8f8f8)
    }
    blocks.push(block)
    const group=[...new Set(block)].sort((a,b)=>a-b)
    if(group.length>4)throw Error('Tile ('+x+', '+y+') uses '+group.length+' colors. Use up to four per 8 × 8 tile.')
    groups.set(group.join(','),group)
  }
  for(const group of [...groups.values()].sort((a,b)=>b.length-a.length)){
    let best=null,cost=Infinity
    for(const palette of palettes){
      const extra=group.filter(c=>!palette.has(c)).length
      if(palette.size+extra<=4&&extra<cost){best=palette;cost=extra}
    }
    if(!best){best=new Set();palettes.push(best)}
    for(const c of group)best.add(c)
  }
  if(palettes.length>7)throw Error('This image needs '+palettes.length+' palettes. Use up to seven.')
  const sum=c=>(c>>16)+(c>>8&255)+(c&255)
  const ordered=palettes.map(p=>[...p].sort((a,b)=>sum(a)-sum(b)||a-b))
  const colors=ordered.map(p=>p.map(c=>'#'+c.toString(16).padStart(6,'0')).concat(Array(4-p.length).fill('#000000')))
  const rows=Array(112).fill(''),tiles=Array(14).fill('')
  blocks.forEach((block,i)=>{
    const owner=palettes.findIndex(p=>block.every(c=>p.has(c)))
    tiles[Math.floor(i/20)]+=owner
    block.forEach((c,j)=>{rows[8*Math.floor(i/20)+(j>>3)]+='.o+x'[ordered[owner].indexOf(c)]})
  })
  const card={palettes:colors,tiles,rows}
  TTExport.packCard(card)
  return card
}
// Optional conversion for art that doesn't fit the exact import rules.
// Build palettes from whole tiles, then reduce the least conspicuous
// one-off details until the picture fits the 240-pattern limit.
function fitPostcard(rgba){
  const blocks=Array.from({length:280},(_,i)=>Array.from({length:64},(_,j)=>{
    const k=4*((8*Math.floor(i/20)+(j>>3))*160+8*(i%20)+(j&7))
    return [rgba[k],rgba[k+1],rgba[k+2]]
  }))
  const cost=(a,b)=>3*(a[0]-b[0])**2+4*(a[1]-b[1])**2+2*(a[2]-b[2])**2
  function nearest(pixel,palette){
    let winner=0
    for(let i=1;i<palette.length;i++)if(cost(pixel,palette[i])<cost(pixel,palette[winner]))winner=i
    return winner
  }
  function paletteOf(tiles){
    const pixels=tiles.flat()
    // Split the cluster with the most total color error.
    const centers=[pixels[0]]
    for(let pass=0;pass<10;pass++){
      const sums=centers.map(()=>[0,0,0,0,0,null,0])
      for(const p of pixels){
        const k=nearest(p,centers),s=sums[k],d=cost(p,centers[k])
        s[0]+=p[0];s[1]+=p[1];s[2]+=p[2];s[3]++;s[4]+=d
        if(s[6]<d){s[5]=p;s[6]=d}
      }
      sums.forEach((s,i)=>{
        if(s[3])centers[i]=s.slice(0,3).map(n=>Math.min(248,Math.round(n/(8*s[3]))*8))
      })
      if(pass%2===1&&centers.length<4){
        const split=sums.sort((a,b)=>b[4]-a[4])[0]
        centers.push(split[5]||centers[0])
      }
    }
    const light=([r,g,b])=>r*3+g*4+b*2
    return centers.sort((a,b)=>light(a)-light(b))
  }
  let palettes=[paletteOf(blocks)]
  const error=(block,palette)=>block.reduce((d,p)=>d+cost(p,palette[nearest(p,palette)]),0)
  function assign(){
    return blocks.map(block=>{
      const scores=palettes.map(p=>error(block,p)),best=Math.min(...scores)
      return {owner:scores.indexOf(best),best}
    })
  }
  while(palettes.length<7){
    const assignment=assign()
    const ranked=blocks.map((b,i)=>[i,assignment[i].best]).sort((a,b)=>b[1]-a[1])
    // Seed each new group with an underrepresented, high-error tile.
    palettes.push(paletteOf([blocks[ranked[0][0]]]))
    const next=assign()
    palettes=palettes.map((p,i)=>{
      const tiles=blocks.filter((_,k)=>next[k].owner===i)
      return tiles.length?paletteOf(tiles):p
    })
  }
  const owners=assign().map(a=>a.owner)
  const patterns=blocks.map((block,i)=>block.map(c=>nearest(c,palettes[owners[i]])).join(''))
  const counts=new Map()
  for(const p of patterns)counts.set(p,(counts.get(p)||0)+1)
  if(counts.size>240){
    // Restrict replacements to singletons. Preserve the target pattern
    // afterwards so a second merge cannot move already matched pixels.
    const prices=palettes.map(p=>p.map(c=>p.map(d=>cost(c,d))))
    const pairs=[]
    for(const [i,p] of patterns.entries())if(counts.get(p)===1){
      const price=prices[owners[i]]
      for(const q of counts.keys())if(q!==p){
        let loss=0
        for(let j=0;j<64;j++)loss+=price[p[j]][q[j]]
        pairs.push({i,p,q,loss})
      }
    }
    for(const {i,p,q} of pairs.sort((a,b)=>a.loss-b.loss)){
      if(counts.size<=240)break
      if(counts.get(p)!==1||!counts.has(q))continue
      patterns[i]=q;counts.delete(p);counts.set(q,counts.get(q)+1)
    }
  }
  const rows=Array(112).fill(''),tiles=Array(14).fill('')
  patterns.forEach((p,i)=>{
    tiles[Math.floor(i/20)]+=owners[i]
    for(let j=0;j<64;j++)rows[8*Math.floor(i/20)+(j>>3)]+='.o+x'[p[j]]
  })
  const hex=c=>c.toString(16).padStart(2,'0')
  const card={palettes:palettes.map(p=>p.map(rgb=>'#'+rgb.map(hex).join(''))),tiles,rows}
  TTExport.packCard(card)
  return card
}
async function readPNG(file,exactCard=false){
  if(file.size>8*1024*1024)throw Error('Choose a PNG no larger than 8 MiB.')
  const header=new DataView(await file.slice(0,24).arrayBuffer())
  if(header.byteLength<24||header.getUint32(0)!==0x89504e47||header.getUint32(4)!==0x0d0a1a0a||
     header.getUint32(12)!==0x49484452)throw Error('Choose a PNG image.')
  const width=header.getUint32(16),height=header.getUint32(20)
  if(!width||!height||width>4096||height>4096)throw Error('Use a PNG up to 4096 × 4096.')
  if(exactCard&&(width!==160||height!==112))throw Error('Choose a 160 × 112 PNG or turn on Fit art.')
  const image=new Image()
  image.src=await new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(Error('Could not read this PNG.'))
    reader.onload=()=>resolve('data:image/png;base64,'+reader.result.split(',')[1])
    reader.readAsDataURL(file)
  })
  await image.decode()
  return {image,width,height}
}
async function readPicture(file,fit){
  const {image,width,height}=await readPNG(file,!fit)
  const canvas=document.createElement('canvas')
  canvas.width=160;canvas.height=112
  const ctx=canvas.getContext('2d')
  if(fit){
    ctx.fillStyle='#101830'
    ctx.fillRect(0,0,160,112)
  }
  const scale=Math.max(160/width,112/height)
  ctx.imageSmoothingEnabled=scale<1
  const w=Math.ceil(width*scale),h=Math.ceil(height*scale)
  ctx.drawImage(image,Math.floor((160-w)/2),Math.floor((112-h)/2),w,h)
  const pixels=ctx.getImageData(0,0,160,112).data
  try{return pngPostcard(pixels)}
  catch(err){
    if(!fit)throw err
    return fitPostcard(pixels)
  }
}
readPrize=readPicture
el('addPictures').onclick=()=>el('pictureFiles').click()
el('pictureFiles').onchange=async()=>{
  const input=el('pictureFiles'),files=Array.from(input.files)
  input.value=''
  if(!files.length||loadingPictures)return
  const count=draft.story.ending?.length||0,stamp=JSON.stringify(draft),fit=el('fitPicture').checked
  let name=''
  loadingPictures=true
  pictureControls()
  el('pictureStatus').classList.remove('bad')
  text('pictureStatus','Reading art…')
  try{
    if(!count||files.length!==1&&files.length!==count)
      throw Error('Choose one PNG to repeat or one for each ending page.')
    const pictures=[]
    for(const file of files){
      name=file.name
      pictures.push(await readPicture(file,fit))
    }
    name=''
    if(JSON.stringify(draft)!==stamp)throw Error('Your draft changed. Choose the pictures again.')
    checkpoint()
    draft.camera='perspective'
    draft.cinema??={zoom:true,shots:[],flight:null,orbit:false}
    draft.postcards=Array.from({length:count},(_,i)=>pictures[i]||pictures[0])
    redraw()
    text('pictureStatus','Art ready. Build your game to see the ending.')
  }catch(err){
    text('pictureStatus',(name?name+' · ':'')+err.message)
    el('pictureStatus').classList.add('bad')
  }finally{
    loadingPictures=false
    pictureControls()
  }
}

const aiPrompt=`Design an original playable island for Turntable on Game Boy Color. Return just one JSON object, no commentary. Use only these fields.
- title: 1–16 uppercase ASCII letters, spaces or digits, trimmed.
- map: exactly 15 strings of exactly 15 characters. The outermost rows and columns must be all ~ water. Use . grass, = trail, + bridge, ^ pine, # rock, T tower, H house, exactly one @ start, one > exit and 1–5 * pickups.
- Only . = + @ * > are walkable. Connect the start, all pickups and the exit with horizontal or vertical steps. Check row lengths and reachability before replying.
- theme: meadow, ember, frost or orbit. hero: scout, mage, bot or astronaut. item: gem, star or key. rule: gather, sequence (row order) or ferry (one at a time to the gate).
- Set camera to "perspective". Sculpt a ridge with a # summit on level 3 and a low crossing. Optional terrain is "terraced" by default. For smooth hills use "rolling" with meadow, frost or ember. Keep the starting view clear.
- Optional views: 16, 32 or 64. Optional auto_walk: boolean. For a race, set seconds to an integer from 1 to 255. Omit seconds for untimed games. Include heights: 15 strings of 15 digits each from 0 to 3. Water and bridges are always 0 and steps may change by at most one level.
- Optional story object: intro is a page, signals is an array of up to one page per pickup in collection order, ending is an array of up to 3 pages. Each page is an array of two lines. Use 1–20 characters per line, uppercase A–Z, spaces or digits 1–5 only.
- Optional frequency: up to 5 letters. Use compass headings like WNES or a tap sequence like AAB (short, short, long). Never mix these.
- Optional tides: up to 16 {"x":5,"z":4,"bearing":1} entries on = trails at height 0. All share a bearing from 0 to 3. Leave solid land before a bridge or overpass.
- Optional bridges: an array like [{"x":4,"z":5,"bearing":1}]. Use only on + cells, with zero-based column x and row z. Bearing is the number of right quarter turns from the start, from 0 through 3. Separate rotating bridges with a landing.
- For an overpass, add "crossings":[{"x":7,"z":7,"axis":"x"}] on terraced terrain. Use up to three, with x and z from 2 to 12. Put = at height 0 in the center. The height 2 deck runs east–west for axis "x" or north–south for "z". Both approaches along that axis must be walkable at height 2 or 3. The two perpendicular approaches must be walkable at height 0 or 1. Leave a tile between crossings. Keep patrols off the center. You can't switch levels, take off or land there. Connect the routes elsewhere if both are needed.
- With at least one shot, add "light":"dawn" or "light":"mist" inside cinema to reveal the island over 64 frames.
- Add "circle":"left" or "circle":"right" to a shot to circle its target once (at least 2*views + 1 frames plus 48 after shot one). Omit orbit if the first shot circles.
- Optional cinema (perspective only): {"shots":[{"x":7,"z":7,"lens":2,"frames":72}],"zoom":true,"flight":1}. For up to 8 shots set x and z to whole numbers 0–14, lens to 0 (ground), 1 (survey) or 2 (whole island) and frames to 12–240. Hold the first, pan to each next, then return automatically to the start. Set orbit to true to turn once during shot 1 (requires lens 2 and at least 2 × views + 1 frames). Zoom is boolean. Flight unlocks after the specified number of pickups, 0 for immediate or null to disable.
- Optional patrol: [[x1,z1],[x2,z2]] adds a red ghost. Use a horizontal or vertical lane of reachable grass or trail at one height. Requires cinema. Leave a safe detour to every goal.
- Optional music: coast or orbit for an adventure, lighthouse for a sea voyage, dusk for a slower song, chase for a race or off for effects only. Or use {"backing":"coast","notes":["E4","G4","B4","-","E5","D5","B4","-"]} as the music field. Use 8, 16, 32 or 64 notes.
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
  delete draft.cinema
  delete draft.patrol
  delete draft.crossings
  delete draft.tides
  delete draft.postcards
  // Keep reusable sprites. The old mission and flight mode are gone.
  delete draft.art?.goal
  delete draft.art?.wing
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
    if(new Blob([field.value]).size>131072)throw Error('World JSON must be at most 128 KiB.')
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
