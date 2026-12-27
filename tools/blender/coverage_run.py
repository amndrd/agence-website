"""
Renders the coverage (tools/blender/coverage.py): every camera over the whole flight, scene by scene, as proxies
(640x360, 6 samples, 12 frames a second), then one clip per camera and a multicam grid, mirrored (the plane flies
toward the right of the frame).

  python3 tools/blender/coverage_run.py --sims                  # the wave simulations the coverage needs, in order
  python3 tools/blender/coverage_run.py --cams c05,c20,c07     # whole flight, camera after camera, in that order
  python3 tools/blender/coverage_run.py --scenes 1[,2] [--cams c01,c14]   # render scene by scene (waits for its simulations)
  python3 tools/blender/coverage_run.py --test 145 [--sim scene1]  # one frame of every camera, as a sheet
  python3 tools/blender/coverage_run.py --encode                # clips and grid from what is rendered

Raw frames: captures/raw/couverture/<camera>/fNNNN.png (film frame numbers, every other one: odd frames)
Clips: captures/blender/film/couverture/<camera>.mp4 and multicam.mp4 (the player's time is the flight's time)
"""
import glob
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import coverage as C  # noqa: E402
import film_data as FD  # noqa: E402

BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'
PY = '/Applications/Blender.app/Contents/Resources/4.5/python/bin/python3.11'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
LOG = '/private/tmp/claude-501/s/558647365839/scratchpad/scenes'
RAW = os.path.join(ROOT, 'captures/raw/couverture')
OUT = os.path.join(ROOT, 'captures/blender/film/couverture')
argv = sys.argv[1:]


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


RES = arg('--res', '640x360')
SAMPLES = arg('--samples', '6')
STEP = 2
CAMS = arg('--cams').split(',') if arg('--cams') else [r[0] for r in C.CAMERAS]     # in the order given
os.makedirs(LOG, exist_ok=True)
os.makedirs(OUT, exist_ok=True)


def sim_dir(name):
    return os.path.join(ROOT, 'assets-src/sim', name)


def sims_needed(scene_nos):
    names = []
    for sc in scene_nos:
        for num in CAMS:
            for w in C.windows(num, sc):
                if w['sim_name'] not in names:
                    names.append(w['sim_name'])
    return names


def run_sims():
    for name in sorted(sims_needed([s[0] for s in C.scenes()]), key=lambda n: (n.endswith('_large'), n)):
        if os.path.exists(os.path.join(sim_dir(name), 'domain.json')):
            continue
        t = time.time()
        with open(os.path.join(LOG, f'sim_{name}.log'), 'w') as fh:
            subprocess.run([PY, os.path.join(HERE, 'wake_sim.py'), '--shot', name], cwd=ROOT, stdout=fh,
                           stderr=subprocess.STDOUT, check=True)
        print(f'[coverage] simulated {name} in {time.time() - t:.0f} s', flush=True)


def odd(f):
    return f if f % 2 == 1 else f + 1


