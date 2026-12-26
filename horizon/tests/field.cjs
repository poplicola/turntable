/* Optional end-to-end check. Run from the source directory:
   node tests/field.cjs /path/to/Field /new/results [chrome|chromium|webkit]
   Playwright and your chosen browser must already be installed. */
const {chromium, webkit} = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL, fileURLToPath} = require('node:url');
const assert = require('node:assert/strict');
const {createHash} = require('node:crypto');

async function check(root, results, browserName) {
    const browser = await (browserName === 'webkit' ? webkit : chromium).launch(
        browserName === 'chrome' ? {channel: 'chrome'} : {}
    );
    const errors = [], report = [];
    try {
        const mobile = browserName === 'webkit';
        const context = await browser.newContext({
            offline: true, hasTouch: mobile,
            viewport: mobile ? {width: 375, height: 744} : {width: 1180, height: 880}
        });
        context.on('request', r => {
            if (/^https?:/i.test(r.url())) errors.push('External request during offline test');
        });
        const p = await context.newPage();
        p.setDefaultTimeout(30000);
        p.on('pageerror', e => errors.push(e.message));
        const capture = name => p.screenshot({path: path.join(results, name + '.png')});
        const handheld = p.locator('#turntablePlayer');
        const node = id => handheld.locator('#' + id);
        const value = async () => Number(await node('timeline').inputValue());
        const frame = () => node('screen').evaluate(c => c.toDataURL());
        async function ready() {
            await node('screen').waitFor();
            await node('veil').waitFor({state: 'hidden'});
        }
        async function play(file) {
            await p.goto(pathToFileURL(file).href);
            await p.click('#watchDemo');
            await ready();
        }
        async function seek(n) {
            await node('timeline').evaluate((el, n) => {
                el.value = n;
                el.dispatchEvent(new Event('change'));
            }, n);
            await ready();
            assert.equal(await value(), n);
        }
        async function download(button, name) {
            const dest = path.join(results, name);
            const event = p.waitForEvent('download');
            await button.click();
            await (await event).saveAs(dest);
            return dest;
        }
        // Selecting a chart neighbor must never drag the previous ring onto it.
        for (const editor of ['Flight School', 'Atlas Studio']) {
            await p.goto(pathToFileURL(path.join(root, 'Tools', editor + '.html')).href);
            if (editor === 'Flight School') await p.selectOption('#route', {index: 1});
            const chart = p.locator('#plan');
            const read = async () => [Number(await p.inputValue('#x')), Number(await p.inputValue('#height'))];
            const ring = i => p.locator('#rings button').nth(i);
            const first = await read();
            await ring(1).click();
            const second = await read();
            await ring(0).click();
            await chart.scrollIntoViewIfNeeded();
            const {x, y, width, height} = await chart.boundingBox();
            const xy = ([u, v]) => [x + width * (396 + u * 7) / 792, y + height * (180 - (v - 28) * 8) / 360];
            const tap = (...pos) => mobile ? p.touchscreen.tap(...pos) : p.mouse.click(...pos);
            await tap(...xy(second));
            assert.equal(await ring(1).getAttribute('aria-pressed'), 'true');
            assert.deepEqual(await read(), second);
            assert(await p.isDisabled('#undo'));
            await tap(...xy(first));
            assert.deepEqual(await read(), first);
            const from = xy(second);
            const to = [second[0] > 0 ? -26 : 26, 30];
            // Grab slightly off centre. Undo must restore the whole drag in one click.
            const offset = width * 10 / 792;
            await p.mouse.move(from[0] + offset, from[1]);
            await p.mouse.down();
            await p.mouse.move(xy(to)[0] + offset, xy(to)[1], {steps: 6});
            await p.mouse.up();
            assert.deepEqual(await read(), to);
            const saved = await download(p.locator('#saveProject'), editor + '.json');
            await p.click('#undo');
            assert.deepEqual(await read(), second);
            assert(await p.isDisabled('#undo'));
            await p.locator('#import').setInputFiles(saved);
            await p.waitForFunction(() => document.getElementById('message').textContent.includes('Project opened'));
            if (editor === 'Flight School') await p.selectOption('#route', {index: 1});
            await ring(0).click();
            assert.deepEqual(await read(), first);
            await ring(1).click();
            assert.deepEqual(await read(), to);
            await chart.screenshot({path: path.join(results, editor + '.png')});
        }
        await p.goto(pathToFileURL(path.join(root, 'Tools', 'Island Studio.html')).href);
        await p.selectOption('#count', '5');
        const count = () => p.inputValue('#count');
        const current = () => p.inputValue('#isle');
        const lastIsland = await current();
        p.once('dialog', d => d.dismiss());
        await p.selectOption('#count', '2');
        assert.equal(await count(), '5');
        assert.equal(await current(), lastIsland);
        p.once('dialog', d => d.accept());
        await p.selectOption('#count', '2');
        assert.equal(await count(), '2');
        await p.click('#undo');
        assert.equal(await count(), '5');
        assert.equal(await current(), lastIsland);
        await p.click('#pixel');
        await p.click('#art');
        await p.waitForFunction(() => document.getElementById('message').textContent.includes('all 5 islands'));
        await capture('Five islands');
        await p.goto(pathToFileURL(path.join(root, 'Play', 'Flightway.html')).href);
        await p.click('#launchROM');
        await ready();
        await node('mute').click();
        assert.equal(await node('mute').innerText(), 'Sound on');
        await p.keyboard.press('Space');
        assert.equal(await node('pause').innerText(), 'Resume');
        await p.keyboard.press('Space');
        assert.equal(await node('pause').innerText(), 'Pause');
        await p.keyboard.down('Enter');
        assert.equal(await handheld.locator('[data-bit="3"]').getAttribute('aria-pressed'), 'true');
        await p.keyboard.up('Enter');
        assert.equal(await node('mute').innerText(), 'Sound on');
        await node('pause').click();
        assert.equal(await node('pause').innerText(), 'Resume');
        await p.keyboard.press('Space');
        assert.equal(await node('pause').innerText(), 'Pause');
        await node('mute').focus();
        await p.keyboard.press('Space');
        assert.equal(await node('mute').innerText(), 'Mute');
        assert.equal(await node('pause').innerText(), 'Pause');
        await p.keyboard.press('Enter');
        assert.equal(await node('mute').innerText(), 'Sound on');
        await node('close').click();
        for (const name of ['Start Here', 'Guide']) {
            await p.goto(pathToFileURL(path.join(root, name + '.html')).href);
            for (const uri of await p.locator('a, img').evaluateAll(xs => xs.map(x => x.href || x.src))) {
                assert(fs.existsSync(fileURLToPath(uri)), 'Broken link ' + uri);
            }
            assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth));
            await capture(name);
        }
        await p.goto(pathToFileURL(path.join(root, 'Start Here.html')).href);
        const examples = await p.locator('#title option').allTextContents();
        const archiveNames = fs.readdirSync(path.join(root, 'Projects')).filter(s => s.endsWith('.zip'));
        assert.deepEqual(examples.map(n => n + '.zip').sort(), archiveNames.sort());
        const prompt = p.locator('#request');
        for (const title of examples) {
            await p.selectOption('#title', {label: title});
            assert((await prompt.inputValue()).includes('Projects/' + title + '.zip'));
        }
        await prompt.fill('My edited idea');
        await p.selectOption('#title', {index: 0});
        await p.selectOption('#title', {index: examples.length - 1});
        assert.equal(await prompt.inputValue(), 'My edited idea');
        await p.click('#reset');
        assert((await prompt.inputValue()).includes('SKILL.md'));
        await p.locator('#prompt').screenshot({path: path.join(results, 'Prompt.png')});
        for (const item of fs.readdirSync(path.join(root, 'Play')).sort()) {
            if (!item.endsWith('.html')) continue;
            const name = path.basename(item, '.html');
            const file = path.join(root, 'Play', item);
            if (['Far Vale', 'Kitefall', 'Ice Harbor'].includes(name)) {
                await p.goto(pathToFileURL(file).href);
                await p.click('#watchIntro');
                await ready();
                const intro = Number(await node('timeline').getAttribute('max'));
                assert(intro > 400);
                await node('pause').click();
                await seek(300);
                const before = await frame();
                await seek(intro);
                assert.notEqual(await frame(), before);
                await node('screen').screenshot({path: path.join(results, name + '-landing.png')});
            }
            await play(file);
            const length = Number(await node('timeline').getAttribute('max'));
            assert(length > 440);
            await seek(440);
            const tapeBytes = Buffer.from(fs.readFileSync(file, 'utf8').match(/const bundled=\/\*demostart\*\/"([A-Za-z0-9+/=]+)"/)[1], 'base64');
            const checkInput = async n => {
                const held = await handheld.locator('[data-bit][aria-pressed=true]').evaluateAll(
                    buttons => buttons.reduce((bits,button) => bits | (1 << Number(button.dataset.bit)), 0)
                );
                assert.equal(held, tapeBytes[n-1], name + ' input at ' + n);
            };
            const change = tapeBytes.findIndex((mask,i) => i>265 && mask && !tapeBytes[i-1]);
            assert(change>0);
            await seek(change);
            await checkInput(change);
            await node('following').click();
            await ready();
            await checkInput(change+1);
            await seek(440);
            const pose = await frame();
            await node('previous').click();
            await ready();
            assert.equal(await value(), 439);
            await node('following').click();
            await ready();
            assert.equal(await frame(), pose);
            await node('back').click();
            await ready();
            assert.equal(await value(), 261);
            await node('pilot').click();
            await p.keyboard.down('ArrowLeft');
            await p.waitForFunction(() => Number(document.querySelector('#turntablePlayer')
                .shadowRoot.querySelector('#timeline').value) >= 282);
            await p.keyboard.up('ArrowLeft');
            await node('pause').click();
            const stopped = await value();
            assert(stopped >= 282 && stopped < length);
            const detour = await frame();
            await handheld.locator('summary').first().click();
            const tape = await download(node('writeTape'), name + '.json');
            const replay = await download(node('saveDemo'), name + ' replay.html');
            await download(node('sheet'), name + ' sheet.png');
            const sha = createHash('sha256').update(fs.readFileSync(path.join(root, 'Games', name + '.gbc'))).digest('hex');
            assert.equal(JSON.parse(fs.readFileSync(tape)).sha256, sha);
            await node('tapeFile').setInputFiles(tape);
            await p.waitForFunction(() => document.querySelector('#turntablePlayer')
                .shadowRoot.querySelector('#message').textContent.includes('saved run'));
            await seek(stopped);
            assert.equal(await frame(), detour);
            await play(replay);
            await seek(stopped);
            assert.equal(await frame(), detour);
            await play(file);
            await seek(length);
            await capture(name + ' finish');
            await seek(440);
            assert.equal(await frame(), pose);
            report.push({name, sha, length, stopped});
            console.log('Verified', name, length, 'frames');
        }
        assert.equal(report.length, examples.length);
        const remix = path.join(root, 'Remix');
        const file = path.join(remix, 'Play.html');
        await p.goto(pathToFileURL(file).href);
        const saving = p.waitForEvent('download');
        await p.click('#downloadCartridge');
        const cart = await saving;
        assert.equal(cart.suggestedFilename(), 'EMBER WOOD.gbc');
        const local = path.join(results, 'Ember Wood.gbc');
        await cart.saveAs(local);
        const rom = fs.readFileSync(path.join(remix, 'Ember Wood.gbc'));
        assert(fs.readFileSync(local).equals(rom));
        await play(file);
        assert.equal(Number(await node('timeline').getAttribute('max')), 2130);
        await node('pause').click();
        for (const tick of [1002, 1342, 1923, 2065]) {
            await seek(tick);
            await node('screen').screenshot({path: path.join(results, 'Ember-' + tick + '.png')});
        }
        const sha = createHash('sha256').update(rom).digest('hex');
        assert.equal(JSON.parse(fs.readFileSync(path.join(remix, 'Run.json'))).sha256, sha);
        report.push({name: 'Ember Wood', sha, length: 2130});
        console.log('Verified Ember Wood 2130 frames');
        assert.deepEqual(errors, []);
        fs.writeFileSync(path.join(results, 'checked.json'), JSON.stringify(report, null, 2));
    } finally {
        await browser.close();
    }
}

const [folder, output, browser = 'chromium'] = process.argv.slice(2);
if (!folder || !output || !['chromium', 'webkit', 'chrome'].includes(browser))
    throw Error('node tests/field.cjs Field Output [chromium|chrome|webkit]');
fs.mkdirSync(output);
check(path.resolve(folder), path.resolve(output), browser).catch(e => {
    console.error(e.message.slice(0, 300));
    process.exitCode = 1;
});
