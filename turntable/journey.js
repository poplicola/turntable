function prepareIsland(map,views,label){
  const maxFrames=(3072-237-3)/3-48,scene=map.cinema||{}
  const shots=(scene.shots||[]).map((shot,k)=>{
    if(!shot.circle&&(k||!scene.orbit))return shot
    return {...shot,frames:Math.max(shot.frames,2*views+1+(k?48:0))}
  })
  const w={...map,views,camera:'perspective',cinema:{zoom:true,flight:null,orbit:false,...scene,shots}}
  const problem=issue(w)
  if(problem)throw Error(label+': '+problem)
  if(shots.reduce((sum,s)=>sum+s.frames,0)>maxFrames)
    throw Error(label+' opening exceeds '+maxFrames+' shot frames. Shorten it and add the file again.')
  return sourceOf(w)
}

// Offline counterpart of journey.py. Keep the file queue, build and download
// independent of the editor's draft, undo stack and last playable cartridge.
if(kit.cores.journey){
  const bank=16384,filmSize=3072
  const islands=[],list=el('islands'),files=el('journeyFiles'),add=el('addIslands')
  const buildTrip=el('buildJourney'),cancel=el('cancelJourney'),save=el('saveJourney')
  const progress=el('journeyProgress'),status=msg=>text('journeyStatus',msg)
  const angles=()=>islands.length===2?64:32
  let result=null,cancelled=false

  const raceTimes=el('raceTimes')
  raceTimes.oninput=()=>{result=null;status('');text('journeyError','');busy(false)}
  const prize=el('prize')
  prize.onchange=raceTimes.oninput
  el('clearPrize').onclick=()=>{prize.value='';raceTimes.oninput()}
  async function link(stages){
    const race=raceTimes.value.trim()?raceTimes.value.trim().split(/[, ]+/).map(Number):null
    if(race&&(race.length!==stages.length||race.some(n=>!Number.isInteger(n)||n<1||n>255)||stages.some(w=>w.seconds)))
      throw Error('Enter one time from 1 to 255 seconds per untimed island or clear the race times.')
    let reward=null
    if(race&&prize.files.length){
      const count=stages.at(-1).postcards?.length
      if(!count)throw Error('Add ending pictures to the final island or remove the race picture.')
      reward=TTExport.packCard(await readPrize(prize.files[0],false),count-1).data
    }
    const {cores}=kit,n=angles(),template=cores.journey[n]
    const raw=atob(template.base64),at=raw.indexOf('TTROUTE1'),director=TTExport.base64(template.director)
    if(raw.length!==bank||director.length!==bank||at<0||raw.lastIndexOf('TTROUTE1')!==at||raw.charCodeAt(at+8)!==n)
      throw Error('Damaged journey runtime.')
    const rom=new Uint8Array(256*bank)
    rom.set(TTExport.base64(template.base64))
    rom[at+9]=stages.length
    rom.set(director,254*bank)
    rom.set(new TextEncoder().encode(cores.notice),255*bank)
    let address=bank
    progress.value=0
    progress.max=stages.length*TTExport.lenses(stages[0]).length
    progress.hidden=false
    for(const [j,w] of stages.entries()){
      status('Building island '+(j+1)+' of '+stages.length+' · '+w.title)
      let keys
      const pages=[],palette=TTTerrain.palettes(w)
      for(const [a,lens] of TTExport.lenses(w)){
        if(pages.length%4===0){
          await new Promise(resolve=>setTimeout(resolve,0))
          if(cancelled)return null
        }
        const data=packTerrain(w,palette,a,lens).rendered.data
        pages.push(data)
        keys??=TTExport.lighting(w,data)
        rom.set(data,address)
        rom.set(keys,address+data.length)
        address+=bank/2
        progress.value++
      }
      // Reuse the exact standalone records. The journey director has a
      // shorter shot window, with the three patrol bytes still at its end.
      const island=TTExport.encode(w,cores,pages),base=(250+j)*bank
      if(race)rom[base+1023]=race[j]
      if(reward&&j===stages.length-1){
        rom[base+1022]=5+w.postcards.length
        rom.set(reward,(242+2*j)*bank+bank/2)
      }
      // The longest journey fills banks 1–240. Reserve two banks per
      // island for up to three postcard half-pages before the configuration.
      island.pictures.forEach((data,i)=>rom.set(data,(241+2*j)*bank+i*bank/2))
      rom.set(island.configuration,base)
      rom.set(island.art,base+0x400)
      rom.set(island.music,base+0x700)
      rom.set(island.film.subarray(0,filmSize-3),base+0x800)
      rom.set(island.film.subarray(-3),base+0x800+filmSize-3)
    }
    return TTExport.finish(rom,stages[0].title)
  }

  function busy(active){
    list.inert=active
    add.disabled=active||islands.length===4
    el('tryTrip').hidden=!!islands.length
    el('tryTrip').disabled=active
    raceTimes.disabled=prize.disabled=el('clearPrize').disabled=active
    el('prizeBox').hidden=islands.length<2||!raceTimes.value.trim()
    el('clearPrize').hidden=!prize.files.length
    el('raceBox').hidden=islands.length<2
    buildTrip.disabled=active||islands.length<2
    buildTrip.hidden=!!result||active
    save.hidden=!result||active
  }
  function refresh(){
    result=null
    text('journeyError','')
    status('')
    list.replaceChildren()
    islands.forEach(({map,name},i)=>{
      const li=document.createElement('li'),title=document.createElement('strong')
      const entry=document.createElement('div'),info=document.createElement('span')
      const file=document.createElement('small'),buttons=document.createElement('div')
      entry.className='entry'
      title.textContent=map.title
      file.textContent=name
      buttons.className='row'
      for(const [step,label,action] of [[-1,'↑','Move up'],[1,'↓','Move down'],[0,'Remove','Remove']]){
        const button=document.createElement('button')
        button.textContent=label
        button.setAttribute('aria-label',action+' island '+(i+1)+' · '+map.title)
        button.disabled=i+step<0||i+step>=islands.length
        button.onclick=()=>{
          const [entry]=islands.splice(i,1)
          if(step)islands.splice(i+step,0,entry)
          refresh()
          const row=list.children[i+step]
          const next=row?.querySelectorAll('button')[step<0?0:step>0?1:2]
          if(next&&!next.disabled)next.focus()
          else (row?.querySelector('button:enabled')||add).focus()
          status(map.title+(step?' moved to island '+(i+step+1)+'.':' removed.'))
        }
        buttons.append(button)
      }
      const saveMap=document.createElement('button')
      saveMap.textContent='JSON'
      saveMap.setAttribute('aria-label','Save island '+(i+1)+' · '+map.title+' as JSON')
      saveMap.onclick=()=>download(new Blob([JSON.stringify(sourceOf(map),null,2)+'\n'],{type:'application/json'}),slug(map.title)+'.json')
      buttons.append(saveMap)
      info.append(title,file)
      entry.append(info,buttons)
      li.append(entry)
      list.append(li)
    })
    text('journeySpecs',islands.length<2?'':'4 MiB · Perspective · '+angles()+' angles per island. Short camera circles extend automatically.')
    busy(false)
  }

  el('journey').hidden=false
  // Editor shortcuts (especially Undo) should leave the draft alone here.
  el('journey').onkeydown=e=>{
    // Native undo can refocus a previously edited input outside this panel.
    if((e.metaKey||e.ctrlKey)&&['z','y'].includes(e.key.toLowerCase()))e.preventDefault()
    e.stopPropagation()
  }
  add.onclick=()=>files.click()
  files.onchange=async()=>{
    const selected=Array.from(files.files)
    files.value=''
    if(!selected.length)return
    text('journeyError','')
    status('')
    busy(true)
    let name=''
    try{
      if(islands.length+selected.length>4)throw Error('A journey fits up to four islands. Add fewer files.')
      const batch=[]
      for(const file of selected){
        name=file.name
        if(file.size>131072)throw Error('World JSON must be at most 128 KiB.')
        batch.push({name,map:parseDraft(await file.text(),true)})
      }
      islands.push(...batch)
      refresh()
      status(islands.length===1?'Add another island.':islands.length+' islands. Check the play order before building.')
    }catch(error){
      text('journeyError',(name?name+' · ':'')+(error instanceof SyntaxError?'Check the JSON syntax.':error.message))
    }finally{
      busy(false)
      // Disabling Add during file selection can drop focus to the map's undo handler.
      if(document.activeElement===document.body||document.activeElement===files||document.activeElement===add){
        const next=add.disabled?buildTrip:add
        next.focus({preventScroll:true})
      }
    }
  }
  el('tryTrip').onclick=()=>{
    if(islands.length||list.inert)return
    islands.push(...kit.trip.map((w,i)=>({name:'duck-'+(i+1)+'.json',map:parseDraft(JSON.stringify(w),true)})))
    refresh()
    status('Build all three islands or save an island as JSON to edit it.')
    buildTrip.focus()
  }
  cancel.onclick=()=>{cancelled=true}
  buildTrip.onclick=async()=>{
    if(buildTrip.disabled)return
    cancelled=false
    busy(true)
    cancel.hidden=false
    cancel.focus({preventScroll:true})
    text('journeyError','')
    try{
      result=await link(islands.map(({map},j)=>prepareIsland(map,angles(),'Island '+(j+1))))
      status(result?'Journey ready. Play the download in a Game Boy Color emulator.':'Build cancelled.')
    }catch(error){
      status('')
      text('journeyError',error.message)
    }finally{
      const restore=document.activeElement===cancel
      progress.hidden=cancel.hidden=true
      busy(false)
      if(restore)(result?save:buildTrip).focus({preventScroll:true})
    }
  }
  save.onclick=()=>download(new Blob([result],{type:'application/octet-stream'}),slug(islands[0].map.title)+'-journey.gbc')
}
