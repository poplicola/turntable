// Keep source objects intact. Python binds the checkpoint to the exact input,
// before validation adds defaults and before the perspective camera is applied.
;(()=>{
  'use strict'
  if(!kit.adventure)return
  const bank=16384,encoder=new TextEncoder()
  const props=['keeper','crate','plate','lift']
  const flags=['rain','night','direct','airbattle','projectile','fastSky']
  const lines=['KEEPER','CHOOSE YOUR GIFT','GOOD LUCK','THE WAY IS OPEN','TALK TO KEEPER']
  const labels=['Keeper name','Gift prompt','After the choice','Plate activated','Keeper hint']
  const tile=([x,z])=>z*15+x
  const pair=i=>[i%15,Math.floor(i/15)]
  const requireValue=(valid,msg)=>{if(!valid)throw Error(msg)}

  function record(w,q){
    const out=new Uint8Array(128)
    requireValue(q&&typeof q==='object'&&!Array.isArray(q),'Give each area a quest object, even if empty.')
    for(const k of Object.keys(q))requireValue([...props,...flags,'guard','dialogue'].includes(k),'Unknown quest field “'+k+'”.')
    props.forEach((key,i)=>{
      if(!(key in q))return
      const p=q[key]
      requireValue(Array.isArray(p)&&p.length===2&&p.every(n=>Number.isInteger(n)&&n>=1&&n<=13),
        'Give the '+key+' an [x, z] position from 1 to 13.')
      requireValue('.=+'.includes(w.map[p[1]][p[0]])&&!out.includes(tile(p)),
        'Place the '+key+' on its own grass, trail or bridge at '+coords(tile(p))+'.')
      out[i]=tile(p)
    })
    requireValue(!!q.crate===!!q.plate,q.crate?'Place a plate for the crate.':'Place a crate to push onto the plate.')
    requireValue(w.item==='key'&&w.rule==='gather','Set pickups to keys and the rule to gather.')
    requireValue(!w.seconds&&!w.frequency&&!w.postcards?.length,'Remove the timer, radio code and ending pictures.')
    const hits='guard' in q?q.guard:Number(!!w.patrol)
    requireValue(Number.isInteger(hits)&&hits>=0&&hits<=5&&!!hits===!!w.patrol,
      'Use 1–5 guard hits with a patrol lane. Use 0 without a lane.')
    for(const key of flags)requireValue(!(key in q)||typeof q[key]==='boolean',key+' must be true or false.')
    requireValue(!q.direct||!w.cinema.shots.length,'Turn off Fast handoff for areas with opening shots.')
    requireValue(!q.projectile||hits,'Add a guard before enabling guard shots.')
    requireValue(!q.airbattle||hits&&w.cinema.flight===0,'Air battles need a patrol and cinema.flight set to 0.')
    out.set([hits,q.rain,w.cinema.flight,q.airbattle,q.direct,q.projectile,q.night],4)
    const dialogue='dialogue' in q?q.dialogue:lines
    requireValue(Array.isArray(dialogue)&&dialogue.length===5,'Use five lines of dialogue.')
    dialogue.forEach((s,i)=>{
      requireValue(typeof s==='string'&&/^[A-Z1-5 ]{1,20}$/.test(s),
        labels[i]+' needs 1–20 uppercase letters, spaces or digits 1–5.')
      out.set(encoder.encode(s),12+21*i)
    })
    return out
  }
  function prepare(area,j){
    const label='Area '+(j+1)
    try{
      const map=parseDraft(JSON.stringify(area.world),true)
      const w=prepareIsland(map,32,label)
      return {map,w,bytes:record(w,area.quest)}
    }catch(e){
      throw Error(e.message.startsWith(label)?e.message:label+' · '+e.message)
    }
  }
  function canonical(value){
    if(Array.isArray(value))return '['+value.map(canonical).join(', ')+']'
    if(value&&typeof value==='object')return '{'+Object.keys(value).sort().map(
      k=>canonical(k)+': '+canonical(value[k])).join(', ')+'}'
    return JSON.stringify(value).replace(/[\u007f-\uffff]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'))
  }
  // Match sky.py byte-for-byte, including unsigned tile order for ties.
  // Keep a common suffix per VRAM page and transfer the visible prefix.
  function packSky(rom,area,views,mapBase){
    const changes=[]
    for(let parity=0;parity<2;parity++){
      const pages=[],counts=new Map()
      for(let i=64+parity;i<96;i+=2){
        const view=views[i],patterns=[],visible=new Set()
        for(let k=0;k<3840;k+=16)patterns.push(String.fromCharCode(...view.subarray(k,k+16)))
        const cells=Array.from(view.subarray(3840,4736),x=>patterns[x^128])
        for(let y=4;y<20;y++)for(let x=6;x<26;x++)visible.add(cells[32*y+x])
        pages.push({i,cells,whole:new Set(cells),visible})
        for(const t of visible)counts.set(t,(counts.get(t)||0)+1)
      }
      const pinned=new Set()
      for(const t of [...counts.keys()].sort().sort((a,b)=>counts.get(b)-counts.get(a))){
        if(counts.get(t)<2)break
        if(pages.every(p=>p.whole.size<240||p.whole.has(t))){
          pinned.add(t)
          for(const p of pages)p.whole.add(t)
        }
      }
      const suffix=[...pinned].sort()
      for(const {i,cells,whole,visible} of pages){
        const hot=[...visible].filter(t=>!pinned.has(t)).sort()
        if(hot.length>120)return false
        const cold=[...whole].filter(t=>!pinned.has(t)&&!visible.has(t)).sort()
        const slots=[...hot,...cold,...Array(240-whole.size).fill(null),...suffix]
        const ids=new Map(slots.map((t,k)=>[t,k^128]))
        const patterns=new Uint8Array(3840)
        slots.forEach((t,k)=>{if(t)for(let j=0;j<16;j++)patterns[k*16+j]=t.charCodeAt(j)})
        changes.push([area*120+i,Math.max(1,hot.length),patterns,Uint8Array.from(cells,t=>ids.get(t))])
      }
    }
    for(const [page,count,patterns,ids] of changes){
      const base=(1+Math.floor(page/4))*bank
      rom[base+15360+page%4]=count
      rom.set(patterns,base+3840*(page%4))
      rom.set(ids,(mapBase+Math.floor(page/6))*bank+2544*(page%6))
    }
    return true
  }
  const skyFallback=[]
  async function compile(doc){
    skyFallback.length=0
    const stages=areas.map(prepare),small=stages.length===2
    const banks=small?128:256,mapBase=small?61:151,metaBase=small?101:251
    const data=kit.adventure[small?'compact':'adventure'],raw=atob(data)
    const quest=raw.indexOf('TTQUEST2'),route=raw.indexOf('TTROUTE1')
    requireValue(raw.length===3*bank&&quest>=0&&route>=0&&raw.lastIndexOf('TTQUEST2')===quest&&
      raw.lastIndexOf('TTROUTE1')===route,'Damaged Adventure template. Open a fresh copy of Turntable.')
    const core=TTExport.base64(data)
    const id=await crypto.subtle.digest('SHA-256',encoder.encode(canonical(doc)))
    core[route+9]=core[quest+8]=stages.length
    core.set(new Uint8Array(id,0,4),quest+9)
    stages.forEach(({bytes},i)=>core.set(bytes,quest+16+128*i))
    const rom=new Uint8Array(bank*banks)
    rom.set(core.subarray(0,bank))
    rom.set(core.subarray(bank),bank*(banks-3))
    rom.set(encoder.encode(kit.cores.notice),bank*(banks-1))
    rom[0x149]=2
    progress.max=stages.length*TTExport.lenses(stages[0].w).length
    let page=0
    for(const [j,{w}] of stages.entries()){
      status('Building '+(j+1)+' of '+stages.length+' · '+w.title)
      const q=doc.quests[j],pages=[],palette=TTTerrain.palettes(w)
      const light=q.night?'dawn':w.cinema.light||(q.rain?'mist':null)
      let keys
      for(const [a,lens] of TTExport.lenses(w)){
        if(page%4===0){
          await new Promise(resolve=>setTimeout(resolve,0))
          if(cancelled)return null
        }
        const view=packTerrain(w,palette,a,lens).rendered.data
        pages.push(view)
        keys??=TTExport.lighting({cinema:{light}},view)
        rom.set(view.subarray(0,3840),(1+Math.floor(page/4))*bank+3840*(page%4))
        const base=(mapBase+Math.floor(page/6))*bank
        rom.set(view.subarray(3840),base+2544*(page%6))
        if(page%6===0)rom.set(keys,base+15264)
        progress.value=++page
      }
      if(q.fastSky&&!packSky(rom,j,pages,mapBase))skyFallback.push(j+1)
      const part=TTExport.encode(w,kit.cores,pages)
      const base=(metaBase+Math.floor(j/3))*bank+(j%3)*5120
      rom.set(part.configuration,base)
      rom.set(part.art,base+1024)
      rom.set(part.music,base+1792)
      rom.set(part.film.subarray(0,3069),base+2048)
      rom.set(part.film.subarray(-3),base+5117)
    }
    const packed=pack.checked&&stages.length===3
      ?TTTrio(rom,core,quest,route,kit.adventure.trio,kit.adventure.dual):null
    return TTExport.finish(packed||rom,stages[0].w.title)
  }

  const dialog=el('adventure'),canvas=el('advMap'),select=el('advSelect')
  const progress=el('advProgress'),files=el('advFile'),areas=[]
  const status=s=>text('advStatus',s)
  const error=s=>text('advError',s)
  const current=()=>areas[index]
  const documentOf=()=>({worlds:areas.map(a=>a.world),quests:areas.map(a=>a.quest)})
  const flagInput=k=>el('adv'+k[0].toUpperCase()+k.slice(1))
  let reading=false,index=0,tool='keeper',first=-1,focus=112,result=null,cancelled=false
  const hints={
    keeper:'Tap a path to place the keeper. In the game, press A nearby to choose a gift.',
    crate:'Tap a path to place a crate. Leave room behind it to push in a straight line.',
    plate:'Tap a path at the same height as the crate. Push the crate here to open the gate.',
    lift:'Tap a path or bridge. Players wait for the lift to come down before crossing.',
    guard:'Tap both ends of a straight, level patrol. Leave a safe detour to each key and the exit.',
    erase:'Tap an object or a guard lane to remove it.'
  }
  function choose(key){
    tool=key;first=-1
    for(const b of el('advTools').children)b.setAttribute('aria-pressed',String(b.dataset.tool===tool))
    text('advTip',hints[tool])
    draw()
  }
  for(const key of Object.keys(hints)){
    const b=document.createElement('button')
    b.textContent=key[0].toUpperCase()+key.slice(1)
    b.dataset.tool=key
    b.onclick=()=>choose(key)
    el('advTools').append(b)
  }
  function draw(){
    const {map:w,quest:q}=current(),ctx=canvas.getContext('2d')
    ctx.setTransform(2,0,0,2,0,0)
    w.map.forEach((t,i)=>{
      const x=i%15*16,y=Math.floor(i/15)*16
      square(ctx,w,t,x,y)
      pixel(ctx,x,y,16,1,'#12203528');pixel(ctx,x,y,1,16,'#12203528')
    })
    drawDecks(ctx,w)
    const lane=patrolCells(w)
    markLane(ctx,lane)
    function badge(i,label,color){
      const [x,z]=pair(i).map(n=>n*16)
      pixel(ctx,x+1,z+1,14,14,color)
      ctx.fillStyle='white';ctx.font='bold 11px monospace'
      ctx.fillText(label,x+5,z+12)
    }
    if(lane.length)badge(lane[0],'G','#9d273a')
    if(first>=0)badge(first,'1','#9d273a')
    for(const k of props)if(q[k])badge(tile(q[k]),k[0].toUpperCase(),'#142a41')
    const [x,z]=pair(focus)
    if(document.activeElement===canvas){
      ctx.strokeStyle='#fff';ctx.lineWidth=1.5
      ctx.strokeRect(x*16+1,z*16+1,14,14)
    }
    const here=props.find(k=>q[k]&&tile(q[k])===focus)
    text('advPos',coords(focus)+' · '+(here||(lane.includes(focus)?'Guard':tileName(w,w.map[focus])))+' · Level '+w.heights[focus])
  }
  const pack=el('advPack')
  pack.onchange=()=>changed()
  const removed=[],restore=el('advRestore'),recent=el('advRecent')
  function changed(){
    result=null
    text('advImportError','')
    el('advSave').hidden=true
    el('advBuild').hidden=false
    const n=areas.length
    const fastSky=areas.some(a=>a.quest.fastSky)
    el('advPackOption').hidden=n!==3
    pack.disabled=n!==3
    if(pack.disabled)pack.checked=false
    el('advHint').hidden=!!n
    el('advPreview').hidden=select.hidden=el('advArea').hidden=el('advExport').hidden=!n
    el('advTry').hidden=el('advIntro').hidden=!!n
    el('advCopy').disabled=el('advOpen').disabled=n>=5
    text('advOpen',n?'Add JSON':'Import JSON')
    el('advRecovery').hidden=!removed.length||n>=5
    if(!n)return
    let problem=''
    try{areas.forEach(prepare)}catch(e){problem=e.message}
    error(problem)
    el('advBuild').disabled=el('advJSON').disabled=n<2||!!problem
    const size=n===2||pack.checked?2:4
    status(n===1?'Add a second area to build and save.':n===3&&fastSky&&pack.checked?
      'Trying 2 MiB with fast turns. If the tiles don’t fit, you’ll get 4 MiB.':
      n+' areas · '+size+' MiB · Battery checkpoints')
    syncOptions()
  }
  function syncOptions(){
    el('advMapFile').disabled=!/^[A-Z0-9 ]{1,16}$/.test(current().world.title)||current().world.title.trim()!==current().world.title
    flagInput('direct').disabled=!!current().world.cinema?.shots?.length
    const noGuard=!current().world.patrol
    el('advHits').disabled=flagInput('airbattle').disabled=flagInput('projectile').disabled=noGuard
    for(const key of flags)flagInput(key).checked=!!current().quest[key]
    el('advHits').value=current().quest.guard||1
  }
  function show(i,invalidate=true){
    index=i
    if(invalidate)changed()
    if(!areas.length)return
    const {world:w,quest:q,map}=current()
    select.replaceChildren(...areas.map(({world},j)=>new Option((j+1)+' · '+world.title,j)))
    select.value=i
    el('advLeft').disabled=!i
    el('advRight').disabled=i===areas.length-1
    el('advName').value=w.title
    for(const [j,input] of [...el('advLines').querySelectorAll('input')].entries())input.value=(q.dialogue||lines)[j]
    focus=map.map.indexOf('@')
    if(!invalidate)syncOptions()
    choose(w.patrol?'guard':q.crate?'crate':'keeper')
  }
  function restoreFlight(a){
    if(!('previousFlight' in a))return
    if(a.previousFlight===undefined)delete a.world.cinema.flight
    else a.world.cinema.flight=a.previousFlight
    delete a.previousFlight
  }
  function place(i){
    if(i<0)return
    focus=i
    const a=current(),w=a.world,q=a.quest,map=a.map,t=map.map[i]
    const item=props.find(k=>q[k]&&tile(q[k])===i)
    const blocked=msg=>{text('advTip',msg);draw()}
    if(tool==='erase'){
      if(item)delete q[item]
      else if(patrolCells(map).includes(i)){
        restoreFlight(a)
        delete w.patrol;delete q.guard;delete q.airbattle;delete q.projectile
        a.map=parseDraft(JSON.stringify(w))
      }else return blocked('Tap a letter or a red patrol dot to erase it.')
    }else if(tool==='guard'){
      if(!'.='.includes(t))return blocked('Choose grass or trail for the patrol.')
      if(first<0){
        first=i
        return blocked('Now tap the other end on the same row or column.')
      }
      const next={...w,camera:'perspective',cinema:w.cinema||{},patrol:[pair(first),pair(i)]}
      try{a.map=parseDraft(JSON.stringify(next))}catch(e){return blocked(e.message+' Tap Guard to start over.')}
      a.world=next;q.guard=q.guard||1;first=-1
    }else{
      if(!'.=+'.includes(t)||item&&item!==tool)return blocked('Choose empty grass, trail or bridge for the '+tool+'.')
      q[tool]=pair(i)
      if(tool==='crate'&&!q.plate)choose('plate')
    }
    text('advTip',hints[tool])
    changed();draw()
  }
  canvas.onclick=e=>place(cellAt(e,15))
  canvas.onfocus=canvas.onblur=draw
  canvas.onkeydown=e=>{
    const [x,z]=pair(focus)
    const next={ArrowLeft:x?focus-1:focus,ArrowRight:x<14?focus+1:focus,
      ArrowUp:z?focus-15:focus,ArrowDown:z<14?focus+15:focus}
    if(Object.hasOwn(next,e.key)){focus=next[e.key];draw()}
    else if(e.key==='Enter'||e.key===' ')place(focus)
    else return
    e.preventDefault()
  }
  function uppercase(input){
    const pos=input.selectionStart
    input.value=input.value.toUpperCase()
    input.setSelectionRange(pos,pos)
  }
  el('advName').oninput=e=>{
    const input=e.target
    uppercase(input)
    current().world.title=input.value
    select.options[index].text=(index+1)+' · '+input.value
    changed()
  }
  labels.forEach((s,i)=>{
    const label=document.createElement('label'),input=document.createElement('input')
    input.type='text';input.maxLength=20;input.spellcheck=false;input.autocomplete='off'
    input.oninput=()=>{
      uppercase(input)
      const q=current().quest
      q.dialogue??=lines.slice()
      q.dialogue[i]=input.value
      changed()
    }
    label.append(s,input)
    el('advLines').append(label)
  })
  for(const k of flags)flagInput(k).onchange=e=>{
    const {world:w,quest:q}=current()
    q[k]=e.target.checked
    if(k==='airbattle'){
      if(q[k]){
        current().previousFlight=w.cinema.flight
        w.cinema.flight=0
      }else restoreFlight(current())
    }
    changed()
  }
  el('advHits').onchange=e=>{current().quest.guard=Number(e.target.value);changed()}
  // The preview uses the same packed page as compile(), without building the
  // other bearings. Keep the grid, unfinished guard lane and ROM untouched.
  const view=el('advView'),preview=el('advPreview'),screen=el('advLens')
  const heading=el('advHeading'),target=el('advTarget'),zoom=el('advZoom')
  let scene=null,distance=0,scroll=0,drag=null,request=0,art
  function questArt(){
    // Read the same 2bpp symbols and moving models uploaded by quest_init.
    // Find their prefixes instead of relying on a particular linker layout.
    const raw=atob(kit.adventure.adventure)
    function offset(...bytes){
      const start=raw.indexOf(String.fromCharCode(...bytes))
      requireValue(start>=0,'Missing Adventure art. Open a fresh copy of Turntable.')
      return start
    }
    const symbols=offset(60,0,126,60,255,126,189,102),models=offset(0,0,15,0,8,7,8,7,8,7,15,0,15,3)
    const brass=['','#281828','#f8f8d0','#f8b000'],blue=['','#181030','#f8f8b0','#60d8f8']
    return (ctx,id,x,y)=>{
      const colors=id===44?blue:brass
      for(let half=0;half<(id>=56?2:1);half++){
        const offset=(id>=56?models+(id-56)*16:symbols+(id-44)*16)+half*32
        for(let row=0;row<16;row++){
          const lo=raw.charCodeAt(offset+2*row),hi=raw.charCodeAt(offset+2*row+1)
          for(let i=0;i<8;i++){
            const color=colors[((lo>>(7-i))&1)|(((hi>>(7-i))&1)<<1)]
            if(color)pixel(ctx,x+i+8*half,y+row,1,1,color)
          }
        }
      }
    }
  }
  function paintPreview(){
    request=0
    if(!scene||view.hidden)return
    const {w,q,cells,palette,start}=scene,a=+heading.value
    const {frame,image}=packView(w,palette,a,distance)
    const [fx,fy]=frame.xy[distance===2?start:+target.value]
    const x=distance===2?48:clamp(fx-80,0,96),y=distance===2?32:clamp(fy-72,0,96)
    const ctx=screen.getContext('2d')
    ctx.drawImage(image,-x,-y)
    if(q.night||q.rain)expose(ctx,q.night?'dawn':w.cinema.light||'mist',q.night?3:9)
    // Match runtime/main.c and tools/adventure_link.py at rest. Draw in
    // reverse OAM priority, using packed scale/stipple for actors only.
    function at(cell,top,draw){
      const [u,v]=frame.xy[cell]
      if(v-y+16-top<=128)draw(u-x,v-y,frame.actors[cell])
    }
    at(cells.indexOf('>'),16,(u,v,b)=>sprite(ctx,w.theme==='orbit'?'lander':'portal',u-8,v-16,false,b,w))
    for(let i=cells.length-1;i>=0;i--)if(cells[i]==='*')
      at(i,12,(u,v,b)=>sprite(ctx,w.item,u-4,v-12,true,b,w))
    if(q.lift)at(tile(q.lift),12,(u,v)=>art(ctx,72,u-8,v-12))
    if(q.plate)at(tile(q.plate),12,(u,v)=>art(ctx,48,u-4,v-12))
    if(q.crate)at(tile(q.crate),16,(u,v)=>art(ctx,56+4*((a>>1)&3),u-8,v-16))
    if(q.keeper)at(tile(q.keeper),12,(u,v)=>art(ctx,44,u-4,v-12))
    if(w.patrol)at(tile(w.patrol[0]),14,(u,v)=>ghostArt(ctx,u-4,v-14,0))
    at(start,16,(u,v,b)=>sprite(ctx,w.hero,u-8,v-16,true,b,w))
  }
  function updateView(immediate=false){
    const label=+heading.value*11.25+'°'
    text('advDegrees',label)
    heading.setAttribute('aria-valuetext',label)
    if(distance===2&&!target.disabled){
      target.dataset.focus=target.value
      target.value='all'
      target.disabled=true
    }else if(distance!==2&&target.disabled){
      target.value=target.dataset.focus
      target.disabled=false
    }
    const caption=distance===2?'Sky keeps the whole area in view.':
      target.value===String(scene?.start)?'Start shows where the player begins.':
      'The camera follows the '+target.selectedOptions[0].text.toLowerCase()+'.'
    text('advAbout','Drag or use ← → to rotate. '+caption)
    Array.from(zoom.children).forEach((b,i)=>b.setAttribute('aria-pressed',String(distance===i)))
    if(immediate===true){
      cancelAnimationFrame(request)
      paintPreview()
    }else if(!request)request=requestAnimationFrame(paintPreview)
  }
  function loadView(){
    drag=scene=null
    screen.getContext('2d').clearRect(0,0,160,128)
    target.replaceChildren()
    text('advWarning','')
    try{
      art??=questArt()
      const q=current().quest,w=prepareIsland(current().map,32,'Area '+(index+1))
      const cells=w.map.join(''),start=cells.indexOf('@')
      scene={w,q,cells,start,palette:TTTerrain.palettes(w)}
      target.disabled=false
      target.add(new Option('Start',start))
      for(const k of props)if(q[k])target.add(new Option(k[0].toUpperCase()+k.slice(1),tile(q[k])))
      if(w.patrol)target.add(new Option('Guard',tile(w.patrol[0])))
      target.add(new Option('Exit',cells.indexOf('>')))
      const all=new Option('Whole area','all')
      all.hidden=true
      target.add(all)
      updateView(true)
    }catch(e){text('advWarning',e.message)}
  }
  function exitView(){
    cancelAnimationFrame(request)
    request=0;drag=scene=null
    view.hidden=true
    preview.setAttribute('aria-expanded','false')
    preview.textContent='Preview'
    el('advEditor').scrollTop=scroll
  }
  preview.onclick=()=>{
    if(!view.hidden)return exitView()
    scroll=el('advEditor').scrollTop
    view.hidden=false
    preview.setAttribute('aria-expanded','true')
    preview.textContent='Edit map'
    loadView()
  }
  select.onchange=()=>{
    show(+select.value,false)
    if(!view.hidden){scroll=0;loadView()}
  }
  function aim(value){
    const next=mod(value,32)
    if(next!==+heading.value){heading.value=next;updateView()}
  }
  heading.oninput=target.onchange=updateView
  Array.from(zoom.children).forEach((b,i)=>b.onclick=()=>{distance=i;updateView()})
  el('advCCW').onclick=()=>aim(+heading.value-1)
  el('advCW').onclick=()=>aim(+heading.value+1)
  screen.onkeydown=e=>{
    if(e.key==='ArrowLeft'||e.key==='ArrowRight'){
      e.preventDefault()
      aim(+heading.value+(e.key==='ArrowLeft'?-1:1))
    }
  }
  screen.onpointerdown=e=>{
    if(e.button||!e.isPrimary)return
    screen.setPointerCapture(e.pointerId)
    drag={id:e.pointerId,x:e.clientX,start:+heading.value}
  }
  screen.onpointermove=e=>{
    if(drag?.id===e.pointerId)aim(drag.start+Math.round((e.clientX-drag.x)*32/screen.clientWidth))
  }
  screen.onlostpointercapture=e=>{if(drag?.id===e.pointerId)drag=null}

  for(const [id,step] of [['advLeft',-1],['advRight',1]])el(id).onclick=()=>{
    areas.splice(index+step,0,...areas.splice(index,1))
    show(index+step)
  }
  el('advRemove').onclick=()=>{
    // Keep up to one game's worth of removed areas, including unfinished edits.
    removed.unshift({area:areas.splice(index,1)[0],slot:index,packed:pack.checked})
    if(removed.length>5)removed.pop()
    show(Math.max(0,Math.min(index,areas.length-1)))
    listRemoved()
    restore.focus()
  }
  function listRemoved(){
    recent.replaceChildren(...removed.map(({area},i)=>
      new Option(area.world.title.trim()||'Untitled area',i)))
    recent.hidden=removed.length<2
    restore.textContent=removed.length===1?'Restore '+recent.options[0].text:'Restore'
  }
  restore.onclick=()=>{
    if(!removed.length||areas.length>=5)return
    const {area,slot,packed}=removed.splice(recent.selectedIndex,1)[0]
    listRemoved()
    const i=Math.min(slot,areas.length)
    areas.splice(i,0,area)
    if(areas.length===3)pack.checked=packed
    show(i)
    select.focus({preventScroll:true})
  }

  function append(inputs){
    const batch=[]
    for(const input of inputs){
      if('worlds' in input||'quests' in input){
        requireValue(Object.keys(input).length===2&&Array.isArray(input.worlds)&&Array.isArray(input.quests)&&
          input.worlds.length>=2&&input.worlds.length<=5&&input.quests.length===input.worlds.length,
          'Use 2–5 worlds and one matching quest per world.')
        input.worlds.forEach((world,i)=>batch.push({world,quest:input.quests[i]}))
      }else batch.push({world:{...input,item:'key',rule:'gather'},quest:{}})
    }
    requireValue(areas.length+batch.length<=5,'An Adventure fits five areas. Remove an area or add fewer files.')
    batch.forEach((a,j)=>{a.map=prepare(a,areas.length+j).map})
    const start=areas.length
    areas.push(...batch)
    show(start)
  }
  const importError=e=>text('advImportError',e instanceof SyntaxError?'Check your JSON syntax.':e.message)
  el('advTry').onclick=()=>{
    try{append([JSON.parse(JSON.stringify(kit.castle))])}catch(e){importError(e)}
  }
  el('advCopy').onclick=()=>{
    try{append([JSON.parse(JSON.stringify(sourceOf(draft)))])}catch(e){importError(e)}
  }
  el('advOpen').onclick=()=>files.click()
  files.onchange=async()=>{
    const selected=Array.from(files.files)
    files.value=''
    if(!selected.length)return
    reading=true
    el('advEditor').inert=el('advExport').inert=select.disabled=el('advClose').disabled=true
    try{
      requireValue(selected.length<=5,'Choose at most five files.')
      const batch=[]
      for(const f of selected){
        requireValue(f.size<=655360,'Choose a JSON file up to 640 KiB.')
        batch.push(readObject(await f.text(),true))
      }
      append(batch)
    }catch(e){importError(e)}
    finally{
      reading=el('advEditor').inert=el('advExport').inert=select.disabled=el('advClose').disabled=false
      el(el('advOpen').disabled?'advSelect':'advOpen').focus({preventScroll:true})
    }
  }
  dialog.onkeydown=e=>e.stopPropagation()
  el('openAdventure').hidden=false
  // The on-screen keyboard can shrink only the visual viewport, even with dvh.
  const viewport=window.visualViewport
  function fitKeyboard(){
    if(!dialog.open||!viewport)return
    const typing=document.activeElement?.matches('#adventure input[type=text]')
    const compact=typing&&viewport.height<innerHeight-60
    dialog.style.maxHeight=compact?Math.max(120,viewport.height-8)+'px':''
    dialog.style.top=compact?viewport.offsetTop+4+'px':''
    dialog.style.bottom=compact?'auto':''
    if(typing)document.activeElement.scrollIntoView({block:'center'})
  }
  dialog.onfocusin=dialog.onfocusout=()=>requestAnimationFrame(fitKeyboard)
  el('openAdventure').onclick=()=>{
    dialog.showModal()
    viewport?.addEventListener('resize',fitKeyboard)
    viewport?.addEventListener('scroll',fitKeyboard)
  }
  dialog.onclose=()=>{
    if(!view.hidden)exitView()
    viewport?.removeEventListener('resize',fitKeyboard)
    viewport?.removeEventListener('scroll',fitKeyboard)
    dialog.style.maxHeight=dialog.style.top=dialog.style.bottom=''
  }
  el('advClose').onclick=()=>dialog.close()
  dialog.oncancel=e=>{if(!view.hidden){e.preventDefault();exitView()}
    else if(reading||!progress.hidden){e.preventDefault();cancelled=true}}
  el('advCancel').onclick=()=>{cancelled=true}
  el('advBuild').onclick=async()=>{
    cancelled=false
    el('advEditor').inert=select.disabled=el('advClose').disabled=el('advJSON').disabled=el('advBuild').hidden=true
    pack.disabled=true
    progress.value=0
    progress.hidden=el('advCancel').hidden=false
    el('advCancel').focus()
    try{
      result=await compile(documentOf())
      if(result&&pack.checked&&result.length>2*1024*1024){
        pack.checked=false
        status('Too many tiles for 2 MiB. Your 4 MiB game is ready to download.')
      }else if(result&&skyFallback.length){
        status((result.length/1048576)+' MiB · Standard sky turns in area '+skyFallback.join(', ')+' to keep the art intact.')
      }else status(result?(result.length/1048576)+' MiB · Open the .gbc in a Game Boy Color emulator.':'Build cancelled.')
    }catch(e){status('Build failed. '+e.message)}
    finally{
      el('advEditor').inert=select.disabled=el('advClose').disabled=el('advJSON').disabled=false
      pack.disabled=areas.length!==3
      progress.hidden=el('advCancel').hidden=true
      el('advBuild').hidden=!!result
      el('advSave').hidden=!result
      el(result?'advSave':'advBuild').focus({preventScroll:true})
    }
  }
  const filename=()=>slug(areas[0].world.title)+'-adventure'
  el('advJSON').onclick=()=>download(new Blob([JSON.stringify(documentOf(),null,2)+'\n'],{type:'application/json'}),filename()+'.json')
  el('advMapFile').onclick=()=>jsonFile(current().world)
  el('advSave').onclick=()=>download(new Blob([result],{type:'application/octet-stream'}),filename()+'.gbc')
})()
