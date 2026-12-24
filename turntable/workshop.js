// The editable proof is one packed view. Never replace the playable game
// or expose its download until every view of a new build has succeeded.
for(const id of ['newProject','workbench','spriteTools'])el(id).hidden=false
el('edit').firstElementChild.append(el('map-tools'))
el('workbench').append(el('valid'),el('actions'))

function proof(canvas,w,bearing){
  const fresh=sourceOf(w)
  const {image,frame}=packView(fresh,TTTerrain.palettes(fresh),bearing,0)
  const ctx=canvas.getContext('2d')
  ctx.drawImage(image,0,0)
  for(const [i,tile] of w.map.entries()){
    if(!'@*>'.includes(tile))continue
    const [x,y]=frame.xy[i],base=frame.actors[i]
    if(tile==='*')sprite(ctx,w.item,x-4,y-12,true,base,w)
    else sprite(ctx,tile==='@'?w.hero:w.theme==='orbit'?'lander':'portal',x-8,y-16,tile==='@',base,w)
  }
  return frame
}

const relief=el('relief'),liveDial=el('liveDial')
let liveFrame,liveRequest,sculpt='livePaint'
function refreshLive(){
  if(el('edit').hidden)return
  liveDial.max=draft.views-1
  text('bearing',+(+liveDial.value*360/draft.views).toFixed(1)+'°')
  for(const kind of ['hero','item']){
    const ctx=el(kind+'Thumb').getContext('2d')
    ctx.clearRect(0,0,16,16)
    sprite(ctx,draft[kind],0,0,true,0,draft)
  }
  if(liveRequest)return
  liveRequest=requestAnimationFrame(()=>{
    liveRequest=0
    if(el('edit').hidden)return
    try{
      liveFrame=proof(relief,draft,+liveDial.value)
      text('liveStatus',liveFrame.tiles+' / 240 tiles')
    }catch(error){
      liveFrame=null
      text('liveStatus','Preview unavailable')
      relief.getContext('2d').clearRect(0,0,256,224)
      text('problems',error.message)
    }
    markLive()
  })
}
function markLive(){
  const ctx=el('focusCell').getContext('2d')
  ctx.clearRect(0,0,256,224)
  if(!liveFrame||cursor<0)return
  const [x,y]=liveFrame.xy[cursor]
  for(const [color,width] of [['#142b29',3],['#ffde7e',1.5]]){
    ctx.beginPath()
    ctx.moveTo(x-7,y);ctx.lineTo(x,y-5);ctx.lineTo(x+7,y);ctx.lineTo(x,y+5);ctx.closePath()
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke()
  }
}
liveDial.oninput=refreshLive
for(const [id,d] of [['liveLeft',-1],['liveRight',1]])el(id).onclick=()=>{
  liveDial.value=mod(+liveDial.value+d,draft.views)
  refreshLive()
}
function selectSculpt(id){
  sculpt=id
  for(const b of el('sculptTools').children)pressed(b.id,b.id===id)
  text('liveHelp',id==='livePaint'?'Paint in either view, or raise and lower land in the live view.':
    'Drag on the live view to '+id+' land one level. Water and bridges stay at zero.')
}
for(const b of el('sculptTools').children)b.onclick=()=>selectSculpt(b.id)
for(const id of ['terrain','levels'])el(id).addEventListener('click',()=>selectSculpt('livePaint'))

