"""
Works one scene of the edit (tools/blender/edit_v2.py): its wave simulations (the wide shots' first, they are
quick), then each shot rendered as a clip once its simulation is there, then the scene cut together.
  python3 tools/blender/scene_run.py --scene 1 [--res 960x540] [--samples 12] [--only m02] [--tag v1]
Clips: captures/blender/film/scenes/scene<N>_<tag>/mNN_<name>.mp4 and scene<N>_<tag>.mp4
"""
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import edit_v2 as E  # noqa: E402
import film_data as FD  # noqa: E402

BLENDER = '/Applications/Blender.app/Contents/MacOS/Blender'
PY = '/Applications/Blender.app/Contents/Resources/4.5/python/bin/python3.11'
argv = sys.argv[1:]


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


SCENE = int(arg('--scene', '1'))
RES = arg('--res', '960x540')
SAMPLES = arg('--samples', '12')
TAG = arg('--tag', 'v1')
ONLY = set(arg('--only', '').split(',')) - {''}
LOG = '/private/tmp/claude-501/s/558647365839/scratchpad/scenes'
os.makedirs(LOG, exist_ok=True)
shots = [s for s in E.edit_shots() if s['scene_no'] == SCENE and (not ONLY or s['name'].split('_')[0] in ONLY)]
sims = sorted({s['sim_name'] for s in shots}, key=lambda n: (n.startswith('scene'), n))     # the wide ones first
OUTDIR = os.path.join(ROOT, f'captures/blender/film/scenes/scene{SCENE}_{TAG}')
os.makedirs(OUTDIR, exist_ok=True)
ready = {}


def simulate():
    for n in sims:
        out = os.path.join(ROOT, 'assets-src/sim', n)
        if not os.path.exists(os.path.join(out, 'domain.json')):
            t = time.time()
            with open(os.path.join(LOG, f'sim_{n}.log'), 'w') as fh:
                subprocess.run([PY, os.path.join(HERE, 'wake_sim.py'), '--shot', n], cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
            print(f'[scene] simulated {n} in {time.time() - t:.0f} s', flush=True)
        ready[n] = True


th = threading.Thread(target=simulate)
th.start()
done = []
for s in sorted(shots, key=lambda s: (s['sim_name'].startswith('scene'), s['t0'])):      # in the order the sims finish
    while not ready.get(s['sim_name']):
        time.sleep(3)
    raw = os.path.join(ROOT, 'captures/raw/scenes', f'scene{SCENE}_{TAG}', s['name'])
    f0, f1 = FD.frame_of(s['t0']), FD.frame_of(s['t1']) - 1
    if not os.path.exists(os.path.join(raw, f'f{f1:04d}.png')):
        t = time.time()
        with open(os.path.join(LOG, f"render_{s['name']}.log"), 'w') as fh:
            subprocess.run([BLENDER, '-b', '-Y', '--factory-startup', '--python', os.path.join(HERE, 'film_scene.py'), '--',
                            '--shot', s['name'], '--wake', f"assets-src/sim/{s['sim_name']}", '--quality', 'previs',
                            '--res', RES, '--samples', SAMPLES, '--out', os.path.relpath(raw, ROOT)],
                           cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT)
        print(f"[scene] rendered {s['name']} ({f1 - f0 + 1} frames) in {time.time() - t:.0f} s", flush=True)
    clip = os.path.join(OUTDIR, f"{s['name']}.mp4")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FD.FPS), '-start_number', str(f0), '-i',
                    os.path.join(raw, 'f%04d.png'), '-frames:v', str(f1 - f0 + 1), '-c:v', 'libx264', '-pix_fmt', 'yuv420p',
                    '-crf', '18', '-preset', 'slow', '-movflags', '+faststart', clip], check=True)
    done.append(s)
th.join()

# the scene, cut together in the edit's order
if not ONLY:
    lst = os.path.join(OUTDIR, 'list.txt')
    with open(lst, 'w') as fh:
        for s in sorted(shots, key=lambda s: s['t0']):
            fh.write(f"file '{s['name']}.mp4'\n")
    scene_clip = os.path.join(os.path.dirname(OUTDIR), f'scene{SCENE}_{TAG}.mp4')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy',
                    '-movflags', '+faststart', scene_clip], check=True)
    print(f'[scene] {os.path.relpath(scene_clip, ROOT)}', flush=True)
