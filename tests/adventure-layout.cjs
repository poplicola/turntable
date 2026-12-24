// Run with node tests/adventure-layout.cjs offline-editor.html NEW_DIR
const {webkit,chromium}=require('playwright')
const {pathToFileURL}=require('node:url')
const fs=require('node:fs'),assert=require('node:assert/strict')
const [editor,out]=process.argv.slice(2)
async function layouts(engine,name){
  const browser=await engine.launch(name==='chrome'?{channel:'chrome'}:{})
  try{
    const page=await browser.newPage({offline:true,isMobile:true,hasTouch:true,viewport:{width:375,height:760}})
    page.setDefaultTimeout(5000)
    const tap=id=>page.locator('#'+id).tap()
    const frame=()=>page.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))))
    const visible=async id=>{
      const rect=await page.locator('#'+id).boundingBox()
      assert(rect&&rect.y>=-1&&rect.y+rect.height<=page.viewportSize().height+1,id+' outside viewport '+JSON.stringify(rect))
      assert(await page.locator('#'+id).evaluate(e=>{
        const r=e.getBoundingClientRect()
        return e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
      }),id+' covered')
    }
    await page.goto(pathToFileURL(editor).href)
    await tap('openAdventure')
    await tap('advTry')
    for(const [width,height,keyHeight] of [[375,760,410],[320,568,288],[812,375,188],[667,375,180],[768,1024,655],[1024,768,435]]){
      const shot=async type=>{
        await frame()
        await page.screenshot({path:out+'/'+name+'-'+width+'-'+type+'.png'})
        await visible('advSelect');await visible('advClose')
        assert(await page.locator('#advEditor').evaluate(e=>e.scrollWidth<=e.clientWidth),'overflow '+width)
      }
      await page.setViewportSize({width,height})
      await page.locator('#advMap').evaluate(m=>m.scrollIntoView({block:'start'}))
      await shot('tools')
      const map=await page.locator('#advMap').boundingBox()
      const editor=await page.locator('#advEditor').boundingBox()
      assert(map.y>=editor.y-1&&map.y+map.height<=editor.y+editor.height+1,'cropped map at '+width)
      await page.locator('#advMap').tap({position:{x:map.width*7.5/15,y:map.height*13.5/15}})
      assert.match(await page.innerText('#advPos'),/X 7 .*Z 13 .*keeper/)
      await visible('advBuild')
      await tap('adventure summary')
      const entry=page.locator('#advLines input').last()
      await entry.tap()
      await page.setViewportSize({width,height:keyHeight})
      await entry.fill('find ada')
      await shot('typing')
      assert.equal(await entry.inputValue(),'FIND ADA')
      assert(await entry.evaluate(e=>{
        const r=e.getBoundingClientRect()
        return document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)===e
      }),'keyboard covered input')
      await entry.blur()
      await page.setViewportSize({width,height})
      await tap('adventure summary')
      await page.locator('#advEditor').evaluate(e=>e.scrollTop=e.scrollHeight)
      await shot('export')
      await visible('advBuild');await visible('advStatus')
      console.log(name,width,'ok')
    }
  }finally{await browser.close()}
}
;(async()=>{
  fs.mkdirSync(out)
  for(const [engine,name] of [[webkit,'webkit'],[chromium,'chrome']])await layouts(engine,name)
})().catch(e=>{console.error(e);process.exitCode=1})
