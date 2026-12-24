// node tests/studio-workshop.cjs inspector.html NEW_DIR
// Follow with python tests/verify_downloads.py NEW_DIR to replay the ROMs.
const assert=require('node:assert/strict')
const fs=require('node:fs'),path=require('node:path')
const {pathToFileURL}=require('node:url')
const {chromium,webkit}=require('playwright')
const [file,dest]=process.argv.slice(2)
fs.mkdirSync(dest)

async function run(mobile){
  const browser=mobile?await webkit.launch():await chromium.launch({channel:process.env.TURNTABLE_BROWSER||'chrome'})
  const name=mobile?'touch':'desk'
  const out=suffix=>path.join(dest,name+suffix)
  try{
    const p=await browser.newPage({offline:true,viewport:mobile?{width:390,height:844}:{width:1440,height:940},hasTouch:mobile})
    const errors=[]
    p.on('pageerror',error=>{errors.push(error.message);console.error(error)})
    p.setDefaultTimeout(10000)
    const field=id=>p.locator('#'+id)
    const click=id=>mobile?field(id).tap():field(id).click()
    const shot=async label=>{
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),label)
      await p.screenshot({path:out('-'+label+'.png')})
    }
    const save=async(id,suffix)=>{
      const [dl]=await Promise.all([p.waitForEvent('download'),click(id)])
      await dl.saveAs(out(suffix))
    }
    const drag=async(from,to)=>{
      await p.mouse.move(from.x,from.y)
      await p.mouse.down()
      await p.mouse.move(to.x,to.y,{steps:8})
      await p.mouse.up()
    }
    await p.goto(pathToFileURL(path.resolve(file)).href)
    await p.waitForSelector('#loading',{state:'hidden'})
    await click('newProject')
    await shot('templates')
    await field('presets').locator('button').nth(1).click()
    await click('backProject')
    await field('presets').locator('button').first().click()
    await field('projectName').fill('!invalid')
    await click('createProject')
    assert(await field('projectError').textContent())
    await field('projectName').fill(name+' bay')
    await field('projectHero').selectOption('mage')
    await shot('project')
    await click('createProject')
    await p.waitForFunction(()=>liveFrame?.tiles>0)
    assert.equal(await field('name').inputValue(),name.toUpperCase()+' BAY')
    await shot('studio')
    await click('newProject');await click('cancelProject')
    assert.equal(await field('name').inputValue(),name.toUpperCase()+' BAY')
    const png=()=>p.evaluate(()=>relief.toDataURL())
    const old=await png()
    await click('liveRight')
    await p.waitForFunction(before=>relief.toDataURL()!==before,old)
    await click('liveLeft')
    await p.waitForFunction(before=>relief.toDataURL()===before,old)
    await click('raise')
    const {i,level,x,y}=await p.evaluate(()=>{
      const i=draft.map.findIndex((tile,k)=>tile==='.'&&+draft.heights[k]<3)
      const [x,y]=liveFrame.xy[i]
      return {i,level:+draft.heights[i],x,y}
    })
    const box=await field('relief').boundingBox()
    const position={x:x*box.width/256,y:y*box.height/224}
    if(mobile)await field('relief').tap({position})
    else await field('relief').click({position})
    assert.equal(await p.evaluate(i=>+draft.heights[i],i),level+1)
    await p.waitForFunction(before=>relief.toDataURL()!==before,old)
    await shot('raised')
    await click('undo')
    assert.equal(await p.evaluate(i=>+draft.heights[i],i),level)
    await click('editHero')
    await field('spriteFile').setInputFiles({name:'broken.png',mimeType:'image/png',buffer:Buffer.from('broken')})
    await p.waitForFunction(()=>el('spriteError').textContent.includes('PNG'))
    await click('spriteCancel')
    for(const [id,size] of [['editHero',16],['editItem',8]]){
      await click(id)
      const payload=await p.evaluate(n=>{
        const c=document.createElement('canvas')
        c.width=c.height=2*n
        const ctx=c.getContext('2d')
        for(const [inset,color] of [[2,'#181830'],[4,'#f8f8c8'],[6,'#6808c8']]){
          ctx.fillStyle=color
          ctx.fillRect(inset,inset,2*n-inset*2,2*n-inset*2)
        }
        return c.toDataURL().split(',')[1]
      },size)
      await field('spriteFile').setInputFiles({name:'test.png',mimeType:'image/png',buffer:Buffer.from(payload,'base64')})
      await p.waitForFunction(()=>!el('spriteUndo').disabled)
      await field('spriteGrid').press('ArrowRight')
      await field('spriteGrid').press('Space')
      await click('spriteUndo')
      await shot(id)
      await click('spriteSave')
    }
    await p.locator('#cinemaEditor summary').click()
    await field('cuts').evaluate(e=>e.scrollIntoView({block:'center'}))
    const point=await p.evaluate(()=>{
      const r=cuts.getBoundingClientRect()
      return {x:r.left+r.width*cutPositions[1]/800,y:r.top+r.height*.70}
    })
    const initial=await p.evaluate(()=>draft.cinema.shots[1].frames)
    await drag(point,{...point,x:point.x+20})
    assert(await p.evaluate(()=>draft.cinema.shots[1].frames)>initial)
    const center=async i=>{
      const r=await p.locator('#timeline button').nth(i).boundingBox()
      return {x:r.x+r.width/2,y:r.y+r.height/2}
    }
    const oldShot=await p.evaluate(()=>draft.cinema.shots[1])
    await drag(await center(1),await center(2))
    assert.deepEqual(await p.evaluate(()=>draft.cinema.shots[2]),oldShot)
    await shot('timing')
    await save('export','.json')
    const w=JSON.parse(fs.readFileSync(out('.json')))
    assert.equal(w.art.hero.length,16)
    assert.equal(w.art.item.length,8)
    assert.equal(w.art.hero[0],'.'.repeat(16))
    assert(w.art.hero.join('').includes('x'))
    await click('bake')
    await p.waitForSelector('#rom')
    await save('rom','.gbc')
    assert.equal(fs.statSync(out('.gbc')).size,4194304)
    assert.deepEqual(errors,[])
    console.log('PASS',name,'wizard, sculpt, PNG import, timeline and ROM download')
  }finally{await browser.close()}
}
run(false).then(()=>run(true)).catch(error=>{console.error(error);process.exitCode=1})
