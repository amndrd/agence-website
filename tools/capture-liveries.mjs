// Captures every livery under every lighting look from the lab page, then
// assembles one comparison sheet per look (needs ffmpeg).
// Usage: node tools/capture-liveries.mjs [--base http://localhost:5173] [--dist medium] [--looks a,b] [--liveries a,b]
import { chromium } from 'playwright-core';
import { mkdirSync, existsSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';

const arg = (name, def) => {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 ? process.argv[i + 1] : def;
};
const BASE = arg('base', 'http://localhost:5173');
const DIST = arg('dist', 'medium');
const W = Number(arg('w', 1280)), H = Number(arg('h', 800));
const OUT = 'captures/liveries';
const RAW = 'captures/raw';
mkdirSync(OUT, { recursive: true });
mkdirSync(RAW, { recursive: true });

const browser = await chromium.launch({
  channel: 'chrome',
  headless: true,
  args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=metal'],
});
const page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1 });
page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.log(`[page ${m.type()}]`, m.text()); });
page.on('pageerror', (e) => console.log('[page error]', e.message));

await page.goto(`${BASE}/lab/liveries.html?capture=1`);
await page.waitForFunction(() => window.__ready === true, null, { timeout: 90_000 });

const { looks, liveries } = await page.evaluate(async () => {
  const [{ LOOKS }, { LIVERIES }] = await Promise.all([import('/src/world/looks.js'), import('/src/jet/liveries.js')]);
  return { looks: Object.keys(LOOKS), liveries: Object.keys(LIVERIES) };
});
const lookList = arg('looks', looks.join(',')).split(',');
const liveryList = arg('liveries', liveries.join(',')).split(',');

for (const look of lookList) {
  const files = [];
  for (const livery of liveryList) {
    await page.evaluate((s) => window.__setState(s), { look, livery, dist: DIST });
    const file = join(RAW, `${look}_${livery}_${DIST}.png`);
    await page.screenshot({ path: file });
    files.push(file);
    console.log('captured', file);
  }
  // 3 x 2 contact sheet per look
  if (files.length === 6) {
    const sheet = join(OUT, `${look}_${DIST}.jpg`);
    const inputs = files.flatMap((f) => ['-i', f]);
    const scale = files.map((_, i) => `[${i}]scale=960:-1[s${i}]`).join(';');
    const layout = '0_0|w0_0|w0+w1_0|0_h0|w0_h0|w0+w1_h0';
    execFileSync('ffmpeg', ['-loglevel', 'error', '-y', ...inputs, '-filter_complex',
      `${scale};${files.map((_, i) => `[s${i}]`).join('')}xstack=inputs=6:layout=${layout}`, '-q:v', '3', sheet]);
    console.log('sheet', sheet);
  }
}
await browser.close();
if (!existsSync(OUT)) process.exit(1);
