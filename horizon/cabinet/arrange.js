const kitSource='__SKELETON__';
let order;
function initialOrder(){
  order=games.map((_,g)=>entries.map((e,n)=>e.g===g?n:-1).filter(n=>n>=0));
}
function layoutList(){
  const list=$('sequenceList');list.replaceChildren();
  let included=0,blocked=false;
  for(const [g,group] of order.entries()){
    const head=document.createElement('strong');head.textContent=label(games[g].title);list.append(head);
    group.forEach((n,i)=>{
      const row=document.createElement('div'),name=document.createElement('label'),check=document.createElement('input');
      check.type='checkbox';check.checked=keep.has(n);
      check.onchange=()=>{if(check.checked)keep.add(n);else keep.delete(n);layoutList();$('slot'+n).focus({preventScroll:true})};
      check.id='slot'+n;
      if(keep.has(n)){included++;if(!solutions[n])blocked=true}
      name.append(check,document.createTextNode(label(entries[n].s.name)+(solutions[n]?'':' · No route')));
      row.append(name);
      for(const delta of [-1,1]){
        const b=document.createElement('button');
        b.textContent=delta===1?'↓':'↑';b.disabled=i+delta<0||i+delta>=group.length;
        b.setAttribute('aria-label','Move '+label(entries[n].s.name)+(delta===1?' down':' up'));
        b.onclick=()=>{group[i]=group[i+delta];group[i+delta]=n;layoutList();$('slot'+n).focus()};
        row.append(b);
      }
      list.append(row);
    });
  }
  $('cost').textContent=included?included+(included===1?' stage':' stages')+' · '+cartBytes(included)/1024+' KiB'+(blocked?' · Fix or uncheck stages without a route.':''):'Choose at least one stage.';
  for(const b of document.querySelectorAll('#output button'))b.disabled=!included||blocked;
  $('outputStatus').textContent='';
}
const keep=new Set();
$('arrange').onclick=()=>{
  stop();
  if(!order){initialOrder();entries.forEach((_,n)=>keep.add(n))}
  layoutList();$('sequence').showModal();
};
$('one').onclick=()=>{keep.clear();keep.add(index);layoutList()};
$('all').onclick=()=>{initialOrder();entries.forEach((_,n)=>keep.add(n));layoutList()};
$('closeSequence').onclick=()=>$('sequence').close();
for(const b of document.querySelectorAll('#output button'))b.onclick=async()=>{
  const status=$('outputStatus');
  try{
    const build=compileSelection(rom,entries,bases,order.map(group=>group.filter(n=>keep.has(n))),BoardSound.track,__NOTICE__);
    const name=build.project.length===1?label(build.project[0].title):'Pocket Worlds';
    if(b.id==='pickedEditor')download(name+' Editor.html',await packEditor(build),'text/html;charset=utf-8');
    else if(b.id==='pickedROM')download(name+'.gbc',build.bytes,'application/octet-stream');
    else download(name+'.json',JSON.stringify(build.project,null,2)+'\n','application/json');
    status.textContent='Requested '+name+' · '+b.textContent;
  }catch(e){status.textContent=e.message}
};

$('saveEditor').onclick=async()=>{
  if(entries.some((e,i)=>!solutions[i]))return;
  const name=games.length===1?label(games[0].title):'Pocket Worlds';
  const raw=Object.fromEntries(entries.map((entry,n)=>[n,Array.from(stageColors(rom,n,'original',bases))]));
  try{
    const bytes=cartridge(rom,games,bases,BoardSound.track);
    const documentCopy=await packEditor({project:JSON.parse(JSON.stringify(games)),raw,bytes});
    download(name+' Editor.html',documentCopy,'text/html;charset=utf-8');
    $('inform').textContent='Open the saved HTML file to keep editing this version.';
  }catch(e){$('inform').textContent='Could not save the editor. '+e.message}
};
