// Repack the standard three-area image. Match trio.py's first-use order,
// 16-byte rounding and tie breaks so both exporters produce identical ROMs.
;(()=>{
  'use strict'
  const bank=16384
  function compact(terrain,patterns,page){
    const top=page>64&&page<96?4:page>=108?Math.floor((page-104)/4):0
    const bottom=28-2*top,left=Math.floor(3*top/2),rows=(bottom-top)*32
    const field=new Uint8Array(2*rows+739),tiles=new Uint8Array(3840)
    const table=new Map()
    field.fill(128,0,rows)
    for(let y=top;y<bottom;y++){
      for(let x=left;x<32-left;x++){
        const id=terrain[32*y+x]^128
        if(id>=240)throw Error('Tile limit exceeded.')
        if(!table.has(id)){
          tiles.set(patterns.subarray(16*id,16*id+16),16*table.size)
          table.set(id,table.size)
        }
        field[32*(y-top)+x]=table.get(id)^128
      }
    }
    field.set(terrain.subarray(896+32*top,896+32*bottom),rows)
    field.set(terrain.subarray(1792),2*rows)
    return [tiles.subarray(0,16*Math.max(33,table.size)),field]
  }

  // The suffix of one transfer can be the prefix of another. Preserve
  // both DMA counts and all palette/flip bits. Only renumber map tiles.
  function* share(pages,fast){
    const lists=pages.map(([tiles])=>{
      const keys=[]
      for(let n=0;n<tiles.length;n+=16)keys.push(String.fromCharCode(...tiles.subarray(n,n+16)))
      return keys
    })
    const sets=lists.map(keys=>new Set(keys)),weights=[],used=new Set()
    for(let i=0;i<sets.length;i++){
      if(fast.has(i)||sets[i].size!==lists[i].length)continue
      for(let j=i+1;j<sets.length;j++){
        if(fast.has(j)||sets[j].size!==lists[j].length)continue
        let score=0
        for(const tile of sets[i])if(sets[j].has(tile))score++
        if(score)weights.push({score,i,j})
      }
    }
    function remap(p,order){
      const index=new Map(order.map((tile,n)=>[tile,n^128]))
      const ids=lists[p].map(tile=>index.get(tile)),field=pages[p][1]
      for(let n=0;n<(field.length-739)/2;n++)field[n]=ids[field[n]^128]
    }
    for(const {i,j} of weights.sort((a,b)=>b.score-a.score||b.i-a.i||b.j-a.j)){
      if(used.has(i)||used.has(j))continue
      const left=lists[i].filter(tile=>!sets[j].has(tile))
      const common=lists[i].filter(tile=>sets[j].has(tile))
      const right=lists[j].filter(tile=>!sets[i].has(tile))
      used.add(i);used.add(j)
      remap(i,left.concat(common))
      remap(j,common.concat(right))
      const raw=left.concat(common,right).join('')
      const data=new Uint8Array(raw.length)
      for(let n=0;n<raw.length;n++)data[n]=raw.charCodeAt(n)
      yield {records:[[i,0,lists[i].length],[j,left.length,lists[j].length]],data}
    }
    for(let p=0;p<pages.length;p++){
      if(!used.has(p))yield {records:[[p,0,lists[p].length]],data:pages[p][0]}
    }
  }

  // Start each bank with the longest payload. Bit i records whether we
  // can fill i more units. Trace back the fullest reachable combination.
  function* plan(groups){
    for(let slot=1;groups.size;slot++){
      const take=size=>{
        const group=groups.get(size),entry=group.pop()
        if(!group.length)groups.delete(size)
        return {slot,size,...entry}
      }
      const largest=Math.max(...groups.keys())
      yield take(largest)
      const room=1024-largest,mask=(1n<<BigInt(room+1))-1n,log=[]
      let occupied=1n
      outer:for(const size of [...groups.keys()].sort((a,b)=>b-a)){
        const count=Math.min(groups.get(size).length,Math.floor(room/size))
        for(let i=0;i<count;i++){
          log.push([size,occupied])
          occupied|=(occupied<<BigInt(size))&mask
          if(occupied>>BigInt(room))break outer
        }
      }
      let pos=occupied.toString(2).length-1
      for(const [size,old] of log.reverse()){
        if((old>>BigInt(pos))&1n)continue
        yield take(size)
        pos-=size
      }
    }
  }

  // Preserve every uploaded prefix. Move the pinned slots together in
  // exactly the same order for all 16 angles using one VRAM page.
  function trimSky(entries,pages,fast,groups,add){
    const replacements=new Map()
    for(const first of [64,65,184,185,304,305]){
      if(!fast.has(first))continue
      const group=Array.from({length:16},(_,i)=>first+2*i)
      const hot=Math.max(...group.map(p=>fast.get(p)))
      const keep=new Set(Array.from({length:hot},(_,i)=>i))
      for(const p of group){
        const field=pages[p][1]
        for(let y=0;y<16;y++){
          const start=32*(y+(p%120===64?4:0))+6
          for(let i=start;i<start+20;i++)keep.add(field[i]^128)
        }
      }
      const order=[...keep].sort((a,b)=>a-b)
      for(let i=0;i<240;i++)if(!keep.has(i))order.push(i)
      const ids=new Uint8Array(256)
      order.forEach((id,n)=>ids[id^128]=n^128)
      for(const p of group){
        const opening=p%120===64,field=new Uint8Array(pages[p][1])
        for(let i=0;i<(opening?896:512);i++){
          field[i]=!opening&&(i%32<6||i%32>=26)?128:ids[field[i]]
        }
        const tiles=new Uint8Array(16*(opening?240:keep.size))
        for(let i=0;i<tiles.length/16;i++){
          const at=16*order[i]
          tiles.set(pages[p][0].subarray(at,at+16),i*16)
        }
        replacements.set(p,[tiles,field])
      }
    }
    for(const {records,data} of entries){
      const [p,,count]=records[0]
      add({records,data:replacements.get(p)?.[count?0:1]??data})
    }
    const rank=({records:[[p,,count]],size})=>count&&fast.has(p)?size:256
    const layout=[...plan(groups)].sort((a,b)=>a.slot-b.slot||rank(a)-rank(b))
    let previous=0,offset=0
    for(const item of layout){
      if(item.slot!==previous){previous=item.slot;offset=0}
      if(rank(item)<256&&offset+240>1024)return null
      offset+=item.size
    }
    return layout
  }

  // Two short final banks can fit after the lighting tables and license.
  function tails(layout,fast,standard){
    const n=layout.at(-1).slot
    if(!fast.size||n<123||n>124||standard.subarray(255*bank+1280).some(x=>x))return null
    const extents=Array.from({length:n},(_,i)=>({slot:i+1,end:0,total:0}))
    for(const {slot,size,records:[[p,,count]]} of layout){
      const e=extents[slot-1]
      e.end=Math.max(e.end,e.total+(count&&fast.has(p)?240:size))
      e.total+=size
    }
    const [a,b]=extents.sort((a,b)=>a.end-b.end)
    const spare=new Map()
    if(n===123){
      if(a.end+80>1024)return null
      spare.set(a.slot,[127,1280])
    }else{
      if(a.end+192>1024||b.end+80>1024)return null
      spare.set(a.slot,[123,3072])
      spare.set(b.slot,[127,1280])
    }
    for(let i=1,next=1;i<=n;i++)if(!spare.has(i))spare.set(i,[next++,0])
    return spare
  }

  globalThis.TTTrio=(standard,source,quest,route,template,dual)=>{
    const fast=new Map()
    for(let p=0;p<360;p++){
      if(p%120<64||p%120>=96)continue
      const count=standard[(1+Math.floor(p/4))*bank+15360+p%4]
      if(count>120)throw Error('Invalid fast sky tile count.')
      if(count)fast.set(p,count)
    }
    for(let area=0;area<3;area++){
      const n=[...fast.keys()].filter(p=>Math.floor(p/120)===area).length
      if(n!==0&&n!==32)throw Error('Incomplete fast sky area.')
    }
    if(fast.size)template=dual
    const raw=atob(template),core=TTExport.base64(template)
    const marker=(s,key)=>{
      const index=s.indexOf(key)
      if(index<0||s.lastIndexOf(key)!==index)throw Error('Damaged Adventure template.')
      return index<bank?index:index+124*bank
    }
    if(raw.length!==3*bank||standard.length!==256*bank)throw Error('Expected three areas.')
    const result=new Uint8Array(128*bank)
    result.set(core.subarray(0,bank))
    result.set(core.subarray(bank),125*bank)
    for(const [key,i,length] of [['TTQUEST2',quest,656],['TTROUTE1',route,10]]){
      result.set(source.subarray(i,i+length),marker(raw,key))
    }
    result.set(standard.subarray(255*bank),127*bank)
    result[0x149]=2
    result.set(standard.subarray(251*bank,252*bank),124*bank)
    for(let area=0;area<3;area++){
      const base=(151+20*area)*bank+15264
      result.set(standard.subarray(base,base+897),123*bank+1024*area)
    }
    const groups=new Map(),pages=[]
    const add=entry=>{
      const size=Math.ceil(entry.data.length/16)
      if(!groups.has(size))groups.set(size,[])
      groups.get(size).push(entry)
    }
    for(let p=0;p<360;p++){
      const src=(1+Math.floor(p/4))*bank+(p%4)*3840
      const maps=(151+Math.floor(p/6))*bank+(p%6)*2544
      const field=standard.subarray(maps,maps+2531),tiles=standard.subarray(src,src+3840)
      if(fast.has(p)){
        // Keep the fixed suffix at the original VRAM indices on both pages.
        const crop=new Uint8Array(1024+739)
        crop.set(field.subarray(128,640))
        crop.set(field.subarray(1024,1536),512)
        crop.set(field.subarray(1792),1024)
        pages.push([tiles,p%120===64?field:crop])
      }else pages.push(compact(field,tiles,p%120))
    }
    const remapped=pages.map(([tiles,field])=>[tiles,field.slice()])
    const entries=[...share(remapped,fast)]
    remapped.forEach(([,data],p)=>entries.push({records:[[p,0,0]],data}))
    entries.forEach(add)
    let layout=[...plan(groups)]
    if(layout.at(-1).slot>122){
      // Independent transfers may fill the last few gaps better.
      pages.forEach(([tiles,field],p)=>{
        add({records:[[p,0,tiles.length/16]],data:tiles})
        add({records:[[p,0,0]],data:field})
      })
      const fallback=[...plan(groups)]
      if(fallback.at(-1).slot<layout.at(-1).slot)layout=fallback
    }
    if(fast.size&&layout.at(-1).slot>122){
      const smaller=trimSky(entries,pages,fast,groups,add)
      if(smaller&&smaller.at(-1).slot<layout.at(-1).slot)layout=smaller
    }
    const relocation=tails(layout,fast,standard)
    const dir=marker(raw,fast.size?'TTDENSE2':'TTDENSE1')+8
    let previous=0,offset=0
    for(const {slot,size,records,data} of layout){
      if(slot>122&&!relocation)return null
      const [physical,base]=relocation?.get(slot)??[slot,0]
      if(previous!==slot){previous=slot;offset=base}
      result.set(data,physical*bank+offset)
      for(const [p,start,count] of records){
        const at=offset+16*start
        if(fast.size){
          const record=dir+6*p
          // Two 16-byte aligned addresses share one byte of low bits.
          if(count){
            result[record]=physical|(fast.has(p)?128:0)
            result[record+1]|=at&255
            result[record+2]=0x40+(at>>8)
            result[record+3]=fast.get(p)||count
          }else{
            result[record+1]|=(at>>4)&15
            result[record+4]=physical
            result[record+5]=0x40+(at>>8)
          }
        }else{
          const record=dir+7*p+(count?0:4)
          result.set([slot,at&255,0x40+(at>>8)],record)
          if(count)result[record+3]=count
        }
      }
      offset+=16*size
    }
    return result
  }
})()
