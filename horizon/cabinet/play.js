// A small rules preview for the editor. The downloaded ROM runs the C player.
let trial=null;
const aimIndex=[0,4,1,5,2,6,3,7];
const aimName=['N','NE','E','SE','S','SW','W','NW'];
function preview(){
  cancelSearch();
  $('inform').textContent='';
  stop();
  angle=(Math.round(angle/16)%4)*16;
  trial={used:0,aim:0,power:2,ended:false};
  startSound('run');if(soundOn)BoardSound.cue(1);
  $('controls').hidden=false;
  $('edit').hidden=$('tools').hidden=$('result').hidden=true;
  $('try').textContent='Edit board';
  $('try').setAttribute('aria-pressed','true');
  const mode=cur().game.mode;
  $('action').hidden=mode==='slide';
  $('action').textContent={golf:'A · Putt',tactics:'A · Hit',flight:'A · Height',vault:'A · Wait'}[mode]||'A';
  $('heal').hidden=mode!=='tactics';
  $('hints').textContent='Try this stage with the arrows or the on-screen controls. Q and E turn the board. Escape returns to editing.';
  $('turnNote').textContent='Use the arrows to play. Q and E turn the board.';
  paintTrial();
}
function endPreview(){
  if(!trial)return;
  trial=null;
  $('hints').textContent='Use Play here for a quick test. For the full game, open the .gbc in an emulator. Press Start then A for help.';
  $('controls').hidden=true;
  $('edit').hidden=$('tools').hidden=$('result').hidden=false;
  $('try').textContent='Play here';
  $('try').setAttribute('aria-pressed','false');
}
function paintTrial(){
  const {game,s}=cur(),m=game.mode,{aim,power,used,ended}=trial;
  const unit=m==='flight'?' fuel':(m==='golf'?' shot':' turn')+(s.limit-used===1?'':'s');
  const stats={
    golf:aimName[aim]+' · power '+power,
    vault:view.items.toString(2).split('1').length-1+' / '+model.keys.length+' keys',
    tactics:view.hp+' hearts · '+(view.t?'foes hit next':'foes move next'),
    flight:(view.t?'High':'Low')+' · '+view.items+' / '+model.rings.length+' rings',
    slide:view.units.filter(p=>model.pads.includes(p)).length+' / '+model.pads.length+' pads'
  };
  $('status').textContent=ended?ended:(s.limit-used)+unit+' left   ·   '+stats[m];
  $('heal').disabled=!view.heal;
  $('nextStage').hidden=!model.won(view)||cur().i+1===game.stages.length;
  for(const key of document.querySelectorAll('[data-input]'))key.disabled=!!ended||(key.id==='heal'&&!view.heal);
  paint();
}
function gameInput(key){
  if(!trial||trial.ended||turnTimer)return;
  const {game,s}=cur(),mode=game.mode;
  if(key==='cw'||key==='ccw'){
    if(soundOn)BoardSound.cue(6);
    let steps=16;
    turnTimer=setInterval(()=>{
      angle=(angle+(key==='cw'?1:63))%64;
      if(!--steps){clearInterval(turnTimer);turnTimer=0}
      paint();
    },30);
    return;
  }
  let cmd=['up','right','down','left','a','heal'].indexOf(key);
  if(cmd<0||(cmd===5&&mode!=='tactics')||(cmd===4&&mode==='slide'))return;
  const rotation=angle/16;
  if(mode==='golf'){
    if(cmd!==4){
      if(soundOn)BoardSound.cue(6);
      trial.aim=(trial.aim+(cmd===1?1:cmd===3?7:0))%8;
      trial.power=Math.min(6,Math.max(1,trial.power+(cmd===0?1:cmd===2?-1:0)));
      $('turnNote').textContent='The green marker is where the ball will stop.';
      paintTrial();return;
    }
    cmd=[aimIndex[(trial.aim+8-2*rotation)%8],trial.power];
  }else if(cmd<4)cmd=(cmd+4-rotation)%4;
  const before=view;
  const result=model.step(view,cmd,why=>{trial.ended=why});
  let message='';
  if(result){
    view=result;trial.used++;
    if(view.items!==before.items)message=mode==='flight'?'Ring clear!':'Key found!';
    if(mode==='tactics')message=view.hp<before.hp?'You took a hit.':cmd===4?'Strike!':cmd===5?'Healed!':'';
    if(model.won(view))trial.ended=(moves&&trial.used===moves.length?'Perfect!':'Clear!')+' · '+trial.used+(mode==='golf'?' shot':' turn')+(trial.used===1?'':'s');
    else if(trial.used>=s.limit)trial.ended=mode==='golf'?'Out of shots':mode==='flight'?'Out of fuel':'Out of turns';
  }else if(!trial.ended){
    message=mode==='tactics'&&cmd===4?'Stand next to a foe.':mode==='flight'?'Try another direction or change height.':mode==='golf'?'Try more power or change direction.':'Blocked. Try another move.';
  }
  if(trial.ended&&!model.won(view))startSound('loss');
  else if(result)actionSound(before,result,cmd);
  else if(soundOn)BoardSound.cue(14);
  $('turnNote').textContent=trial.ended?'Retry or go back to editing.':message||'Q and E rotate. Esc returns to editing.';
  paintTrial();
}
function golfMarks(mark){
  if(turnTimer||trial.ended)return;
  const path=model.roll(view.p,aimIndex[(trial.aim+8-angle/8)%8],trial.power);
  path.forEach((p,i)=>i+1===path.length?mark(p,12,6,1):mark(p,23,4,1));
}
$('try').onclick=()=>{
  if(trial){stop();paint()}
  else preview();
};
$('retry').onclick=preview;
$('nextStage').onclick=()=>{jump(index+1);preview()};
for(const key of document.querySelectorAll('[data-input]'))key.onclick=()=>gameInput(key.dataset.input);
document.addEventListener('keydown',e=>{
  if(!trial||e.altKey||e.metaKey||e.ctrlKey||e.repeat)return;
  if(e.key==='Escape'){stop();paint();return}
  const action={arrowup:'up',arrowdown:'down',arrowleft:'left',arrowright:'right',a:'a',z:'a',h:'heal',q:'ccw',e:'cw'}[e.key.toLowerCase()];
  if(action){e.preventDefault();gameInput(action)}
});

