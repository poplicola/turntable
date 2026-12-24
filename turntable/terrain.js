// Turntable's terrain renderer. Indexed buffers keep the same
// pixel grid in Node, the browser, and offline pages without canvas filters.
(() => {
  "use strict";
  const INK=0, DEEP=1, WATER=2, SURF=3, ROCK=4, TREE=5, SHADE=6,
        GRASS=7, SUN=8, PATH=9, LIGHT=10, WOOD=11, ROOF=12;
  const swatches = {
    city:"090c24 3f2a76 111032 875ec8 383477 201f50 696acd 5651a7 ffc883 44fada fff9cd a83273 fd4083",
    orbit:"0c0d29 343566 0c0d29 5b6ba4 45457c 262650 656997 8992bf ffda97 63f7ed fbfbea ae456f ff825f",
    meadow:"182840 185088 1888d0 70e8e8 606888 086048 48b048 a0e048 e0f088 f0a048 fff2b1 9d4343 f86a3e",
    frost:"1f2049 343887 486bc0 62d8fc 665893 2d5990 789edb c1eefb fffff2 9994ca fff1c0 a23263 fa5773",
    ember:"27152e 9c2348 ee4624 ffd65e 544169 3b244b 77375f b26682 f0a684 ffb344 ffe9b4 12605f 4fe6a7"
  };
  const overrides = {water:WATER,grass:GRASS,path:PATH,tree:TREE,rock:ROCK,roof:ROOF};
  // Same fixed seven-palette profiles as render.py, across every bearing.
  const groups = {
    city:[WATER,DEEP,SURF,SUN, INK,DEEP,SURF,ROOF, INK,DEEP,GRASS,SHADE,
      INK,ROCK,GRASS,PATH, INK,GRASS,LIGHT,ROOF, INK,ROCK,ROOF,SUN,
      INK,ROCK,PATH,LIGHT],
    orbit:[WATER,WOOD,ROOF,SUN, WATER,DEEP,SURF,LIGHT, WATER,TREE,ROCK,GRASS,
      INK,ROCK,GRASS,PATH, INK,GRASS,LIGHT,ROOF, INK,ROCK,SHADE,GRASS,
      INK,ROCK,PATH,LIGHT],
    meadow:[DEEP,WATER,SURF,SHADE, WATER,SURF,SHADE,GRASS, INK,ROCK,SHADE,GRASS,
      INK,SHADE,GRASS,PATH, INK,WATER,LIGHT,ROOF, SURF,ROCK,SHADE,GRASS,
      INK,GRASS,SUN,ROOF],
    frost:[DEEP,WATER,SURF,LIGHT, WATER,SURF,SHADE,GRASS, INK,ROCK,SHADE,GRASS,
      DEEP,SHADE,GRASS,PATH, INK,WATER,GRASS,ROOF, INK,ROCK,GRASS,PATH,
      INK,WATER,SHADE,GRASS],
    ember:[DEEP,WATER,SURF,ROCK, WATER,SURF,SHADE,GRASS, INK,WATER,SURF,SHADE,
      INK,SHADE,GRASS,PATH, WATER,SURF,TREE,ROOF, INK,SURF,ROCK,GRASS,
      TREE,GRASS,LIGHT,ROOF],
    meadow3d:[DEEP,WATER,SURF,ROCK, WATER,SURF,SHADE,GRASS, INK,ROCK,SHADE,GRASS,
      TREE,SHADE,GRASS,PATH, INK,WATER,LIGHT,ROOF, INK,DEEP,TREE,LIGHT,
      INK,GRASS,PATH,WOOD],
    frost3d:[DEEP,WATER,SURF,LIGHT, WATER,SHADE,GRASS,SUN, INK,ROCK,SHADE,GRASS,
      INK,TREE,GRASS,PATH, INK,WATER,LIGHT,ROOF, INK,DEEP,TREE,LIGHT,
      INK,WATER,SURF,ROCK],
    ember3d:[DEEP,WATER,SURF,TREE, WATER,SURF,SHADE,GRASS, INK,SURF,ROCK,GRASS,
      INK,SHADE,GRASS,PATH, INK,WATER,LIGHT,ROOF, INK,DEEP,TREE,LIGHT,
      INK,WATER,SURF,SHADE],
    rolling:[DEEP,WATER,SURF,GRASS, TREE,SHADE,GRASS,SUN, SURF,ROCK,TREE,SHADE,
      TREE,SHADE,GRASS,PATH, INK,WATER,LIGHT,ROOF, INK,DEEP,TREE,LIGHT,
      DEEP,TREE,PATH,ROOF],
    crossing:[DEEP,WATER,SURF,ROCK, INK,DEEP,TREE,LIGHT, INK,SURF,ROCK,SHADE,
      INK,WATER,SHADE,PATH, INK,WATER,WOOD,ROOF, INK,ROCK,PATH,LIGHT,
      INK,ROCK,GRASS,PATH],
  };

  function isRolling(world){
    return world.terrain==="rolling" && world.camera==="perspective" && world.theme!=="orbit";
  }

  function isCity(world){
    return world.scenery==="city";
  }

  function colors(world) {
    const list = swatches[isCity(world)?"city":world.theme || "meadow"].split(" ");
    for (const [k,v] of Object.entries(world.colors || {}))
      list[overrides[k]]=v.replace(/^#/,"");
    const table=list.map(hex => [0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)));
    if(!isCity(world) && world.theme!=="orbit" && world.colors?.grass)
      table[SHADE]=table[GRASS].map((v,i)=>Math.floor((5*v+2*table[TREE][i])/7));
    return table;
  }
  function palettes(world) {
    const table=colors(world);
    let profile=world.theme || "meadow";
    if(world.camera==="perspective" && profile!=="orbit"){
      if(world.crossings?.length) profile="crossing";
      else if(isRolling(world)) profile="rolling";
      else profile+="3d";
    }
    return Uint8Array.from(groups[isCity(world)?"city":profile].flatMap(k=>table[k]));
  }

  // Python and NumPy round half-integers to the nearest even integer.
  function round(x) {
    const a=Math.floor(x);
    return x-a===0.5 ? a+(a&1) : Math.round(x);
  }

  class Pixels {
    constructor(width, data) {
      this.width=width;
      this.data=data;
    }
    dot([x,y], color) {
      if(x>=0 && x<this.width) this.data[y*this.width+x]=color;
    }
    span(left,y,right,color) {
      if(y<0 || y*this.width>=this.data.length || right<0 || left>=this.width) return;
      const start=y*this.width;
      this.data.fill(color,start+Math.max(0,left),start+Math.min(this.width,right+1));
    }
    box(x,y,u,v,color) {
      for(let j=y;j<=v;j++) this.span(x,j,u,color);
    }
    // Symmetrical scanline insets describe the small fixed ellipses and
    // rounded squares used by the map without floating-point edge tests.
    oval(x,y,w,h,insets,color) {
      for(let j=0;j<=h;j++) {
        const k=insets[Math.min(j,h-j)] || 0;
        this.span(x+k,y+j,x+w-k,color);
      }
    }
    stamp(x,y,rows) {
      rows.forEach((row,j)=>{
        for(let i=0;i<row.length;i++)
          if(row[i]!==".") this.dot([x+i,y+j],Number(row[i]));
      });
    }
    line([x,y],[u,v],color) {
      const dx=Math.abs(u-x), dy=Math.abs(v-y);
      const sx=u>x?1:-1, sy=v>y?1:-1;
      let err=dx-dy;
      for(;;) {
        this.dot([x,y],color);
        if(x===u && y===v) return;
        const e=2*err;
        if(e>=-dy) {err-=dy;x+=sx;}
        if(e<=dx) {err+=dx;y+=sy;}
      }
    }
    // Projected faces are convex. Fill their horizontal intersections,
    // including the end rows, then trace the one-pixel silhouette.
    poly(points,color,edge=INK) {
      const ys=points.map(p=>p[1]);
      const lo=Math.min(...ys), hi=Math.max(...ys);
      for(let y=lo;y<=hi;y++) {
        let left=Infinity,right=-Infinity;
        for(let i=0;i<points.length;i++) {
          const [a,b]=points[i], [u,v]=points[(i+1)%points.length];
          if(y<Math.min(b,v) || y>Math.max(b,v)) continue;
          if(b===v) {
            left=Math.min(left,a,u); right=Math.max(right,a,u);
          } else {
            const x=a+(y-b)*(u-a)/(v-b);
            left=Math.min(left,x); right=Math.max(right,x);
          }
        }
        this.span(Math.floor(left+0.5),y,Math.ceil(right-0.5),color);
      }
      if(edge!==null)
        points.forEach((p,i)=>this.line(p,points[(i+1)%points.length],edge));
    }
  }
  // Fixed-size foliage and fissure stamps. A dot leaves the terrain visible.
  const stamps=[
    [
      "...........",
      "...........",
      ".....7.....",
      ".....70....",
      "....760....",
      "....7550...",
      "...07550...",
      "...665550..",
      "..0005550..",
      "..0760000..",
      "..6665550..",
      ".000555500.",
      "..7600000..",
      ".666655550.",
      "00005555500",
      "....00000..",
      "....000....",
      "....000....",
    ],
    [
      "...........",
      ".....7.....",
      ".....7.....",
      "....760....",
      "....760....",
      "...07550...",
      "...67550...",
      "..0665550..",
      "..0005550..",
      "..0760000..",
      "..6665550..",
      ".000555500.",
      ".076000050.",
      ".666655550.",
      "00005555500",
      "....00000..",
      "....000....",
      "....000....",
    ],
    [
      ".....7.....",
      ".....7.....",
      "....760....",
      "....760....",
      "....7550...",
      "...07550...",
      "...67550...",
      "..0665550..",
      "..0005550..",
      "..0760000..",
      "..66655550.",
      ".000555500.",
      ".076000050.",
      ".666655550.",
      "00005555500",
      "....00000..",
      "....000....",
      "....000....",
    ],
    [
      "........66.",
      ".6......66.",
      "666....66..",
      "..666..66..",
      "...66666...",
      ".....666...",
      "......6....",
      ".....66....",
      ".....6.....",
      "....66.....",
      "....6666666",
      "..........6",
    ],
    [
      ".........6",
      "........66",
      "6......66.",
      ".66....66.",
      ".666..666.",
      "..6666666.",
      "..666666..",
      "...66666..",
      "...66666..",
    ],
  ];

  const offsets=[ [0,-1],[1,0],[0,1],[-1,0] ];
  const shadows={
    "^":[28,[10,7,5,4,3,2,1,1]], "#":[22,[8,6,4,3,2,1,1,1]],
    H:[31,[11,8,6,4,3,2,1,1]], T:[35,[13,9,6,5,3,2,1,1]]
  };
  function patch(draw,u,v,r,[n,e,s,w],color) {
    draw.oval(u-r,v-r,r*2,r*2,r===12?[4,3,2,1]:[3,1,1],color);
    if(n) draw.box(u-r,v-12,u+r,v,color);
    if(e) draw.box(u,v-r,u+12,v+r,color);
    if(s) draw.box(u-r,v,u+r,v+12,color);
    if(w) draw.box(u-12,v-r,u,v+r,color);
  }

  function decoration(d,u,v,x,z,theme) {
    const seed=(x*31+z*29+x*z*5+(x+z)**2)%17;
    u+=seed-8;
    v+=(seed*5)%13-6;
    if(theme==="orbit"){
      if(seed<10){
        d.oval(u-8,v-3,16,9,[5,3,1,0],SHADE);
        d.oval(u-6,v-3,12,8,[4,2,1],ROCK);
        d.box(u+6,v-6,u+8,v-4,SHADE);
      }
    }else if(theme==="ember") {
      if(seed<9) {
        d.stamp(u-6,v-5,stamps[3]);
        d.box(u-3,v-3,u,v,SUN);
      } else if(seed>13) d.box(u,v,u+2,v+2,LIGHT);
    } else if(theme==="frost") {
      if(seed<5) {
        d.box(u-4,v,u+4,v+1,SUN);
        d.box(u,v-5,u+1,v+5,SUN);
      } else if(seed<=10) {
        d.oval(u-6,v-1,12,3,[2],SHADE);
        d.oval(u-4,v-4,10,5,[3,1],SUN);
      }
    } else if(seed<7) {
      d.stamp(u-5,v-6,stamps[4]);
      d.box(u-1,v-6,u+2,v-3,seed<=2?LIGHT:SUN);
    } else if(seed<13) {
      d.oval(u-6,v-3,11,5,[3,1],SUN);
      d.box(u+6,v-5,u+9,v-3,SUN);
    }
  }

  // A northwest sun shades the foot of uphill steps and the far rim of
  // downhill steps. Bake once at texture resolution before painting trails.
  function terrainLight(upper) {
    const shade=new Uint8Array(size*size);
    for(let z=0;z<15;z++) for(let x=0;x<15;x++) {
      const h=upper[z][x];
      for(const [dx,dz] of [[0,-1],[-1,0],[-1,-1],[0,1],[1,0],[1,1]]) {
        const other=upper[z+dz]?.[x+dx] ?? -1;
        const reach=Math.min(2,dx+dz<0?other-h:h-other)*11;
        if(reach<=0) continue;
        for(let b=0;b<24;b++) for(let a=0;a<24;a++) {
          const u=dx>0?23-a:dx<0?a:0, v=dz>0?23-b:dz<0?b:0;
          shade[(z*24+b)*size+x*24+a]+=Math.max(0,reach-u-v);
        }
      }
    }
    return shade;
  }

  // Cache the last map's texture across angles, even when a caller
  // reuses an object and edits its map or elevation in place.
  let cachedKey, cachedSlices;
  const size=360;
  const rollingShadows={
    "^":[19,[7,4,3,2,1]], "#":[15,[5,3,2,1,1]],
    H:[21,[7,5,3,2,1]], T:[24,[8,5,3,2,1,1]]
  };
  function texture(grid, heights, theme, rolling=false) {
    const key=theme+rolling+grid.join("")+heights.join("");
    if(key===cachedKey) return cachedSlices;
    const slices=[], cells=[];
    const upper=grid.map((row,z)=>Array.from(row,(tile,x)=>{
      const h="~+".includes(tile)?-1:Number(heights[z][x]);
      cells.push({x,z,tile,h,u:x*24+12,v:z*24+12});
      return h;
    }));
    const maxLevel=rolling?0:Math.max(...upper.flat());
    const shade=rolling || theme==="orbit" || theme==="city"?null:terrainLight(upper);
    for(let level=0;level<=maxLevel;level++) {
      const data=new Uint8Array(size*size).fill(255);
      const draw=new Pixels(size,data);
      let radius2=0;
      for(const {x,z,u,v,h} of cells) {
        if(h<level) continue;
        // Far corner plus one texture pixel of slack for rounding.
        radius2=Math.max(radius2,(Math.abs(x-7)+13/24)**2+(Math.abs(z-7)+13/24)**2);
        const links=offsets.map(([a,b])=>upper[z+b]?.[x+a]>=level);
        patch(draw,u,v,12,links,GRASS);
      }
      const mask=data.slice();
      if(shade) for(let i=0;i<data.length;i++) if(shade[i]>=7) data[i]=SHADE;
      for(const {x,z,u,v,tile} of cells) {
        if(tile==="." && theme==="city"){
          draw.box(u-11,v-11,u+11,v+11,ROCK);
          draw.box(u-8,v-8,u+8,v+8,GRASS);
        } else if(tile==="." && !rolling) decoration(draw,u,v,x,z,theme);
        else if("=@*>".includes(tile)) {
          const connections=tile==="="?"=+@*H>T":"=+";
          const links=offsets.map(([a,b])=>connections.includes(grid[z+b]?.[x+a] || "~"));
          if(tile!=="=" && !links.some(Boolean)) continue;
          patch(draw,u,v,8,links,PATH);
          if(theme==="city"){
            if(links[0] && links[2]) draw.box(u-1,v-6,u+1,v+6,ROCK);
            if(links[1] && links[3]) draw.box(u-6,v-1,u+6,v+1,ROCK);
          } else if((3*x+z)%5<2) {
            draw.box(u-5,v-2,u-2,v-1,LIGHT);
            draw.dot([u+4,v+2],LIGHT);
          }
        }
      }
      for(const {u,v,tile,h} of cells) {
        if(!shadows[tile] || (!rolling && h!==level)) continue;
        const [width,insets]=(rolling?rollingShadows:shadows)[tile];
        if(rolling) draw.oval(u-7,v-5,width,14,insets,TREE);
        else draw.oval(u-9,v-7,width,20,insets,theme==="city"?TREE:SHADE);
      }
      for(let i=0;i<mask.length;i++) if(mask[i]===255) data[i]=255;
      slices.push({slice:data,radius2});
    }
    if(rolling) {
      slices[0].field=hills(upper);
      // Keep sunlit grass from blending into trails.
      const data=slices[0].slice;
      for(let i=0;i<data.length;i++) if(data[i]===GRASS){
        const x=i%size;
        if(data[i-3*size]===PATH || data[i+3*size]===PATH ||
           (x>=3 && data[i-3]===PATH) || (x<size-3 && data[i+3]===PATH)) data[i]=SHADE;
      }
    }
    cachedKey=key;
    cachedSlices=slices;
    return slices;
  }

  const width=256, height=224, count=width*height;
  function starfield(pixels,shift) {
    for(let j=0;j<14;j++) for(let i=0;i<8;i++){
      const n=(i*19+j*29+i*j*5)%41;
      const x=(i*16+n*5%16+shift/4)%128,y=j*16+n*11%16;
      pixels[y*width+x]=pixels[y*width+x+128]=n<15?SURF:DEEP;
    }
    for(let j=0;j<30;j++){
      const x=(j*99+53+shift)%256,y=(j*73+32)%218+3;
      if(j%5===0){
        for(let k=-2;k<=2;k++)pixels[(y+k)*width+x]=SURF;
        pixels[y*width+(x+255)%256]=pixels[y*width+(x+1)%256]=SURF;
      }
      pixels[y*width+x]=LIGHT;
    }
    // Tilted rings. Only the nearer arc crosses the planet.
    for(let v=-26;v<=26;v++)for(let u=-41;u<=41;u++){
      const x=(u+127+shift)%512;
      if(x>=width) continue;
      const y=v+46,r=u*u+v*v,tilt=4*v-u,ring=u*u+tilt*tilt;
      if(ring>=900 && ring<=1521 && (r>441 || tilt>=0)){
        pixels[y*width+x]=ring>=1225 && ring<1369?WOOD:SUN;
      }else if(r<=441){
        const lat=v+Math.floor(u/5)+Math.floor(u*u/135);
        const band=lat< -13?SUN:lat< -9?ROOF:lat< -6?SUN:lat<0?ROOF:lat<4?WOOD:lat<10?ROOF:lat<13?SUN:WOOD;
        const shade=(u+9)**2+(v+7)**2>484;
        pixels[y*width+x]=shade?(band===SUN?ROOF:WOOD):band;
      }
    }
    for(let v=-17;v<=17;v++)for(let u=-17;u<=17;u++){
      const x=(u+377+shift)%512,y=v+43,r=u*u+v*v;
      if(x>=width || r>256)continue;
      const crater=(u+8)**2+(v+3)**2<=8 || (u-4)**2+(v+2)**2<=12 || (u+3)**2+(v-7)**2<=3;
      const shadow=(u-5)**2+(v-4)**2<=225;
      pixels[y*width+x]=shadow?(crater?TREE:DEEP):(r>169?LIGHT:crater?ROCK:SURF);
    }
  }

  function keels(pixels,top) {
    // A scanline run [x,end) erodes from both ends on each lower slice.
    for(let y=height-2;y>=0;y--){
      for(let x=0;x<width;){
        if(top[y*width+x]===255){x++;continue;}
        let end=x+1;
        while(end<width && top[y*width+end]!==255)end++;
        for(let k=1;k<18 && y+k<height;k++){
          const shrink=Math.max(0,k-2);
          if(x+shrink>=end-shrink)break;
          for(let col=x+shrink;col<end-shrink;col++){
            const facet=Math.floor((col+k)/12)%2===0;
            pixels[(y+k)*width+col]=k>=6 && facet?(k<=12?DEEP:TREE):k>7?TREE:ROCK;
          }
        }
        x=end;
      }
    }
  }

  let waterfront;
  function harbor(shift){
    if(!waterfront){
      waterfront=new Uint8Array(512*height).fill(WATER);
      const d=new Pixels(512,waterfront);
      d.box(0,40,511,55,DEEP);
      d.box(0,56,511,79,SURF);
      for(let i=0;i<64;i++) d.dot([i*8+i%7,(i*11+i*i)%31],SURF);
      for(const cx of [96,368]) for(let dy=-16;dy<=16;dy++){
        if([3,7,10,13,14].includes(dy)) continue;
        const dx=Math.floor(Math.sqrt(264-dy*dy));
        d.span(cx-dx,44+dy,cx+dx,SUN);
      }
      for(let i=0;i<32;i++){
        const x=i*16,top=8+[40,56,48,32,48,56,64,56,48,40,56,32,48,56,40,48][i%16];
        d.box(x,top+8,x+15,79,INK);
        d.box(x+1,top,x+12,79,INK);
        d.box(x+4,top-4,x+9,top-1,INK);
        if(top<=40){
          d.box(x+6,top-12,x+6,top-1,INK);
          d.dot([x+6,top-12],ROOF);
        }
        d.span(x+2,top+1,x+11,SURF);
        for(let j=top+4;j<79;j+=4) for(let k=3;k<11;k+=3) d.dot([x+k,j],SURF);
        for(let j=top+4;j<79;j+=8) d.dot([x+6,j],DEEP);
        d.box(x+14,top+10,x+14,77,DEEP);
        const glint=i%3===0?ROOF:SURF;
        d.box(x+1,top+3,x+1,Math.min(79,top+11),glint);
        d.span(x,80,x+15,DEEP);
        d.span(x+1,81,x+5,glint);
        for(let y=84;y<=196;y+=8){
          const offset=((y>>3)+i*i+Math.floor(y/24))%4;
          if(y>120 && (i*7+(y>>3))%5>1) continue;
          const bright=y<96 || (i%5===1 && y<128);
          d.span(x+offset,y+offset,x+offset+4,bright?SURF:DEEP);
          d.span(x+10,y+3,x+12,DEEP);
        }
      }
    }
    const pixels=new Uint8Array(count);
    for(let i=0;i<count;i++) pixels[i]=waterfront[(i>>8)*512+(((i&255)-shift)&511)];
    return pixels;
  }

  function sea(theme,shift,c,s,view) {
    if(theme==="city") return harbor(shift);
    const pixels=new Uint8Array(count).fill(WATER);
    if(theme==="orbit"){
      starfield(pixels,shift);
      return pixels;
    }
    const [range,stride,step,rise,base,sky]=view || [0,12,8,0,114,0];
    const horizon=view?55-round(sky):0;
    for(let j=0;j<21;j++) for(let i=0;i<21;i++){
      const seed=(37*i+67*j+13*i*j)%31;
      const x=4*(i-10)+(j%2)*2+(seed-15)/16;
      const z=4*(j-10)+(seed*7%31-15)/16;
      const d=x*s+z*c, across=x*c-z*s;
      const scale=view?range/Math.max(range-d,1):1;
      const u=round(128+stride*across*scale), v=round(base+(step*d+rise/2)*scale);
      if(v<horizon || v>=height || u< -4 || u>259)continue;
      const factor=scale*stride/12;
      const r=1+(factor>=.95)+(factor>=1.4);
      const left=Math.max(0,u-r), right=Math.min(width,u+r+1);
      if(left>=right)continue;
      pixels.fill(seed%3?DEEP:SURF,v*width+left,v*width+right);
      if(r>1 && seed%4===1 && v<223){
        const start=(v+1)*width+left;
        pixels.fill(theme==="frost"?LIGHT:SURF,start,start+Math.min(r,width-left));
      }
    }
    return pixels;
  }

  // Reproject from a continuous camera path. Match _LENSES in render.py.
  // Each row is distance, width, depth step, elevation step, baseline, sky lift.
  const lenses=[[18,12,6,6,94,0],[25,9,5.75,4.25,96,2],[36,6.75,4.875,2.625,97,4]];
  function lensAt(level) {
    if(!Number.isFinite(level)||level<0||level>2) throw new RangeError("Lens must be between 0 and 2");
    const i=Math.floor(level);
    return i===level?lenses[i]:lenses[i].map((a,k)=>a+(lenses[i+1][k]-a)*(level-i));
  }

  // The sky and distant ridge wrap once per turn, the nearer hills twice.
  function skyline(pixels,shift,lift,dawn) {
    const horizon=48-lift;
    pixels.fill(INK,0,horizon*width);
    if(dawn) {
      pixels.fill(DEEP,(16-lift)*width,(24-lift)*width);
      pixels.fill(ROOF,(24-lift)*width,(33-lift)*width);
      pixels.fill(PATH,(33-lift)*width,horizon*width);
    } else for(let j=0;j<16;j++){
      const x=(j*13+j*j*18+shift/2)%256, y=(j*7+j*j*11)%34+4-lift;
      pixels[y*width+x]=LIGHT;
    }
    const glints=[[1,3],[3,5],[5,4],[8,7],[12,4],[16,2]];
    for(let x=0;x<width;x++){
      const i=(x-shift/2+1024)%256,far=i%128,near=(x-shift+1024)%128;
      for(let y=21;y<48;y++)
        if(dawn ? (i-109)**2+(y-37)**2<=121 :
           (i-109)**2+(y-33)**2<=100 && (i-106)**2+(y-29)**2>82)
          pixels[(y-lift)*width+x]=LIGHT;
      const ridge=Math.max(19-Math.floor(Math.abs(far-25)*3/4),13-Math.floor(Math.abs(far-42)*2/3),
        9-Math.floor(Math.abs(far-53)/2),20-Math.floor(Math.abs(far-78)*2/3),
        15-Math.abs(far-89),5-Math.floor(Math.abs(far-125)/3));
      const hill=Math.max(9-Math.floor(Math.abs(near-13)/2),4-Math.floor(Math.abs(near-48)/5),
        11-Math.floor(Math.abs(near-78)/3),6-Math.floor(Math.abs(near-109)/4),2+Math.floor(near%5/4));
      for(let k=1;k<=Math.max(ridge,hill);k++)
        pixels[(horizon-k)*width+x]=k<=hill?TREE:!dawn && ridge>=16 && ridge-k<3?LIGHT:DEEP;
      for(let k=0;k<5;k++) pixels[(horizon+k)*width+x]=DEEP;
      if(near%24<14) pixels[horizon*width+x]=SURF;
      if(near%22<14) pixels[(horizon+2)*width+x]=WATER;
      if(far%24<11) pixels[(horizon+6)*width+x]=DEEP;
      for(const [k,w] of glints)
        if(Math.abs(i-109+k*7%9-4)<w) pixels[(horizon+k)*width+x]=k<6?LIGHT:SURF;
    }
  }

  // A short shelf shadow behind the single pixel of white water.
  function shore(pixels,land,shadow=2) {
    const offset=shadow*width;
    if(shadow) for(let i=0;i<count-offset;i++) {
      if(!land[i] && !land[i-width] && !land[i+width] &&
        !(i%width && land[i-1]) && !(i%width!==255 && land[i+1])) continue;
      if(!land[i+offset]) pixels[i+offset]=DEEP;
    }
    for(let i=0;i<count;i++) {
      if(!land[i] && (land[i-width] || land[i+width] || (i%width && land[i-1]) ||
        (i%width!==255 && land[i+1]))) pixels[i]=SURF;
    }
  }

  // Separable quadratic B-spline. The three integer weights sum to 1152.
  function hills(upper) {
    function blend(t,a,b,c){
      return (24-t)**2*a+(576+2*t*(24-t))*b+t*t*c;
    }
    const rows=new Int32Array(17*size).fill(-64*1152);
    for(let z=0;z<15;z++){
      const row=upper[z].map(h=>h<0?-64:h*296);
      row.unshift(-64);
      row.push(-64);
      for(let u=0;u<size;u++){
        const i=Math.floor(u/24);
        rows[(z+1)*size+u]=blend(u%24,row[i],row[i+1],row[i+2]);
      }
    }
    const field=new Int16Array(size*size);
    for(let v=0;v<size;v++)for(let u=0;u<size;u++){
      const i=Math.floor(v/24)*size+u;
      const f=blend(v%24,rows[i],rows[i+size],rows[i+2*size]);
      field[v*size+u]=Math.floor((f+663552)/1327104);
    }
    return field;
  }

  // Walk through depth planes, painting each span back to front.
  function rollingGround(pixels,depth,{slice,field,radius2},c,s,view,theme){
    const [distance,stride,step,rise,baseline,sky]=view;
    const gx=round(13*c+9*s),gz=round(-13*s+9*c);
    const land=new Uint8Array(count);
    const bound=Math.floor(16*Math.sqrt(radius2))+2;
    const half=Math.min(128,Math.floor(stride*distance*Math.sqrt(radius2/(distance*distance-radius2)))+2);
    for(let x=128-half;x<128+half;x++){
      let prev=-1,top=0;
      for(let k=-bound;k<=bound;k++){
        const d=k/16, scale=distance/(distance-d);
        const across=(x-128)*(24/stride)/scale,along=24*d;
        const u=round(180+c*across+s*along),v=round(180-s*across+c*along);
        const i=u>=0 && u<size && v>=0 && v<size && slice[v*size+u]!==255?v*size+u:-1;
        const y=i<0?0:round(baseline+(step*d-rise*field[i]/256)*scale);
        if(prev>=0){
          const z=d-1/16;
          const end=i<0?round(baseline+(step*z+rise/2)*(distance/(distance-z))):y;
          if(end>top){
            let color=slice[prev];
            if(color===GRASS){
              const a=prev%size,b=Math.floor(prev/size);
              const dx=field[prev+Math.min(size-1-a,4)]-field[prev-Math.min(a,4)];
              const dz=field[prev+Math.min(size-1-b,4)*size]-field[prev-Math.min(b,4)*size];
              // Camera-left light and map-anchored pasture markings.
              const meadow=theme==='meadow'?33*((Math.floor((a+18)/40)+Math.floor((b+18)/40))%2)-16:0;
              const light=Math.floor((gx*dx+gz*dz)/16)-Math.floor((dx*dx+dz*dz)/210)+
                          Math.floor(field[prev]/20)+meadow;
              color=light< -85?TREE:light< -9?SHADE:light>40?SUN:GRASS;
            }
            for(let row=Math.max(0,top);row<Math.min(height,end);row++){
              const j=row*width+x;
              pixels[j]=i<0 && row>top?((row-top)*3>=(end-top)*2?INK:ROCK):color;
              depth[j]=z;
              land[j]=1;
            }
          }
        }
        top=y;
        prev=i;
      }
    }
    shore(pixels,land,2-round(sky/2));
    return {pixels,depth,field};
  }

  function relief(grid,heights,c,s,theme,shift,view,rolling,dawn) {
    const [distance,stride,step,rise,baseline,sky]=view;
    const pixels=sea(theme,shift,c,s,view), depth=new Float64Array(count).fill(-100);
    if(theme!=="orbit" && theme!=="city") skyline(pixels,shift,round(sky),dawn);
    const slices=texture(grid,heights,theme,rolling);
    if(rolling) return rollingGround(pixels,depth,slices[0],c,s,view,theme);
    slices.forEach(({slice,radius2},h)=>{
      const top=new Uint8Array(count).fill(255), ds=[], lengths=[], edges=[];
      for(let y=0;y<height;y++){
        const row=y-baseline,d=distance*(row+rise*h)/(step*distance+row);
        const scale=distance/(distance-d),along=24*d;
        ds.push(d); lengths.push(round(scale*(h?rise:rise/2)));
        // Intersect this row with the disk enclosing the slice.
        if(d*d>radius2) continue;
        const span=Math.ceil(Math.sqrt(radius2-d*d)*stride*scale);
        for(let x=Math.max(0,128-span);x<=Math.min(width-1,128+span);x++){
          const across=(x-128)*(24/stride)/scale;
          const u=round(180+c*across+s*along),v=round(180-s*across+c*along);
          if(u>=0 && v>=0 && u<size && v<size) top[y*width+x]=slice[v*size+u];
        }
      }
      if(!h && theme==="orbit") keels(pixels,top);
      for(let i=0;i<count-width;i++) if(top[i]!==255 && top[i+width]===255) edges.push(i);
      const low=h && theme!=="orbit" && theme!=="city"?slices[h-1].slice:null;
      const slopes=new Uint8Array(edges.length), trails=new Uint8Array(edges.length);
      if(low) edges.forEach((i,m)=>{
        // Sample one projected scanline beyond the lip on the lower terrace.
        const d=ds[(i>>8)+1],scale=distance/(distance-d);
        const across=(i%width-128)*(24/stride)/scale,along=24*d;
        const u=round(180+c*across+s*along),v=round(180-s*across+c*along);
        if(u>=0 && v>=0 && u<size && v<size){
          slopes[m]=low[v*size+u]!==255;
          trails[m]=low[v*size+u]===PATH;
        }
      });
      for(let k=1;k<(h?16:7);k++) for(let m=0;m<edges.length;m++){
        const i=edges[m];
        const y=i>>8,len=lengths[y],j=i+k*width;
        if(k>len || j>=count) continue;
        const path=top[i]===PATH && pixels[Math.min(y+len,223)*width+i%width]===PATH;
        if(!h && theme==="city"){
          pixels[j]=k===1?SHADE:k*3>len*2?INK:ROCK;
        } else if(low){
          const shadow=k*3>len*2 && len>=6;
          pixels[j]=path && trails[m]?PATH:slopes[m]?(shadow?TREE:SHADE):(shadow?INK:ROCK);
        } else pixels[j]=path && k%3===1?PATH:k*3>len*2?INK:ROCK;
        depth[j]=ds[y];
      }
      for(let i=0;i<count;i++) if(top[i]!==255){ pixels[i]=top[i];depth[i]=ds[i>>8]; }
      if(!h && theme!=="orbit" && theme!=="city") {
        const land=new Uint8Array(count);
        for(let i=0;i<count;i++) land[i]=depth[i]>-100;
        shore(pixels,land,2-round(sky/2));
      }
    });
    return {pixels,depth};
  }

  function ground(grid,heights,c,s,theme,shift) {
    const pixels=sea(theme,shift,c,s);
    const top=new Uint8Array(count), face=new Uint8Array(count);
    texture(grid,heights,theme).forEach(({slice},h)=>{
      top.fill(255);
      face.fill(0);
      for(let y=0;y<height;y++) {
        const along=(y-112+4*h)*3;
        for(let x=0;x<width;x++) {
          const across=(x-128)*2;
          const u=round(180+c*across+s*along), v=round(180-s*across+c*along);
          if(u<0 || u>=size || v<0 || v>=size) continue;
          const index=slice[v*size+u];
          if(index===255) continue;
          const i=y*width+x;
          top[i]=index;
          face[i+width]=1;
          face[i+2*width]=1;
          if(h) {
            face[i+3*width]=2;
            face[i+4*width]=2;
          }
        }
      }
      if(!h && theme==="orbit") keels(pixels,top);
      else if(!h) {
        const land=new Uint8Array(count);
        for(let i=0;i<count;i++) land[i]=face[i] || top[i]!==255;
        shore(pixels,land);
      }
      // Read the lower trail before painting the cliff over it.
      if(h && theme!=="orbit") {
        for(let i=0;i<count-4*width;i++) {
          if(top[i]===PATH && pixels[i+4*width]===PATH)
            for(let k=1;k<=4;k++) face[i+k*width]=3;
        }
      }
      for(let i=0;i<count;i++) {
        if(face[i]) pixels[i]=face[i]===1?ROCK:face[i]===2?INK:PATH;
      }
      for(let i=0;i<count;i++) if(top[i]!==255) pixels[i]=top[i];
    });
    return pixels;
  }

  // Intersect each ray with the arched facade and deck as in render._arch.
  function arch(px,depth,crossing,c,s,view) {
    const [distance,stride,step,rise,baseline]=view;
    const x=crossing.x-7,z=crossing.z-7,swap=crossing.axis==="z";
    const scale=distance/(distance-x*s-z*c);
    const center=round(128+stride*(x*c-z*s)*scale);
    const base=round(baseline+step*(x*s+z*c)*scale);
    for(let j=Math.max(0,center-40);j<Math.min(width,center+41);j++){
      const col=(j-128)/stride;
      let u=c*col-x,du=s-c*col/distance,v=-s*col-z,dv=c+s*col/distance;
      if(swap) [u,du,v,dv]=[v,dv,u,du];
      const wall=(.57-Math.sign(dv)*v)/Math.max(Math.abs(dv),1e-9);
      for(let k=Math.max(0,base-56);k<Math.min(height,base+32);k++){
        const row=k-baseline,top=distance*(row+2*rise)/(step*distance+row);
        const d=Math.min(top,wall),a=Math.abs(u+du*d),b=Math.abs(v+dv*d);
        const h=(step*d-row*(1-d/distance))/rise,i=k*width+j;
        if(a>.84 || b>=.571 || h<0 || d<depth[i]-.09) continue;
        if(top<=wall) px[i]=b<.31?PATH:b<.43 && a<=.58?LIGHT:INK;
        else {
          const radius=a*a+(Math.max(0,h-.72)*.56)**2;
          let face=radius<.43**2?INK:radius<.58**2?LIGHT:ROCK;
          if((h<.18 && a>.43) || h>1.78 || a>.76) face=INK;
          px[i]=a<.32 && h<.28?PATH:face;
        }
        depth[i]=d;
      }
    }
    for(const side of [-1,1]) for(const end of [-1,1]){
      const dx=swap?side*.44:end*.68,dz=swap?end*.68:side*.44;
      const along=(x+dx)*s+(z+dz)*c,scale=distance/(distance-along);
      const u=round(128+stride*((x+dx)*c-(z+dz)*s)*scale);
      const v=round(baseline+(step*along-2*rise)*scale);
      if(u>0 && u<255 && v>3 && v<224 && depth[(v-1)*width+u]<=along+.22){
        for(let k=v-3;k<v;k++) px.fill(INK,k*width+u-1,k*width+u+2);
        px[(v-2)*width+u]=LIGHT;
      }
    }
  }

  class Scene {
    constructor(draw,x,y,c,s,scale=1) {
      this.scale=scale;
      this.draw=draw;
      this.x=x;
      this.y=y;
      this.c=c;
      this.s=s;
    }
    point(a,b,h=0) {
      return [round(this.x+(a*this.c-b*this.s)*this.scale),round(this.y+((a*this.s+b*this.c)*2/3-h)*this.scale)];
    }
    poly(vertices,color,edge=INK) {
      this.draw.poly(vertices.map(p=>this.point(...p)),color,edge);
    }
    line(p,q,color) {
      this.draw.line(this.point(...p),this.point(...q),color);
    }
    bridge(links) {
      const [n,e,s,w]=links;
      if((n||s) && (e||w)) {
        offsets.forEach(([a,b],i)=>{
          if(!links[i]) return;
          const arm=(d,k)=>[a*d-b*k,b*d+a*k];
          this.poly([arm(2,-4),arm(7,-4),arm(7,4),arm(2,4)],PATH);
          this.line(arm(6,-3),arm(6,3),ROCK);
        });
        this.poly([[-4,-4],[-4,4],[4,4],[4,-4]],PATH,null);
        for(const d of [-3,0,3]) this.line([-4,d],[4,d],ROCK);
        for(const a of [-4,4]) for(const b of [-4,4]) {
          this.line([a,b],[a,b,3],INK);
          this.draw.dot(this.point(a,b,3),LIGHT);
        }
        return;
      }
      const p=(a,b,h=0)=>(e||w)?[b,a,h]:[a,b,h];
      for(const k of [-4,4]) this.poly([p(k,-7,-3),p(k,7,-3),p(k,7),p(k,-7)],ROCK);
      this.poly([p(-4,-7),p(-4,7),p(4,7),p(4,-7)],PATH);
      for(const k of [-5,-2,1,4]) this.line(p(-3,k),p(3,k),ROCK);
      for(const k of [-4,4]) {
        this.line(p(k,-6),p(k,6),LIGHT);
        for(const j of [-5,5]) {
          this.line(p(k,j),p(k,j,3),INK);
          this.draw.dot(this.point(...p(k,j,3)),LIGHT);
        }
      }
    }
    prism(r,low,high,light,shade,detail=false) {
      const ring=[[-r,-r],[r,-r],[r,r],[-r,r]];
      ring.forEach(([a,b],i)=>{
        const [u,v]=ring[(i+1)%4];
        if((b+v)*this.c+(a+u)*this.s<=0) return;
        this.poly([[a,b,low],[u,v,low],[u,v,high],[a,b,high]],i%2?shade:light);
        if(detail && Math.abs(this.point(a,b)[0]-this.point(u,v)[0])>=5) {
          const wall=(t,h)=>[a+(u-a)*t,b+(v-b)*t,h];
          this.poly([wall(.35,low),wall(.65,low),wall(.65,low+4),wall(.35,low+4)],WOOD);
          for(const k of [.18,.82]) this.line(wall(k,low+2),wall(k,low+3),INK);
          if(high-low>=12) {
            this.line(wall(.15,high-7),wall(.85,high-7),ROCK);
            for(const k of [.3,.7]) {
              this.line(wall(k,high-5),wall(k,high-2),INK);
              this.draw.dot(this.point(...wall(k,high-4)),ROOF);
            }
          }
        }
      });
      this.poly(ring.map(([a,b])=>[a,b,high]),light);
    }
    skyscraper(tile,variant){
      const height=tile==="T"?19:9+variant*2, neon=variant===1?PATH:ROOF;
      const r=tile==="T"?5:4;
      this.prism(r,0,height,ROCK,TREE);
      for(const [a,b] of [[0,1],[1,0],[0,-1],[-1,0]]){
        if(a*this.s+b*this.c<=0) continue;
        const wall=(d,h)=>[r*a+b*d,r*b-a*d,h];
        this.line(wall(-4,height-1),wall(4,height-1),neon);
        if(Math.abs(this.point(...wall(4,0))[0]-this.point(...wall(-4,0))[0])>=5){
          for(const d of [-3,0,3]) for(let h=2;h<height-2;h+=3)
            this.draw.dot(this.point(...wall(d,h)),d!==0?SUN:neon);
        }
      }
      this.prism(3,height,height+3,neon,ROCK);
      if(variant===1) this.line([-1,0,height+3],[1,0,height+3],INK);
      if(tile==="T" || variant===2){
        this.prism(2,height+3,height+6,LIGHT,neon);
        this.line([0,0,height+6],[0,0,height+11],INK);
        this.draw.dot(this.point(0,0,height+11),neon);
      }
    }
    home() {
      this.prism(5,0,7,LIGHT,PATH,true);
      const roof=[
        [[-7,-6,7],[7,-6,7],[7,0,14],[-7,0,14]],
        [[7,-6,7],[7,6,7],[7,0,14]],
        [[-7,6,7],[7,6,7],[7,0,14],[-7,0,14]],
        [[-7,-6,7],[-7,6,7],[-7,0,14]]
      ];
      [this.c<0,this.s>0,this.c>=0,this.s<=0].forEach((show,i)=>{
        if(!show) return;
        this.poly(roof[i],i%2?WOOD:ROOF);
        if(i%2===0) {
          const sign=i===2?1:-1;
          this.line([-6,5*sign,8],[6,5*sign,8],WOOD);
          for(const [a,b] of [[-5,2],[0,3],[3,2]]) this.line([a,b*sign,14-b],[a+1,b*sign,14-b],INK);
        } else {
          const sign=i===1?1:-1;
          this.line([7*sign,0,10],[7*sign,0,11],LIGHT);
        }
      });
      this.line([-6,0,14],[6,0,14],LIGHT);
      const [x,y]=this.point(4,-1,14);
      this.draw.box(x-1,y-3,x+1,y,INK);
      this.draw.box(x,y-2,x,y-1,WOOD);
      this.draw.box(x-1,y-3,x+1,y-3,LIGHT);
    }
    tower() {
      this.prism(5,0,3,PATH,ROCK);
      this.prism(4,2,18,LIGHT,PATH,true);
      this.prism(6,16,19,ROOF,WOOD);
      const ring=[[-6,-6],[6,-6],[6,6],[-6,6]];
      ring.forEach(([a,b],i)=>{
        const [u,v]=ring[(i+1)%4];
        if((b+v)*this.c+(a+u)*this.s>0){
          this.poly([[a,b,19],[u,v,19],[0,0,26]],i%2?WOOD:ROOF);
          if(Math.abs(this.point(a,b)[0]-this.point(u,v)[0])>=6)
            this.line([a*.8,b*.8,19],[u*.8,v*.8,19],LIGHT);
        }
      });
      const [x,y]=this.point(0,0,26);
      const tip=y-Math.max(3,round(6*this.scale)),span=Math.max(3,round(7*this.scale));
      this.draw.line([x,y],[x,tip],INK);
      this.draw.poly([[x+1,tip],[x+span,tip+Math.floor(span/3)],[x+1,tip+Math.floor(2*span/3)]],ROOF,null);
      this.draw.dot([x,tip],LIGHT);
    }
    orbital(tile){
      const {x,y,draw}=this;
      if(tile==="T"){
        this.prism(4,0,5,GRASS,ROCK);
        this.prism(2,5,14,LIGHT,GRASS);
        this.prism(3,12,15,ROOF,ROOF);
        draw.line([x,y-14],[x,y-20],LIGHT);
        draw.line([x-3,y-19],[x+4,y-26],INK);
        draw.poly([[x-7,y-25],[x+6,y-17],[x+1,y-16],[x-5,y-19]],GRASS);
        draw.line([x-7,y-25],[x+6,y-17],LIGHT);
        draw.box(x+3,y-27,x+5,y-25,ROOF);
        draw.dot([x+4,y-26],LIGHT);
      }else if(tile==="H"){
        this.prism(6,0,6,LIGHT,GRASS,true);
        this.prism(6,6,8,ROOF,ROOF);
        this.prism(4,8,11,LIGHT,GRASS);
        this.prism(2,11,12,ROCK,ROCK);
      }else{
        const rim=[[-5,-2],[1,-4],[5,0],[1,4],[-4,3]];
        rim.forEach(([a,b],i)=>{
          const [u,v]=rim[(i+1)%rim.length];
          if((a+u)*this.s+(b+v)*this.c<=0)return;
          const lit=(a+u)*this.c-(b+v)*this.s<0;
          this.poly([[a,b,0],[u,v,0],[1,0,15]],lit?PATH:ROCK);
        });
        this.line([1,0,14],[1,0,16],LIGHT);
      }
    }
    peak() {
      const rim=[[-8,-2],[-4,-7],[4,-7],[8,0],[4,6],[-3,7]];
      rim.forEach(([a,b],i)=>{
        const [u,v]=rim[(i+1)%rim.length];
        if((a+u)*this.s+(b+v)*this.c<=0)return;
        const lit=(a+u)*this.c-(b+v)*this.s<0;
        this.poly([[a,b,0],[u,v,0],[0,0,23]],lit?ROCK:TREE);
        this.poly([[a*.4,b*.4,14],[u*.4,v*.4,14],[0,0,23]],lit?LIGHT:GRASS,null);
      });
    }
    broadleaf(variant) {
      const {x,y,scale,draw}=this;
      const r=Math.max(2,round(4*scale)),base=y-Math.max(2,round(4*scale));
      const top=base-2*r-round(variant*scale);
      const branch=round((r-1)*(variant===0?this.c:this.s));
      draw.box(x-1,base-1,x+1,y,INK);
      draw.line([x,y-1],[x+branch,base-2],INK);
      for(let j=top;j<=base;j++){
        const dy=Math.max(top+r-j,j-base+r,0);
        const w=Math.floor(Math.sqrt(r*r+Math.floor(r/2)-dy*dy));
        draw.span(x-w,j,x+w,TREE);
        if(w && top<j && j<base-1){
          draw.span(x-w+1,j,x+w-1,SHADE);
          if(j<=top+r)draw.span(x-w+1,j,x+Math.floor(w/2),GRASS);
        }
      }
      draw.span(x-Math.floor(r/2),top+1,x,SUN);
      draw.dot([x+branch,top+r],SUN);
    }
    rock() {
      const x=this.x,y=this.y;
      const rim=[[-4,-1],[-2,-4],[2,-3],[5,-1],[4,2],[0,4],[-5,2]];
      this.draw.oval(x-5,y-5,10,6,[3,1],INK);
      this.poly(rim.map(([a,b])=>[a*.7,b*.7,5]),ROCK);
      this.draw.line([x-2,y-6],[x,y-6],LIGHT);
      this.draw.line([x+2,y-3],[x+3,y-1],ROCK);
      this.draw.dot([x+5,y+1],ROCK);
    }
  }

  // Project the shoal onto the sea plane. Keep the actual terrain (including
  // rolling slopes) fixed throughout the turn. See _shoal in render.py.
  function tide(px,depth,world,angle,c,s,view) {
    const n=world.views||32;
    const gap=Math.abs(angle-world.tides[0].bearing*(n/4));
    const phase=Math.min(3,Math.ceil(Math.min(gap,n-gap)*32/n));
    const distance=new Uint16Array(size*size).fill(1024);
    for(const {x,z} of world.tides){
      const [north,east,south,west]=offsets.map(([a,b])=>
        ".=@*>+".includes(world.map[z+b]?.[x+a]||"~"));
      for(let row=-18;row<=18;row++) for(let col=-18;col<=18;col++){
        const dx=(col>0?east:west)?0:col;
        const dz=(row>0?south:north)?0:row;
        const i=(24*z+12+row)*size+24*x+12+col;
        distance[i]=Math.min(distance[i],dx*dx+row*row,col*col+dz*dz);
      }
    }
    const [range,stride,step,,baseline]=view;
    for(let y=0;y<height;y++){
      const row=y-baseline,d=range*row/(step*range+row);
      const scale=range/(range-d);
      const along=depth?24*d:(y-112)*3;
      for(let x=0;x<width;x++){
        const i=y*width+x;
        if(depth?(phase?depth[i]!==-100:depth[i]>=d):![WATER,SURF,DEEP].includes(px[i])) continue;
        const across=depth?(x-128)*(24/stride)/scale:(x-128)*2;
        const u=round(180+c*across+s*along),v=round(180-s*across+c*along);
        if(u<0 || v<0 || u>=size || v>=size) continue;
        const d2=distance[v*size+u];
        if(d2>=256) continue;
        const r=8+Math.floor(Math.abs((u+v)%38-19)/5)+Math.floor(Math.abs((u-v+374)%22-11)/6);
        const ripple=Math.abs((2*u+v)%41-20)+Math.abs((u+2*v)%33-16);
        const crest=(u+3*v+ripple+4*phase)%29;
        if(!phase){
          if(d2<=r*r) px[i]=PATH;
          else if(d2<=(r+2)**2) px[i]=SURF;
          else if(d2<(r+4)**2 && crest<15) px[i]=LIGHT;
        }else{
          const width=[0,12,7,3][phase];
          if(d2<(r+3)**2 && crest<width) px[i]=crest<Math.floor(width/3)?LIGHT:SURF;
        }
      }
    }
  }

  function render(world,angle,lens=0) {
    const view=lensAt(lens), [distance,stride,step,rise,baseline]=view;
    const grid=world.map.slice(), heights=world.heights || Array(15).fill("000000000000000");
    for(const {x,z} of world.tides||[]) grid[z]=grid[z].slice(0,x)+"~"+grid[z].slice(x+1);
    const t=angle*2*Math.PI/(world.views || 32);
    const c=Number(Math.cos(t).toFixed(14)), s=Number(Math.sin(t).toFixed(14));
    const perspective=world.camera==="perspective", city=isCity(world), theme=world.theme || "meadow";
    const {pixels:px,depth,field}=perspective?relief(grid,heights,c,s,city?"city":theme,angle*512/(world.views||32),view,isRolling(world),world.cinema?.light==='dawn'):
      {pixels:ground(grid,heights,c,s,theme,angle*512/(world.views||32))};
    if(world.tides?.length) tide(px,depth,world,angle,c,s,view);
    if(perspective) for(const crossing of world.crossings||[]) arch(px,depth,crossing,c,s,view);
    const foreground=perspective?depth.slice():null,actors=new Uint8Array(225);
    const draw=new Pixels(width,px), xy=new Uint8Array(450), objects=[];
    for(let z=0;z<15;z++) for(let x=0;x<15;x++) {
      const tile=grid[z][x];
      const h="~+".includes(tile)?0:field?field[(z*24+12)*size+x*24+12]/256:Number(heights[z][x]);
      const along=(x-7)*s+(z-7)*c;
      const scale=perspective?distance/(distance-along):1;
      const u=Math.max(0,Math.min(255,round(128+(perspective?stride:12)*((x-7)*c-(z-7)*s)*scale)));
      const v=Math.max(0,Math.min(223,round(perspective?baseline+(step*along-rise*h)*scale:112+8*along-4*h)));
      const i=(z*15+x)*2;
      xy[i]=u;xy[i+1]=v;
      if(tile==="+" && (world.bridges||[]).some(a=>a.x===x && a.z===z && angle!==a.bearing*world.views/4))continue;
      if("+^#HT".includes(tile)) objects.push({tile,x,z,u,v,along,layer:tile==="+"?0:1});
    }
    objects.sort((a,b)=>a.layer-b.layer || a.along-b.along || a.x-b.x || a.z-b.z);
    for(const {x,z,tile,u,v,along} of objects) {
      const sizeOnScreen=perspective?(stride/12)*distance/(distance-along):1;
      const vector=(tile==="^" && field && theme!=="frost") || tile==="+" || ("TH".includes(tile) && (city || theme!=="orbit")) || (tile==="#" && heights[z][x]==="3");
      const plane=perspective?new Uint8Array(48*88).fill(255):null;
      const brush=perspective?new Pixels(48,plane):draw;
      const scene=new Scene(brush,perspective?24:u,perspective?68:v,c,s,vector?sizeOnScreen:1);
      if(tile==="+")
        scene.bridge(offsets.map(([a,b])=>".=+@*>".includes(grid[z+b]?.[x+a] || "~") &&
                                           Number(heights[z+b][x+a])<=1));
      else if(city && "TH".includes(tile)) scene.skyscraper(tile,(x+2*z)%3);
      else if(theme==="orbit" && "TH^".includes(tile))scene.orbital(tile);
      else if(tile==="^" && field && theme!=="frost") scene.broadleaf((x+z)%3);
      else if(tile==="^") brush.stamp(scene.x-5,scene.y-17,stamps[(x+z)%3]);
      else if(tile==="#" && perspective && heights[z][x]==="3") scene.peak();
      else if(tile==="#") scene.rock();
      else if(tile==="H") scene.home();
      else if(tile==="T") scene.tower();
      if(perspective){
        const scale=vector?1:sizeOnScreen;
        for(let row=Math.max(0,v-64);row<Math.min(height,v+18);row++){
          const sy=round((row-v)/scale)+68;
          if(sy<0 || sy>=88) continue;
          for(let col=Math.max(0,u-22);col<Math.min(width,u+23);col++){
            const sx=round((col-u)/scale)+24,i=row*width+col;
            if(sx<0 || sx>=48)continue;
            const color=plane[sy*48+sx];
            if(color!==255 && depth[i]<=along+.65) {
              px[i]=color;
              if(tile!=="+")foreground[i]=along;
            }
          }
        }
      }
    }
    const rgb=new Uint8Array(count*3), table=colors(world);
    for(let i=0;i<count;i++) {
      const color=table[px[i]];
      rgb[i*3]=color[0];rgb[i*3+1]=color[1];rgb[i*3+2]=color[2];
    }
    if(perspective)for(let i=0;i<225;i++){
      const u=xy[2*i],v=xy[2*i+1],along=(i%15-7)*s+(Math.floor(i/15)-7)*c;
      const scale=(stride/12)*distance/(distance-along);
      const tier=scale<18/20.5?2:scale<18/16.5?1:0;
      let clip=0;
      if(u>=2 && u<254 && v>=6)for(let j=0;j<2;j++){
        let count=0;
        for(let dy=1;dy<=3;dy++) for(let dx=-2;dx<=2;dx++)
          if(foreground[(v-dy-3*j)*width+u+dx]>along+.65)count++;
        if(count>=8)clip=j+1;
      }
      actors[i]=tier*14+(city?Math.min(1,clip):clip)*42;
    }
    if(perspective) (world.crossings||[]).forEach(({x,z},index)=>{
      const cell=15*z+x,along=(x-7)*s+(z-7)*c;
      const scale=distance/(distance-along);
      const y=baseline+(step*along-2*rise)*scale;
      actors[index]=Math.max(0,Math.min(223,round(y)));
      actors[3+index]=actors[cell]%42;
      actors[cell]=actors[3+index]+84;
    });
    return {rgb,xy,actors};
  }
  globalThis.TTTerrain=Object.freeze({render,palettes});
})();
