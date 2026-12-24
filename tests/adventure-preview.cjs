// node tests/adventure-preview.cjs offline-editor.html NEW_DIR
const {chromium,webkit}=require('playwright')
const assert=require('node:assert/strict'),fs=require('node:fs'),{pathToFileURL}=require('node:url')
const [editor,out]=process.argv.slice(2)
async function test(engine,label,width,height){
  const browser=await engine.launch(label==='chrome'?{channel:'chrome'}:{})
  try{
    const page=await browser.newPage({offline:true,isMobile:true,hasTouch:true,viewport:{width,height}})
    page.setDefaultTimeout(5000)
    const errors=[]
    page.on('pageerror',e=>errors.push(String(e)))
    const tap=id=>page.locator('#'+id).tap()
    const screen=page.locator('#advLens')
    const shot=name=>page.screenshot({path:out+'/'+label+'-'+name+'.png'})
    const frame=()=>page.evaluate(()=>new Promise(requestAnimationFrame))
    const pixels=async()=>{await frame();return screen.evaluate(c=>c.toDataURL())}
    const grid=()=>page.evaluate(()=>['advTip','advPos','advName','advMap','advEditor','advTools'].map(id=>{
      const e=document.getElementById(id)
      return e.toDataURL?.()??e.value??(id==='advEditor'?e.scrollTop:e.innerHTML)
    }))
    await page.goto(pathToFileURL(editor).href)
    await tap('openAdventure')
    assert(await page.isHidden('#advPreview'))
    await tap('advTry')
    await shot('grid')
    await page.setViewportSize({width:375,height:760})
    await page.selectOption('#advSelect','2')
    await frame()
    assert((await page.locator('#advMap').boundingBox()).width>=275)
    const hits=await page.locator('#advHits').boundingBox()
    const pane=await page.locator('#advEditor').boundingBox()
    assert(hits.y+hits.height<=pane.y+pane.height,'Guard hits cut off by footer')
    await shot('guard')
    await page.selectOption('#advSelect','0')
    await page.setViewportSize({width,height})
    await page.fill('#advName','ada tower')
    await page.locator('#advTools button[data-tool=guard]').tap()
    const map=page.locator('#advMap'),r=await map.boundingBox()
    await map.tap({position:{x:7.5*r.width/15,y:10.5*r.height/15}})
    assert.match(await page.innerText('#advTip'),/other end/)
    await page.focus('#advPreview')
    const before=await grid()
    await tap('advPreview')
    await shot('ground')
    const north=await pixels()
    assert(north.length>1500)
    await tap('advCCW')
    assert.equal(await page.inputValue('#advHeading'),'31')
    assert.notEqual(await pixels(),north)
    await screen.press('ArrowRight')
    assert.equal(await pixels(),north)
    const b=await screen.boundingBox()
    await page.mouse.move(b.x+10,b.y+20)
    await page.mouse.down()
    await page.mouse.move(b.x+10+b.width/4,b.y+20)
    await page.mouse.up()
    assert.equal(await page.inputValue('#advHeading'),'8')
    await shot('east')
    await page.keyboard.press('Escape')
    await page.waitForSelector('#advView',{state:'hidden'})
    assert.deepEqual(await grid(),before)
    await tap('advPreview')
    await page.selectOption('#advSelect','1')
    await page.selectOption('#advTarget',{label:'Crate'})
    const crate=await pixels()
    assert.match(await page.innerText('#advAbout'),/crate/)
    await page.selectOption('#advTarget',{label:'Plate'})
    assert.notEqual(crate,await pixels())
    for(const k of [1,2,0]){
      await page.locator('#advZoom button').nth(k).tap()
      await frame()
      await shot('lens'+k)
      if(k===2)assert(await page.isDisabled('#advTarget'))
      else assert.equal(await page.innerText('#advTarget option:checked'),'Plate')
    }
    for(const [w,h] of [[320,568],[375,760],[667,375],[812,375],[768,1024],[1280,800]]){
      await page.setViewportSize({width:w,height:h})
      await frame()
      await shot(w)
      assert(await page.locator('#advView').evaluate(e=>e.scrollWidth<=e.clientWidth))
      for(const id of ['advPreview','advClose','advLens','advTurn','advZoom','advTarget']){
        assert(await page.locator('#'+id).evaluate(e=>{
          const r=e.getBoundingClientRect()
          return r.left>=0&&r.right<=innerWidth&&r.top>=0&&r.bottom<=innerHeight&&
            e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }),id+' clipped or covered at '+w+' × '+h)
      }
    }
    for(let i=0;i<5;i++){
      await page.selectOption('#advSelect',String(i))
      for(let l=0;l<3;l++){
        await page.locator('#advZoom button').nth(l).tap()
        const count=await page.evaluate(async()=>{
          const seen=new Set(),a=document.getElementById('advHeading')
          for(let k=0;k<32;k++){
            a.value=k
            a.dispatchEvent(new Event('input'))
            await new Promise(requestAnimationFrame)
            seen.add(document.getElementById('advLens').toDataURL())
          }
          return seen.size
        })
        assert.equal(count,32)
      }
    }
    await tap('advPreview')
    await page.selectOption('#advSelect','0')
    assert.equal(await page.inputValue('#advName'),'ADA TOWER')
    await tap('advBuild')
    await page.waitForSelector('#advSave',{timeout:15000})
    const rom=async()=>{
      const [file]=await Promise.all([page.waitForEvent('download'),tap('advSave')])
      return fs.readFileSync(await file.path())
    }
    const first=await rom()
    await tap('advPreview')
    await page.selectOption('#advSelect','3')
    await tap('advCCW')
    await tap('advPreview')
    assert(first.equals(await rom()),'Preview replaced the built ROM')
    assert.deepEqual(errors,[])
    console.log(label, '480 distinct poses, keyboard, pointer drag, touch, grid and layout OK')
  }finally{await browser.close()}
}
;(async()=>{
  fs.mkdirSync(out)
  await test(chromium,'chrome',1280,800)
  await test(webkit,'webkit',375,760)
})().catch(e=>{console.error(e);process.exitCode=1})
