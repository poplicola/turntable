// Turntable's terrain renderer. Indexed buffers keep the same
// pixel grid in Node, the browser, and offline pages without canvas filters.
(() => {
  "use strict";
  const INK=0, DEEP=1, WATER=2, SURF=3, ROCK=4, TREE=5, SHADE=6,
        GRASS=7, SUN=8, PATH=9, LIGHT=10, WOOD=11, ROOF=12;
  const swatches = {
    orbit:"0c0d29 343566 0c0d29 5b6ba4 45457c 262650 656997 8992bf ffda97 63f7ed fbfbea ae456f ff825f",
    meadow:"172338 165592 208acd 70e4ed 636285 126165 43a554 93d34c e0f08a f0b45b fff2b1 9d4343 f86a3e",
    frost:"1f2049 343887 486bc0 62d8fc 665893 2d5990 789edb c1eefb fffff2 9994ca fff1c0 a23263 fa5773",
    ember:"27152e 9c2348 ee4624 ffd65e 544169 3b244b 77375f b26682 f0a684 ffb344 ffe9b4 12605f 4fe6a7"
  };
  const overrides = {water:WATER,grass:GRASS,path:PATH,tree:TREE,rock:ROCK,roof:ROOF};
  const common = [DEEP,WATER,SURF,LIGHT, WATER,SURF,ROCK,GRASS,
                  INK,TREE,SHADE,GRASS, INK,ROCK,GRASS,PATH];
  const groups = {
    meadow:[INK,GRASS,LIGHT,ROOF, INK,WATER,TREE,GRASS, INK,WATER,WOOD,ROOF],
    frost:[INK,WATER,GRASS,ROOF, INK,WATER,SURF,GRASS, INK,GRASS,WOOD,ROOF],
    ember:[INK,SHADE,GRASS,SUN, INK,WATER,SURF,ROCK, INK,WATER,WOOD,ROOF]
  };

  function colors(world) {
    const list = swatches[world.theme || "meadow"].split(" ");
    for (const [k,v] of Object.entries(world.colors || {}))
      list[overrides[k]]=v.replace(/^#/,"");
    return list.map(hex => [0,2,4].map(i=>parseInt(hex.slice(i,i+2),16)));
  }
  function palettes(world) {
    const table=colors(world);
    let ids;
    if(world.theme==="orbit") ids=[
      WATER,WOOD,ROOF,SUN, WATER,DEEP,SURF,LIGHT, WATER,TREE,ROCK,GRASS, INK,ROCK,GRASS,PATH,
      INK,GRASS,LIGHT,ROOF, INK,TREE,SHADE,GRASS, INK,ROCK,PATH,LIGHT
    ];
    else {
      ids=common.concat(groups[world.theme || "meadow"]);
      if(world.camera==="perspective") ids=ids.slice(0,20).concat([INK,TREE,DEEP,LIGHT,INK,WATER,WOOD,ROOF]);
    }
    return Uint8Array.from(ids.flatMap(k=>table[k]));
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
      "....6550...",
      "...06550...",
      "...665550..",
      "..0005550..",
      "..0660000..",
      "..6665550..",
      ".000555500.",
      "..6600000..",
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
      "....660....",
      "...06550...",
      "...66550...",
      "..0665550..",
      "..0005550..",
      "..0660000..",
      "..6665550..",
      ".000555500.",
      ".066000050.",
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
      "....660....",
      "....6550...",
      "...06550...",
      "...66550...",
      "..0665550..",
      "..0005550..",
      "..0660000..",
      "..66655550.",
      ".000555500.",
      ".066000050.",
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

  // Cache the last map's texture across angles, even when a caller
  // reuses an object and edits its map or elevation in place.
  let cachedKey, cachedSlices;
  const size=360;
  function texture(grid, heights, theme) {
    const key=theme+grid.join("")+heights.join("");
    if(key===cachedKey) return cachedSlices;
    const slices=[], cells=[];
    const upper=grid.map((row,z)=>Array.from(row,(tile,x)=>{
      const h="~+".includes(tile)?-1:Number(heights[z][x]);
      cells.push({x,z,tile,h,u:x*24+12,v:z*24+12});
      return h;
    }));
    const maxLevel=Math.max(...upper.flat());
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
      for(const {x,z,u,v,tile} of cells) {
        if(tile===".") decoration(draw,u,v,x,z,theme);
        else if("=@*>".includes(tile)) {
          const connections=tile==="="?"=+@*H>T":"=+";
          const links=offsets.map(([a,b])=>connections.includes(grid[z+b]?.[x+a] || "~"));
          if(tile!=="=" && !links.some(Boolean)) continue;
          patch(draw,u,v,8,links,PATH);
          if((3*x+z)%5<2) {
            draw.box(u-5,v-2,u-2,v-1,LIGHT);
            draw.dot([u+4,v+2],LIGHT);
          }
        }
      }
      for(const {u,v,tile,h} of cells) {
        if(h!==level || !shadows[tile]) continue;
        const [width,insets]=shadows[tile];
        draw.oval(u-9,v-7,width,20,insets,SHADE);
      }
      for(let i=0;i<mask.length;i++) if(mask[i]===255) data[i]=255;
      slices.push({slice:data,radius2});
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

  function sea(theme,shift) {
    const pixels=new Uint8Array(count).fill(WATER);
    if(theme==="orbit"){
      starfield(pixels,shift);
      return pixels;
    }
    for(let y=0;y<height;y++) for(let x=0;x<width;x++) {
      const i=y*width+x, row=y%16,col=(x+(y>>4)*24)%56;
      if(theme==="ember") {
        if((row===5 && col<7)||(row===4 && col<4 && col>0)) pixels[i]=DEEP;
        if((row===6 && col<5)||(row===13 && col>=33 && col<=37)) pixels[i]=SURF;
        if(row===12 && col===36) pixels[i]=LIGHT;
      } else if(theme==="frost") {
        if(row===5 && col<7) pixels[i]=DEEP;
        if((row===4 && col<5)||(row===14 && col===35)) pixels[i]=SURF;
        if(row===3 && col===2) pixels[i]=LIGHT;
      } else {
        if(row===5 && col<6) pixels[i]=DEEP;
        if((row===6 && col<3)||(y%32===13 && col===33)) pixels[i]=SURF;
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

  function relief(grid,heights,c,s,theme,shift,view) {
    const [distance,stride,step,rise,baseline,sky]=view;
    const pixels=sea(theme,shift), depth=new Float64Array(count).fill(-100);
    if(theme!=="orbit"){
      const lift=round(sky),horizon=48-lift;
      pixels.fill(INK,0,horizon*width);
      for(let x=0;x<width;x++){
        const i=(x-shift/2+1024)%256,r=(x-shift+1024)%128;
        if(i%17===4 && (i*31)%35+3>=lift) pixels[((i*31)%35+3-lift)*width+x]=LIGHT;
        if(lift<4)for(let y=20;y<38;y++)
          if((i-109)**2+(y-29)**2<=64 && (i-106)**2+(y-26)**2>54) pixels[(y-lift)*width+x]=LIGHT;
        const slope=(p,k)=>Math.floor(Math.abs(r-p)/k);
        const ridge=Math.max(1,14-slope(22,2),9-slope(40,2),12-slope(96,3));
        const hill=Math.max(1,7-slope(12,3),5-slope(53,4),8-slope(83,3));
        for(let y=horizon-Math.max(ridge,hill);y<horizon;y++) pixels[y*width+x]=y>=horizon-hill?TREE:DEEP;
        if(r%24<16)pixels[horizon*width+x]=SURF;
        if(r%36<10)pixels[(horizon+2)*width+x]=DEEP;
      }
    }
    texture(grid,heights,theme).forEach(({slice,radius2},h)=>{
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
      for(let k=1;k<(h?16:7);k++) for(const i of edges){
        const y=i>>8,len=lengths[y],j=i+k*width;
        if(k>len || j>=count) continue;
        const path=top[i]===PATH && pixels[Math.min(y+len,223)*width+i%width]===PATH;
        pixels[j]=path && k%3===1?PATH:k*3>len*2?INK:ROCK;
        depth[j]=ds[y];
      }
      for(let i=0;i<count;i++) if(top[i]!==255){ pixels[i]=top[i];depth[i]=ds[i>>8]; }
      if(!h && theme!=="orbit") for(let i=0;i<count;i++) if(depth[i]===-100 &&
        (depth[i-width]>-100 || depth[i+width]>-100 || (i%width && depth[i-1]>-100) ||
         (i%width!==255 && depth[i+1]>-100))) pixels[i]=SURF;
    });
    return {pixels,depth};
  }

  function ground(grid,heights,c,s,theme,shift) {
    const pixels=sea(theme,shift);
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
        for(let i=0;i<count;i++) {
          if(!face[i] && top[i]===255) continue;
          pixels[i-width]=pixels[i+width]=SURF;
          if(i%width) pixels[i-1]=SURF;
          if(i%width!==width-1) pixels[i+1]=SURF;
        }
      }
      for(let i=0;i<count;i++) {
        if(face[i]) pixels[i]=face[i]===1?ROCK:INK;
      }
      if(h) {
        for(let i=0;i<count-4*width;i++) {
          if(top[i]===PATH && pixels[i+4*width]===PATH) {
            if(face[i+width]) pixels[i+width]=PATH;
            if(face[i+3*width]) pixels[i+3*width]=PATH;
          }
        }
      }
      for(let i=0;i<count;i++) if(top[i]!==255) pixels[i]=top[i];
    });
    return pixels;
  }

  class Scene {
    constructor(draw,x,y,c,s) {
      this.draw=draw;
      this.x=x;
      this.y=y;
      this.c=c;
      this.s=s;
    }
    point(a,b,h=0) {
      return [round(this.x+a*this.c-b*this.s),round(this.y+(a*this.s+b*this.c)*2/3-h)];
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
        if((b+v)*this.c+(a+u)*this.s>0)
          this.poly([[a,b,19],[u,v,19],[0,0,26]],i%2?WOOD:ROOF);
      });
      const x=this.x,y=this.y-26;
      this.draw.line([x,y],[x,y-6],INK);
      this.draw.poly([[x+1,y-6],[x+7,y-4],[x+1,y-2]],ROOF,null);
      this.draw.dot([x,y-6],LIGHT);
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

  function render(world,angle,lens=0) {
    const view=lensAt(lens), [distance,stride,step,rise,baseline]=view;
    const grid=world.map, heights=world.heights || Array(15).fill("000000000000000");
    const t=angle*2*Math.PI/(world.views || 32);
    const c=Number(Math.cos(t).toFixed(14)), s=Number(Math.sin(t).toFixed(14));
    const perspective=world.camera==="perspective", theme=world.theme || "meadow";
    const {pixels:px,depth}=perspective?relief(grid,heights,c,s,theme,angle*512/(world.views||32),view):
      {pixels:ground(grid,heights,c,s,theme,angle*512/(world.views||32))};
    const foreground=perspective?depth.slice():null,actors=new Uint8Array(225);
    const draw=new Pixels(width,px), xy=new Uint8Array(450), objects=[];
    for(let z=0;z<15;z++) for(let x=0;x<15;x++) {
      const tile=grid[z][x];
      const h="~+".includes(tile)?0:Number(heights[z][x]);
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
      const plane=perspective?new Uint8Array(48*56).fill(255):null;
      const brush=perspective?new Pixels(48,plane):draw;
      const scene=new Scene(brush,perspective?24:u,perspective?40:v,c,s);
      if(tile==="+")
        scene.bridge(offsets.map(([a,b])=>".=+@*>".includes(grid[z+b]?.[x+a] || "~") &&
                                           Number(heights[z+b][x+a])<=1));
      else if(theme==="orbit" && "TH^".includes(tile))scene.orbital(tile);
      else if(tile==="^") brush.stamp(scene.x-5,scene.y-17,stamps[(x+z)%3]);
      else if(tile==="#" && perspective && heights[z][x]==="3") scene.peak();
      else if(tile==="#") scene.rock();
      else if(tile==="H") scene.home();
      else if(tile==="T") scene.tower();
      if(perspective){
        const scale=(stride/12)*distance/(distance-along);
        for(let row=Math.max(0,v-64);row<Math.min(height,v+18);row++){
          const sy=round((row-v)/scale)+40;
          if(sy<0 || sy>=56) continue;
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
        for(let dx=-2;dx<=2;dx++) if(foreground[(v-2-3*j)*width+u+dx]>along+.65)count++;
        if(count>=3)clip=j+1;
      }
      actors[i]=tier*14+clip*42;
    }
    return {rgb,xy,actors};
  }
  globalThis.TTTerrain=Object.freeze({render,palettes});
})();
