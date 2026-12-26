// Decode the game's 2bpp picture, visible actor slots and 8 × 16 objects.
function inks(palette){
 return Array.from({length:32},(_,i)=>{
   const p=palette[2*i]+256*palette[2*i+1];
   return [(p&31)*8,(p>>5&31)*8,(p>>10&31)*8];
 });
}
function paint(frame,state,time=0,cover=false){
 const canvas=$('view'),ctx=canvas.getContext('2d');
 const data=new ImageData(160,96),dst=data.data;
 const bg=inks(kit.palette[stage().light]),obj=inks(original.subarray(0x5800,0x5840));
 function stamp(sheet,at,l,t,h,palette,id,flip=false,alpha=false){
   for(let y=0;y<h;y++){
     const row=t+y;if(row<0||row>=96)continue;
     const a=sheet[at+2*y],b=sheet[at+2*y+1];
     for(let x=0;x<8;x++){
       const col=l+x;if(col<0||col>=160)continue;
       const j=flip?x:7-x,k=((a>>j)&1)+2*((b>>j)&1);
       if(alpha&&k===0)continue;
       const rgb=palette[4*id+k],n=(row*160+col)*4;
       dst[n]=rgb[0];dst[n+1]=rgb[1];dst[n+2]=rgb[2];dst[n+3]=255;
     }
   }
 }
 for(let i=0;i<240;i++)stamp(frame,16*i,8*(i%20),8*Math.floor(i/20),8,bg,frame[3840+i]);
 function actor(x,y,code,pal,flip=false){
   stamp(original,0x5000+16*code,x,y,16,obj,pal,flip,true);
 }
 function shape(x,y,size,index,pal){
   let tile=index*20;
   if(!size)return actor(x-4,y-8,tile,pal);
   if(size===1){actor(x-8,y-8,tile+2,pal);actor(x,y-8,tile+2,pal,true);return}
   tile+=size===2?4:12;
   x-=size===2?12:16;y-=16;
   for(let k=0;k<2;k++){
     actor(x,y,tile,pal);actor(x+8,y,tile+2,pal);
     if(size===3)actor(x+16,y,tile+2,pal,true);
     actor(x+size*8,y,tile,pal,true);
     y+=16;tile+=4;
   }
 }
 if(!cover){
   const {m}=proof.decode(state),slots=[];
   let prior=-100;
   for(let i=4080;i<4096&&frame[i];i+=2){
     const p=frame[i+1]&63,size=frame[i+1]>>6,x=frame[i]-16;
     if((p!==proof.gate&&!(m&proof.bits[p]))||Math.abs(x-prior)<14)continue;
     slots.push([p,x,size]);prior=x;
   }
   for(let i=0;i<9;i++)actor(126+i%3*8,46+Math.floor(i/3)*16,80+i*2,4);
   for(const [p,x,size] of slots.reverse()){
     if(p===proof.gate)shape(x,52,size,3,(m&proof.goals)?2:3);
     else if(proof.bits[p]&proof.goals)shape(x,46+Math.round(2*Math.sin(time/125)),size,Math.floor(time/130)%2,0);
     else shape(x,52,size,2,1);
   }
 }
 ctx.putImageData(data,0,0);
}
function sequence(state,id,next){
 const {p,d}=proof.decode(state),out=[];
 const before=indexAt(state),after=indexAt(next);
 if(id===1)return [after];
 if(id===3||id===4){
   for(let j=1;j<kit.turn;j++)out.push(id===4?before+j:after+kit.turn-j);
 }else{
   const pos=id===5?proof.decode(next).p:p;
   const at=0x4180+pos*8+2*d,first=original[at]+256*original[at+1];
   for(let j=0;j<kit.walk-1;j++)out.push(first+j);
   if(id===5)out.reverse();
 }
 out.push(after);
 return out;
}
function view(id){return lensView(id)}
function drawChart(){
 const g=$('map').getContext('2d'),rows=stage().rows;
 g.fillStyle='#18182e';g.fillRect(0,0,324,324);
 brickwork(g);if(draft)return;
 const pose=proof&&proof.decode(state);
 for(let j=0;j<kit.cells.length;j++){
   const [x,y]=kit.cells[j],c=rows[y][x],l=36*x,t=36*y;
   g.fillStyle='#353c60';g.fillRect(l,t,36,36);
   g.strokeStyle='#555779';g.strokeRect(l+.5,t+.5,35,35);
   if(j===selected){g.strokeStyle='#f3ce79';g.lineWidth=3;g.strokeRect(l+1.5,t+1.5,33,33);g.lineWidth=1}
   if(pose&&(c==='M'||c==='!')&&!(proof.bits[j]&pose.m))continue;
   if(headings.includes(c)||c==='.')continue;
   g.fillStyle={M:'#f9c269','!':'#ec8095',O:'#77dace'}[c];
   g.textAlign='center';g.textBaseline='middle';g.font='bold 23px monospace';
   g.fillText({M:'◆','!':'×',O:'Ω'}[c],l+18,t+19);
 }
 const pos=pose?pose.p:kit.cells.findIndex(([x,y])=>headings.includes(rows[y][x]));
 if(pos>=0){
   const [x,y]=kit.cells[pos];
   g.save();g.translate(x*36+18,y*36+18);g.rotate((pose?pose.d:headings.indexOf(rows[y][x]))*Math.PI/2);
   g.fillStyle='#fff6db';g.beginPath();g.moveTo(0,-13);g.lineTo(11,11);g.lineTo(0,6);g.lineTo(-11,11);g.fill();g.restore();
 }
}
