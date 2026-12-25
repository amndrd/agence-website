// One screenshot of a page once it says it is ready.
// Usage: node tools/shot.mjs <url> <out.png> [width] [height]
import { chromium } from 'playwright-core';
const [url, out, w = 1000, h = 625] = process.argv.slice(2);
const b = await chromium.launch({ channel: 'chrome', headless: true, args: ['--ignore-gpu-blocklist','--use-angle=metal'] });
const p = await b.newPage({ viewport: { width: Number(w), height: Number(h) } });
p.on('pageerror', (e) => console.log('[page error]', e.message));
await p.goto(url); await p.waitForFunction(() => window.__ready === true, null, { timeout: 90000 });
await p.waitForTimeout(300); await p.screenshot({ path: out }); await b.close();
