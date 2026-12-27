"""
The plane's waves: a simulation of the sea surface pushed by the air under the paper plane.

Physics:
- linear water waves on deep water, gravity and surface tension (w^2 = g k + sigma/rho k^3), viscous damping;
  solved exactly wave by wave in Fourier space, so every wave travels at its true speed (the long ones fast,
  the short ones slow) whatever the time step;
- forced by the pressure of the air the wings push down (eta'' + 2 gamma eta' + w^2 eta = -k p / rho per wave).
  The closer to the water, the stronger the push (ground effect); in a bank the low wing pushes more;
- under the plane and behind each wingtip the air is turbulent where it touches the water, a fluctuating
  pressure (a random field with a few centimetres' grain, renewed every few hundredths of a second) that
  roughens the water with short ripples; the blown air spreads sideways over the water as it ages (a fan
  that widens behind the plane), weakening and calming down;
- the domain follows the plane (shifted exactly, in Fourier space), with absorbing borders.

The wake angle, the wavelengths, how it widens and fades, how it curves in a turn: all come from the flight.
Only the strength of the push is a choice (a real paper plane barely marks the water).

Writes two EXRs per film frame (half float), plus domain.json (where the domain is at each frame):
- wake_####.exr: R height (m), G and B the slopes of the real (displaced) surface, A the disturbed water
  (the blown air over the water: 1 where fresh, fading and widening: for the matte
  ruffled water, foam and spray);
- chop_####.exr: R and G the horizontal displacement of the water (m): in a wave the water moves in circles,
  so the crests gather and sharpen and the troughs widen; B the surface's stretch (below 0.3 the crests
  are close to folding over); A the age of the blown air (s: how long ago it was blown, for the mist's rise);
- drops.npz: the spray's droplets, torn off where the blown air is fresh and strong: where and when each
  is lifted, its speed, its drag time and size (the film scene moves them, ballistically).

Run with Blender's Python (numpy + OpenImageIO), from the project root:
  /Applications/Blender.app/Contents/Resources/4.5/python/bin/python3.11 tools/blender/wake_sim.py \
      --shot trois_quarts_avant [--res 2048x1536] [--size 6x4.5] [--out assets-src/sim/trois_quarts_avant]
      [--set "p_main=12;p_turb=6"] [--preview 6]
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import film_data as FD  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
argv = sys.argv[1:]


def arg(name, default=None):
    if f'--{name}' in argv:
        i = argv.index(f'--{name}')
        return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default


RHO, G, SIGMA = 1000.0, 9.81, 0.0728
PAPER_LEN, PAPER_SPAN = 0.280, 0.132

WAKE = {
    'dt': 1 / 120,           # s (5 steps per film frame: exact for each wave, the push moves 4 cm a step)
    'warmup': 2.5,           # s simulated before the shot, so the wake already trails behind
    'behind': 2.2,           # m: the domain's middle is this far behind the plane (room for the trail)
    'sponge': 0.6,           # m: absorbing band along the borders
    'sponge_rate': 180.0,    # 1/s at the very edge (what crosses the band at 5 m/s keeps a thousandth)
    'h0': 0.06,              # m: ground effect scale: the push is 1 / (1 + (h / h0)^2)
    'p_main': 60.0,          # Pa: the downwash under the wings (at full ground effect)
    'p_tip': 40.0,           # Pa: the tip vortex's footprint under each wingtip (narrow: it draws the fine crests)
    'tip_size': (0.03, 0.012),   # m: its sigma along and across the track (low)
    'substeps': 3,           # the moving push is averaged over this many positions per step
    'p_turb': 1.2,           # Pa: the turbulent pressure along the vortex trails (r.m.s. at the freshest)
    'turb_grain': 0.022,     # m: the turbulence's typical size
    'turb_tau': 0.06,        # s: how fast it renews
    'trail_tau': 0.45,       # s: how fast a trail calms down
    'trail_width': 0.025,    # m: the trail's half-width under each tip (low)
    'lay_main': 0.7,         # the blown air under the wings, relative to a tip's
    'drop_flux': 2.4e6,      # droplets per second and per m2 of blown air (times how far beyond the threshold, squared)
    'drop_min_air': 0.35,    # the air must be at least this fresh to tear droplets off
    'drop_up': 0.8,          # m/s: their lift (times a random 0.15..1)
    'spread': 0.06,          # m^2/s: how fast the blown air spreads over the water (its zone widens as sqrt(2 spread t))
    'nu': 3e-6,              # m^2/s: damping of the short ripples (a little more than clean water)
    'gamma0': 0.08,          # 1/s: a slow overall decay
    'gain': 1.0,             # all the pushes times this (the shot's own setting: film_data, wake=...)
    'chop': 1.0,             # horizontal displacement: 1 is linear theory's circles (the water's own motion)
    'loop': 0.0,             # s: the hero's loop (loop_flight): the turbulence and the spray come back as they were
                             # after this long, so the simulated water does too (0: no loop)
}
SHOT = next(s for s in FD.SHOTS + getattr(FD, 'EXTRA_SHOTS', []) if s['name'] == arg('shot'))
WAKE.update(SHOT.get('wake', {}))
if arg('set'):
    import ast
    for kv in str(arg('set')).split(';'):
        k, v = kv.split('=', 1)
        assert k.strip() in WAKE, k
        WAKE[k.strip()] = ast.literal_eval(v.strip())

NX, NY = (int(v) for v in str(arg('res', SHOT.get('sim', {}).get('res', '2304x960'))).split('x'))
LX, LY = (float(v) for v in str(arg('size', SHOT.get('sim', {}).get('size', '7.2x3.0'))).split('x'))
OUT = os.path.join(ROOT, arg('out', f"assets-src/sim/{SHOT['name']}"))
DX, DY = LX / NX, LY / NY
DT = WAKE['dt']
FPS = FD.FPS
STEPS_PER_FRAME = int(round(1 / (FPS * DT)))
assert abs(STEPS_PER_FRAME * DT * FPS - 1) < 1e-9

# frames to write: the shot, one frame of margin each side
F0, F1 = FD.frame_of(SHOT['t0']) - 1, FD.frame_of(SHOT['t1'])
T_START = (F0 - 1) / FPS - WAKE['warmup']

# ------------------------------------------------------------------ the grid and its waves
kx = 2 * np.pi * np.fft.rfftfreq(NX, DX)
ky = 2 * np.pi * np.fft.fftfreq(NY, DY)
KX, KY = np.meshgrid(kx, ky)
K = np.hypot(KX, KY)
W2 = G * K + SIGMA / RHO * K ** 3
GAM = WAKE['gamma0'] + 2 * WAKE['nu'] * K ** 2
WD = np.sqrt(np.maximum(W2 - GAM ** 2, 1e-12))
E = np.exp(-GAM * DT)
CS, SN = np.cos(WD * DT), np.sin(WD * DT)
INV_W2 = np.where(K > 0, 1 / np.where(W2 > 0, W2, 1), 0.0)
FORCE = -K / RHO                 # times the pressure's transform
CHOP_X = np.where(K > 0, KX / np.where(K > 0, K, 1), 0.0) * WAKE['chop']
CHOP_Y = np.where(K > 0, KY / np.where(K > 0, K, 1), 0.0) * WAKE['chop']
xs = -LX / 2 + (np.arange(NX) + 0.5) * DX
ys = -LY / 2 + (np.arange(NY) + 0.5) * DY


def damping_rate(n, d, w):
    edge = np.minimum(np.arange(n) + 0.5, n - np.arange(n) - 0.5) * d
    return WAKE['sponge_rate'] * np.clip(1 - edge / w, 0, 1) ** 2


SPONGE = np.exp(-DT * (damping_rate(NY, DY, WAKE['sponge'])[:, None] + damping_rate(NX, DX, WAKE['sponge'])[None, :]))


def heading_vectors(psi):
    return np.array([math.cos(psi), math.sin(psi)]), np.array([-math.sin(psi), math.cos(psi)])


def ground_effect(h):
    return 1.0 / (1.0 + (max(h, 0.005) / WAKE['h0']) ** 2)


def domain_center(t):
    s = FD.state(t)
    f, _ = heading_vectors(s['heading'])
    return np.array(s['pos'][:2]) - f * WAKE['behind']


def stamp(field, centre, cx, sa, sb, fwd, amp):
    """Adds an elliptic Gaussian (sigma sa along fwd, sb across) at world point cx."""
    if amp == 0:
        return
    r = 3.2 * max(sa, sb)
    lx, ly = cx[0] - centre[0], cx[1] - centre[1]
    i0, i1 = max(0, int((lx - r + LX / 2) / DX)), min(NX, int((lx + r + LX / 2) / DX) + 2)
    j0, j1 = max(0, int((ly - r + LY / 2) / DY)), min(NY, int((ly + r + LY / 2) / DY) + 2)
    if i0 >= i1 or j0 >= j1:
        return
    if sa == sb:      # round: separable, much cheaper
        field[j0:j1, i0:i1] += amp * np.outer(np.exp(-0.5 * ((ys[j0:j1] - ly) / sb) ** 2), np.exp(-0.5 * ((xs[i0:i1] - lx) / sa) ** 2))
        return
    gx, gy = np.meshgrid(xs[i0:i1] - lx, ys[j0:j1] - ly)
    a = gx * fwd[0] + gy * fwd[1]
    b = -gx * fwd[1] + gy * fwd[0]
    field[j0:j1, i0:i1] += amp * np.exp(-0.5 * ((a / sa) ** 2 + (b / sb) ** 2))


# ------------------------------------------------------------------ the vortex trails behind the tips
def tips(s):
    """World positions and heights of the two wingtips (the vortex touches the water a little behind)."""
    f, left = heading_vectors(s['heading'])
    h, ph = s['pos'][2], s['bank']
    out = []
    for side in (1, -1):          # left tip, right tip (bank > 0: right wing down)
        hz = h + side * (PAPER_SPAN / 2) * math.sin(ph)
        p = np.array(s['pos'][:2]) + left * side * (PAPER_SPAN / 2) * math.cos(ph) - f * (0.12 + hz)
        out.append((p, hz, left * side))
    return out


def steady_push(field, t, centre, weight):
    s = FD.state(t)
    f, left = heading_vectors(s['heading'])
    h = s['pos'][2]
    ramp = min(1.0, max(0.0, (t - T_START) / 0.3)) * weight * WAKE['gain']
    # the downwash under the wings, a little aft of the middle, wider and softer the higher the plane flies
    mid = np.array(s['pos'][:2]) - f * (0.03 + 0.5 * h)
    stamp(field, centre, mid, 0.3 * PAPER_LEN + 0.4 * h, 0.32 * PAPER_SPAN + 0.4 * h, f,
          WAKE['p_main'] * ground_effect(h) * ramp)
    ta, tb = WAKE['tip_size']
    for p, hz, out_dir in tips(s):
        stamp(field, centre, p, ta + 0.15 * hz, tb + 0.12 * hz, f, WAKE['p_tip'] * ground_effect(hz) * ramp)


def pressure(t, centre):
    s = FD.state(t)
    f, left = heading_vectors(s['heading'])
    p_steady = np.zeros((NY, NX))
    n = WAKE['substeps']
    for i in range(n):
        steady_push(p_steady, t + ((i + 0.5) / n - 0.5) * DT, centre, 1.0 / n)
    # where the trails are fresh: each tip lays its footprint, which calms down with time (a world-fixed map)
    ramp = min(1.0, max(0.0, (t - T_START) / 0.3))
    lay = np.zeros((NY, NX))
    for p, hz, out_dir in tips(s):
        stamp(lay, centre, p, 0.03, WAKE['trail_width'] + 0.15 * hz, f, ground_effect(hz) * ramp)
    h = s['pos'][2]
    mid = np.array(s['pos'][:2]) - f * (0.03 + 0.5 * h)
    stamp(lay, centre, mid, 0.03, 0.32 * PAPER_SPAN + 0.4 * h, f, WAKE['lay_main'] * ground_effect(h) * ramp)
    return p_steady, lay


# ------------------------------------------------------------------ run
os.makedirs(OUT, exist_ok=True)
np.random.seed(5)
eta = np.zeros(K.shape, complex)
vel = np.zeros(K.shape, complex)
trail = np.zeros(K.shape, complex)
tage = np.zeros(K.shape, complex)       # trail x its age: their ratio is the blown air's mean age
drng = np.random.default_rng(3)
drops = {'x': [], 'y': [], 'tb': [], 'vx': [], 'vy': [], 'vz': [], 'tau': [], 'size': []}
noise = np.zeros(K.shape, complex)
TRAIL_DECAY = math.exp(-DT / WAKE['trail_tau'])
SPREAD = np.exp(-WAKE['spread'] * K ** 2 * DT)          # the blown air spreads (diffuses) over the water
NOISE_A = math.exp(-DT / WAKE['turb_tau'])
k0 = 2 * np.pi / (2 * WAKE['turb_grain'])
NOISE_SPEC = (K / k0) ** 2 * np.exp(-(K / k0) ** 2)                 # a band around the grain size
nrng = np.random.default_rng(7)
_probe = np.fft.irfft2(NOISE_SPEC * (nrng.standard_normal(K.shape) + 1j * nrng.standard_normal(K.shape)), s=(NY, NX))
NOISE_SPEC /= np.sqrt((_probe ** 2).mean())                         # unit r.m.s. in space
LOOP = WAKE['loop']
if LOOP:
    # the turbulence over one loop: n(i) = sqrt(i/N) A(i) + sqrt(1 - i/N) B(i), where A starts from a fixed draw
    # and B starts where A ends after N steps: n is the same at i = 0 and i = N, and keeps its strength (A and B
    # are unrelated within a loop). A and B are drawn again, the same, at each loop
    N_LOOP = int(round(LOOP / DT))
    assert abs(N_LOOP * DT - LOOP) < 1e-9
    SHIFT_STEP = None                      # the domain's move per step (constant: a straight flight)

    def loop_draw(seed, i):
        r = np.random.default_rng((seed, i + 1))       # (i = -1: the first draw)
        return r.standard_normal(K.shape) + 1j * r.standard_normal(K.shape)

    def loop_a0():
        return NOISE_SPEC * loop_draw(11, -1) / math.sqrt(2)

    def loop_phase(t):
        return int(round((t % LOOP) / DT)) % N_LOOP
LAY_NORM = FD.SPEED * DT / (0.03 * math.sqrt(2 * math.pi))         # a fresh trail at full ground effect reads 1
n_steps = int(round(((F1 - 1) / FPS - T_START) / DT))
centre = domain_center(T_START)
frames = {}
t_clock = time.time()
preview = int(arg('preview', 0))
jmin = 1.0
n_drops_frame = []
import OpenImageIO as oiio  # noqa: E402


def write_exr(path, rgba):
    spec = oiio.ImageSpec(NX, NY, 4, 'half')
    spec.attribute('compression', 'zip')
    o = oiio.ImageOutput.create(path)
    o.open(path, spec)
    o.write_image(np.ascontiguousarray(rgba[::-1]).astype(np.float32))     # row 0 at the bottom in Blender
    o.close()


if LOOP:
    _d = domain_center(DT) - domain_center(0.0)
    SHIFT_STEP = np.exp(1j * ky * _d[1])[:, None] * np.exp(1j * kx * _d[0])[None, :]
    _c = time.time()
    loop_AN = loop_a0()
    for i in range(N_LOOP):
        loop_AN = (NOISE_A * loop_AN + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * loop_draw(11, i)) * SHIFT_STEP
    # the run starts mid-loop (the warm-up): A and B brought to that phase the same way
    loop_A, loop_B = loop_a0(), loop_AN.copy()
    for i in range(loop_phase(T_START)):
        loop_A = (NOISE_A * loop_A + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * loop_draw(11, i)) * SHIFT_STEP
        loop_B = (NOISE_A * loop_B + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * loop_draw(12, i)) * SHIFT_STEP
    print(f'[wake] loop of {LOOP} s: turbulence prepared in {time.time() - _c:.0f} s', flush=True)

for step in range(n_steps + 1):
    t = T_START + step * DT
    # droplets: sampled once per film frame, from 1.5 s before the shot (the oldest still in the air)
    fr = (t * FPS) + 1
    in_window = (0.0 <= t < LOOP) if LOOP else (t >= (F0 - 1) / FPS - 1.5 and round(fr) <= F1)
    if WAKE['drop_flux'] > 0 and abs(fr - round(fr)) < 1e-6 and in_window:
        sp = np.sqrt(np.clip(np.fft.irfft2(trail, s=(NY, NX)) * LAY_NORM, 0, 1.5))
        # droplets torn off over the coming frame, where the air is fresh (w: how much beyond the threshold)
        w = np.clip(sp - WAKE['drop_min_air'], 0, None) ** 2
        nzi = np.flatnonzero(w)
        if len(nzi):
            wsum = w.ravel()[nzi].sum()
            n_new = drng.poisson(WAKE['drop_flux'] * wsum * DX * DY / FPS)
            if n_new:
                pick = drng.choice(nzi, size=n_new, p=w.ravel()[nzi] / wsum)
                jj, ii = np.unravel_index(pick, w.shape)
                bx = centre[0] + xs[ii] + drng.uniform(-0.5, 0.5, n_new) * DX
                by = centre[1] + ys[jj] + drng.uniform(-0.5, 0.5, n_new) * DY
                tb = t + drng.uniform(0, 1 / FPS, n_new)
                st = FD.state(t)
                fw, lf = heading_vectors(st['heading'])
                side = np.sign((bx - st['pos'][0]) * lf[0] + (by - st['pos'][1]) * lf[1] + 1e-9)
                ws = np.sqrt(w.ravel()[pick]) / (1.5 - WAKE['drop_min_air'])         # 0..1: how strong the air
                r = drng.random((5, n_new))
                v_up = WAKE['drop_up'] * (0.15 + 0.85 * r[0] ** 2) * (0.4 + 0.6 * ws)
                v_out = side * (0.05 + 0.45 * r[1] ** 2)
                v_fwd = 0.15 + 0.7 * r[2]                       # dragged along by the plane's air
                drops['x'].append(bx); drops['y'].append(by); drops['tb'].append(tb)
                drops['vx'].append(fw[0] * v_fwd + lf[0] * v_out)
                drops['vy'].append(fw[1] * v_fwd + lf[1] * v_out)
                drops['vz'].append(v_up)
                drops['tau'].append(0.03 + 0.25 * r[3] ** 2)   # small droplets are slowed fast
                drops['size'].append(r[3])
                n_drops_frame.append(n_new)
    # output at film frames
    fr = (t * FPS) + 1
    if abs(fr - round(fr)) < 1e-6 and F0 <= round(fr) <= F1:
        f = int(round(fr))
        h = np.fft.irfft2(eta, s=(NY, NX))
        hx = np.fft.irfft2(1j * KX * eta, s=(NY, NX))
        hy = np.fft.irfft2(1j * KY * eta, s=(NY, NX))
        trr = np.fft.irfft2(trail, s=(NY, NX))
        sp = np.sqrt(np.clip(trr * LAY_NORM, 0, 1.5))                                  # the blown air, now
        age = np.clip(np.fft.irfft2(tage, s=(NY, NX)) / np.maximum(trr, 1e-4 / LAY_NORM), 0, 4.0)
        # the water's horizontal motion (D = -i k/|k| eta) and its derivatives: the displaced surface
        dxe = -1j * CHOP_X * eta
        dye = -1j * CHOP_Y * eta
        Dx, Dy = np.fft.irfft2(dxe, s=(NY, NX)), np.fft.irfft2(dye, s=(NY, NX))
        a = np.fft.irfft2(1j * KX * dxe, s=(NY, NX))       # dDx/dx
        b = np.fft.irfft2(1j * KX * dye, s=(NY, NX))       # dDy/dx (= dDx/dy)
        d = np.fft.irfft2(1j * KY * dye, s=(NY, NX))       # dDy/dy
        # normal of P(x, y) = (x + Dx, y + Dy, h): (1 + a, b, hx) x (b, 1 + d, hy), as slopes -n/nz
        nx_ = b * hy - hx * (1 + d)
        ny_ = hx * b - (1 + a) * hy
        jac = (1 + a) * (1 + d) - b * b
        nz_ = np.maximum(jac, 0.05)
        write_exr(os.path.join(OUT, f'wake_{f:04d}.exr'), np.dstack([h, -nx_ / nz_, -ny_ / nz_, sp]))
        write_exr(os.path.join(OUT, f'chop_{f:04d}.exr'), np.dstack([Dx, Dy, jac, age]))
        jmin = min(jmin, float(jac.min()))
        frames[f] = [float(centre[0]), float(centre[1])]
        if preview and (f - F0) % preview == 0:
            shade = np.clip(0.5 + 6.0 * (hx * 0.6 - hy * 0.8), 0, 1)
            img = (np.dstack([shade] * 3)[::-1] * 255).astype(np.uint8)
            o = oiio.ImageOutput.create(os.path.join(OUT, f'preview_{f:04d}.png'))
            o.open(os.path.join(OUT, f'preview_{f:04d}.png'), oiio.ImageSpec(NX, NY, 3, 'uint8'))
            o.write_image(np.ascontiguousarray(img))
            o.close()
            print(f'[wake] frame {f}: height {h.min() * 1000:.2f}..{h.max() * 1000:.2f} mm, slope max {np.hypot(hx, hy).max():.3f}, '
                  f'turbulence r.m.s. {np.sqrt((pt ** 2).mean()):.2f} Pa (max {np.abs(pt).max():.1f}), {time.time() - t_clock:.0f} s', flush=True)
    if step == n_steps:
        break
    # the air's push this step, and the waves' exact evolution under it
    p, lay = pressure(t + DT / 2, centre)
    trail = (trail * TRAIL_DECAY + np.fft.rfft2(lay)) * SPREAD
    tage = (tage * TRAIL_DECAY + trail * DT) * SPREAD
    if LOOP:
        i = loop_phase(t)
        if i == 0:
            loop_A, loop_B = loop_a0(), loop_AN.copy()
        w_ = i / N_LOOP
        noise = math.sqrt(w_) * loop_A + math.sqrt(1 - w_) * loop_B
        loop_A = (NOISE_A * loop_A + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * loop_draw(11, i)) * SHIFT_STEP
        loop_B = (NOISE_A * loop_B + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * loop_draw(12, i)) * SHIFT_STEP
    else:
        xi = nrng.standard_normal(K.shape) + 1j * nrng.standard_normal(K.shape)
        noise = NOISE_A * noise + math.sqrt(1 - NOISE_A ** 2) * NOISE_SPEC * xi
    tr = np.fft.irfft2(trail, s=(NY, NX)) * SPONGE          # (the trail map leaves through the borders too)
    trail = np.fft.rfft2(tr)
    tage = np.fft.rfft2(np.fft.irfft2(tage, s=(NY, NX)) * SPONGE)
    # spread thin, the air still ruffles the water: the push follows the square root of its strength
    air = np.sqrt(np.clip(tr * LAY_NORM, 0, 1.5))
    pt = WAKE['gain'] * WAKE['p_turb'] * np.fft.irfft2(noise, s=(NY, NX)) * air
    F = FORCE * np.fft.rfft2(p + pt)
    part = F * INV_W2
    A = eta - part
    C2 = (vel + GAM * A) / WD
    eta = part + E * (A * CS + C2 * SN)
    vel = E * (vel * CS - (WD * A + GAM * C2) * SN)
    # the domain follows the plane: shift everything by its move, exactly (a phase per wave)
    new_centre = domain_center(t + DT)
    d = new_centre - centre
    shift = np.exp(1j * ky * d[1])[:, None] * np.exp(1j * kx * d[0])[None, :]
    eta *= shift
    vel *= shift
    trail *= shift
    tage *= shift
    noise *= shift
    eta[0, 0] = vel[0, 0] = 0      # no change of the mean level
    centre = new_centre
    # absorbing borders: what leaves the domain must not wrap around
    if True:
        e = np.fft.irfft2(eta, s=(NY, NX)) * SPONGE
        v = np.fft.irfft2(vel, s=(NY, NX)) * SPONGE
        eta, vel = np.fft.rfft2(e), np.fft.rfft2(v)

if drops['x'] and LOOP:
    D = {k: np.concatenate(v) for k, v in drops.items()}
    move = np.array(FD.state(LOOP)['pos'][:2]) - np.array(FD.state(0.0)['pos'][:2])
    late = D['tb'] >= LOOP - 1.7                     # still in the air when the loop starts again
    early = D['tb'] < 0.2
    parts = [D]
    for sel, sgn in ((late, -1), (early, 1)):
        c = {k: v[sel].copy() for k, v in D.items()}
        c['tb'] += sgn * LOOP
        c['x'] += sgn * move[0]
        c['y'] += sgn * move[1]
        parts.append(c)
    drops = {k: [p[k] for p in parts] for k in D}
    print(f"[wake] loop: {len(D['tb'])} droplets in one loop, {late.sum()} copied before it, {early.sum()} after")
if drops['x']:
    np.savez_compressed(os.path.join(OUT, 'drops.npz'), **{k: np.concatenate(v).astype(np.float32) for k, v in drops.items()})
    print(f"[wake] droplets: {sum(n_drops_frame)} ({np.mean(n_drops_frame) * FPS:.0f} per second)")
with open(os.path.join(OUT, 'domain.json'), 'w') as fh:
    json.dump({'fps': FPS, 'size': [LX, LY], 'res': [NX, NY], 'frames': frames, 'wake': {k: v for k, v in WAKE.items()}}, fh)
print(f'[wake] lowest stretch {jmin:.2f} (below 0 the crests would fold over)')
print(f'[wake] {SHOT["name"]}: {len(frames)} frames, {n_steps} steps on {NX}x{NY} ({DX * 1000:.1f} mm) in {time.time() - t_clock:.0f} s -> {OUT}')
