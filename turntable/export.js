// Cartridge writer. Builds from local data only, without a web server.
(() => {
  const bank = 16384, size = 991
  const chars = s => Uint8Array.from(s,c=>c.charCodeAt(0))
  const base64 = s => chars(atob(s))
  function lenses(w){
    const poses=[],n=w.views
    for(let lens=0;lens<(w.cinema?3:1);lens++)for(let a=0;a<n;a++)poses.push([a,lens])
    if(w.cinema)for(const grade of [1,2,3,5,6,7])for(let a=0;a<n;a+=n/4)poses.push([a,grade/4])
    return poses
  }
  function track(w,pages){
    const shots=w.cinema?.shots||[]
    if(!shots.length)return new Uint8Array()
    const north=[],path=[],spawn=w.map.join('').indexOf('@')
    lenses(w).forEach(([a,l],i)=>{
      if(a===0)north[l*4]=typeof pages[i]==='string'?base64(pages[i]):pages[i]
    })
    let prev=shots[0]
    for(const [j,target] of [...shots,{x:spawn%15,z:Math.floor(spawn/15),lens:0,frames:48}].entries()){
      const length=target.frames,d=length**3
      for(let tick=1;tick<=length;tick++){
        const i=tick*tick*(3*length-2*tick)
        const t=d-i,grade=Math.floor((8*(prev.lens*t+target.lens*i)+d)/(2*d)),buf=north[grade]
        const angle=!j&&w.cinema.orbit?Math.floor((tick-1)*w.views/(length-1))%w.views:0
        path.push(grade+angle)
        for(let axis=0;axis<2;axis++){
          const anchor=p=>Math.max(0,Math.min(96,buf[5632+2*(15*p.z+p.x)+axis]-(axis?72:80)))
          const mix=t*anchor(prev)+i*anchor(target),k=Math.max(0,grade-4)
          path.push(Math.floor(((4-k)*mix+(axis?32:48)*k*d+2*d)/(4*d)))
        }
      }
      prev=target
    }
    return new Uint8Array(path)
  }
  function compile(w, cores, views) {
    const n=w.views
    if (![16,32,64].includes(n) || views.length!==lenses(w).length) throw Error('Unexpected view count')
    const count=w.cinema?(n===64?256:128):2*n
    const rom=new Uint8Array(count*bank)
    const core=w.cinema?cores.cinema[n]:cores.views[n]
    const raw=atob(core.base64)
    const at=raw.indexOf('TTABLE03')
    if (raw.length!==bank || at<0 || at+size>bank || raw.charCodeAt(at+8)!==n) throw Error('Damaged runtime')
    rom.set(chars(raw))
    const art=raw.indexOf('TTART001')
    if(art<0||art+605>bank)throw Error('Damaged sprite section')
    if(w.art){
      if(w.art.goal)rom.set(chars(w.art.goal),art+8)
      for(const [key,offset] of [['hero',29],['item',285],['wing',349]]){
        if(w.art[key])rom.set(chars(w.art[key].join('')),art+offset)
      }
    }
    rom.fill(255,at+33,at+size)
    rom[at+605]=w.seconds??0
    const storyAt=at+606, story=w.story||{}
    rom.fill(0,storyAt,at+size)
    rom[storyAt]=Number(w.theme==='orbit')
    rom.set(chars(w.frequency||''),storyAt+1)
    function page(n,pair){
      if(pair)pair.forEach((line,k)=>rom.set(chars(line),storyAt+7+n*42+k*21))
    }
    page(0,story.intro)
    ;(story.signals||[]).forEach((pair,i)=>page(1+i,pair))
    ;(story.ending||[]).forEach((pair,i)=>page(6+i,pair))
    const map=w.map.join(''), heights=w.heights.join(''), items=[]
    for(let i=0;i<225;i++){
      if(map[i]==='*')items.push(i)
      if('.=+@*>'.includes(map[i]))rom[at+38+i]=Number(heights[i])
    }
    const start=map.indexOf('@'),exit=map.indexOf('>')
    rom.set([['gather','sequence','ferry'].indexOf(w.rule),['scout','mage','bot','astronaut'].indexOf(w.hero),
      ['gem','star','key'].indexOf(w.item),Number(w.auto_walk),start,exit,items.length],at+9)
    rom.fill(0,at+16,at+33)
    rom.set(chars(w.title),at+16)
    rom.set(items,at+33)
    // Reverse BFS. A byte holds the next direction to take for this goal,
    // or 255 for a blocked square or the destination itself.
    const steps=[1,15,-1,-15]
    const walk=rom.subarray(at+38,at+263)
    let exitRoute
    ;[...items,exit].forEach((goal,k)=>{
      const q=[goal],row=new Uint8Array(225).fill(255)
      for(const here of q) for(let i=0;i<4;i++){
        const j=here-steps[i]
        if(j!==goal && row[j]===255 && walk[j]!==255 && Math.abs(walk[here]-walk[j])<=1){
          row[j]=i;q.push(j)
        }
      }
      if(row[start]===255)throw Error('No route to a goal')
      if(goal===exit)exitRoute=row
      const offset=at+263+57*k
      rom.fill(0,offset,offset+57)
      row.forEach((direction,i)=>{rom[offset+(i>>2)]|=(direction&3)<<((i&3)*2)})
    })
    if(w.cinema){
      const driver=atob(core.director),offset=driver.indexOf("TTFILM01")
      if(driver.length!==bank||offset<0||offset+6144>bank)throw Error('Damaged camera bank')
      const base=bank*(count-2),dest=base+offset,c=w.cinema
      rom.set(chars(driver),base)
      const path=track(w,views),length=path.length/3
      if(path.length>5904)throw Error('Opening is too long')
      rom.fill(0,dest+8,dest+6144)
      rom.set([Number(c.zoom!==false),c.flight??255,length&255,length>>8],dest+8)
      for(let i=0;i<225;i++){
        rom[dest+12+i]='.=@'.includes(map[i]) && exitRoute[i]!==255 ? 2 : Number('*>'.includes(map[i]))
      }
      rom.set(path,dest+237)
    }
    for(const a of w.bridges||[])rom[at+38+a.z*15+a.x]=4+a.bearing
    views.forEach((payload,i)=>{
      if(payload.length!==6371)throw Error('Invalid terrain bank')
      rom.set(payload,bank*(i+1))
    })
    rom.set(chars(cores.notice),rom.length-bank)
    rom.fill(0,0x134,0x143)
    rom.set(chars(w.title.replaceAll(' ','').slice(0,11)),0x134)
    rom[0x148]=Math.log2(count)-1
    let checksum=0
    for(let i=0x134;i<0x14d;i++)checksum-=rom[i]+1
    rom[0x14d]=checksum&255
    rom[0x14e]=rom[0x14f]=0
    let total=0
    for(const byte of rom)total+=byte
    rom[0x14e]=(total>>8)&255
    rom[0x14f]=total&255
    return rom
  }
  globalThis.TTExport=Object.freeze({compile,base64,lenses,track})
})()
