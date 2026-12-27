"""
The hero's loop (the user, 2026-12-26): one shot, played over and over behind the hero section, the reprise
invisible. The paper plane flies straight on at a steady speed, low over the water, and the camera holds on it.

Everything in the shot comes back exactly as it was after LOOP_T seconds:
- the flight: straight along +X at SPEED; the paper's flutter has only frequencies that are multiples of
  1 / LOOP_T (1.3, 2.9, 1.1 and 0.9 Hz: whole numbers of cycles in 10 s);
- the camera: its offsets and its shake also on multiples of 1 / LOOP_T;
- the water: the background waves, the gusts and the mist are made periodic for a camera that moves SPEED *
  LOOP_T metres per loop (film_scene), and the plane's own waves are simulated with a periodic push (wake_sim).
Since the heading never changes, the sun stays at the same angle to the plane and the camera: the light is one
for the whole loop.

  FILM_FLIGHT=loop python3 tools/blender/loop_flight.py     # the shots and their frames
"""
import math

FPS = 24
LOOP_T = 10.0            # s: the loop (240 frames)
SPEED = 5.0              # m/s, as the film
HEIGHT = 0.095           # m: the paper's middle over the water (the frame the user chose: 9.7 cm)
PITCH = math.radians(2.0)    # the glide's nose-up attitude, as in that frame
END = LOOP_T
SUN_TIME = 0.0           # (the heading is 0 all along: the sun's azimuth is LOOK['sun_az'] from +X)


def _flutter(t):
    """The light paper's wobble (bank, pitch, height), as in the film: every frequency a multiple of 0.1 Hz."""
    return (math.radians(1.5) * math.sin(2 * math.pi * 1.3 * t + 0.4) + math.radians(0.8) * math.sin(2 * math.pi * 2.9 * t),
            math.radians(0.8) * math.sin(2 * math.pi * 1.1 * t + 1.7),
            0.004 * math.sin(2 * math.pi * 0.9 * t))


def state(t):
    db, dp, dz = _flutter(t)
    return {'pos': (SPEED * t, 0.0, HEIGHT + dz), 'heading': 0.0, 'bank': db, 'pitch': PITCH + dp, 'curvature': 0.0,
            'bank_steady': 0.0, 'pitch_steady': PITCH, 'speed': SPEED}


def frame_of(t):
    return int(round(t * FPS)) + 1


# the camera of the frame the user chose (film shot 2 at 3.17 s, the three-quarter front of the stock, s14),
# on the plane's right this time (the plane flies to the right of the frame without mirroring the film), the sun
# mirrored with it: low, 111 deg from the heading, behind the plane as the camera sees it (backlit, golden)
def _quintic(x, T, p0, v0, a0, p1, v1, a1):
    """From (p0, v0, a0) to (p1, v1, a1) in T seconds: position, speed and acceleration all join up."""
    h = p1 - p0 - v0 * T - a0 * T * T / 2
    hv, ha = (v1 - v0 - a0 * T) * T, (a1 - a0) * T * T
    c3, c4, c5 = 10 * h - 4 * hv + ha / 2, -15 * h + 7 * hv - ha, 6 * h - 3 * hv + ha / 2
    u = x / T
    return p0 + v0 * x + a0 * x * x / 2 + c3 * u ** 3 + c4 * u ** 4 + c5 * u ** 5


def catch_up(x, it):
    """The intro's gap between the plane and its place, x seconds in (1: where it starts, 0: in place). As in action
    films (the user): it comes in with too much speed, goes a little past its place ('over'), then drops back into it."""
    T1, T2 = it['attack'], it['dur'] - it['attack']
    if x <= 0:
        return 1.0 + it['v0'] * x
    if x >= it['dur']:
        return 0.0
    if x < T1:
        return _quintic(x, T1, 1.0, it['v0'], 0.0, -it['over'], 0.0, it['a1'])
    return _quintic(x - T1, T2, -it['over'], 0.0, it['a1'], 0.0, 0.0, 0.0)


def intro_bank(x, it):
    """The plane's lean during the intro (radians), x seconds in: it leans in as it comes up, then levels out while it
    drops back into its place (the user: a few degrees, not too much); flat again before the loop takes over."""
    def ease(e0, e1):
        u = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
        return u ** 3 * (10 - 15 * u + 6 * u * u)
    return math.radians(it.get('bank', 0.0)) * (0.3 + 0.7 * ease(-0.3, 1.5)) * (1.0 - ease(it['attack'] - 0.25, it['dur'] - 0.2))


