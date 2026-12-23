// Optional browser smoke test. Install Playwright and its Chromium build.
// node tests/inspector.cjs build/inspector.html [more/inspector.html ...]
// Set TURNTABLE_BROWSER=chrome to use an installed Chrome instead.
const {chromium} = require('playwright')
const {pathToFileURL} = require('node:url')
const {existsSync,readFileSync} = require('node:fs')
const assert = require('node:assert/strict')

async function test(browser, file) {
  const p = await browser.newPage({acceptDownloads:true})
  const errors = []
  p.setDefaultTimeout(6000)
  p.on('pageerror', e => errors.push(e.message))
  p.on('request', r => {
    if (/^https?:/.test(r.url())) errors.push('External request ' + r.url())
  })
  const click = selector => p.locator(selector).click()
  async function download(selector) {
    const [entry] = await Promise.all([p.waitForEvent('download'), click(selector)])
    return readFileSync(await entry.path())
  }
  const upload = text => p.setInputFiles('#import', {
    name:'local.json', mimeType:'application/json', buffer:Buffer.from(text)
  })
  try {
    await p.goto(pathToFileURL(file).href)
    await p.waitForSelector('#loading', {state:'hidden'})
    const source = JSON.parse(await download('#origin'))
    assert.equal(await p.textContent('#title'), source.title)
    if(source.art){
      const rom = require('node:path').join(require('node:path').dirname(file),'game.gbc')
      if(existsSync(rom)){
        assert(await p.isVisible('#rom'), 'Custom art incorrectly marked the document as edited')
        assert(readFileSync(rom).equals(await download('#rom')), 'Custom sprites lost in browser ROM')
      }
    }
    await click('#prev')
    assert.equal(Number(await p.inputValue('#dial')), source.views - 1)
    await click('#next')
    await click('#play')
    await p.waitForFunction(() => Number(document.querySelector('#dial').value)>0)
    await click('#play')
    await click('#lcd')
    const png = await download('#snapshot')
    assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [160,144])
    await click('#reset')
    await p.evaluate(()=>{
      window.visits=[position]
      const originalStep=step
      step=i=>{originalStep(i);window.visits.push(position)}
    })
    await click('#tour')
    await p.waitForFunction(() => document.querySelector('#mission').textContent==='Route complete!',
      null,{timeout:240000})

    const guide = require('node:path').join(require('node:path').dirname(file),'guide.json')
    if (existsSync(guide)) assert.deepEqual(await p.evaluate(()=>window.visits),JSON.parse(readFileSync(guide)))
    for (const width of [1280,390,320]) {
      await p.setViewportSize({width,height:850})
      for (const tab of ['#camera','#editor']) {
        await click(tab)
        assert(await p.evaluate(() => document.documentElement.scrollWidth<=innerWidth))
      }
    }
    await p.getByRole('button',{name:'Water',exact:true}).click()
    await p.focus('#grid')
    await p.keyboard.press('Space') // start cell
    assert(await p.isDisabled('#export'))
    await click('#undo')
    assert(await p.isEnabled('#export'))
    await click('#redo')
    assert(await p.isDisabled('#export'))
    await click('#undo')
    await p.fill('#name','new world')
    await p.selectOption('#views','64')
    await p.selectOption('#auto_walk','false')
    const changed = JSON.parse(await download('#export'))
    assert.deepEqual(changed,{...source,title:'NEW WORLD',views:64,auto_walk:false})
    await upload('{"title":"TWICE",'+JSON.stringify(changed).slice(1))
    await p.waitForSelector('#problems:not(:empty)')
    assert.match(await p.textContent('#problems'), /uplicate/)
    await upload(JSON.stringify(source))
    await p.waitForSelector('#import-status:not(:empty)')
    assert.deepEqual(JSON.parse(await download('#export')), source)
    assert.deepEqual(errors, [])
    console.log('PASS',source.title,'rotation, route, crop, mobile, edit, undo and JSON round trip')
  } finally {
    await p.close()
  }
}

async function main(files) {
  assert(files.length,'Pass the path to at least one inspector.html')
  const browser = await chromium.launch({channel:process.env.TURNTABLE_BROWSER})
  try {
    await Promise.all(files.map(file => test(browser,file)))
  } finally {
    await browser.close()
  }
}
main(process.argv.slice(2)).catch(error => {console.error(error); process.exitCode=1})
