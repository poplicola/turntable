// Cartridge writer. Builds from local data only, without a web server.
(() => {
  // The editor uses 225 flat entries, the writer uses 15 rows.
  const flat=rows=>rows.length===225?rows:rows.flat().join('')
  const steps=[1,15,-1,-15]
  const index=entry=>15*entry.z+entry.x
  const walkable=c=>!!c&&'.=+@*>'.includes(c)
  const coords=i=>'('+(i%15)+','+Math.floor(i/15)+')'
  // Ground keys match physical map cells. The last three slots in a
  // 57-byte hint row are the elevated routes, in author-supplied order.
  function cell(w,state){
    if(state<225)return state
    const deck=w.crossings?.[state-225]
    return deck?index(deck):-1
  }
  function high(w,i){
    const n=w.crossings?.findIndex(entry=>index(entry)===i)??-1
    return n<0?-1:225+n
  }
  function tideIssue(w){
    if(!Object.hasOwn(w,'tides'))return ''
    const entries=w.tides
    if(!Array.isArray(entries)||entries.length>16)return 'Use a list of up to 16 tidal tiles.'
    if(!entries.length)return ''
    const map=flat(w.map),heights=flat(w.heights||[]),used=new Set(),blocked=new Set()
    for(const list of [w.bridges,w.crossings])if(Array.isArray(list))
      for(const tile of list)if(tile)blocked.add(index(tile))
    for(const entry of entries){
      if(!entry||Object.keys(entry).length!==3||![entry.x,entry.z].every(n=>Number.isInteger(n)&&n>=1&&n<=13)||
        !Number.isInteger(entry.bearing)||entry.bearing<0||entry.bearing>3)
        return 'Each tide needs integer x, z from 1 to 13 and bearing from 0 to 3.'
      const i=index(entry)
      if(map[i]!=='='||Number(heights[i]??0)!==0)return 'Use a trail (=) at height 0 for the tide at '+coords(i)+'.'
      if(entry.bearing!==entries[0].bearing)return 'Use one bearing for all tides on an island.'
      if(used.has(i))return 'Duplicate tide at '+coords(i)+'.'
      if(blocked.has(i)||steps.some(d=>blocked.has(i+d)))return 'Leave a landing between tides and rotating bridges or crossings.'
      if(Array.isArray(w.patrol)&&w.patrol.length===2&&w.patrol.every(Array.isArray)){
        const [[x,z],[u,v]]=w.patrol
        if((entry.x-x)*(entry.x-u)<=0&&(entry.z-z)*(entry.z-v)<=0)
          return 'Keep the patrol off the tide at '+coords(i)+'.'
      }
      used.add(i)
    }
    return ''
  }
  function issue(w){
    const problem=tideIssue(w)
    if(problem)return problem
    if(!Object.hasOwn(w,'crossings'))return ''
    const entries=w.crossings
    if(!Array.isArray(entries)||entries.length>3)return 'Use a list of up to three crossings.'
    if(!entries.length)return ''
    if(w.camera!=='perspective'||(w.terrain!==undefined&&w.terrain!=='terraced'))
      return 'Crossings need perspective and terraced terrain.'
    const map=flat(w.map),heights=flat(w.heights||[]),used=new Set()
    for(const entry of entries){
      if(!entry||Object.keys(entry).length!==3||!['x','z'].includes(entry.axis)||
        ![entry.x,entry.z].every(n=>Number.isInteger(n)&&n>=2&&n<=12))
        return "Each crossing needs integer x, z from 2 to 12 and axis 'x' or 'z'."
      const i=index(entry)
      if(map[i]!=='='||Number(heights[i])!==0)return 'Use a trail (=) at height 0 for the crossing at '+coords(i)+'.'
      if(used.has(i)||steps.some(d=>used.has(i+d)))return 'Leave a landing between crossings.'
      if(w.bridges?.some?.(b=>b&&index(b)===i))return 'Keep rotating bridges off crossings.'
      if(Array.isArray(w.patrol)&&w.patrol.length===2&&w.patrol.every(Array.isArray)){
        const [[x,z],[u,v]]=w.patrol
        if((entry.x-x)*(entry.x-u)<=0&&(entry.z-z)*(entry.z-v)<=0)
          return 'Keep the patrol off the crossing at '+coords(i)+'.'
      }
      used.add(i)
    }
    for(const entry of entries)for(const d of steps){
      const i=index(entry),other=i+d
      const low=Math.abs(d)===(entry.axis==='x'?1:15)?2:0
      if(!walkable(map[other])||![low,low+1].includes(Number(heights[other])))
        return 'Crossing at '+coords(i)+' needs a walkable tile at '+coords(other)+' at height '+low+' or '+(low+1)+'.'
    }
    return ''
  }
  function graph(w){
    const map=flat(w.map),heights=flat(w.heights),decks=new Map()
    for(const [k,entry] of (w.crossings||[]).entries())
      decks.set(index(entry),{state:225+k,axis:entry.axis==='x'?1:15})
    function node(i,d){
      const deck=decks.get(i)
      return deck&&deck.axis===Math.abs(d)?deck.state:i
    }
    const level=state=>state>=225?2:Number(heights[state])
    return (state,d)=>{
      const i=cell(w,state),j=i+d
      if(!steps.includes(d)||!walkable(map[i])||!walkable(map[j])||Math.abs(i%15-j%15)>1||
        node(i,d)!==state)return -1
      const other=node(j,d)
      return Math.abs(level(state)-level(other))<=1?other:-1
    }
  }
  function paths(w,origin,reverse=false,avoid=[]){
    const prev=new Map()
    if(origin<0)return prev
    const move=graph(w)
    prev.set(origin,-1)
    for(const i of prev.keys())for(const d of steps){
      const j=move(i,reverse?-d:d)
      if(j>=0&&!prev.has(j)&&!avoid.includes(cell(w,j)))prev.set(j,i)
    }
    return prev
  }
  globalThis.TTCross=Object.freeze({paths,issue,cell,high,move:(w,state,d)=>graph(w)(state,d)})

  // See cinema.lighting. Operate on CGB 5-bit channels, including the
  // intermediate steps, so the inspector and handheld use the same keys.
  function tint(kind,step,r,g,b){
    const luma=Math.floor((2*r+3*g+b)/6)
    const shade=kind==='dawn'?[2+(r>>1),2+(3*g>>3),6+(b>>1)+Math.floor(luma/5)]:
      [15+Math.floor(r/3),18+Math.floor(g/3),20+Math.floor(b/3)]
    return [r,g,b].map((end,i)=>(shade[i]*(16-step)+end*step+8)>>4)
  }
  function lighting(w,data){
    const kind=w.cinema?.light
    if(!kind)return new Uint8Array()
    const out=new Uint8Array(1+56*16)
    out[0]=0x71
    for(let step=0;step<16;step++)for(let k=0;k<56;k+=2){
      const i=6082+k,q=data[i]+256*data[i+1]
      const [r,g,b]=tint(kind,step,q&31,q>>5&31,q>>10&31)
      const key=r|(g<<5)|(b<<10),at=1+56*step+k
      out[at]=key&255
      out[at+1]=key>>8
    }
    return out
  }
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
    const anchors=new Map(),path=[],spawn=w.map.join('').indexOf('@')
    lenses(w).forEach(([a,l],i)=>{
      if(a===0||w.cinema.shots.some(s=>s.circle&&s.lens===l)){
        anchors.set(l*256+a,typeof pages[i]==='string'?base64(pages[i]):pages[i])
      }
    })
    let prev=shots[0]
    for(const [j,target] of [...shots,{x:spawn%15,z:Math.floor(spawn/15),lens:0,frames:48}].entries()){
      const length=target.frames,approach=j&&target.circle?48:0,pan=approach||length,d=pan**3
      for(let tick=1;tick<=length;tick++){
        const frame=Math.min(tick,pan),i=frame*frame*(3*pan-2*frame)
        const t=d-i
        let grade=Math.floor((8*(prev.lens*t+target.lens*i)+d)/(2*d))
        if(pan<23&&Math.abs(prev.lens-target.lens)===2){
          const grades=pan<14?[0,1,4,7,8]:pan<18?[0,1,2,3,6,7,8]:[0,1,2,3,4,5,6,7,8]
          grade=grades[Math.floor(tick*grades.length/(pan+1))]
          if(prev.lens===2)grade=8-grade
        }
        let angle=0
        if(tick>approach&&(target.circle||(!j&&w.cinema.orbit))){
          const step=Math.floor((tick-approach-1)*w.views/(length-approach-1))
          angle=(target.circle==='left'?w.views-step:step)%w.views
        }
        const buf=anchors.get(grade*64+angle)||anchors.get(grade*64)
        path.push(angle?8+(2-target.lens)*64+angle:grade)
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
  // Copy the selected score. Custom melodies replace just the pulse notes,
  // preserving the tempo and bass line of the chosen backing.
  function score(w,book){
    const value='music' in w?w.music:w.theme==='orbit'?'orbit':'coast'
    const {notes,songs}=book
    if(typeof value==='string'&&Object.hasOwn(songs,value))return Uint8Array.from(songs[value])
    if(!value||typeof value!=='object'||Array.isArray(value)||!Object.hasOwn(value,'notes')||
      Object.keys(value).some(k=>!['notes','backing'].includes(k)))
      throw Error('Choose coast, orbit, chase, dusk, lighthouse, off or custom notes for music.')
    const backing='backing' in value?value.backing:'coast'
    if(typeof backing!=='string'||!Object.hasOwn(songs,backing)||backing==='off')
      throw Error('Choose coast, orbit, chase, dusk or lighthouse for music.backing.')
    if(!Array.isArray(value.notes)||![8,16,32,64].includes(value.notes.length))
      throw Error('Use 8, 16, 32 or 64 notes including rests.')
    const data=Uint8Array.from(songs[backing])
    for(let i=0;i<64;i++){
      const n=notes.indexOf(value.notes[i%value.notes.length])
      if(n<0)throw Error('Check music note '+(i+1)+'. Use a note name or - for a rest.')
      data[9+i]=n
    }
    return data
  }
  // A postcard is a 20 × 14 tile window at the top left of a terrain page.
  // ID space, palette slot 7 and the lower 32 LCD lines are shared with the HUD.
  const pictureInk='.o+x'
  function packCard(card,page=0){
    function need(ok,message){
      if(!ok)throw Error('Ending picture '+(page+1)+' · '+message)
    }
    need(card&&typeof card==='object'&&Object.keys(card).sort().join()==='palettes,rows,tiles',
      'Supply palettes, tiles and rows.')
    const {palettes,tiles,rows}=card
    need(Array.isArray(palettes)&&palettes.length>0&&palettes.length<=7&&
      palettes.every(p=>Array.isArray(p)&&p.length===4&&
        p.every(c=>typeof c==='string'&&c.length===7&&/^#[0-9a-fA-F]{6}$/.test(c))),
      'Use 1–7 palettes with four #RRGGBB colors each.')
    need(Array.isArray(tiles)&&tiles.length===14&&tiles.every(line=>
      typeof line==='string'&&line.length===20&&/^[0-6]+$/.test(line)&&[...line].every(c=>+c<palettes.length)),
      'Use 14 rows of 20 palette digits. Count from 0.')
    need(Array.isArray(rows)&&rows.length===112&&rows.every(line=>
      typeof line==='string'&&line.length===160&&/^[.o+x]+$/.test(line)),
      'Use 112 rows of 160 pixels from . o + x.')
    const data=new Uint8Array(6371),patterns=new Map(),vram=(1-page%2)<<3
    data.fill(128,3840,4736)
    data.fill(vram,4736,5632)
    for(let y=0;y<14;y++)for(let x=0;x<20;x++){
      let tile=''
      for(let i=0;i<8;i++)tile+=rows[8*y+i].slice(x*8,x*8+8)
      if(!patterns.has(tile)){
        need(patterns.size<240,'More than 240 distinct tiles. Repeat an 8 × 8 detail.')
        const id=patterns.size
        patterns.set(tile,id)
        for(let k=0;k<64;k++){
          const color=pictureInk.indexOf(tile[k]),off=id*16+2*(k>>3),shift=7-(k&7)
          data[off]|=(color&1)<<shift
          data[off+1]|=(color>>1)<<shift
        }
      }
      const slot=32*y+x
      data[3840+slot]=128^patterns.get(tile)
      data[4736+slot]=vram|Number(tiles[y][x])
    }
    function palette(colors,n){
      colors.forEach((c,i)=>{
        const rgb=parseInt(c.slice(1),16),at=6082+8*n+2*i
        const word=(rgb>>19)|((rgb>>11&31)<<5)|((rgb>>3&31)<<10)
        data[at]=word&255
        data[at+1]=word>>8
      })
    }
    palettes.forEach(palette)
    palette(['#101830','#fff8dc','#ffbf40','#60d8e8'],7)
    return {data,count:patterns.size}
  }
  function postcards(w){
    if(!Object.hasOwn(w,'postcards'))return []
    if(!w.cinema||w.camera!=='perspective'||w.theme==='orbit')
      throw Error('Ending pictures need a Perspective camera, cinema and a Meadow, Frost or Ember theme.')
    if(!Array.isArray(w.postcards)||w.postcards.length<1||w.postcards.length>3||
      w.postcards.length!==w.story?.ending?.length)
      throw Error('Use one ending picture per two lines of ending text. Add matching art or remove the pictures.')
    return w.postcards.map((card,i)=>packCard(card,i).data)
  }
  function encode(w, cores, views) {
    const pictures=postcards(w)
    const problem=issue(w)
    if(problem)throw Error(problem)
    const n=w.views
    if (![16,32,64].includes(n) || views.length!==lenses(w).length) throw Error('Unexpected view count')
    const count=w.cinema?(n===64?256:128):2*n
    const rom=new Uint8Array(count*bank)
    const core=w.cinema?cores.cinema[n]:cores.views[n]
    const raw=atob(core.base64)
    const at=raw.indexOf('TTABLE03')
    if (raw.length!==bank || at<0 || at+size>bank || raw.charCodeAt(at+8)!==n) throw Error('Damaged runtime')
    rom.set(chars(raw))
    const songAt=raw.indexOf('TTSCORE1')
    if(songAt<0||songAt+105>bank||songAt!==raw.lastIndexOf('TTSCORE1'))throw Error('Damaged music section')
    rom.set(score(w,cores.songbook),songAt)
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
    const lane=[]
    if(w.patrol){
      const [a,b]=w.patrol.map(([x,z])=>15*z+x),d=Math.sign(b-a)*(a%15===b%15?15:1)
      if(!d||Math.floor(a/15)!==Math.floor(b/15)&&a%15!==b%15)throw Error('Invalid patrol')
      for(let j=a;j!==b+d&&lane.length<15;j+=d)lane.push(j)
    }
    function flood(goal,avoid){
      const row=new Uint8Array(225+(w.crossings?.length||0)).fill(255)
      for(const [here,next] of paths(w,goal,true,avoid)){
        if(next>=0)row[here]=steps.indexOf(cell(w,next)-cell(w,here))
      }
      return row
    }
    let exitRoute
    ;[...items,exit].forEach((goal,k)=>{
      const row=flood(goal,[])
      if(row[start]===255)throw Error('No route to a goal')
      if(goal===exit)exitRoute=row
      if(lane.length){
        const safe=flood(goal,lane)
        if(safe[start]===255)throw Error('Leave a safe path around the patrol')
        safe.forEach((d,j)=>{if(d!==255)row[j]=d})
      }
      const offset=at+263+57*k
      rom.fill(0,offset,offset+57)
      row.forEach((direction,i)=>{rom[offset+(i>>2)]|=(direction&3)<<((i&3)*2)})
    })
    let film
    if(w.cinema){
      const driver=atob(core.director),offset=driver.indexOf("TTFILM01")
      if(driver.length!==bank||offset<0||offset+6144>bank)throw Error('Damaged camera bank')
      const base=bank*(count-2),dest=base+offset,c=w.cinema
      rom.set(chars(driver),base)
      film=rom.subarray(dest,dest+6144)
      const path=track(w,views),length=path.length/3
      if(path.length>5904)throw Error('Opening is too long')
      rom.fill(0,dest+8,dest+6144)
      rom.set([Number(c.zoom!==false)|(pictures.length?2:0),c.flight??255,length&255,length>>8],dest+8)
      pictures.forEach((data,i)=>rom.set(data,(count-6+i)*bank))
      const tides=new Set((w.tides||[]).map(index))
      for(let i=0;i<225;i++){
        rom[dest+12+i]='.=@'.includes(map[i]) && !lane.includes(i) && !tides.has(i) && high(w,i)<0 && exitRoute[i]!==255 ? 2 : Number('*>'.includes(map[i])||lane.includes(i))
      }
      rom.set(path,dest+237)
      if(lane.length)rom.set([lane[0],lane.at(-1),lane[1]-lane[0]],dest+6141)
    }
    for(const a of [...w.bridges||[],...w.tides||[]])rom[at+38+index(a)]=4+a.bearing
    for(const [i,entry] of (w.crossings||[]).entries())
      rom[at+38+index(entry)]=8+2*i+Number(entry.axis==='z')
    const keys=lighting(w,views[0])
    views.forEach((payload,i)=>{
      if(payload.length!==6371)throw Error('Invalid terrain bank')
      rom.set(payload,bank*(i+1))
      rom.set(keys,bank*(i+1)+payload.length)
    })
    rom.set(chars(cores.notice),rom.length-bank)
    return {
      rom,film,pictures,configuration:rom.subarray(at,at+size),
      art:rom.subarray(art,art+605),music:rom.subarray(songAt,songAt+105)
    }
  }
  function finish(rom,title){
    rom.fill(0,0x134,0x143)
    rom.set(chars(title.replaceAll(' ','').slice(0,11)),0x134)
    rom[0x148]=Math.log2(rom.length/bank)-1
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
  function compile(w,cores,views){
    return finish(encode(w,cores,views).rom,w.title)
  }
  globalThis.TTExport=Object.freeze({compile,encode,tint,lighting,finish,score,base64,lenses,track,packCard,postcards})
})()