// Keep the foot points frozen during each stroke. Raising a hill should
// never accidentally paint the ground that moves underneath it.
function nearestFoot(e,frame){
  const r=relief.getBoundingClientRect()
  const x=(e.clientX-r.left)*256/r.width,y=(e.clientY-r.top)*224/r.height
  let best=-1,dist=120
  frame.xy.forEach(([u,v],i)=>{
    const d=(x-u)**2+2*(y-v)**2
    if(d<dist){dist=d;best=i}
  })
  return best
}
function applySculpt(i){
  if(picking){aimAt(i);return}
  if(sculpt==='livePaint'){paint(i);return}
  if('~+'.includes(draft.map[i]))return
  const next=String(clamp(+draft.heights[i]+(sculpt==='raise'?1:-1),0,3))
  if(next===draft.heights[i])return
  if(!paintStroke?.applied)checkpoint()
  if(paintStroke)paintStroke.applied=true
  draft.heights[i]=next
  feedback()
}
function pointLive(e){
  if(!liveFrame||paintStroke&&paintStroke.pointer!==e.pointerId)return
  const i=nearestFoot(e,paintStroke?.frame||liveFrame)
  if(i<0)return
  if(paintStroke?.seen&&!paintStroke.seen.has(i)){
    paintStroke.seen.add(i)
    applySculpt(i)
  }
  cursor=i;updateGrid()
}
relief.onpointerdown=e=>{
  if(paintStroke||e.button!==0||!liveFrame)return
  if(picking){
    const i=nearestFoot(e,liveFrame)
    if(i>=0)aimAt(i)
    return
  }
  relief.setPointerCapture(e.pointerId)
  paintStroke={pointer:e.pointerId,frame:liveFrame,seen:new Set(),applied:false}
  pointLive(e)
}
relief.onpointermove=pointLive
relief.onlostpointercapture=()=>{paintStroke=null}
relief.onkeydown=e=>{
  const d=['ArrowRight','ArrowDown','ArrowLeft','ArrowUp'].indexOf(e.key)
  if(d<0&&e.key!==' ')return
  e.preventDefault()
  if(d<0)applySculpt(cursor)
  else{
    const i=cursor+shifts[d]
    if(i>=0&&i<225&&Math.abs(i%15-cursor%15)<2)cursor=i
  }
  updateGrid()
}

// Choose an already playable island. Each example stays immutable until
// the second step is confirmed, so Cancel is safe even with unsaved edits.
const project=el('project')
let proposed
for(const kind of ['Hero','Item']){
  const field=el('project'+kind)
  for(const opt of el(kind.toLowerCase()).options)field.add(opt.cloneNode(true))
  field.onchange=()=>{
    proposed[kind.toLowerCase()]=field.value
    proof(el('projectScene'),proposed,0)
  }
}
function projectStep(next){
  text('step',next?'02 / 02   ·   Personalize':'01 / 02   ·   New project')
  text('projectHeading',next?'Make it yours':'Choose a starting point')
  el('presets').hidden=next
  el('projectForm').hidden=el('backProject').parentElement.hidden=!next
  text('projectError','')
  project.scrollTop=0
}
for(const [key,hint] of [
  ['lighthouse','Gather stars and unlock flight'],
  ['moonfall','Collect stars in order'],
  ['watch','Dodge a patrolling ghost'],
  ['overpass','Cross a two-level trail'],
  ['harbor','Turn to reveal a sandbar'],
  ['last-orbit','Send a signal from orbit']
]){
  const w=kit.examples[key]
  if(!w)continue
  const card=document.createElement('button'),scene=document.createElement('canvas')
  scene.width=256;scene.height=224
  const title=document.createElement('strong'),note=document.createElement('small')
  title.textContent=w.title;note.textContent=hint
  card.append(scene,title,note)
  card.onclick=()=>{
    proposed=fromJson(w)
    projectStep(true)
    el('projectName').value=w.title
    el('projectHero').value=w.hero
    el('projectItem').value=w.item
    text('projectRule',w.rule==='sequence'?'Collect items in order, then reach the exit.':'Collect every item, then reach the exit.')
    proof(el('projectScene'),proposed,0)
    el('projectName').focus({preventScroll:true})
    el('projectName').select()
  }
  el('presets').append(card)
  card.dataset.example=key
}
el('newProject').onclick=()=>{
  if(el('edit').inert)return
  stop();stopMusic()
  projectStep(false)
  project.showModal()
  for(const card of el('presets').children){
    if(card.dataset.ready)continue
    proof(card.firstElementChild,fromJson(kit.examples[card.dataset.example]),0)
    card.dataset.ready='1'
  }
}
el('cancelProject').onclick=()=>project.close()
el('backProject').onclick=()=>{
  projectStep(false)
  el('presets').firstElementChild.focus()
}
el('projectName').oninput=()=>text('projectError','')
el('projectName').onkeydown=e=>{if(e.key==='Enter')el('createProject').click()}
el('createProject').onclick=()=>{
  proposed.title=el('projectName').value.trim().toUpperCase()
  const problem=issue(proposed)
  if(problem){text('projectError',problem);return}
  checkpoint()
  draft=proposed;cursor=draft.map.indexOf('@')
  currentShot=0;liveDial.value=0;brush='.';levels=false;selectSculpt('livePaint')
  project.close()
  workspace(true)
  window.scrollTo(0,0)
  text('import-status','Ready to play. Paint a tile or choose Build & preview.')
}

