// PYTHON=... node tests/studio-journey.cjs offline-editor.html NEW_DIR
// Compare real downloads from two offline engines with PyBoy-tested journeys.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url')
const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict')
const {chromium,webkit}=require('playwright')
const [editor,dest]=process.argv.slice(2)
const example=name=>path.resolve(__dirname,'../examples',name+'.json')
const [duck,wick,bakery]=[1,2,3].map(i=>example('duck-'+i))
const mixed=JSON.parse(fs.readFileSync(example('watch')))
mixed.views=32
mixed.cinema.shots[0].frames=65
mixed.music={backing:'chase',notes:['E4','G4','B4','-','E5','D5','B4','-']}
const routes=[[duck,wick,bakery],[path.resolve(dest,'mixed.json'),bakery],
  [wick,example('north'),bakery,example('lighthouse')]]

async function exercise(browser,label,viewport){
  const page=await browser.newPage({offline:true,viewport}),errors=[]
  page.on('pageerror',e=>errors.push(String(e)))
  page.setDefaultTimeout(20000)
  const click=id=>page.locator('#'+id).click()
  const shot=name=>page.locator('#journey').screenshot({path:path.join(dest,label+'-'+name+'.png')})
  const add=async files=>{
    const [chooser]=await Promise.all([page.waitForEvent('filechooser'),click('addIslands')])
    await chooser.setFiles(files)
    await page.waitForFunction(()=>!document.querySelector('#islands').inert)
  }
  const bad=(data,name='invalid.json')=>add({name,mimeType:'application/json',buffer:Buffer.from(data)})
  const remove=()=>page.locator('#islands').getByText('Remove').first().click()
  const clear=async()=>{while(await page.locator('#islands li').count())await remove()}
  await page.goto(pathToFileURL(editor).href)
  await page.waitForSelector('#loading',{state:'hidden'})
  await click('editor')
  // An optional timer added to a world without one must invalidate the old ROM.
  const stale=()=>page.evaluate(()=>[unbuilt(),document.querySelector('#rombar').hidden])
  assert.deepEqual(await stale(),[false,false])
  await page.fill('#seconds','30')
  assert.deepEqual(await stale(),[true,true])
  await page.fill('#seconds','')
  assert.deepEqual(await stale(),[false,false])
  await page.fill('#name','MY DRAFT')
  await click('journey summary')
  const before=()=>page.evaluate(()=>[JSON.stringify(draft),JSON.stringify(world),compiled.length,compiled[334],compiled[335]])
  const unchanged=await before()
  await click('tryTrip')
  assert.equal(await page.locator('#islands li').count(),3)
  assert(await page.isHidden('#tryTrip'))
  const [jsonFile]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:/Save island 1/}).click()])
  const file=path.join(dest,label+'-duck.json')
  await jsonFile.saveAs(file)
  assert.equal(JSON.parse(fs.readFileSync(file)).title,'DUCK POST')
  await shot('example')
  await add(duck)
  assert.equal(await page.locator('#islands li').count(),4)
  assert.equal(await page.evaluate(()=>document.activeElement.id),'buildJourney')
  await page.keyboard.press('Meta+z')
  assert.deepEqual(await before(),unchanged)
  await clear()
  assert(!await page.isHidden('#tryTrip'))
  assert.deepEqual(await before(),unchanged)
  await add(duck)
  assert(await page.isDisabled('#buildJourney'))
  for(const invalid of ['{',' '.repeat(65537),'{"map":[],"map":[]}',JSON.stringify({...mixed,views:7}),
    ...['32.0','32e0'].map(v=>JSON.stringify(mixed).replace('"views":32','"views":'+v)),
    JSON.stringify({...mixed,cinema:{orbit:true,shots:[]}})]){
    await bad(invalid)
    assert(await page.textContent('#journeyError'))
    assert.equal(await page.evaluate(()=>document.activeElement.id),'addIslands')
    assert.equal(await page.locator('#islands li').count(),1)
  }
  await add([duck,wick,bakery,duck])
  assert.match(await page.textContent('#journeyError'),/four/)
  const shotSpec={x:2,z:2,lens:1,frames:225}
  await bad(JSON.stringify({...mixed,cinema:{shots:Array(4).fill(shotSpec)}}),'long.json')
  await click('buildJourney')
  assert.match(await page.textContent('#journeyError'),/Island 2.*896 shot frames/)
  await clear()
  for(const files of routes){
    const n=files.length
    if(n===3){
      await add([wick,duck])
      await add(bakery)
      await page.getByRole('button',{name:/Move up island 2/}).press('Enter')
      await page.keyboard.press('Control+z')
      assert.deepEqual(await before(),unchanged)
      await click('buildJourney')
      await page.waitForSelector('#journeyProgress')
      assert(await page.isDisabled('#addIslands'))
      await click('cancelJourney')
      await page.waitForSelector('#buildJourney')
      assert.match(await page.textContent('#journeyStatus'),/cancelled/)
      assert(await page.isHidden('#saveJourney'))
    }else await add(files)
    assert.equal(await page.isDisabled('#addIslands'),n===4)
    assert.deepEqual(await page.locator('#islands strong').allTextContents(),files.map(f=>JSON.parse(fs.readFileSync(f)).title))
    await shot(n+'-ready')
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await click('buildJourney')
    await page.waitForSelector('#saveJourney')
    assert.equal(await page.evaluate(()=>document.activeElement.id),'saveJourney')
    await shot(n+'-done')
    const [dl]=await Promise.all([page.waitForEvent('download'),click('saveJourney')])
    const filename=path.join(dest,label+'-'+n+'.gbc')
    await dl.saveAs(filename)
    assert.match(dl.suggestedFilename(),/-journey\.gbc$/)
    const bytes=fs.readFileSync(filename),reference=fs.readFileSync(path.join(dest,String(n),'game.gbc'))
    assert.equal(bytes.length,4194304)
    assert.equal(bytes.findIndex((b,i)=>b!==reference[i]),-1,label+' '+n+' first differing byte')
    console.log('PASS',label,n,dl.suggestedFilename(),bytes.length)
    await clear()
    assert(await page.isHidden('#saveJourney'))
  }
  assert.deepEqual(await before(),unchanged)
  assert.deepEqual(errors,[])
}
async function run(){
  fs.mkdirSync(dest)
  fs.writeFileSync(routes[1][0],JSON.stringify(mixed))
  for(const files of routes){
    execFileSync(process.env.PYTHON||'python3',['-c',
      'from turntable.journey import journey; from turntable.world import load; import sys; journey([load(p) for p in sys.argv[2:]],sys.argv[1])',
      path.resolve(dest,String(files.length)),...files],{cwd:path.resolve(__dirname,'..'),stdio:'inherit'})
  }
  for(const [engine,label,viewport] of [[chromium,'chrome',{width:1260,height:920}],[webkit,'webkit',{width:320,height:735}]]){
    const browser=await engine.launch(engine===chromium?{channel:'chrome'}:{})
    try{await exercise(browser,label,viewport)}finally{await browser.close()}
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
