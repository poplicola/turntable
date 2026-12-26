// A stage has its own tile atlas, 64 views of 4 KiB each and a record.
// Move them together. The fixed code, sprites and font are shared.
function cartBytes(count){
  if(!Number.isInteger(count)||count<1||count>15)throw Error('Choose 1–15 stages.');
  return (count===1?32:count<=3?64:count<=7?128:256)*16384;
}
function compileSelection(rom,entries,bases,groups,track,notice){
  const count=groups.flat().length,template=new Uint8Array(cartBytes(count));
  const project=[],raw={},seen=new Set();
  let source=rom;
  const copy=(a,n,b)=>template.set(source.subarray(a,a+n),b);
  copy(0,0x8009,0);
  copy(0x9400,0x800,0x9400);
  copy(rom.length-notice,notice,template.length-notice);
  template[328]=Math.log2(template.length/32768);template[0x8000]=count;
  let j=0;
  for(const group of groups){
    if(!group.length)continue;
    const base=j,first=entries[group[0]];
    const game={...first.game,stages:[]};
    project.push(game);
    for(const [i,n] of group.entries()){
      if(seen.has(n)||!entries[n]||entries[n].game!==first.game)throw Error('Invalid stage order');
      seen.add(n);
      const {s,i:old}=entries[n],stage=JSON.parse(JSON.stringify(s));
      if((stage.variation??old)!==i)stage.variation=stage.variation??old;
      game.stages.push(stage);
      source=entries[n].source??rom;
      const slot=entries[n].slot??n;
      copy(0x8100+256*slot,256,0x8100+256*j);
      template.set([i+1,group.length,base],0x8101+256*j);
      copy(0x9000+64*slot,64,0x9000+64*j);
      raw[j]=Array.from(stageColors(source,slot,'original',bases));
      copy(0xc000+672*slot,672,0xc000+672*j);
      copy(0x10000+262144*slot,262144,0x10000+262144*j);
      j++;
    }
  }
  return {project,raw,bytes:cartridge(template,project,raw,track)};
}

async function packEditor({project,raw,bytes}){
  const shell=new Blob([Uint8Array.from(atob(kitSource),c=>c.charCodeAt(0))]).stream().pipeThrough(new DecompressionStream('gzip'));
  const text=await new Response(shell).text();
  const data=new Uint8Array(await new Response(new Blob([bytes]).stream().pipeThrough(new CompressionStream('gzip'))).arrayBuffer());
  let bits='';
  for(let i=0;i<data.length;i+=8192)bits+=String.fromCharCode(...data.subarray(i,i+8192));
  const fields={ROM:btoa(bits),MODEL:JSON.stringify(project).replaceAll('<','\\u003c'),BASES:JSON.stringify(raw),SKELETON:kitSource};
  return text.replace(/__(ROM|MODEL|BASES|SKELETON)__/g,(_,key)=>fields[key]);
}