SHOTS = [
    dict(name='boucle_34', label='Boucle : trois-quarts avant', t0=0.0, t1=LOOP_T,
         cam=dict(type='track', off=(0.597, -0.557, 0.100), look=(0.10, 0.0, -0.09), lag=0.0, lens=26.4, fstop=2.0,
                  shake=0.1, shift=(-0.27, 0.0225),
                  # a slow float of a few centimetres (forward, sideways, up), as a camera boat holding on it
                  float=(0.03, 0.02, 0.008)),
         sun_cam=None,
         # the water near the plane, fine (3.1 mm), long behind it: the waves and the blown air of the first 7 m
         wake=dict(gain=6.0, warmup=6.0, loop=LOOP_T, behind=3.6),
         sim=dict(size='9.6x4.8', res='3072x1536'),
         look=dict(sun_az=111.0, sun_el=4.5, wake_rough=0.08, fog_banks=(0.0, 90.0, 2.5), jet_fx=1.0, streak_strength=0.0,
                   bloom=0.25, bloom_threshold=1.2, bloom_size=0.7, dispersion=0.006,
                   max_subdiv=6, trail_mode='surface', trail_tau=9.0, spray_step=0.009, volume_bounces=1,
                   wake_gain=3.0,
                   # a light spray and a sharper lens: the waves must read (the user, 2026-12-26)
                   spray_density=9.0, spray_sun=0.25, fstop=5.6,
                   # the paper the user chose ("naturel")
                   paper_relief=0.8, paper_mottle=0.06, paper_translucency=0.38, paper_through='#f7e3c2',
                   fill_power=3.0, fill_color='#f3e9dc',
                   # the jet stays a dark, guessed shape with a thin rim: too well lit, it looks like a 3D model (the user)
                   jet_rim=9.0, jet_rim_az=125.0, jet_rim_el=-3.0, water_roughness=0.045)),
    # the waves far behind (1.6 cm): the same push on a domain 32 m long, so the waves the plane made are still
    # there long after it has passed (the user: real waves that do not vanish behind it); blended with the fine
    # domain around the plane by film_scene (--wake-far)
    dict(name='boucle_large', label='Boucle : les vagues au loin', t0=0.0, t1=LOOP_T, cam=dict(type='track', off=(1, 0, 0)),
         wake=dict(gain=6.0, warmup=16.0, loop=LOOP_T, behind=13.0, dt=1 / 48, substeps=6, sponge=1.2, drop_flux=0.0),
         sim=dict(size='32x16', res='2048x1024')),
]


if __name__ == '__main__':
    for s in SHOTS:
        print(s['name'], frame_of(s['t0']), frame_of(s['t1']) - 1)


# the hero's intro, played once when a visitor arrives, then the loop takes over: the plane flies its loop (the last
# INTRO_T seconds of it, so the waves behind it are the loop's own), the camera starts ahead and is caught up
# (the user, 2026-12-26: the camera does the move; the plane is already in frame and settles into its place, no
# long entrance). Its last frame is the loop's first: frames (LOOP_T - INTRO_T) * FPS + 1 .. LOOP_T * FPS
INTRO_T = 4.25            # 102 frames: 2.55 s to come up (faster broke the rhythm, the user), 1.7 s to settle
# The camera keeps the loop's exact orientation (off and look shift together: no pan, no re-aiming) and only starts
# ahead, a little slower than the plane: the plane comes up from behind, on the left, goes a little past its place and drops back into it (catch_up).
INTROS = {'boucle_intro': (1.5, 0.15, 0.0),       # straight ahead along the flight: it comes from far behind
          'boucle_intro_b': (0.85, 0.42, 0.0)}    # nearer the plane's line: it comes in from the frame's left edge
for _name, _off in INTROS.items():
    _intro = dict(SHOTS[0], name=_name, label='Intro : le jet rattrape la caméra', t0=LOOP_T - INTRO_T, t1=LOOP_T)
    _intro['cam'] = dict(SHOTS[0]['cam'], intro=dict(t_end=LOOP_T, dur=INTRO_T, over=0.085, attack=2.55, v0=-0.4, a1=0.45, bank=4.0, off=_off, look=_off))
    SHOTS.append(_intro)
