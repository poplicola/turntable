// PYTHON=... node tests/studio-adventure.cjs offline-editor.html NEW_DIR
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process'),{pathToFileURL}=require('node:url')
const {chromium,webkit}=require('playwright')
const [editor,out]=process.argv.slice(2)
const castle=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../turntable/castle.json')))
const target=name=>path.resolve(out,name)
const sample=n=>({
  worlds:castle.worlds.slice(0,n),
  quests:castle.quests.slice(0,n)
})
async function exercise(browser,label,viewport){
  const page=await browser.newPage({offline:true,viewport}),errors=[]
  page.on('pageerror',e=>errors.push(String(e)))
  page.setDefaultTimeout(12000)
  const click=id=>page.locator('#'+id).click()
  const shot=name=>page.screenshot({path:target(label+'-'+name+'.png')})
  const add=async data=>{
    const [file]=await Promise.all([page.waitForEvent('filechooser'),click('advOpen')])
    await file.setFiles({name:'game.json',mimeType:'application/json',buffer:Buffer.from(
      typeof data==='string'?data:JSON.stringify(data))})
    await page.waitForFunction(()=>!document.querySelector('#advEditor').inert)
  }
  const download=async(id,name)=>{
    const [file]=await Promise.all([page.waitForEvent('download'),click(id)])
    await file.saveAs(target(label+'-'+name))
    return fs.readFileSync(target(label+'-'+name))
  }
  const clear=async()=>{while(await page.isVisible('#advRemove'))await click('advRemove')}
  const build=async(name,source)=>{
    const json=JSON.parse(await download('advJSON',name+'.json'))
    if(source)assert.deepEqual(json,source)
    await click('advBuild')
    await page.waitForSelector('#advProgress',{state:'hidden'})
    assert(await page.isVisible('#advSave'),await page.innerText('#advStatus'))
    const rom=await download('advSave',name+'.gbc')
    if(!fs.existsSync(target(name))){
      execFileSync(process.env.PYTHON||'python3',['-m','turntable.adventure',target(label+'-'+name+'.json'),'-o',target(name)],
        {cwd:path.resolve(__dirname,'..'),stdio:'inherit'})
    }
    const expected=fs.readFileSync(target(name+'/game.gbc'))
    assert(rom.equals(expected),label+' '+name+' first mismatch '+rom.findIndex((v,i)=>v!==expected[i]))
    console.log(label,name,rom.length,'bytes match')
    return json
  }
  const tool=k=>click('advTools [data-tool="'+k+'"]')
  const place=async(x,z)=>{
    const canvas=page.locator('#advMap'),box=await canvas.boundingBox()
    await canvas.click({position:{x:(x+.5)*box.width/15,y:(z+.5)*box.height/15}})
  }
  await page.goto(pathToFileURL(editor).href)
  await page.waitForSelector('#loading',{state:'hidden'})
  const snapshot=()=>page.evaluate(()=>[JSON.stringify(draft),JSON.stringify(world),compiled[334],compiled[335]])
  const before=await snapshot()
  await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))))
  const hasView=()=>page.evaluate(()=>{
    const canvas=document.querySelector('#view')
    return new Set(canvas.getContext('2d').getImageData(0,0,canvas.width,canvas.height).data).size>12
  })
  assert(await hasView(),'Opening the editor should render the camera')
  await shot('home')
  await click('openAdventure')
  await shot('start')
  await click('advTry')
  assert.equal(await page.locator('#advSelect option').count(),5,await page.innerText('#advImportError'))
  await shot('keeper')
  // Recover unpublished edits, then restore the exact original play order.
  await page.fill('#advName','my castle')
  await click('advRight')
  await click('advRemove')
  assert.match(await page.innerText('#advRestore'),/MY CASTLE/)
  await click('advClose')
  await click('openAdventure')
  await click('advRestore')
  assert.equal(await page.inputValue('#advName'),'MY CASTLE')
  assert.equal(await page.inputValue('#advSelect'),'1')
  await click('advLeft')
  await page.fill('#advName',castle.worlds[0].title)
  await clear()
  assert.equal(await page.locator('#advRecent option').count(),5)
  for(let i=0;i<5;i++)await click('advRestore')
  assert(await page.isHidden('#advRecovery'))
  await page.locator('#advMap').evaluate(m=>m.scrollIntoView({block:'start'}))
  await shot('tools')
  assert(await page.evaluate(()=>document.querySelector('#adventure').scrollWidth<=document.querySelector('#adventure').clientWidth))
  await click('advBuild')
  await click('advCancel')
  await page.waitForSelector('#advProgress',{state:'hidden'})
  assert.match(await page.innerText('#advStatus'),/cancelled/)
  await build('castle',castle)
  await shot('ready')
  assert.match(await page.innerText('#advStatus'),/Game Boy Color emulator/)
  for(const id of ['advSelect','advClose','advStatus','advSave'])assert(await page.locator('#'+id).evaluate(e=>{
    const r=e.getBoundingClientRect()
    return r.top>=0&&r.bottom<=innerHeight&&e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
  }),id+' clipped on download screen')
  await page.selectOption('#advSelect','1')
  await shot('crate')
  assert(await page.isVisible('#advSave'))
  await click('advRain')
  assert(await page.isHidden('#advSave'))
  await clear()
  for(const [input,re] of [
    ['{"title":"A","title":"B"}',/Duplicate/],
    [JSON.stringify(sample(2)).replace('"views":32','"views":32.0'),/integers/],
    [{worlds:castle.worlds,quests:[]},/matching/],
    [{...sample(2),quests:[{guard:2},{}]},/patrol/],
    [{...sample(2),quests:[{plate:[3,10]},{}]},/crate/],
    [{...sample(2),quests:[{keeper:[0,0]},{}]},/position/],
    [{...sample(2),quests:[{rain:'yes'},{}]},/true or false/],
    [{...sample(2),quests:[{dialogue:[]},{}]},/five lines/]
  ]){
    await add(input)
    assert.match(await page.innerText('#advImportError'),re)
    assert(await page.isHidden('#advArea'))
  }
  for(const n of [2,3,4,5]){
    const data=sample(n)
    await add(data)
    assert.equal(await page.locator('#advSelect option').count(),n,await page.innerText('#advImportError'))
    if(n===5)assert(await page.isDisabled('#advOpen'))
    await build('import'+n,data)
    await clear()
  }
  await click('advCopy')
  assert(await page.isDisabled('#advBuild'))
  await add({worlds:castle.worlds,quests:castle.quests})
  assert.match(await page.innerText('#advImportError'),/five areas/)
  assert.equal(await page.locator('#advSelect option').count(),1)
  await add(castle.worlds[1])
  await tool('crate');await place(5,10)
  assert(await page.isDisabled('#advBuild'))
  assert.match(await page.innerText('#advError'),/plate/)
  await place(8,8)
  await tool('lift');await place(7,6)
  await tool('keeper');await place(6,10)
  await tool('erase');await place(6,10)
  // Direct entry requires a map without a scripted opening.
  const patrolMap=JSON.parse(JSON.stringify(castle.worlds[4]))
  delete patrolMap.cinema.shots
  delete patrolMap.cinema.orbit
  await add(patrolMap)
  const [start,end]=castle.worlds[4].patrol
  await tool('erase');await place(...start)
  assert(await page.isDisabled('#advHits'))
  await tool('guard');await place(...start);await place(...end)
  await page.selectOption('#advHits','3')
  await click('advRain')
  await page.fill('#advName','sky patrol')
  await click('advLeft')
  await click('advRight')
  await click('adventure summary')
  await page.locator('#advLines input').first().fill('ada')
  for(const flag of ['Night','Direct','Projectile','Airbattle'])await click('adv'+flag)
  await click('advRemove')
  await click('advRestore')
  assert.equal(await page.inputValue('#advName'),'SKY PATROL')
  await shot('guard')
  await click('adventure summary')
  await page.locator('#advMap').evaluate(m=>m.scrollIntoView({block:'start'}))
  await shot('patrol')
  const authored=await build('authored')
  assert.equal(authored.worlds[0].item,'key')
  assert.equal(authored.worlds[2].title,'SKY PATROL')
  assert.deepEqual(authored.quests[1],castle.quests[1])
  assert.equal(authored.quests[2].guard,3)
  assert.equal(authored.quests[2].dialogue[0],'ADA')
  await click('advClose')
  await click('openAdventure')
  assert(await page.isVisible('#advSave'))
  await clear()
  await add(authored)
  await click('advBuild')
  await page.waitForSelector('#advSave')
  const roundtrip=await download('advSave','roundtrip.gbc')
  assert(roundtrip.equals(fs.readFileSync(target('authored/game.gbc'))))
  await click('advClose')
  assert.deepEqual(await snapshot(),before)
  await click('next')
  assert(await hasView(),'Closing Adventure should leave a working camera')
  assert.deepEqual(errors,[])
}
async function run(){
  fs.mkdirSync(out)
  for(const [engine,label,viewport] of [[chromium,'chrome',{width:1280,height:850}],[webkit,'webkit',{width:375,height:760}]]){
    const browser=await engine.launch(engine===chromium?{channel:'chrome'}:{})
    try{await exercise(browser,label,viewport)}finally{await browser.close()}
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
