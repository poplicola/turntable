// PYTHON=... node tests/studio-postcards.cjs NEW_DIR
// Exercise standalone and journey exports against the Python ROMs and compare
// each ending's on-screen 160 × 112 pixels with the corresponding source PNG.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url')
const {execFileSync}=require('node:child_process'),assert=require('node:assert/strict')
const {chromium,webkit}=require('playwright')
const dir=path.resolve(process.argv[2]),file=name=>path.join(dir,name)
const python=process.env.PYTHON||'python3'
const prepare=String.raw`
from pathlib import Path
import json,sys
from turntable.build import build
from turntable.postcards import read_png
from turntable.journey import journey
from PIL import Image
p=Path(sys.argv[1]);p.mkdir(parents=True,exist_ok=False)
demo=Image.new("RGBA",(320,224))
for y in range(224):
    for x in range(320):
        demo.putpixel((x,y),((x+2*y)%256,(x+y)%256,(x*x+3*y)%256,max(0,min(255,x*3))))
demo.save(p/'gradient.png')
cards=[]
for j in range(3):
    im=Image.new("RGB",(160,112))
    pal=[(16,24,48),(248,184,64),(96,216,232),(248,248,216)]
    for y in range(112):
        for x in range(160):
            v=(x//8 + y//8*2 + j)%7
            shade=((x//(1+j)) + (y//3)+v)%4
            color=pal[shade] if shade!=1 else (248-v*8,184-v*16,64+v*8)
            im.putpixel((x,y),color)
    path=p/f'plate{j}.png'
    im.save(path)
    cards.append(read_png(path))
w={'title':'HARBOR','views':16,'camera':'perspective','cinema':{'zoom':False},'map':['~'*15]*7+['~~~~~@*>~~~~~~~']+['~'*15]*7,'frequency':'AAB','story':{'ending':[['THE LIGHT','IS ON'],['THE FOG','LIFTS'],['YOUR BOAT','IS HOME']]},'postcards':cards}
build(w,p/'book',verify=True)
worlds=[{**w,'title':f'HARBOR {i+1}','cinema':{'zoom':bool(i%2)},'postcards':cards[i%3:]+cards[:i%3]} for i in range(4)]
for i,world in enumerate(worlds):
    (p/f'island{i}.json').write_text(json.dumps(world,indent=2)+' '*5000)
journey(worlds,p/'trip')
`
async function trial(engine,name,width){
  const browser=await engine.launch({headless:true})
  try{
    const errors=[],p=await browser.newPage({offline:true,viewport:{width,height:920}})
    p.setDefaultTimeout(12000)
    p.on('pageerror',e=>{errors.push(e.message);console.error(e.message)})
    const click=id=>p.locator('#'+id).click()
    const key=k=>p.keyboard.press(k)
    const download=async(id,ref)=>{
      const [dl]=await Promise.all([p.waitForEvent('download'),click(id)])
      const out=file(name+'-'+id+'.gbc')
      await dl.saveAs(out)
      const expected=fs.readFileSync(file(ref)),actual=fs.readFileSync(out)
      assert.equal(actual.length,expected.length)
      assert.equal(actual.findIndex((v,i)=>v!==expected[i]),-1,'First mismatched ROM byte')
    }
    await p.goto(pathToFileURL(file('book/inspector.html')).href)
    await p.waitForSelector('#loading',{state:'hidden'})
    assert.deepEqual(errors,[])
    const checks=await p.evaluate(()=>{
      let n=0,seed=7642
      const first=world.postcards[0],rgba=Uint8ClampedArray.from({length:160*112*4},
        (_,i)=>i%4===3?255:(seed=(Math.imul(seed,1664525)+1013904223)>>>0)>>>24)
      const packed=TTExport.packCard(fitPostcard(rgba))
      const badCard=card=>({postcards:[card,first,first]})
      for(const change of [{postcards:[]},{postcards:null},{postcards:[first]},{cinema:null},
          {theme:'orbit'},badCard(null),badCard({...first,unknown:false}),
          badCard({...first,palettes:[['#000000']]}),
          badCard({...first,palettes:first.palettes.slice(0,2)}),
          badCard({...first,tiles:Array(14).fill('0'.repeat(19)+'7')}),
          badCard({...first,rows:Array(112).fill('o'.repeat(159)+'z')}),
          badCard({...first,rows:first.rows.slice(1)})]){
        try{TTExport.postcards({...world,...change})}catch{n++}
      }
      return [n,packed.count]
    })
    assert.deepEqual(checks,[12,240])
    await click('lcd')
    await key('ArrowRight');await key('ArrowRight')
    assert.equal(await p.textContent('#radioLabel'),'SEND THE SIGNAL')
    await key('b')
    assert.equal(await p.evaluate(()=>tuned),0)
    await key('a');await key('a');await key('b')
    for(let i=0;i<3;i++){
      if(i)await key('a')
      assert.equal(await p.evaluate(()=>endingIndex),i)
      const data=await p.evaluate(()=>document.getElementById('view').toDataURL().split(',')[1])
      fs.writeFileSync(file(name+'-'+i+'.png'),Buffer.from(data,'base64'))
    }
    execFileSync(python,['-c',String.raw`
from PIL import Image
from pathlib import Path
import sys
p=Path(sys.argv[1])
for i in range(3):
    frame=Image.open(p/f'{sys.argv[2]}-{i}.png').crop((0,0,160,112)).convert("RGB")
    assert frame.tobytes()==Image.open(p/f'plate{i}.png').tobytes(),i
`,dir,name])
    assert(await p.evaluate(()=>complete()))
    await key('r')
    await click('tour')
    await p.waitForFunction(()=>complete())
    await click('editor')
    await click('storyEditor summary')
    assert.equal(await p.locator('#pictureStrip figure').count(),3)
    assert.equal(await p.evaluate(()=>unbuilt()),false)
    await click('clearPictures')
    assert.equal(await p.evaluate(()=>unbuilt()),true)
    await click('undo')
    assert.equal(await p.evaluate(()=>unbuilt()),false)
    await click('redo')
    assert.equal(await p.locator('#pictureStrip figure').count(),0)
    const upload=async list=>{
      await p.setInputFiles('#pictureFiles',list)
      await p.waitForFunction(()=>!loadingPictures)
    }
    const files=[0,1,2].map(i=>file('plate'+i+'.png'))
    await upload(files.slice(0,2))
    assert.match(await p.textContent('#pictureStatus'),/one PNG/)
    await upload([file('book/test/title.png')])
    assert.match(await p.textContent('#pictureStatus'),/160 × 112/)
    await p.check('#fitPicture')
    await upload([file('gradient.png')])
    assert.match(await p.textContent('#pictureStatus'),/ready/)
    const fit=await p.evaluate(()=>sourceOf(draft))
    assert.equal(fit.postcards.length,3)
    const fitPath=file(name+'-fit.json')
    fs.writeFileSync(fitPath,JSON.stringify(fit))
    execFileSync(python,['-m','turntable','check',fitPath],{cwd:path.resolve(__dirname,'..')})
    await p.locator('#pictures').screenshot({path:file(name+'-fit.png')})
    await p.uncheck('#fitPicture')
    await upload(files.slice(0,1))
    assert.equal(await p.locator('#pictureStrip figure').count(),3)
    assert(await p.evaluate(()=>unbuilt()))
    await upload(files)
    assert.match(await p.textContent('#pictureStatus'),/ready/)
    assert.deepEqual(await p.evaluate(()=>draft.postcards),JSON.parse(fs.readFileSync(file('book/world.json'))).postcards)
    assert.equal(await p.evaluate(()=>unbuilt()),false)
    assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    await p.locator('#pictures').screenshot({path:file(name+'-strip.png')})
    await p.fill('#storyEnding','THE LIGHT\nIS ON')
    assert(await p.isDisabled('#bake'))
    await p.fill('#storyEnding','THE LIGHT\nIS ON\nTHE FOG\nLIFTS\nYOUR BOAT\nIS HOME')
    assert(!await p.isDisabled('#bake'))
    await click('bake')
    await p.waitForSelector('#rom')
    await download('rom','book/game.gbc')
    await click('editor')
    await click('journey summary')
    await p.setInputFiles('#journeyFiles',[0,1,2,3].map(i=>file('island'+i+'.json')))
    await p.waitForFunction(()=>!document.getElementById('islands').inert)
    assert.equal(await p.textContent('#journeyError'),'')
    await click('buildJourney')
    await p.waitForSelector('#saveJourney',{timeout:90000})
    await download('saveJourney','trip/game.gbc')
    assert.deepEqual(errors,[])
    console.log('PASS',name,'PNG import, undo, exact LCD pictures, standalone and four-island ROMs')
  }finally{await browser.close()}
}
async function run(){
  execFileSync(python,['-c',prepare,dir],{cwd:path.resolve(__dirname,'..')})
  await trial(chromium,'chrome',1180)
  await trial(webkit,'webkit',360)
}
run().catch(err=>{console.error(err);process.exitCode=1})
