// Standalone CGB terrain compiler. Inputs and outputs are byte arrays.
// One view: 240 2bpp patterns, two 32 × 28 maps, 225 (x,y) pairs, 8 palettes.
;(() => {
  'use strict'
  const LIMIT = 240, CELLS = 896, PIXELS = 256 * 224
  const IDS = LIMIT * 16, ATTR = IDS + CELLS, XY = ATTR + CELLS, PAL = XY + 450
  const HUD = [16,24,48, 255,248,220, 255,191,64, 96,216,232]

  const distance = (r,g,b) => 3*r*r + 4*g*g + 2*b*b

  // An 8-pixel row fits in a 16-bit word. Reflect 2-bit groups, not bits.
  function mirror(v) {
    v = ((v & 0x3333)<<2) | ((v >>> 2) & 0x3333)
    v = ((v & 0x0f0f)<<4) | ((v >>> 4) & 0x0f0f)
    return ((v & 255)<<8) | (v >>> 8)
  }

  // Treat the eight words as UTF-16 code units. Native string comparisons
  // give us the same ordering as comparing the big-endian bytes in pack.py.
  function key(rows, reverse) {
    return reverse ?
      String.fromCharCode(rows[7],rows[6],rows[5],rows[4],rows[3],rows[2],rows[1],rows[0]) :
      String.fromCharCode(rows[0],rows[1],rows[2],rows[3],rows[4],rows[5],rows[6],rows[7])
  }

  function fit(rgb, pal) {
    const ids = new Uint16Array(CELLS), attrs = new Uint8Array(CELLS)
    const rows = new Uint16Array(8), flip = new Uint16Array(8)
    const cache = new Map(), bank = new Map(), cellKeys = []
    const pixels = new Array(64), costs = new Int32Array(7)
    for (let cell=0; cell<CELLS; cell++) {
      // Map each source color to the nearest of four shades in each palette.
      const base = (cell >> 5)*2048 + (cell & 31)*8
      costs.fill(0)
      for (let j=0; j<64; j++) {
        const src = 3*(base + (j >> 3)*256 + (j & 7))
        const r=rgb[src], g=rgb[src+1], b=rgb[src+2]
        const color = (r<<16) | (g<<8) | b
        let choice = cache.get(color)
        if (!choice) {
          choice = new Int32Array(14)
          for (let p=0; p<7; p++) {
            let best = Infinity
            for (let z=0; z<4; z++) {
              const k = 12*p + 3*z
              const cost = distance(r-pal[k],g-pal[k+1],b-pal[k+2])
              if (cost<best) {best=cost; choice[p+7]=z}
            }
            choice[p]=best
          }
          cache.set(color,choice)
        }
        pixels[j]=choice
        for (let p=0; p<7; p++) costs[p]+=choice[p]
      }
      let palette=0
      for (let p=1; p<7; p++) if (costs[p]<costs[palette]) palette=p
      for (let y=0; y<8; y++) {
        let row=0
        for (let x=0; x<8; x++) row=(row<<2) | pixels[y*8+x][7+palette]
        rows[y]=row
        flip[y]=mirror(row)
      }
      let pattern=key(rows,false), mode=0
      const h=key(flip,false), v=key(rows,true), hv=key(flip,true)
      if (h<pattern) {pattern=h; mode=1}
      if (v<pattern) {pattern=v; mode=2}
      if (hv<pattern) {pattern=hv; mode=3}
      bank.set(pattern,0)
      cellKeys.push(pattern)
      attrs[cell]=palette | (mode<<5)
    }
    const keys = Array.from(bank.keys()).sort()
    const patterns = new Uint8Array(keys.length*64)
    keys.forEach((pattern,i) => {
      bank.set(pattern,i)
      for (let y=0;y<8;y++) {
        const v=pattern.charCodeAt(y)
        for (let x=0;x<8;x++) patterns[i*64+y*8+x]=(v >> (14-2*x)) & 3
      }
    })
    for (let i=0;i<CELLS;i++) ids[i]=bank.get(cellKeys[i])
    return {patterns,ids,attrs}
  }

  // All palette differences are multiples of eight. Work in RGB555 units,
  // so the sum over all 57,344 pixels fits in a signed 32-bit integer.
  function paletteCosts(pal) {
    const costs = new Int32Array(7*16)
    for (let p=0;p<7;p++) for(let i=0;i<16;i++) {
      const a=p*12+3*(i>>2), b=p*12+3*(i&3)
      costs[p*16+i]=distance((pal[a]-pal[b])>>3,(pal[a+1]-pal[b+1])>>3,(pal[a+2]-pal[b+2])>>3)
    }
    return costs
  }

  function pop32(word) {
    word -= (word>>>1)&0x55555555
    word = (word&0x33333333)+((word>>>2)&0x33333333)
    return Math.imul((word+(word>>>4))&0x0f0f0f0f,0x01010101)>>>24
  }

  // Each pattern has two bitplanes, split into 32-bit halves. A pixel
  // differs if either plane changed. Count it once, even if both changed.
  function shortlists(patterns,weight) {
    const n=patterns.length/64, masks=new Uint32Array(4*n)
    const choices=new Uint16Array(n*8), losses=new Int32Array(n)
    for(let i=0;i<n;i++) for(let k=0;k<64;k++){
      const color=patterns[64*i+k], half=4*i+(k>>5)
      masks[half]|=(color&1)<<(k&31)
      masks[half+2]|=(color>>1)<<(k&31)
    }
    const distances=new Uint8Array(8), shortlist=new Uint16Array(8)
    const scores=new Int32Array(8)
    for(let i=0;i<n;i++){
      distances.fill(65)
      for(let j=0;j<n;j++){
        const a=4*i, b=4*j
        const dist=i===j ? 64 :
          pop32((masks[a]^masks[b])|(masks[a+2]^masks[b+2]))+
          pop32((masks[a+1]^masks[b+1])|(masks[a+3]^masks[b+3]))
        // Lower pattern indices win ties, matching the stable sort in pack.py.
        if(dist>=distances[7])continue
        let k=7
        while(k && dist<distances[k-1]){
          distances[k]=distances[k-1]
          shortlist[k]=shortlist[k-1]
          k--
        }
        distances[k]=dist
        shortlist[k]=j
      }
      // Reorder this shortlist by actual aggregate color cost, then tile ID.
      const start=i*8
      for(let k=0;k<8;k++){
        const j=shortlist[k]
        const error=loss(patterns,64*i,patterns,64*j,weight,16*i,Infinity)
        let t=k
        while(t && (error<scores[t-1] || (error===scores[t-1] && j<choices[start+t-1]))){
          choices[start+t]=choices[start+t-1]
          scores[t]=scores[t-1]
          t--
        }
        choices[start+t]=j
        scores[t]=error
      }
      losses[i]=scores[0]
    }
    return {choices,losses}
  }

  function loss(a,src,b,dst,table,offset,cutoff) {
    let error=0
    for (let k=0;k<64;k++) {
      error+=table[offset+(a[src+k]<<2)+b[dst+k]]
      if(error>=cutoff)break
    }
    return error
  }

  function reduce(patterns,ids,attrs,pal) {
    const n=patterns.length/64
    if(n<=LIMIT)return patterns
    const costs=paletteCosts(pal), weight=new Int32Array(16*n)
    const counts=new Uint16Array(n)
    for(let i=0;i<CELLS;i++){
      const j=ids[i], group=(attrs[i]&7)*16
      counts[j]++
      for(let k=0;k<16;k++)weight[j*16+k]+=costs[group+k]
    }
    const {choices,losses}=shortlists(patterns,weight)

    // Keep targets of cheap merges. A locked target cannot be discarded
    // by a later merge. In unusually dense scenes, favor frequent survivors.
    const order=Array.from({length:n},(_,i)=>i)
    const keep=new Uint8Array(n).fill(1), locked=new Uint8Array(n)
    let remaining=n
    order.sort((a,b)=>losses[a]-losses[b]||a-b)
    for(const i of order) {
      if(remaining<=LIMIT)break
      if(locked[i])continue
      for(let k=0;k<8;k++){
        const target=choices[i*8+k]
        if(!keep[target])continue
        keep[i]=0;locked[target]=1;remaining--
        break
      }
    }
    if(remaining>LIMIT) {
      order.sort((a,b)=>counts[a]-counts[b]||a-b)
      for(const i of order)if(keep[i]){
        keep[i]=0
        if(--remaining===LIMIT)break
      }
    }
    const variants=new Uint8Array(4*LIMIT*64), remap=new Uint16Array(n)
    let used=0
    for(let i=0;i<n;i++)if(keep[i]){
      remap[i]=used
      for(let mode=0;mode<4;mode++){
        const start=(mode*LIMIT+used)*64
        const mask=((mode&1)?7:0) ^ ((mode&2)?56:0)
        for(let k=0;k<64;k++)variants[start+k]=patterns[i*64+(k^mask)]
      }
      used++
    }

    // Refit discarded cells over every surviving tile and reflection using
    // that cell's actual palette. Compose each flip with the canonical one.
    const fitted=new Uint16Array(n*7).fill(65535)
    for(let i=0;i<CELLS;i++){
      const source=ids[i], group=attrs[i]&7
      if(keep[source]){ids[i]=remap[source];continue}
      const k=source*7+group
      let pick=fitted[k]
      if(pick===65535){
        let best=Infinity
        for(let j=0;j<4*LIMIT;j++){
          const error=loss(patterns,source*64,variants,j*64,costs,group*16,best)
          if(error<best){best=error;pick=j}
        }
        fitted[k]=pick
      }
      ids[i]=pick%LIMIT
      attrs[i]^=Math.floor(pick/LIMIT)<<5
    }
    return variants.subarray(0,LIMIT*64)
  }

  function encode(tiles,ids,attrs,xy,pal,angle) {
    const data=new Uint8Array(PAL+64)
    for(let i=0;i<tiles.length;i+=8){
      let lo=0,hi=0
      for(let k=0;k<8;k++){
        lo=(lo<<1)|(tiles[i+k]&1)
        hi=(hi<<1)|(tiles[i+k]>>1)
      }
      data[i>>2]=lo
      data[(i>>2)+1]=hi
    }
    const bank=(angle&1)<<3
    for(let i=0;i<CELLS;i++) {
      data[IDS+i]=ids[i]^128
      data[ATTR+i]=attrs[i]|bank
    }
    data.set(xy,XY)
    for(let i=0;i<32;i++){
      const val=(pal[i*3]>>3)|((pal[i*3+1]>>3)<<5)|((pal[i*3+2]>>3)<<10)
      data[PAL+i*2]=val&255
      data[PAL+i*2+1]=val>>8
    }
    return data
  }

  // Decode exactly what the handheld will see, including page and flip bits.
  function decode(data,source) {
    const pal=new Uint8Array(96),rgb=new Uint8Array(PIXELS*3)
    let total=0
    for(let i=0;i<32;i++){
      const v=data[PAL+i*2]|(data[PAL+i*2+1]<<8)
      for(let c=0;c<3;c++)pal[i*3+c]=((v>>(5*c))&31)<<3
    }
    for(let i=0;i<CELLS;i++){
      const start=16*(data[IDS+i]^128), flags=data[ATTR+i]
      const base=(i>>5)*2048+(i&31)*8
      for(let y=0;y<8;y++){
        const row=start+2*((flags&64)?7-y:y)
        const lo=data[row], hi=data[row+1]
        let dst=(base+y*256)*3
        for(let x=0;x<8;x++){
          const shift=(flags&32)?x:7-x
          const index=((flags&7)*4+((lo>>shift)&1)+2*((hi>>shift)&1))*3
          for(let c=0;c<3;c++){
            rgb[dst]=pal[index+c]
            total+=Math.abs(source[dst]-rgb[dst])
            dst++
          }
        }
      }
    }
    // Match Python's round-to-even convention on exact thousandth ties.
    const m=total*1000/rgb.length
    const scaled=m%2===0.5 ? Math.floor(m) : Math.round(m)
    return {rgb,error:scaled/1000}
  }

  function pack(rgb,xy,palettes,angle,actors=new Uint8Array(225)) {
    for(const [value,size] of [[rgb,PIXELS*3],[xy,450],[palettes,84]]){
      if(!(value instanceof Uint8Array) || value.length!==size)throw new TypeError('Expected '+size+' unsigned bytes')
    }
    if(!Number.isInteger(angle)||angle<0||angle>63)throw new RangeError('Angle must be a view index from 0 to 63')
    const pal=new Uint8Array(96)
    pal.set(palettes)
    pal.set(HUD,84)
    for(let i=0;i<84;i++)pal[i]=(Math.min(248,pal[i])+4)&248
    const {patterns,ids,attrs}=fit(rgb,pal)
    const tiles=reduce(patterns,ids,attrs,pal)
    const payload=encode(tiles,ids,attrs,xy,pal,angle)
    const preview=decode(payload,rgb)
    const data=new Uint8Array(6371)
    data.set(payload);data.set(actors,6146)
    return {data,rgb:preview.rgb,stats:{tiles:tiles.length/64,unique:patterns.length/64,error:preview.error}}
  }

  globalThis.TTPack=Object.freeze({pack})
})()
