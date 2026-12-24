// PYTHON=... node tests/studio-trio.cjs offline-editor.html NEW_DIR
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict')
const {execFileSync}=require('node:child_process'),{pathToFileURL}=require('node:url')
const {chromium,webkit}=require('playwright')
const [editor,out]=process.argv.slice(2)
const target=name=>path.resolve(out,name)
const python=args=>execFileSync(process.env.PYTHON||'python3',args,{cwd:path.resolve(__dirname,'..'),stdio:'inherit'})
async function exercise(browser,label,viewport){
  const page=await browser.newPage({offline:true,viewport}),errors=[]
  page.on('pageerror',e=>errors.push(String(e)))
  const click=id=>page.click('#'+id)
  const download=async(id,name)=>{
    const [file]=await Promise.all([page.waitForEvent('download'),click(id)])
    const dest=target(label+'-'+name)
    await file.saveAs(dest)
    return fs.readFileSync(dest)
  }
  await page.goto(pathToFileURL(editor).href)
  for(const [name,packed] of [['star',true],['dual',true],['reservoir',true],['castle',true],['dense',false]]){
    if(name!=='star')await page.reload()
    await click('openAdventure')
    const input=target(name+'/adventure.json')
    await page.setInputFiles('#advFile',input)
    await page.waitForSelector('#advPack')
    assert(!await page.isChecked('#advPack'))
    const build=async(expected,filename)=>{
      await click('advBuild')
      await page.waitForSelector('#advProgress',{state:'hidden'})
      assert(await page.isVisible('#advSave'),await page.innerText('#advStatus'))
      const rom=await download('advSave',filename)
      assert(rom.equals(fs.readFileSync(target(expected))),label+' mismatch '+expected)
      console.log(label,filename,rom.length,'bytes match Python')
    }
    if(name==='star')await build('star/game.gbc','standard.gbc')
    await page.check('#advPack')
    assert(await page.isHidden('#advSave'))
    await build(packed?name+'-packed.gbc':'dense/game.gbc',name+'.gbc')
    assert.equal(await page.isChecked('#advPack'),packed)
    assert.match(await page.innerText('#advStatus'),packed?/2 MiB/:/Too many tiles.*4 MiB/)
    assert.deepEqual(JSON.parse(await download('advJSON',name+'.json')),JSON.parse(fs.readFileSync(input)))
    await page.screenshot({path:target(label+'-'+name+'.png')})
    await click('advRemove')
    assert(await page.isHidden('#advPack'))
    assert(!await page.isChecked('#advPack'))
  }
  assert.deepEqual(errors,[])
}
// Keep an intentionally crowded fallback case with a clear path down the middle.
function crowded(){
  let seed=1
  const pick=s=>s[((seed=(1664525*seed+1013904223)>>>0)>>>8)%s.length]
  const worlds=[1,2,3].map(i=>{
    const rows=fn=>Array.from({length:15},(_,z)=>Array.from({length:15},(_,x)=>fn(x,z)).join(''))
    const edge=(x,z)=>!x||!z||x===14||z===14
    const map=rows((x,z)=>edge(x,z)?'~':x===7?({2:'>',4:'*',12:'@'}[z]||'='):pick('^TTH#^.=='))
    const heights=rows((x,z)=>edge(x,z)||x===7?'0':pick('0123'))
    return {title:'DENSE '+i,map,heights,rule:'gather',item:'key',camera:'perspective',theme:'meadow',views:32,cinema:{zoom:true},auto_walk:false}
  })
  return {worlds,quests:[{},{},{}]}
}
async function run(){
  fs.mkdirSync(out)
  const castle=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../turntable/castle.json')))
  const dual=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../turntable/star-salvage.json')))
  dual.quests.forEach(q=>q.fastSky=true)
  fs.writeFileSync(target('dual.json'),JSON.stringify(dual))
  python(['-m','turntable.adventure',target('dual.json'),'-o',target('dual')])
  const dense=crowded()
  fs.writeFileSync(target('castle.json'),JSON.stringify({worlds:castle.worlds.slice(0,3),quests:castle.quests.slice(0,3)}))
  python(['-m','turntable.adventure',target('castle.json'),'-o',target('castle')])
  fs.writeFileSync(target('dense.json'),JSON.stringify(dense))
  python(['-m','turntable.adventure','turntable/star-salvage.json','-o',target('star')])
  python(['-m','turntable.adventure',target('dense.json'),'-o',target('dense')])
  python(['-c',`from turntable.trio import reflow
from turntable.adventure import build
from turntable.create import generate
from pathlib import Path
import sys
p=Path(sys.argv[1])
worlds=[]
for i,(theme,layout) in enumerate([('meadow','crater'),('orbit','crater'),('ember','causeways')]):
    w=generate(943+i,theme=theme,layout=layout)
    w.update(camera="perspective",item="key",auto_walk=False,cinema={"zoom":True,"flight":0})
    worlds.append(w)
build({"worlds":worlds,"quests":[{"fastSky":True}]*3},p/"reservoir")
for name in ('castle','star','dual','reservoir'):
    rom,stats=reflow((p/name/'game.gbc').read_bytes())
    assert stats['shared_patterns'] > 0
    (p/(name+'-packed.gbc')).write_bytes(rom)
try: reflow((p/'dense/game.gbc').read_bytes())
except ValueError as e: assert 'Only 122 fit' in str(e)
else: raise AssertionError('Expected overflow')`,target('.')])
  for(const [engine,label,viewport] of [[chromium,'chrome',{width:1280,height:850}],[webkit,'webkit',{width:375,height:760}]]){
    const browser=await engine.launch(engine===chromium?{channel:'chrome'}:{})
    try{await exercise(browser,label,viewport)}finally{await browser.close()}
  }
}
run().catch(e=>{console.error(e);process.exitCode=1})