// A diamond marks the last frame of a shot. Moving it ripples the cuts
// after it without changing the duration of any other shot.
const cuts=el('cuts')
let cutDrag,cutScale,cutPositions=[]
function drawCuts(){
  const shots=draft.cinema?.shots
  el('cutEditor').hidden=!shots?.length
  if(!shots?.length)return
  const ctx=cuts.getContext('2d')
  ctx.clearRect(0,0,cuts.width,cuts.height)
  const durations=shots.map(s=>clamp(s.frames||12,12,240))
  const frames=durations.reduce((sum,d)=>sum+d,0)
  cutScale=cutDrag?.scale||740/(frames+48)
  cutPositions=[]
  ctx.textAlign='center'
  ctx.font='600 26px monospace'
  let x=28
  for(let i=0;i<shots.length;i++){
    const w=durations[i]*cutScale
    pixel(ctx,x,18,Math.max(1,w-3),54,i===currentShot?'#ffcf78':i%2?'#88bca7':'#c1e0c6')
    ctx.fillStyle='#152324'
    if(w>37)ctx.fillText(String(i+1),x+w/2,54)
    x+=w;cutPositions.push(x)
  }
  pixel(ctx,x,18,48*cutScale,54,'#54817b')
  for(const [i,end] of cutPositions.entries()){
    ctx.save()
    ctx.translate(end,93);ctx.rotate(Math.PI/4)
    ctx.fillStyle=i===currentShot?'#ffcf78':'#fffef7'
    ctx.fillRect(-15,-15,30,30)
    ctx.strokeStyle='#203b3a';ctx.lineWidth=3;ctx.strokeRect(-15,-15,30,30)
    ctx.restore()
  }
  text('cutTime','Shot '+(currentShot+1)+' ends at '+(durations.slice(0,currentShot+1).reduce((a,b)=>a+b,0)/rate).toFixed(2)+' s')
}
cuts.onpointerdown=e=>{
  if(cutDrag||e.button!==0)return
  const r=cuts.getBoundingClientRect(),x=(e.clientX-r.left)*800/r.width
  let i=0
  for(let j=1;j<cutPositions.length;j++)if(Math.abs(cutPositions[j]-x)<Math.abs(cutPositions[i]-x))i=j
  if((e.clientY-r.top)/r.height<.53)i=cutPositions.findIndex(end=>end>=x)
  if(i<0)return
  currentShot=i
  drawDirector();updateGrid()
  cuts.setPointerCapture(e.pointerId)
  cutDrag={pointer:e.pointerId,x:e.clientX,unit:800/r.width/cutScale,scale:cutScale,
    frames:draft.cinema.shots[i].frames||12,min:+el('shotFrames').min}
}
cuts.onpointermove=e=>{
  if(cutDrag?.pointer!==e.pointerId)return
  const n=clamp(cutDrag.frames+Math.round((e.clientX-cutDrag.x)*cutDrag.unit),cutDrag.min,240)
  const shot=draft.cinema.shots[currentShot]
  if(n===shot.frames)return
  if(!cutDrag.changed)checkpoint()
  cutDrag.changed=true
  shot.frames=n
  el('shotFrames').value=n
  updateTimeline();feedback()
}
cuts.onlostpointercapture=()=>{cutDrag=null;drawCuts()}

