// Captures stills and/or a video of the hero film, frame-exact (the film is time-driven).
// Usage:
//   node tools/capture-film.mjs --name plan1 --stills 0.5,3,6,8.5
//   node tools/capture-film.mjs --name plan1 --video 0,9 --fps 30
//   options: --base http://localhost:5173  --w 1600 --h 900  --dpr 2  --query "&notitle"
import { chromium } from 'playwright-core';
import { mkdirSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

const arg = (name, def) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : def;
};
const BASE = arg('base', 'http://localhost:5173');
const NAME = arg('name', 'film');
const W = Number(arg('w', 1600)), H = Number(arg('h', 900));
const QUERY = arg('query', '');
const DPR = Number(arg('dpr', 1));
const OUT = join('captures', NAME);
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--ignore-gpu-blocklist', '--use-angle=metal'] });
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: DPR });
page.on('pageerror', (e) => console.log('[page error]', e.message));
page.on('console', (m) => { if (m.type() === 'error') console.log('[console]', m.text()); });
await page.goto(`${BASE}/?capture&dpr=${DPR}${QUERY}`);
await page.waitForFunction(() => window.__ready === true, null, { timeout: 90_000 });

const tag = `${W}x${H}${DPR !== 1 ? '@' + DPR : ''}`;
const stills = arg('stills', '');
if (stills) {
  for (const t of stills.split(',').map(Number)) {
    await page.evaluate((x) => window.__seek(x), t);
    const file = join(OUT, `${NAME}_${tag}_t${t.toFixed(2)}.png`);
    await page.screenshot({ path: file });
    console.log('still', file);
  }
}

const video = arg('video', '');
if (video) {
  const [t0, t1] = video.split(',').map(Number);
  const fps = Number(arg('fps', 30));
  const dir = join('captures', 'raw', `${NAME}_frames`);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(dir, { recursive: true });
  const n = Math.round((t1 - t0) * fps);
  for (let i = 0; i < n; i++) {
    await page.evaluate((x) => window.__seek(x), t0 + i / fps);
    await page.screenshot({ path: join(dir, `f${String(i).padStart(5, '0')}.png`) });
  }
  const file = join(OUT, `${NAME}_${tag}.mp4`);
  execFileSync('ffmpeg', ['-loglevel', 'error', '-y', '-framerate', String(fps), '-i', join(dir, 'f%05d.png'),
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'slow', '-movflags', '+faststart', file]);
  console.log('video', file, `${n} frames`);
}
await browser.close();
