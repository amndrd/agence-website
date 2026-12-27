"""
The film's flight and its shots, shared by the animatic and the final render (tools/blender/film_scene.py).

Blender axes: Z up, metres, seconds. Film time is flight time: each cut jumps to another camera while the
flight goes on, so the edit is one continuous flight seen from many places. Frame f shows time (f - 1) / FPS.

The flight is written as a timetable: how sharply the plane turns (curvature, 1/m, > 0 to the left) and how
high it flies, each change eased in and out. The rest follows from it: the path (integrated at constant
speed), the bank of each turn (a coordinated turn: tan(bank) = v^2 * curvature / g, leaning in a little
before the turn as a pilot would), the pitch when it climbs or descends, and the small wobble of a light
paper plane.
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

FPS = 24                 # the cinema's cadence (and a fifth fewer frames to render than 30)
SPEED = 5.0              # m/s: a well-thrown paper plane gliding
G = 9.81
END = 23.7               # seconds of film


def ease(t, a, b):
    """0 before a, 1 after b, smooth in between."""
    if t <= a:
        return 0.0
    if t >= b:
        return 1.0
    x = (t - a) / (b - a)
    return x * x * (3 - 2 * x)


# turns: (ease in from, to, ease out from, to, curvature 1/m). 0.25 is a 4 m radius: a 32 degree bank at 5 m/s
TURNS = [
    (8.9, 9.4, 10.5, 11.0, 0.25),         # left turn, seen from behind (shot 5)
    (11.5, 12.0, 14.3, 14.8, -0.20),      # right turn, past a fixed camera, then seen from high up (shots 6-7)
    (18.9, 19.4, 20.2, 20.7, 0.06),       # a gentle left curve in the low chase (shot 10)
]
# height above the water (m, the plane's middle): start, then (ease from, to, new height)
HEIGHT_START = 0.10
HEIGHT_MOVES = [
    (6.2, 7.0, 0.055),     # down close to the water (the wingtip close-up)
    (8.2, 8.8, 0.12),      # up again before the banked turns
    (14.6, 15.2, 0.10),
    (15.2, 16.5, 0.05),    # the lowest pass, wings level (head on)
    (18.6, 19.8, 0.10),
]
BANK_LEAD = 0.2          # s: the plane leans into a turn this much before it starts
TRIM_PITCH = math.radians(2.0)


def curvature(t):
    return sum(k * ease(t, a, b) * (1 - ease(t, c, d)) for a, b, c, d, k in TURNS)


def height(t):
    h = HEIGHT_START
    for a, b, h1 in HEIGHT_MOVES:
        h += (h1 - h) * ease(t, a, b)
    return h


# ------------------------------------------------------------------ the integrated flight, sampled finely
DT = 1.0 / (FPS * 8)
T_FROM, T_TO = -2.0, END + 2.0
_samples = []


def _build():
    n = int(round((T_TO - T_FROM) / DT)) + 1
    x = y = 0.0
    psi = 0.0
    out = []
    for i in range(n):
        t = T_FROM + i * DT
        k = curvature(t)
        h = height(t)
        dh = (height(t + DT) - height(t - DT)) / (2 * DT)
        bank0 = -math.atan(SPEED * SPEED * curvature(t + BANK_LEAD) / G)
        pitch0 = math.atan2(dh, SPEED) + TRIM_PITCH
        # a light paper plane is never perfectly still (its reflection, a fighter jet, is: it keeps only the
        # steady attitude, the banks of the turns and the climbs, without the flutter)
        bank = bank0 + math.radians(1.5) * math.sin(2 * math.pi * 1.3 * t + 0.4) + math.radians(0.8) * math.sin(2 * math.pi * 2.9 * t)
        pitch = pitch0 + math.radians(0.8) * math.sin(2 * math.pi * 1.1 * t + 1.7)
        z = h + 0.004 * math.sin(2 * math.pi * 0.9 * t)
        out.append((t, x, y, z, psi, bank, pitch, k, bank0, pitch0))
        psi += SPEED * k * DT
        x += SPEED * math.cos(psi) * DT
        y += SPEED * math.sin(psi) * DT
    # the film starts at the origin (time 0), whatever came before
    i0 = int(round(-T_FROM / DT))
    x0, y0 = out[i0][1], out[i0][2]
    return [(o[0], o[1] - x0, o[2] - y0) + o[3:] for o in out]


_samples = _build()


def state(t):
    """Where the plane is at time t: dict with pos (x, y, z), heading (rad, from +X toward +Y), bank (rad,
    > 0 right wing down), pitch (rad, > 0 nose up), curvature; bank_steady and pitch_steady: the attitude
    without the paper's flutter (the jet's)."""
    u = (t - T_FROM) / DT
    i = max(0, min(len(_samples) - 2, int(math.floor(u))))
    f = min(1.0, max(0.0, u - i))
    a, b = _samples[i], _samples[i + 1]
    lerp = [a[j] + (b[j] - a[j]) * f for j in range(10)]
    return {'pos': (lerp[1], lerp[2], lerp[3]), 'heading': lerp[4], 'bank': lerp[5], 'pitch': lerp[6], 'curvature': lerp[7],
            'bank_steady': lerp[8], 'pitch_steady': lerp[9]}


# ------------------------------------------------------------------ the shots
# Cameras, in the frame of the plane's heading (f forward, l to the left, u up, metres):
#   track: follows the plane at offset off, aimed at the plane + look; lag (s) makes it follow a little late,
#          as a camera car or a drone would; roll: share of the plane's bank the camera leans with;
#          z: an absolute height over the water instead of off's u
#   fixed: stands still where off puts it relative to the plane at time tref (z: absolute height), and pans
#          to follow the plane, lag seconds late
# lens: mm on a 36 mm wide sensor. shake: degrees of handheld shake; near: metres under which the shake
# grows as the plane rushes past. ev: exposure change for the shot, in stops (the shots facing the sun).
SHOTS = [
    dict(name='large_fixe', label='Plan large, fixe', t0=0.0, t1=3.0,
         cam=dict(type='fixed', tref=1.8, off=(3.0, 9.0), z=0.35, lag=0.25, lens=100, fstop=8.0, shake=0.0)),
    dict(name='profil', label='Profil, travelling', t0=3.0, t1=5.2,
         cam=dict(type='track', off=(0.05, 0.75, 0.03), look=(0.05, 0.0, -0.01), lag=0.12, lens=32, fstop=2.8, shake=0.15)),
    dict(name='ras_de_l_eau', label="Au ras de l'eau, il passe a cote", t0=5.2, t1=6.8,
         cam=dict(type='fixed', tref=6.2, off=(0.0, -0.22), z=0.035, lag=0.06, lens=18, fstop=4.0, shake=0.6, near=0.6)),
    dict(name='gros_plan_aile', label="Gros plan, l'aile frole l'eau", t0=6.8, t1=8.6,
         cam=dict(type='track', off=(-0.25, -0.2, 0.0), z=0.025, look=(0.02, -0.05, -0.03), lag=0.08, lens=40, fstop=2.8, shake=0.2)),
    dict(name='virage_arriere', label='Le virage, vu de derriere', t0=8.6, t1=11.4,
         cam=dict(type='track', off=(-1.1, 0.0, 0.22), look=(0.3, 0.0, -0.03), lag=0.25, roll=0.25, lens=45, fstop=4.0, shake=0.2)),
    dict(name='fixe_pivot', label='Plan fixe qui pivote', t0=11.4, t1=13.4,
         cam=dict(type='fixed', tref=12.6, off=(0.0, 2.6), z=0.06, lag=0.15, lens=40, fstop=4.0, shake=0.1, ev=-0.3)),
    dict(name='vue_plongeante', label='Vue plongeante', t0=13.4, t1=15.0,
         cam=dict(type='track', off=(-1.4, 0.8, 1.6), look=(0.6, 0.0, 0.0), lag=0.3, lens=35, fstop=8.0, shake=0.05)),
    dict(name='descente_face', label='Il descend, vu de face', t0=15.0, t1=17.2,
         cam=dict(type='track', off=(0.9, 0.45, -0.03), look=(0.0, 0.0, -0.02), lag=0.1, lens=40, fstop=2.8, shake=0.15, zmin=0.02)),
    dict(name='passage_face', label="Il fonce sur l'objectif", t0=17.2, t1=18.5,
         cam=dict(type='fixed', tref=18.0, off=(0.0, -0.12), z=0.07, lag=0.08, lens=24, fstop=4.0, shake=0.8, near=0.4)),
    dict(name='poursuite_basse', label="Poursuite au ras de l'eau", t0=18.5, t1=20.7,
         cam=dict(type='track', off=(-0.9, 0.15, 0.0), z=0.04, look=(0.2, 0.0, 0.0), lag=0.2, roll=0.15, lens=35, fstop=2.8, shake=0.25, ev=-0.4)),
    dict(name='depart_soleil', label='Il file vers le soleil', t0=20.7, t1=23.7,
         cam=dict(type='fixed', tref=20.2, off=(0.0, 0.35), z=0.12, lag=0.2, lens=100, fstop=5.6, shake=0.05, ev=-0.8)),
]
# shots being worked on one by one, outside the animatic's edit (their flight time may overlap other shots)
EXTRA_SHOTS = [
    # shot 1 of the first renders (the spray), at the new speed: a three-quarter front tracking view that swings
    # to the side; the plane on the right of the frame, its trail to the left (off_end: the camera's offset at the
    # end of the shot, eased; shift: the lens shifted, in frame widths)
    dict(name='trois_quarts_avant', label='Trois-quarts avant, la bruine', t0=0.4, t1=5.4,
         cam=dict(type='track', off=(0.62, -0.55, 0.10), off_end=(-0.10, -0.78, 0.11), look=(0.10, 0.0, -0.09),
                  lag=0.1, lens=26.4, fstop=2.0, shake=0.1, shift=(-0.27, 0.0225)),
         sun_cam=(13.0, 4.5),
         # the simulated wake's strength: the push of a fighter jet's air, not a paper plane's
         wake=dict(gain=6.0),
         # the ruffled water under the blown air is a little matte (more would blur the jet's reflection)
         look=dict(wake_rough=0.08)),
    # tests of the water in the flight's harder moments (same strength as above: the physics stays one)
    # the first banked turn (left, up to 34 degrees, the low wingtip some 8 cm over the water), tracked from
    # the inside of the turn, low and a little behind: the banked plane shows its top, its low wing skims the
    # water on our side (from behind, the camera looked through the spray and the reflection was lost in it);
    # the simulated domain is square (the trail curves)
    dict(name='test_virage', label='Test : le virage', t0=8.4, t1=11.8,
         cam=dict(type='track', off=(-0.45, 0.85, 0.07), look=(0.25, -0.05, -0.05), lag=0.12, roll=0.3,
                  lens=30.0, fstop=2.8, shake=0.12),
         sun_cam=(14.0, 4.5), wake=dict(gain=6.0), sim=dict(size='6.4x6.4', res='2048x2048'),
         look=dict(wake_rough=0.08, spray_curve=0.25)),
    # the lowest pass (down from 10 to 5 cm, the keel some 3 cm over the water), framed as the validated shot
    dict(name='test_ras_eau', label='Test : au ras de l eau', t0=14.8, t1=18.6,
         cam=dict(type='track', off=(0.62, -0.55, 0.08), off_end=(-0.10, -0.78, 0.09), look=(0.10, 0.0, -0.07),
                  lag=0.1, lens=26.4, fstop=2.0, shake=0.1, shift=(-0.27, 0.0225)),
         sun_cam=(13.0, 4.5), wake=dict(gain=6.0), sim=dict(size='6.4x6.4', res='2048x2048'),   # (it flies diagonally)
         look=dict(wake_rough=0.08)),
]
SUN_TIME = 22.5          # the plane flies straight toward the sun in the last shot

# ------------------------------------------------------------------ the flight the film uses
# v2 (validated 2026-12-25): the open path of tools/blender/circuit.py, and the stock of shots filmed on it
# (tools/blender/stock_shots.py). FILM_FLIGHT=v1 brings back the first flight and its animatic (the
# simulations made before that date were made on it).
FLIGHT = os.environ.get('FILM_FLIGHT', 'v2')
if FLIGHT == 'v2':
    import circuit as _circuit
    import stock_shots as _stock
    state = _circuit.state
    END = _circuit.END
    SPEED = _circuit.V0
    SUN_TIME = 56.6      # the way out, wings rocking, toward the sun
    import edit_v2 as _edit
    EXTRA_SHOTS = EXTRA_SHOTS + _stock.STOCK + _edit.edit_shots() + _edit.sims()
    import coverage as _cov          # plan B: every camera over the whole flight (tools/blender/coverage.py)
    EXTRA_SHOTS = EXTRA_SHOTS + _cov.shots() + _cov.sims()

elif FLIGHT == 'loop':
    # the hero's loop (tools/blender/loop_flight.py): a straight flight that comes back as it was every LOOP_T s
    import loop_flight as _loop
    state = _loop.state
    END = _loop.END
    SPEED = _loop.SPEED
    SUN_TIME = _loop.SUN_TIME
    LOOP_T = _loop.LOOP_T
    SHOTS = []
    EXTRA_SHOTS = list(_loop.SHOTS)


def frame_of(t):
    return int(round(t * FPS)) + 1


if __name__ == '__main__':
    for s in SHOTS:
        a, b = state(s['t0']), state(s['t1'])
        print(f"{s['name']:16s} {s['t0']:5.1f}-{s['t1']:5.1f} s  frames {frame_of(s['t0'])}-{frame_of(s['t1']) - 1}  "
              f"height {a['pos'][2] * 100:4.1f}->{b['pos'][2] * 100:4.1f} cm  heading {math.degrees(a['heading']):6.0f}->{math.degrees(b['heading']):6.0f}")
    worst = max((abs(state(i / FPS)['bank']), i / FPS) for i in range(int(END * FPS)))
    print(f'max bank {math.degrees(worst[0]):.0f} deg at {worst[1]:.1f} s; frames {frame_of(END) - 1}')
