// Decode the same 128 ground views as Inspector. Actors here are editor overlays.
function camera(rom,level,angle,center,crop,palette){
 const B=16384,base=B*(1+47*level),p=rom.length-(3*B)+2048*level;
 const page=base+(angle>>2)*B+3584*(angle&3);
 const extra=angle%32?rom[page+3583]:0,cut=96+extra;
 const map=page+cut*16,rows=896-extra*8,attr=map+rows;
 const dict=(angle&1||rom[attr+1]&16)?4:angle>>5;
 const bank=base+40*B+dict*2304+extra*16;
 function spot(cell){
   const n=rom[p+1280+cell];
   if(rom[p+1505]===2&&n>=43){
     const q=n-43,pos=base+(angle>>2)*B+(q&3)*3584+3414+(q>>2)*5;
     let x=rom[pos],y=rom[pos+1];
     for(let k=0;k<(angle&3);++k){
       const d=rom[pos+2+k];x+=(d>>4)-10;y+=(d&15)-8;
     }
     return [x,y];
   }
   const q=page+3328+2*n;
   return [rom[q],rom[q+1]];
 }
 const [x,y]=spot(center),left=crop?crop[0]:Math.max(0,Math.min(96,x-80)),top=crop?crop[1]:Math.max(0,Math.min(rows/4-128,y-72));
 const inks=Array.from({length:32},(_,i)=>{
   const a=p+1506+2*i,v=palette?palette[2*i]+(palette[2*i+1]<<8):rom[a]+(rom[a+1]<<8);
   return [(v&31)*8,((v>>5)&31)*8,((v>>10)&31)*8];
 });
 const frame=new ImageData(160,128);
 for(let dy=0;dy<128;dy++){
   const yy=top+dy,row=(yy>>3)*32;
   for(let dx=0;dx<160;dx++){
     const xx=left+dx,i=row+(xx>>3);
     const tile=rom[map+i]^128,props=rom[attr+i];
     const pattern=tile>=cut?bank+(tile-cut)*16:page+tile*16;
     const off=pattern+2*((yy&7)^(props&64?7:0)),b=(xx&7)^(props&32?0:7);
     const rgb=inks[(props&7)*4+(rom[off]>>b&1)+2*(rom[off+1]>>b&1)];
     const n=(dy*160+dx)*4;
     frame.data[n]=rgb[0];frame.data[n+1]=rgb[1];frame.data[n+2]=rgb[2];frame.data[n+3]=255;
   }
 }
 return {frame,xy:cell=>{const [x,y]=spot(cell);return [x-left,y-top]}};
}
const colors={'.':'#ded6b7',o:'#221636',x:'#ff863a','+':'#fff3c9'};
function sprite(g,rows,x,y,token=false){
 const r=rows.length;
 rows.forEach((line,j)=>[...line].forEach((c,i)=>{
   if(c===".")return;
   g.fillStyle=token&&c==='x'?'#ffcf35':colors[c];g.fillRect(x-r/2+i,y-r+j,1,1);
 }));
}
function paintScene(){
 stopMovie();
 const w=levels[isle],route=plan(w);
 const pos=walk>=0?route.path[walk]:route.home;
 drawLevel($('view'),w,route,pos,walk<0?0:route.found[walk],+$('angle').value);
 $('angleLabel').textContent=String(+$('angle').value+1).padStart(3,'0')+' / 128';
 $('step').textContent=walk>=0?'Step '+walk+' / '+(route.path.length-1):(route.path.length-1)+' steps';
}
function drawLevel(canvas,w,route,pos,taken,angle){
 const {frame,xy}=camera(rom,isle,angle,pos);
 const g=canvas.getContext('2d');g.putImageData(frame,0,0);
 const [x,y]=xy(route.gate);
 g.fillStyle='#382449';g.fillRect(x-5,y-14,11,14);
 g.fillStyle='#f4ca66';g.fillRect(x-4,y-13,9,13);g.fillStyle='#382449';g.fillRect(x-2,y-9,5,9);

 for(const [n,cell] of route.keys.entries())if(!(taken&(1<<n))){
   const [a,b]=xy(cell);sprite(g,w.art.item,a,b-4,true);
 }
 sprite(g,w.art.hero,...xy(pos));
}
function drawMap(){
 const w=levels[isle],cells=w.map.join(''),g=$('grid').getContext('2d');
 const icon={'@':'F','*':'◆','>':'⚑','+':'+','^':'▲',T:'●',H:'■'};
 g.font='bold 14px monospace';g.textAlign='center';g.textBaseline='middle';
 for(let i=0;i<225;i++){
   const a=i%15*19,b=Math.floor(i/15)*19,c=cells[i];
   g.fillStyle=c==='~'?'#244953':('HT^'.includes(c)?'#317060':c==='+'?'#997b54':c==='='?'#b6bf84':'#95b983');
   g.fillRect(a,b,19,19);
   if('.=@*>'.includes(c)){g.strokeStyle='#24324133';g.strokeRect(a+.5,b+.5,18,18)}
   if('@*>'.includes(c)){
     g.fillStyle='#24243a';g.fillRect(a+1,b+1,17,17);
   }
   if(icon[c]){
     g.fillStyle=c==='*'?'#ffdc65':c==='@'?'#ff9055':c==='>'?'white':'#244953';g.fillText(w.rule==='sequence'&&c==='*'?cells.slice(0,i+1).split('*').length-1:icon[c],a+9.5,b+10);
   }
   if(i===selected){g.strokeStyle='white';g.lineWidth=2;g.strokeRect(a+1,b+1,17,17);g.lineWidth=1}
 }
 if(walk>=0){
   const route=plan(w).path;
   g.strokeStyle='#fff4bd';g.lineWidth=2;g.beginPath();
   for(const n of route.slice(0,walk+1))g.lineTo(n%15*19+9.5,Math.floor(n/15)*19+9.5);
   g.stroke();g.lineWidth=1;
 }
}