def render(num, scene_no):
    ws = C.windows(num, scene_no)
    f0 = odd(FD.frame_of(ws[0]['t0']))
    f1 = FD.frame_of(ws[-1]['t1']) - 1
    last = max(range(f0, f1 + 1, STEP))
    raw = os.path.join(RAW, num)
    if os.path.exists(os.path.join(raw, f'f{last:04d}.png')):
        return
    sim = ws[0]['sim_name']
    while not os.path.exists(os.path.join(sim_dir(sim), 'domain.json')):
        time.sleep(20)
    t = time.time()
    with open(os.path.join(LOG, f'cov_{num}_sc{scene_no}.log'), 'w') as fh:
        r = subprocess.run([BLENDER, '-b', '-Y', '--factory-startup', '--python', os.path.join(HERE, 'film_scene.py'), '--',
                            '--shot', ','.join(w['name'] for w in ws), '--wake', os.path.relpath(sim_dir(sim), ROOT),
                            '--quality', 'previs', '--res', RES, '--samples', SAMPLES, '--frames', f'{f0},{f1}',
                            '--step', str(STEP), '--keep', '--out', os.path.relpath(raw, ROOT)],
                           cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
    n = len(range(f0, f1 + 1, STEP))
    print(f'[coverage] {num} scene {scene_no}: {n} frames in {time.time() - t:.0f} s (exit {r.returncode})', flush=True)


def label_overlay(w, h, cols, rows, path, nums=None):
    """The cameras' numbers over the grid (a transparent picture made by Chrome: this ffmpeg has no text)."""
    cells = ''.join(f'<div style="left:{(i % cols) * w}px;top:{(i // cols) * h}px">{num[1:]}</div>'
                    for i, num in enumerate(nums or CAMS))
    html = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>html,body{{margin:0;background:transparent}}'
            f'div{{position:absolute;margin:6px;padding:1px 7px;border-radius:9px;background:rgba(0,0,0,.55);color:#f1e7c8;'
            f'font:600 17px -apple-system,Helvetica,Arial,sans-serif}}</style></head><body>{cells}</body></html>')
    page = path.replace('.png', '.html')
    open(page, 'w').write(html)
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--default-background-color=00000000',
                    '--user-data-dir=/private/tmp/claude-501/s/558647365839/scratchpad/chrome-headless',
                    f'--window-size={cols * w},{rows * h}', f'--screenshot={path}', f'file://{page}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def encode():
    """One clip per camera (mirrored, 12 fps), then the grid of all the cameras rendered as far."""
    clips = []
    for num in CAMS:
        frames = sorted(glob.glob(os.path.join(RAW, num, 'f*.png')))
        if not frames:
            continue
        clip = os.path.join(OUT, f'{num}.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FD.FPS // STEP), '-pattern_type', 'glob', '-i',
                        os.path.join(RAW, num, 'f*.png'), '-vf', 'hflip', '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                        '-crf', '18', '-preset', 'slow', '-movflags', '+faststart', clip], check=True)
        clips.append((num, clip, len(frames)))
    if len(clips) < 2:
        return
    n = min(c[2] for c in clips)
    cols = 5 if len(clips) > 6 else (2 if len(clips) <= 4 else 3)
    rows = -(-len(clips) // cols)
    w, h = 384, 216
    overlay = os.path.join(OUT, 'multicam_labels.png')
    label_overlay(w, h, cols, rows, overlay, [c[0] for c in clips])
    inputs, scaled = [], []
    for i, (_num, clip, _n) in enumerate(clips):
        inputs += ['-i', clip]
        scaled.append(f'[{i}:v]scale={w}:{h},trim=end_frame={n},setpts=PTS-STARTPTS[v{i}]')
    while len(scaled) < cols * rows:                     # empty cells
        k = len(scaled)
        scaled.append(f'color=black:s={w}x{h}:r={FD.FPS // STEP}:d={n / (FD.FPS / STEP)}[v{k}]')
    layout = '|'.join(f'{(i % cols) * w}_{(i // cols) * h}' for i in range(cols * rows))
    graph = ';'.join(scaled) + ';' + ''.join(f'[v{i}]' for i in range(cols * rows)) + \
        f'xstack=inputs={cols * rows}:layout={layout}:fill=black[g];[g][{len(clips)}:v]overlay=0:0[o]'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-i', overlay, '-filter_complex', graph, '-map', '[o]',
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', '-preset', 'medium', '-movflags', '+faststart',
                    os.path.join(OUT, 'multicam.mp4')], check=True)
    print(f'[coverage] {len(clips)} clips, multicam {n} frames ({n / (FD.FPS / STEP):.1f} s)', flush=True)


