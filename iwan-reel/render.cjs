// Renders index.html frame-by-frame with headless Chromium and encodes with ffmpeg.
//   node render.cjs stills 0,1.5,4.5        -> out/stills/still-<t>.png (quick layout check)
//   node render.cjs frames [workers]         -> frames into $FRAMES_DIR (default ./frames), plus out/cues.json
//   node render.cjs cover 1.6                -> out/cover.jpg
//   node render.cjs cues                     -> out/cues.json (sound-effect cue times for audio.py)
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const OUT = path.join(ROOT, 'out');
const URL = 'file://' + path.join(ROOT, 'index.html') + '?render=1';

// Optional voiceover time warp (sync.py): output time -> animation time.
function loadWarp(dur) {
  const p = path.join(OUT, 'warp.json');
  if (!fs.existsSync(p)) return { dur, toAnim: T => T };
  const w = JSON.parse(fs.readFileSync(p, 'utf8'));
  const A = w.anchors;
  const toAnim = T => {
    if (T >= A[A.length - 1][1]) return A[A.length - 1][0] + (T - A[A.length - 1][1]);
    for (let i = 1; i < A.length; i++) if (T <= A[i][1]) {
      const [t0, v0] = A[i - 1], [t1, v1] = A[i];
      return t0 + (t1 - t0) * (T - v0) / (v1 - v0);
    }
  };
  return { dur: w.dur, toAnim };
}

async function openPage(browser) {
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  page.on('pageerror', e => console.error('PAGE ERROR:', e.message));
  page.on('console', m => { if ((m.type() === 'error' || m.type() === 'warning') && !m.text().includes('GL Driver Message') && !m.text().includes('ERR_FILE_NOT_FOUND')) console.error('console:', m.text()); });
  await page.goto(URL);
  await page.waitForFunction(() => window.READY === true, null, { timeout: 60000 });
  return page;
}

async function main() {
  const [mode = 'frames', arg] = process.argv.slice(2);
  fs.mkdirSync(OUT, { recursive: true });
  // WebGL (3D characters) runs on SwiftShader in headless Chromium
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await openPage(browser);
  const { dur, fps, cues, words } = await page.evaluate(() => ({ dur: window.DUR, fps: window.FPS, cues: window.CUES, words: window.WORDS }));

  if (mode === 'cues') {
    fs.writeFileSync(path.join(OUT, 'cues.json'), JSON.stringify({ dur, fps, cues, words }, null, 1));
    console.log(`${cues.length} cues, ${words.length} spoken words written`);
  } else if (mode === 'stills') {
    const dir = path.join(OUT, 'stills');
    fs.mkdirSync(dir, { recursive: true });
    const warp = loadWarp(dur);   // stills and cover take output (voice) time
    for (const t of (arg || '1').split(',').map(Number)) {
      await page.evaluate(([a, T]) => window.renderFrame(a, T), [warp.toAnim(t), t]);
      await page.screenshot({ path: path.join(dir, `still-${t.toFixed(2)}.png`) });
    }
  } else if (mode === 'cover') {
    const warp = loadWarp(dur), T = Number(arg || 1.6);
    await page.evaluate(([a, T]) => window.renderFrame(a, T), [warp.toAnim(T), T]);
    await page.screenshot({ path: path.join(OUT, 'cover.jpg'), type: 'jpeg', quality: 95 });
  } else {
    fs.writeFileSync(path.join(OUT, 'cues.json'), JSON.stringify({ dur, fps, cues, words }, null, 1));
    const dir = process.env.FRAMES_DIR || path.join(ROOT, 'frames');
    fs.mkdirSync(dir, { recursive: true });
    const warp = loadWarp(dur);
    const total = Math.round(warp.dur * fps);
    const workers = Number(arg || 3);
    const pages = [page];
    for (let i = 1; i < workers; i++) pages.push(await openPage(browser));
    let done = 0;
    const t0 = Date.now();
    await Promise.all(pages.map(async (p, w) => {
      for (let f = w; f < total; f += workers) {
        await p.evaluate(([a, T]) => window.renderFrame(a, T), [warp.toAnim(f / fps), f / fps]);
        await p.screenshot({ path: path.join(dir, `f${String(f).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 95 });
        if (++done % 60 === 0) console.log(`${done}/${total} frames  (${((Date.now() - t0) / 1000).toFixed(0)}s)`);
      }
    }));
    console.log(`done: ${total} frames in ${((Date.now() - t0) / 1000).toFixed(0)}s`);
  }
  await browser.close();
}
main().catch(e => { console.error(e); process.exit(1); });
