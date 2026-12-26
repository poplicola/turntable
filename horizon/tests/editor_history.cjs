// Offline regression for restored form fields disagreeing with the exported game.
// node tests/editor_history.cjs Field [chrome|chromium|webkit]
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {chromium, webkit} = require('playwright');

async function run([folder, engine='chrome']){
  const browser = await (engine==='webkit' ? webkit : chromium)
    .launch(engine==='chrome' ? {channel:'chrome'} : {});
  const errors=[];
  try {
    const home=pathToFileURL(path.join(folder,'Start Here.html')).href;
    for(const blocked of [false,true]){
      const page=await browser.newPage({offline:true,acceptDownloads:true});
      page.on('pageerror',e=>errors.push(e.message));
      page.setDefaultTimeout(12000);
      if(blocked)await page.addInitScript(()=>{
        History.prototype.replaceState=()=>{throw new DOMException('Blocked','SecurityError')};
      });
      const settle=()=>page.evaluate(()=>new Promise(resolve=>
        requestAnimationFrame(()=>requestAnimationFrame(()=>resolve()))));
      const download=async()=>{
        const [file]=await Promise.all([page.waitForEvent('download'),
          page.getByRole('button',{name:'Save JSON',exact:true}).click()]);
        return JSON.parse(fs.readFileSync(await file.path(),'utf8'));
      };
      const roundTrip=async()=>{
        const url=page.url();
        await page.goBack();
        await page.waitForURL(home);
        await page.goForward();
        await page.waitForURL(url);
        await settle();
      };
      const field=async(id,text)=>{
        const control=page.locator('input#'+id);
        await control.fill(text);
        await control.press('Tab');
      };
      const flight=async()=>{
        await page.waitForFunction(()=>document.getElementById('stats').innerText.startsWith('Approaching ring'));
        return page.evaluate(()=>{
          const get=id=>document.getElementById(id);
          return {
            pace:get('pace').value,title:get('name').value,route:get('route').selectedIndex,label:get('label').value,
            ring:get('heading').textContent,x:get('x').value,caption:get('xVal').textContent,
            picture:get('native').toDataURL(),landscape:!get('landTools').hidden
          };
        });
      };
      const race=()=>page.evaluate(()=>{
        const get=id=>document.getElementById(id);
        return {
          throttle:get('throttle').value,course:document.querySelector('#tabs [aria-pressed=true]').textContent,
          selected:get('selected').textContent,name:get('name').value,need:get('need').value,
          from:get('entry').value,exit:get('exit').value,picture:get('screen').toDataURL()
        };
      });
      for(const name of ['Flight School','Atlas Studio','Water Race']){
        await page.goto(home);
        await page.getByRole('link',{name:name+' ↗',exact:true}).click();
        await settle();
        const isRace=name==='Water Race',view=isRace?race:flight;
        const initial=await view(),stock=await download();
        if(isRace){
          await page.locator('#tabs button').nth(2).click();
          await page.locator('#course button').nth(2).click();
          await field('name','NIGHT FEVER');
          await field('need','4');
          await page.locator('#exit').press('End');
          await page.locator('#lane button').nth(4).click();
          await page.locator('#throttle').selectOption('boost');
        }else{
          await page.locator('#route').selectOption({index:1});
          await field('name','NIGHT FEVER');
          await field('label','SLALOM');
          await page.locator('#rings button').nth(1).click();
          await page.locator('#x').press('End');
          await page.locator('#pace').selectOption('fast');
          if(name==='Atlas Studio'){
            await page.locator('#worldTab').click();
            await page.locator('#ridgeWorld').click({position:{x:100,y:10}});
          }
        }
        const edited=await view(),project=await download();
        assert.notDeepEqual(project,stock);
        assert.notEqual(edited.picture,initial.picture);
        if(isRace){
          assert.equal(project[2].name,'NIGHT FEVER');
          assert.equal(project[2].need,4);
        }else{
          assert.equal(project.title,'NIGHT FEVER');
          assert.equal(project.routes[1].name,'SLALOM');
          assert.equal(project.routes[1].gates[1].x,44);
        }
        await roundTrip();
        const expected=blocked?initial:edited;
        assert.deepEqual(await view(),expected,name+' fields and preview after navigation');
        assert.deepEqual(await download(),blocked?stock:project,name+' JSON after navigation');
        if(!blocked){
          await Promise.all([page.waitForEvent('load'),page.reload()]);
          await settle();
          assert.deepEqual(await view(),edited,name+' after reload');
          assert.deepEqual(await download(),project,name+' JSON after reload');
        }
        console.log(engine,name,blocked?'storage blocked':'history preserved','OK');
      }
      await page.context().close();
    }
    assert.deepEqual(errors,[]);
  }finally{await browser.close()}
}
run(process.argv.slice(2)).catch(e=>{console.error(e);process.exitCode=1});