def test(frame):
    """One frame of every camera (the simulation given for all), mirrored, as a sheet, to check the cameras."""
    t = (frame - 1) / FD.FPS
    sc = next(s[0] for s in C.scenes() if s[1] <= t < s[2])
    out = os.path.join(ROOT, 'captures/raw/couverture_test', f'f{frame:04d}')
    for num in CAMS:
        ws = C.windows(num, sc)
        sim = arg('--sim', ws[0]['sim_name'])
        if not os.path.exists(os.path.join(out, f'{num}.png')):
            subprocess.run([BLENDER, '-b', '-Y', '--factory-startup', '--python', os.path.join(HERE, 'film_scene.py'), '--',
                            '--shot', ','.join(w['name'] for w in ws), '--wake', os.path.relpath(sim_dir(sim), ROOT),
                            '--quality', 'previs', '--res', RES, '--samples', SAMPLES, '--list', str(frame),
                            '--out', os.path.relpath(os.path.join(out, num), ROOT)],
                           cwd=ROOT, stdout=open(os.path.join(LOG, f'covtest_{num}.log'), 'w'), stderr=subprocess.STDOUT)
            os.replace(os.path.join(out, num, f'f{frame:04d}.png'), os.path.join(out, f'{num}.png'))
        print(f'[coverage] test {num}', flush=True)
    cols, w, h = 5, 384, 216
    rows = -(-len(CAMS) // cols)
    overlay = os.path.join(out, 'labels.png')
    label_overlay(w, h, cols, rows, overlay)
    inputs = sum((['-i', os.path.join(out, f'{num}.png')] for num in CAMS), [])
    scaled = [f'[{i}:v]scale={w}:{h},hflip[v{i}]' for i in range(len(CAMS))]
    while len(scaled) < cols * rows:
        scaled.append(f'color=black:s={w}x{h}:d=1[v{len(scaled)}]')
    layout = '|'.join(f'{(i % cols) * w}_{(i // cols) * h}' for i in range(cols * rows))
    graph = ';'.join(scaled) + ';' + ''.join(f'[v{i}]' for i in range(cols * rows)) + \
        f'xstack=inputs={cols * rows}:layout={layout}:fill=black[g];[g][{len(CAMS)}:v]overlay=0:0'
    sheet = os.path.join(OUT, f'test_cameras_f{frame:04d}.png')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-i', overlay, '-filter_complex', graph, '-frames:v', '1', sheet],
                   check=True)
    print(f'[coverage] {os.path.relpath(sheet, ROOT)}', flush=True)


if __name__ == '__main__' and '--stills' not in argv:
    if '--sims' in argv:
        run_sims()
    elif arg('--test'):
        test(int(arg('--test')))
    elif '--encode' in argv:
        encode()
    elif arg('--scenes'):
        for sc in [int(x) for x in arg('--scenes').split(',')]:
            for num in CAMS:
                render(num, sc)
            print(f'[coverage] scene {sc} rendered', flush=True)
        encode()
    else:
        # one camera after the other, in the order given (the user's favourites first), scene by scene; a scene whose
        # simulation is not there yet is skipped for now and taken up again as soon as it is
        def done(num, sc):
            ws = C.windows(num, sc)
            f0, f1 = odd(FD.frame_of(ws[0]['t0'])), FD.frame_of(ws[-1]['t1']) - 1
            return os.path.exists(os.path.join(RAW, num, f'f{max(range(f0, f1 + 1, STEP)):04d}.png'))

        jobs = [(num, sc) for num in CAMS for sc, _a, _b in C.scenes()]
        while True:
            todo = [j for j in jobs if not done(*j)]
            if not todo:
                break
            ready = [j for j in todo if os.path.exists(os.path.join(sim_dir(C.windows(*j)[0]['sim_name']), 'domain.json'))]
            if not ready:
                time.sleep(20)
                continue
            num, sc = ready[0]
            render(num, sc)
            if all(done(num, k) for k, _a, _b in C.scenes()):
                print(f'[coverage] {num}: the whole flight is rendered', flush=True)
        encode()


# ------------------------------------------------------------------ the cameras, one still each, for the user to choose
STILL_AT = {'c02': (7.5, 's02_drone_descente_large'), 'c05': (10.0, 'scene1'), 'c06': (7.5, 'scene1')}
KIND = {'follow': "suit l'avion sur tout le vol", 'cycle': 'son mouvement en aller-retour sur tout le vol'}


