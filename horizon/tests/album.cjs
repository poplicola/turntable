// node tests/album.cjs "/path/to/Field Kit" /new/results [chrome|webkit]
const fs = require('node:fs');
const {join} = require('node:path');
const {pathToFileURL} = require('node:url');
const assert = require('node:assert/strict');
const {chromium, webkit} = require('playwright');
const [kit, output, engine='chrome'] = process.argv.slice(2);

async function test(){
    fs.mkdirSync(output);
    const browser=await (engine==='webkit'?webkit:chromium).launch(engine==='chrome'?{channel:engine}:{});
    try {
        const p=await browser.newPage({offline:true, viewport:{width:engine==='webkit'?375:1240,height:850}});
        p.setDefaultTimeout(5000);
        const errors=[];
        p.on('pageerror',err=>errors.push(err.message));
        await p.goto(pathToFileURL(join(kit,'Music','Sound.html')).href);
        const cards=p.locator('main a');
        const names=await cards.locator('b').allTextContents();
        assert.equal(names.length,10);
        assert(await p.evaluate(()=>[...document.images].every(i=>i.naturalWidth===160)));
        await p.screenshot({path:join(output,'All.png'),fullPage:true});
        for(const [i,name] of names.entries()){
            await cards.nth(i).click();
            await p.waitForSelector('#musicOnly');
            assert.equal(await p.innerText('#sampleName'),name);
            assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
            await p.click('#musicOnly');
            assert.match(await p.innerText('#where'), /Change a note/);
            const lead=(await p.innerText('#summary')).startsWith('Flute')?'reed':'flute';
            await p.selectOption('#tone',lead);
            await p.click('#play');
            await p.waitForFunction(()=>document.getElementById('play').textContent==='Stop');
            await p.click('#play');
            const event=p.waitForEvent('download');
            await p.click('#musicOnly');
            const d=await event;
            const file=join(output,d.suggestedFilename());
            await d.saveAs(file);
            const score=JSON.parse(fs.readFileSync(file,'utf8'));
            assert.equal(score.format,'Turntable Score 1');
            assert.equal(score.changes.length,1);
            assert.equal(score.changes[0].music.tone,lead);
            assert((await p.innerText('#command')).includes(d.suggestedFilename()));
            await p.screenshot({path:join(output,name+'.png')});
            console.log(name,lead);
            await p.click('#albumLink');
            await p.waitForSelector('main a');
        }
        assert.deepEqual(errors,[]);
    } finally {await browser.close()}
}
test().catch(e=>{console.error(e);process.exitCode=1});
