// Optional Playwright regression for the bundled islands.
// python3 start.py sound -o <folder>
// node tests/sound_editor.cjs <folder>/Sound.html [chrome|webkit|chromium]
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const engine = process.argv[3] || "chromium";
const { chromium, webkit } = require("playwright");

async function check() {
  const browser = await (engine === "webkit" ? webkit : chromium)
    .launch(engine === "chrome" ? { channel: "chrome" } : {});
  try {
    const page = await browser.newPage({
      offline: true, viewport: { width: engine === "webkit" ? 375 : 1280, height: 812 }
    });
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const click = id => page.click("#" + id);
    const read = () => page.evaluate(() => files.map(f => f.data));
    await page.goto(pathToFileURL(process.argv[2]).href);
    const initial = await read();
    assert.equal(initial.length, 15);
    await click("themeOpen");
    assert(await page.evaluate(() => {
      const panel = document.querySelector("#suite");
      return panel.scrollWidth <= panel.clientWidth && document.documentElement.scrollWidth <= innerWidth;
    }));
    const protectedTracks = await page.evaluate(() =>
      [...document.querySelectorAll("#choices input")].map(box => !box.checked)
    );
    assert(protectedTracks.some(Boolean) && protectedTracks.some(v => !v));
    await click("idea");
    await click("applyTheme");
    const partial = await read();
    for (const [i, protectedTrack] of protectedTracks.entries()) {
      if (protectedTrack) assert.deepEqual(partial[i], initial[i]);
      else assert.notDeepEqual(partial[i], initial[i]);
    }
    await click("themeUndo");
    assert.deepEqual(await read(), initial);

    await click("themeOpen");
    for (const [i, note] of ["1", "3", "6"].entries()) await page.selectOption("#call" + i, note);
    await click("includeAll");
    await click("nextTake");
    await click("themePlay");
    await page.waitForFunction(() => ac?.state === "running" && document.querySelector("#shape .active"));
    await click("before");
    await page.waitForSelector("#shape .active");
    await click("themePlay");
    await click("applyTheme");
    const all = await read();
    for (const [i, { music, ...rest }] of all.entries()) {
      const { music: old, ...before } = initial[i];
      assert.deepEqual(rest, before);
      const notes = music.notes.split(" ");
      assert.equal(notes.length, 64);
      assert.deepEqual(notes.filter(n => n !== "-").slice(0, 3), music.cues.clear.split(" ").slice(0, 3));
    }
    const download = page.waitForEvent("download");
    await click("saveMaps");
    const zip = await download;
    assert.equal(zip.suggestedFilename(), "maps.zip");
    assert.equal(await zip.failure(), null);
    const edited = Number(await page.inputValue("#track"));
    await page.selectOption("#tone", "reed");
    const manual = await read();
    await click("themeUndo");
    assert.notDeepEqual(manual[edited], all[edited]);
    assert.deepEqual(await read(), initial.map((t, i) => i === edited ? manual[i] : t));
    assert.deepEqual(errors, []);
    console.log(engine, "offline theme editor passed");
  } finally {
    await browser.close();
  }
}
check().catch(error => { console.error(error); process.exitCode = 1; });