let soundOn=false;
function stopSound(){
  if(soundOn)BoardSound.stop();
}
function startSound(part){
  if(!soundOn)return;
  const {game,s,i}=cur();
  BoardSound.play(BoardSound.track(game,s,i),game.mode,part);
}
function actionSound(before,after,cmd){
  if(!soundOn)return;
  if(model.won(after)){
    startSound(cur().i===cur().game.stages.length-1?'ending':'win');
    return;
  }
  const mode=cur().game.mode;
  let cue=15;
  if(before.items!==after.items||cmd===5)cue=2;
  else if(after.hp<before.hp)cue=3;
  else if(mode==='flight'&&cmd===4)cue=after.t?7:8;
  else if(mode==='golf')cue=12;
  else if(mode==='tactics'&&cmd===4)cue=11;
  else if(mode==='slide'&&after.units!==before.units)cue=after.units.some((p,i)=>p!==before.units[i]&&model.pads.includes(p))?2:12;
  BoardSound.cue(cue);
}
$('sound').onclick=async()=>{
  if(soundOn){stopSound();soundOn=false}
  else{
    try{soundOn=await BoardSound.enable()}catch{soundOn=false}
    if(!soundOn){$('sound').textContent='Audio unavailable';return}
    if(model.won(view))startSound(cur().i===cur().game.stages.length-1?'ending':'win');
    else if(trial?.ended)startSound('loss');
    else startSound(trial||manual||routeTimer?'run':'title');
  }
  $('sound').textContent=soundOn?'Sound on':'Sound off';
  $('sound').setAttribute('aria-pressed',soundOn);
};