def still_time(num):
    """A moment that shows the camera at its best: the stock shot's (the pass, for a camera standing still)."""
    import stock_shots as ST
    c = C.camera(num)
    st = next(s for s in ST.STOCK if s['name'] == c['stock'])
    if num in STILL_AT:
        return STILL_AT[num]
    if c['kind'] != 'relay':
        t = 0.5 * (st['t0'] + st['t1'])
    else:
        tref, d = st['cam']['tref'], st['t1'] - st['t0']
        key = min(st['t1'] - 0.2 * d, max(st['t0'] + 0.2 * d, tref))       # as the storyboard's stills
        ws = [w for sc, _a, _b in C.scenes() for w in C.windows(num, sc)]
        inside = [w for w in ws if st['t0'] + 0.3 <= w['cam']['tref'] <= st['t1'] - 0.3] or ws
        w = min(inside, key=lambda w: abs(w['cam']['tref'] - tref))
        t = w['cam']['tref'] + key - tref
    return t, ('scene1' if t < 12.8 and not c['wide'] else st['name'])


def stills(fav):
    out = os.path.join(ROOT, 'captures/raw/couverture_test/plans')
    os.makedirs(out, exist_ok=True)
    cards = []
    for num in CAMS:
        t, sim = still_time(num)
        f = FD.frame_of(t)
        sc = next(s[0] for s in C.scenes() if s[1] <= t < s[2])
        png = os.path.join(out, f'{num}.png')
        if not os.path.exists(png):
            subprocess.run([BLENDER, '-b', '-Y', '--factory-startup', '--python', os.path.join(HERE, 'film_scene.py'), '--',
                            '--shot', ','.join(w['name'] for w in C.windows(num, sc)), '--wake', f'assets-src/sim/{sim}',
                            '--quality', 'previs', '--res', '960x540', '--samples', '12', '--list', str(f),
                            '--out', os.path.relpath(os.path.join(out, num), ROOT)],
                           cwd=ROOT, stdout=open(os.path.join(LOG, f'still_{num}.log'), 'w'), stderr=subprocess.STDOUT)
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', os.path.join(out, num, f'f{f:04d}.png'), '-vf', 'hflip', png],
                           check=True)
        c = C.camera(num)
        kind = KIND[c['kind']] if c['kind'] in KIND else f"caméra fixe, replacée toutes les {c['length']:.0f} s environ"
        star = ' ★' if num in fav else ''
        cards.append(f'<div class="card"><img src="file://{png}"><div class="t"><b>{num[1:]}</b>{star}</div>'
                     f'<div class="l">{c["label"]}</div><div class="c">{kind}</div></div>')
        print(f'[coverage] still {num} at {t:.2f} s ({sim})', flush=True)
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0b1118;color:#e9e4da;font-family:-apple-system,Helvetica,Arial,sans-serif;padding:26px 28px}}
h1{{font-size:34px;margin:0 0 6px}} .sub{{color:#8d97a3;font-size:19px;margin-bottom:22px}}
.grid{{display:grid;grid-template-columns:repeat(4,384px);gap:18px 14px}} img{{width:384px;height:216px;border-radius:5px;display:block}}
.t{{margin-top:7px;font-size:20px;color:#e9d27a}} .t b{{background:#e9d27a;color:#0b1118;border-radius:12px;padding:0 9px;margin-right:4px}}
.l{{font-size:17px;margin-top:4px;line-height:1.25}} .c{{font-size:14px;color:#8d97a3;margin-top:3px}}
</style></head><body><h1>Les 20 caméras de la couverture</h1>
<div class="sub">Chacune filme tout le vol · une image par caméra, au moment où elle rend le mieux · ★ tes préférées</div>
<div class="grid">{"".join(cards)}</div></body></html>"""
    page = os.path.join(OUT, 'les_20_cameras.html')
    open(page, 'w').write(html)
    rows = -(-len(CAMS) // 4)
    subprocess.run([CHROME, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files',
                    '--user-data-dir=/private/tmp/claude-501/s/558647365839/scratchpad/chrome-headless',
                    f'--window-size={56 + 4 * 384 + 3 * 14},{120 + rows * 330}', f'--screenshot={page.replace(".html", ".png")}',
                    f'file://{page}'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f'[coverage] {os.path.relpath(page.replace(".html", ".png"), ROOT)}', flush=True)


if __name__ == '__main__' and '--stills' in argv:
    stills(set(arg('--fav', '').split(',')))
