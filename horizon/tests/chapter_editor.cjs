// Optional Playwright check for an audible flight or dungeon.
// Pass the --record editor, the mix page and the matching offline builder.
// node tests/chapter_editor.cjs Sound.html Listen.html Lantern.html [chrome|webkit|chromium]
const assert = require("node:assert/strict");
const fs = require("node:fs");
const { pathToFileURL } = require("node:url");
const { chromium, webkit } = require("playwright");

async function run([studio, mix, builder, engine = "chromium"]) {
  const browser = await (engine === "webkit" ? webkit : chromium)
    .launch(engine === "chrome" ? { channel: "chrome" } : {});
  try {
    const page = await browser.newPage({
      offline: true, viewport: { width: engine === "webkit" ? 375 : 1280, height: 812 }
    });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const load = async file => {
      await page.goto(pathToFileURL(file).href);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    };
    const save = async id => {
      const download = page.waitForEvent("download");
      await page.click("#" + id);
      return fs.readFileSync(await (await download).path());
    };

    await load(studio);
    const { mode, first, source } = await page.evaluate(() => ({
      mode: tracks[0].mode,
      first: tracks.findIndex(t => t.original[0] === 3),
      source: files[0].data
    }));
    assert(first >= 0, "Use a project with a track that has both music and effects enabled");
    const flight = mode === "flightway", key = flight ? "routes" : "nights";
    await page.selectOption("#track", String(first));
    await page.selectOption("#clip", "hurt");
    await page.waitForFunction(() => $("player").readyState >= 1);
    assert.equal(await page.evaluate(() => $("player").duration), 1.3);
    assert(await page.locator("#chip").isVisible());
    await page.evaluate(async () => {
      await $("player").play();
      $("player").pause();
      $("player").currentTime = .1;
    });
    await page.waitForFunction(() => !$("player").seeking);
    assert(await page.evaluate(() => {
      const bits = parseInt(current().apu.hurt[Math.floor($("player").currentTime * 60)], 16);
      return [...$("chip").querySelectorAll("span")].every((lamp, i) =>
        lamp.dataset.on === String(Boolean(bits & (1 << i))));
    }));
    assert.deepEqual(JSON.parse(await save("save")), source);

    await page.selectOption("#song", "effects");
    assert(!await page.isVisible("#bars"));
    assert(await page.isVisible("#cues"));
    assert(await page.isEnabled("#pickupPlay"));
    await page.selectOption("#song", "off");
    assert(!await page.isVisible("#cues"));
    await page.click("#undo");
    await page.click("#undo");
    assert(await page.isVisible("#bars"));
    assert.deepEqual(await page.evaluate(() => files[0].data), source);

    await page.click("#themeOpen");
    await page.click("#includeAll");
    await page.click("#idea");
    await page.selectOption("#themePart", flight ? "rush" : "duel");
    await page.click("#themePlay");
    await page.waitForFunction(() => ac?.state === "running");
    await page.click("#applyTheme");
    const music = await page.evaluate(() => tracks.map(t => [...compile({ music: t.setting }, t)]));
    const download = await save("save");
    const after = JSON.parse(download);
    assert.notDeepEqual(after[key][first].music, source[key][first].music);
    const strip = obj => obj[key].map(({ music, ...rest }) => rest);
    assert.deepEqual(strip(after), strip(source));
    assert((await page.textContent("#command")).includes(mode + "-build"));
    await page.click("#themeUndo");
    assert.deepEqual(await page.evaluate(() => files[0].data), source);

    await load(mix);
    await page.selectOption("#choose", String(first));
    await page.click("#play");
    await page.waitForFunction(() => $("song").currentTime > .08);
    await page.click('[data-mix="effects"]');
    await page.waitForFunction(() => !$("song").paused && $("song").currentTime > .15);
    assert(await page.locator("#chip").isVisible());
    await page.click("#retry");
    await page.selectOption("#filter", flight ? "miss" : "blocked");
    await page.click("#list button:first-child");
    await page.waitForFunction(() => !$("song").seeking && $("song").currentTime > .1);

    await load(builder);
    await page.waitForSelector(flight ? "#loadProject:enabled" : "#open:enabled");
    await page.setInputFiles(flight ? "#import" : "#file", {
      name: mode + ".json", mimeType: "application/json", buffer: download
    });
    await page.waitForFunction(id => document.getElementById(id).textContent.includes("Project opened"),
      flight ? "message" : "feedback");
    assert.deepEqual(JSON.parse(await save(flight ? "saveProject" : "project")), after);
    const rom = await save(flight ? "export" : "save");
    assert.equal(rom[0x4010], music.length);
    music.forEach((notes, i) => {
      const at = (flight ? 0x4180 : 0x4380) + i * 256;
      assert.deepEqual([...rom.subarray(at, at + 128)], notes);
    });
    assert.deepEqual(errors, []);
    console.log(engine, mode, "offline round trip OK");
  } finally {
    await browser.close();
  }
}
run(process.argv.slice(2)).catch(e => { console.error(e); process.exitCode = 1; });