function dragShot(button,i){
  let start,to
  const roll=el('timeline')
  button.onpointerdown=e=>{
    if(e.button!==0)return
    start=e.clientX;to=i
    button.setPointerCapture(e.pointerId)
  }
  button.onpointermove=e=>{
    if(!button.hasPointerCapture(e.pointerId)||Math.abs(e.clientX-start)<4&&to===i)return
    const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('button')
    if(target?.parentElement!==roll)return
    to=Array.from(roll.children).indexOf(target)
    for(const other of roll.children)other.classList.toggle('destination',other===target&&i!==to)
    button.classList.toggle('moving',i!==to)
  }
  button.onpointerup=e=>{
    if(!button.hasPointerCapture(e.pointerId)||to===i)return
    checkpoint()
    const {shots}=draft.cinema
    shots.splice(to,0,...shots.splice(i,1))
    if(!i||!to)draft.cinema.orbit=false
    for(const [k,shot] of shots.entries())if(shot.circle)shot.frames=Math.max(shot.frames,2*draft.views+1+(k?48:0))
    currentShot=to
    redraw()
  }
  button.onlostpointercapture=()=>{
    for(const other of roll.children)other.classList.remove('moving','destination')
  }
}

// Edit on a temporary layer. Only Apply writes the .o+x rows to the map.
const spriteDialog=el('spriteDialog'),spriteGrid=el('spriteGrid')
let artLayer,ink='x',pixelCursor,inkStroke
function showArt(){
  const {rows,size,palette}=artLayer,ctx=spriteGrid.getContext('2d')
  const sample=el('spriteSample').getContext('2d')
  const unit=spriteGrid.width/size
  ctx.clearRect(0,0,320,320)
  sample.clearRect(0,0,size,size)
  for(const [i,key] of rows.entries()){
    const x=i%size,y=Math.floor(i/size)
    if(key!=='.'){
      pixel(ctx,x*unit,y*unit,unit,unit,palette[key])
      pixel(sample,x,y,1,1,palette[key])
    }
    pixel(ctx,x*unit,y*unit,unit,1,'#0a111644')
    pixel(ctx,x*unit,y*unit,1,unit,'#0a111644')
  }
  const x=pixelCursor%size,y=Math.floor(pixelCursor/size)
  if(document.activeElement===spriteGrid){
    ctx.strokeStyle='#f0551c';ctx.lineWidth=3;ctx.strokeRect(x*unit+2,y*unit+2,unit-4,unit-4)
  }
  const name={'.':'clear',o:'ink',x:'accent','+':'light'}
  text('spritePosition','Column '+(x+1)+' · Row '+(y+1)+' · '+name[rows[pixelCursor]])
  el('spriteUndo').disabled=!artLayer.history.length
  el('spriteSave').disabled=!/[ox+]/.test(rows.join(''))
}
function artCheckpoint(){
  artLayer.history.push(artLayer.rows.slice())
  if(artLayer.history.length>100)artLayer.history.shift()
  text('spriteError','')
}
function openArt(kind){
  const name=draft[kind],size=kind==='hero'?16:8
  const palette=spritePalette(name,draft)
  artLayer={kind,name,size,palette,history:[],rows:[...(draft.art?.[kind]||sprites[name]).join('')]}
  pixelCursor=0;inkStroke=null
  spriteGrid.width=spriteGrid.height=320
  el('spriteSample').width=el('spriteSample').height=size
  text('spriteTitle',(size===16?'Hero':'Item')+' · '+size+' × '+size)
  text('spriteHelp','A PNG fits inside '+size+' × '+size+' pixels. Transparent areas stay clear. Other pixels use the three closest game colors.')
  text('spriteError','')
  el('inks').replaceChildren()
  for(const [key,label] of [['o','Ink'],['x','Accent'],['+','Light'],['.','Erase']]){
    const b=document.createElement('button'),chip=document.createElement('span')
    chip.style.background=palette[key]||'linear-gradient(45deg, white 46%, #d34024 47% 53%, white 54%)'
    b.append(chip,label)
    b.setAttribute('aria-pressed',key===ink)
    b.onclick=()=>{
      ink=key
      for(const brush of el('inks').children)brush.setAttribute('aria-pressed',brush===b)
    }
    el('inks').append(b)
  }
  spriteDialog.showModal()
  showArt()
}
el('editHero').onclick=()=>openArt('hero')
el('editItem').onclick=()=>openArt('item')
el('spriteCancel').onclick=()=>spriteDialog.close()
el('spriteUndo').onclick=()=>{
  artLayer.rows=artLayer.history.pop()
  text('spriteError','')
  showArt()
}
el('spriteReset').onclick=()=>{artCheckpoint();artLayer.rows=[...sprites[artLayer.name].join('')];showArt()}
el('spriteSave').onclick=()=>{
  const {rows,size,kind,name}=artLayer
  checkpoint()
  if(rows.join('')===sprites[name].join('')){
    delete draft.art?.[kind]
    if(draft.art&&!Object.keys(draft.art).length)delete draft.art
  }else{
    draft.art??={}
    draft.art[kind]=Array.from({length:size},(_,i)=>rows.slice(i*size,(i+1)*size).join(''))
  }
  spriteDialog.close()
  redraw()
}
function drawInk(e){
  const i=cellAt(e,artLayer.size)
  if(i<0||inkStroke?.pointer!==e.pointerId)return
  pixelCursor=i
  if(artLayer.rows[i]!==ink){
    if(!inkStroke.changed)artCheckpoint()
    inkStroke.changed=true
    artLayer.rows[i]=ink
  }
  showArt()
}
spriteGrid.onpointerdown=e=>{
  if(e.button!==0||inkStroke)return
  spriteGrid.setPointerCapture(e.pointerId)
  inkStroke={pointer:e.pointerId}
  drawInk(e)
}
spriteGrid.onpointermove=drawInk
spriteGrid.onlostpointercapture=()=>{inkStroke=null}
spriteGrid.onfocus=spriteGrid.onblur=showArt
spriteGrid.onkeydown=e=>{
  const n=artLayer.size
  if(e.key===' '){
    artCheckpoint()
    artLayer.rows[pixelCursor]=ink
  }else{
    const d=['ArrowRight','ArrowDown','ArrowLeft','ArrowUp'].indexOf(e.key)
    if(d<0)return
    const i=pixelCursor+[1,n,-1,-n][d]
    if(i>=0&&i<n*n&&Math.abs(i%n-pixelCursor%n)<2)pixelCursor=i
  }
  e.preventDefault();showArt()
}
el('spriteLoad').onclick=()=>el('spriteFile').click()
el('spriteFile').onchange=async e=>{
  const file=e.target.files[0]
  if(!file)return
  e.target.value=''
  const layer=artLayer,{size,palette}=layer,stamp=layer.rows.join('')
  const request=layer.request={}
  try{
    const {image,width,height}=await readPNG(file)
    if(!spriteDialog.open||artLayer!==layer||request!==layer.request)return
    if(layer.rows.join('')!==stamp)throw Error('The sprite changed. Pick the PNG again.')
    const canvas=document.createElement('canvas')
    canvas.width=canvas.height=size
    const ctx=canvas.getContext('2d')
    ctx.imageSmoothingEnabled=false
    const scale=size/Math.max(width,height)
    const w=Math.max(1,Math.round(width*scale)),h=Math.max(1,Math.round(height*scale))
    ctx.drawImage(image,Math.floor((size-w)/2),Math.floor((size-h)/2),w,h)
    const rgba=ctx.getImageData(0,0,size,size).data
    const inks=Object.entries(palette).map(([symbol,hex])=>[symbol,hex.slice(1).match(/../g).map(c=>parseInt(c,16))])
    const rows=Array.from({length:size*size},(_,i)=>{
      if(rgba[4*i+3]<128)return '.'
      let best=Infinity,match
      for(const [symbol,rgb] of inks){
        const distance=rgb.reduce((sum,v,k)=>sum+(v-rgba[4*i+k])**2,0)
        if(distance<best){best=distance;match=symbol}
      }
      return match
    })
    if(!/[ox+]/.test(rows.join('')))throw Error('No visible pixels. Choose a PNG with opaque artwork.')
    artCheckpoint();layer.rows=rows;showArt()
  }catch(error){
    if(layer===artLayer&&request===layer.request)text('spriteError',error.message)
  }
}
