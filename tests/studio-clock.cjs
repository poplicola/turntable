// node tests/studio-clock.cjs <offline editor HTML> <timed world JSON> <new output folder>
// Run tests/verify_downloads.py on the output to compare byte-for-byte and play the ROM.
const fs=require('node:fs'),path=require('node:path'),{pathToFileURL}=require('node:url')
const {chromium}=require('playwright'),assert=require('node:assert/strict')
async function run(editor,worldFile,out){
  fs.mkdirSync(out)
  const browser=await chromium.launch({channel:process.env.TURNTABLE_BROWSER||'chrome'})
  try{
    const page=await browser.newPage({offline:true,reducedMotion:'reduce',viewport:{width:1240,height:950}})
    const source=JSON.parse(fs.readFileSync(worldFile))
    const errors=[]
    page.on('pageerror',e=>{errors.push(String(e));console.error(e)})
    page.setDefaultTimeout(15000)
    const click=id=>page.locator('#'+id).click()
    const take=name=>page.screenshot({path:path.join(out,name+'.png')})
    const save=async(id,file)=>{
      const [download]=await Promise.all([page.waitForEvent('download'),click(id)])
      await download.saveAs(path.join(out,file))
    }
    const pixels=async name=>{
      const data=await page.locator('#view').evaluate(canvas=>canvas.toDataURL().split(',')[1])
      fs.writeFileSync(path.join(out,name+'.png'),Buffer.from(data,'base64'))
    }
    await page.goto(pathToFileURL(editor).href)
    await page.waitForSelector('#loading',{state:'hidden'})
    await click('editor')
    await page.setInputFiles('#import',worldFile)
    await page.waitForFunction(s=>+document.querySelector('#seconds').value===s,source.seconds)
    await page.fill('#seconds','256')
    assert(await page.isDisabled('#bake'))
    await page.fill('#seconds','')
    assert(!await page.isDisabled('#bake'))
    await page.fill('#seconds',String(source.seconds))
    await take('settings')
    await click('bake')
    await page.waitForSelector('#rom')
    await save('origin','race.json')
    await save('rom','race.gbc')
    assert.equal(JSON.parse(fs.readFileSync(path.join(out,'race.json'))).seconds,source.seconds)
    await click('lcd')
    await click('ack')
    await pixels('spawn')
    if(source.cinema?.flight===0){
      await click('flight')
      await pixels('flight')
      await click('sky')
      await pixels('sky')
      await click('flight')
    }
    await click('editor')
    await page.fill('#seconds','2')
    await click('bake')
    await page.waitForSelector('#rom')
    await click('lcd')
    await click('ack')
    await page.waitForFunction(()=>document.querySelector('#raceTime').textContent.includes('1 second left'))
    await take('hurry')
    await page.waitForFunction(()=>document.querySelector('#radioLabel').textContent==='TIME UP')
    await take('time-up')
    await page.keyboard.press('ArrowUp')
    assert.equal(await page.textContent('#raceTime'),'Time up')
    await click('ack')
    assert.match(await page.textContent('#raceTime'),/Time limit/)
    await take('retry')
    assert.deepEqual(errors,[])
    console.log('PASS',source.title)
  }finally{await browser.close()}
}
run(...process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1})
