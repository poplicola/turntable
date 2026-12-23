// Cartridge writer. Builds from local data only, without a web server.
(() => {
  const bank = 16384, size = 1998
  const chars = s => Uint8Array.from(s,c=>c.charCodeAt(0))
  const base64 = s => chars(atob(s))
  function compile(w, cores, views) {
    const n=w.views
    if (![16,32,64].includes(n) || views.length!==n) throw Error('Unexpected view count')
    const rom=new Uint8Array(2*n*bank)
    const raw=atob(cores.views[n].base64)
    const at=raw.indexOf('TTABLE02')
    if (raw.length!==bank || at<0 || at+size>bank || raw.charCodeAt(at+8)!==n) throw Error('Damaged runtime')
    rom.set(chars(raw))
    rom.fill(255,at+33,at+size)
    const storyAt=at+1613, story=w.story||{}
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
    ;[...items,exit].forEach((goal,k)=>{
      const q=[goal],row=rom.subarray(at+263+225*k,at+263+225*(k+1))
      for(const here of q) for(let i=0;i<4;i++){
        const j=here-steps[i]
        if(j!==goal && row[j]===255 && walk[j]!==255 && Math.abs(walk[here]-walk[j])<=1){
          row[j]=i;q.push(j)
        }
      }
      if(row[start]===255)throw Error('No route to a goal')
    })
    for(const a of w.bridges||[])rom[at+38+a.z*15+a.x]=4+a.bearing
    views.forEach((payload,i)=>{
      if(payload.length!==6371)throw Error('Invalid terrain bank')
      rom.set(payload,bank*(i+1))
    })
    rom.set(chars(cores.notice),rom.length-bank)
    rom.fill(0,0x134,0x143)
    rom.set(chars(w.title.replaceAll(' ','').slice(0,11)),0x134)
    rom[0x148]=Math.log2(n)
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
  globalThis.TTExport=Object.freeze({compile,base64})
})()
