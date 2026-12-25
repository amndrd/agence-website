"""
Shoots the stock (tools/blender/stock_shots.py) as stills: for each shot a coarse wave simulation (CPU), then
three frames rendered in Blender (GPU): early, the key moment (the pass for a fixed camera, else the middle)
and late. Simulations run one shot ahead of the renders. Then one contact sheet per reel, with the labels.
  python3 tools/blender/stock_run.py [--only s01,s02] [--reel 1|2]
"""
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import film_data as FD  # noqa: E402
import stock_shots as ST  # noqa: E402

BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'
PY = '/Applications/Blender.app/Contents/Resources/4.5/python/bin/python3.11'
LOG = '/private/tmp/claude-501/s/558647365839/scratchpad/stock'
os.makedirs(LOG, exist_ok=True)
argv = sys.argv[1:]
only = set(argv[argv.index('--only') + 1].split(',')) if '--only' in argv else None
reel = int(argv[argv.index('--reel') + 1]) if '--reel' in argv else None
SHOTS = [s for s in ST.STOCK if (only is None or s['name'].split('_')[0] in only or s['name'] in only)]
REEL1 = [s['name'] for s in ST.STOCK[:13]]
if reel:
    SHOTS = [s for s in SHOTS if (s['name'] in REEL1) == (reel == 1)]


def stills(s):
    d = s['t1'] - s['t0']
    key = s['cam'].get('tref', 0.5 * (s['t0'] + s['t1'])) if s['cam']['type'] == 'fixed' else 0.5 * (s['t0'] + s['t1'])
    key = min(s['t1'] - 0.2 * d, max(s['t0'] + 0.2 * d, key))
    return [FD.frame_of(t) for t in (s['t0'] + 0.12 * d, key, s['t1'] - 0.12 * d)]


ready = {}


def simulate():
    for s in SHOTS:
        out = os.path.join(ROOT, 'assets-src/sim', s['name'])
        if not os.path.exists(os.path.join(out, 'domain.json')):
            t = time.time()
            with open(os.path.join(LOG, f"sim_{s['name']}.log"), 'w') as fh:
                subprocess.run([PY, os.path.join(HERE, 'wake_sim.py'), '--shot', s['name']], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
            print(f"[stock] simulated {s['name']} in {time.time() - t:.0f} s", flush=True)
        ready[s['name']] = True


th = threading.Thread(target=simulate)
th.start()
for s in SHOTS:
    while not ready.get(s['name']):
        time.sleep(2)
    out = os.path.join(ROOT, 'captures/raw/stock', s['name'])
    fr = stills(s)
    if all(os.path.exists(os.path.join(out, f'f{f:04d}.png')) for f in fr):
        continue
    t = time.time()
    with open(os.path.join(LOG, f"render_{s['name']}.log"), 'w') as fh:
        subprocess.run([BLENDER, '-b', '-Y', '--factory-startup', '--python', os.path.join(HERE, 'film_scene.py'), '--',
                        '--shot', s['name'], '--quality', 'previs', '--res', '960x540', '--samples', '16',
                        '--list', ','.join(str(f) for f in fr), '--out', os.path.relpath(out, ROOT)],
                       cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
    print(f"[stock] rendered {s['name']} frames {fr} in {time.time() - t:.0f} s", flush=True)
th.join()

# ------------------------------------------------------------------ contact sheets, one per reel
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
for r, names in ((1, REEL1), (2, [s['name'] for s in ST.STOCK[13:]])):
    shots = [s for s in ST.STOCK if s['name'] in names]
    if not all(all(os.path.exists(os.path.join(ROOT, 'captures/raw/stock', s['name'], f'f{f:04d}.png')) for f in stills(s))
               for s in shots):
        continue
    rows = []
    for s in shots:
        num = s['name'].split('_')[0][1:]
        imgs = ''.join(f'<img src="file://{ROOT}/captures/raw/stock/{s["name"]}/f{f:04d}.png">' for f in stills(s))
        rows.append(f'<div class="row"><div class="cap"><b>{int(num)}</b> {s["label"]}<span> · figure {s["figure"]}, '
                    f'{s["t1"] - s["t0"]:.1f} s, {s["cam"]["lens"]:.0f} mm</span></div><div class="imgs">{imgs}</div></div>')
    title = 'Bobine 1 — depuis l\'eau, et plans larges' if r == 1 else 'Bobine 2 — en vol, au plus près'
    html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0b1118;color:#e9e4da;font-family:-apple-system,Helvetica,Arial,sans-serif;padding:28px 30px}}
h1{{font-size:34px;margin:0 0 22px}} .row{{margin-bottom:22px}} .cap{{font-size:22px;margin-bottom:8px}}
.cap b{{display:inline-block;background:#e9d27a;color:#0b1118;border-radius:14px;padding:1px 10px;margin-right:8px}}
.cap span{{color:#8d97a3;font-size:18px}} .imgs{{display:flex;gap:6px}} img{{width:480px;height:270px;border-radius:4px}}
</style></head><body><h1>{title}</h1>{''.join(rows)}</body></html>'''
    page = os.path.join(ROOT, f'captures/blender/stock/bobine_{r}.html')
    os.makedirs(os.path.dirname(page), exist_ok=True)
    open(page, 'w').write(html)
    height = 100 + len(shots) * 330
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
                    f'--user-data-dir={LOG}/chrome', f'--window-size=1560,{height}',
                    f'--screenshot={ROOT}/captures/blender/stock/bobine_{r}.png', f'file://{page}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f'[stock] sheet captures/blender/stock/bobine_{r}.png', flush=True)
