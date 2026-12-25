"""
The plane's whole flight over the sea (v2 of the flight): an open path that the film repeats.

Everything changes smoothly, as in a real flight: the path's curvature never jumps (each turn eases in and
out over a second or more, so the plane rolls in progressively, never "straight, then a sudden arc"), the
bank follows the curvature (a coordinated turn: tan(bank) = V^2 k / g, rolled in a little before), the
height eases between levels (before a tight turn, so the wingtips stay clear), and the speed trades with
height (V^2 = V0^2 - 2 g (h - h_ref): slower at the top of a climb, faster after a dive).

Same interface as film_data's flight: state(t) -> pos, heading, bank, pitch, curvature, bank_steady,
pitch_steady, speed. Run it to print the figures and write the JSON the map is drawn from:
  python3 tools/blender/circuit.py [--json captures/blender/circuit/circuit.json]
"""
import json
import math
import os
import sys

FPS = 24
G = 9.81
V0 = 5.0                 # m/s at the reference height (a well-thrown paper plane gliding)
H_REF = 0.08             # m
BANK_LEAD = 0.25         # s: the plane rolls in a little before the path curves
TRIM_PITCH = math.radians(2.0)


def smoother(x):
    """0 -> 1 with zero first and second derivatives at both ends (no jerk)."""
    x = min(1.0, max(0.0, x))
    return x * x * x * (x * (6 * x - 15) + 10)


def window(t, a, b, ramp):
    """1 between a and b, easing in over [a, a + ramp] and out over [b - ramp, b]."""
    return smoother((t - a) / ramp) * (1.0 - smoother((t - (b - ramp)) / ramp))


# ------------------------------------------------------------------ the figures
# An open path that the film repeats (the loop is made by the edit, not by flying back to the start).
# Figures 1-4 as the user liked them (opening curve, descent, zigzag slalom, wide arc, stopped heading
# north-west), then the line the user drew: a pop-up on the north-west straight, a long gentle curve to the
# right, an S low over the water (left, then right), a long low curve to the left for the flybys, a tight
# left turn and the way out with a wing salute. Turns are given by how far they turn (degrees, > 0 to the
# left) and how long they take: heading change = V k (duration - ramp) with these windows.
def k_for(deg, dur, ramp):
    return math.radians(deg) / (V0 * (dur - ramp))


def turn_note(deg, dur, ramp):
    k = k_for(deg, dur, ramp)
    side = 'gauche' if deg > 0 else 'droite'
    return f'{abs(deg):.0f} degrés à {side}, rayon {1 / abs(k):.0f} m, inclinaison {math.degrees(math.atan(V0 * V0 * abs(k) / G)):.0f} degrés'


def figures():
    F = []
    t = 0.0

    def add(name, label, dur, note, turns=(), **kw):
        """turns: (degrees, duration, ramp), laid end to end from the figure's start."""
        nonlocal t
        ts, u = [], t
        for deg, d, ramp in turns:
            ts.append((u, u + d, k_for(deg, d, ramp), ramp))
            u += d
        F.append(dict(name=name, label=label, t0=t, t1=t + dur, note=note, turns=ts, **kw))
        t += dur

    add('ouverture', 'Ouverture : longue courbe très douce', 7.0, turn_note(20, 7.0, 2.0), turns=[(20, 7.0, 2.0)], h=0.10)
    add('descente', "Descente au ras de l'eau", 4.0, 'de 10 à 5 cm, ailes à plat', h=0.05)
    add('slalom', 'Slalom en zigzag', 7.0, '4 virages alternés, rayon 6 m, inclinaison 23 degrés', zigzag=(0.17, 3.5), h=0.085)
    add('grand_arc', 'Grand arc large', 8.5, turn_note(122, 8.5, 2.6), turns=[(122, 8.5, 2.6)], h=0.09)
    # (a pop-up to 45 cm flew here until the user chose to stay low: 'j'aime bien poursuivre le jet à ras l'eau')
    add('ligne_basse', "Ligne au ras de l'eau", 5.4, 'ligne droite, ailes à plat, à 5 cm', h=0.05)
    add('courbe_droite', 'Longue courbe douce à droite', 6.5, turn_note(-46, 6.5, 2.0), turns=[(-46, 6.5, 2.0)], h=0.08)
    add('s_rasant', "S au ras de l'eau", 7.0, 'gauche 75 degrés (rayon 15 m) puis droite 53 degrés (rayon 11 m), à 6 cm',
        turns=[(75, 4.0, 1.3), (-53, 3.0, 1.0)], h=0.062)
    add('courbe_rasante', 'Longue courbe rasante (passages caméra)', 6.6, turn_note(54, 6.6, 2.0) + ', à 5 cm',
        turns=[(54, 6.6, 2.0)], h=0.048)
    add('virage_serre', 'Virage serré', 2.6, turn_note(80, 2.6, 1.1), turns=[(80, 2.6, 1.1)], h=0.10)
    add('sortie', 'Sortie : salut des ailes', 4.6, 'ligne droite, il balance les ailes', rock=(math.radians(16), 1.4), h=0.09)
    return F, t


def programs(F):
    """Curvature, extra bank and height as functions of time (seconds from the loop's start)."""
    def curvature(t):
        k = 0.0
        for f in F:
            for a, b, kk, ramp in f.get('turns', ()):
                if a <= t <= b:
                    k += kk * window(t, a, b, ramp)
            if 'zigzag' in f and f['t0'] <= t <= f['t1']:
                # the heading swings evenly to either side of the line and comes back to it (the curvature is
                # its rate of change), so the path weaves across the line instead of stepping sideways
                amp, period = f['zigzag']
                d = f['t1'] - f['t0']
                omega = 2 * math.pi / period
                swing = amp * V0 / omega

                def psi(u):
                    return swing * math.sin(omega * (u - f['t0'])) * window(u, f['t0'], f['t1'], 1.4)
                e = 1e-3
                k += (psi(t + e) - psi(t - e)) / (2 * e * V0)
            if 'slalom' in f:
                amp, period = f['slalom']
                d = f['t1'] - f['t0']
                if f['t0'] <= t <= f['t1']:
                    k += amp * math.sin(2 * math.pi * (t - f['t0']) / period) * window(t, f['t0'], f['t1'], min(0.9, d / 4))
        return k

    def rock(t):
        b = 0.0
        for f in F:
            if 'rock' in f and f['t0'] <= t <= f['t1']:
                amp, period = f['rock']
                b += amp * math.sin(2 * math.pi * (t - f['t0']) / period) * window(t, f['t0'], f['t1'], 0.6)
        return b

    # heights: each figure's height is reached over 1.5 s around its start, mostly before it (a pilot climbs
    # before rolling into a tight turn, so the wingtips stay clear of the water); the pop-up climbs and dives
    levels = []
    for f in F:
        levels.append((f['t0'] - 0.9, f['t0'] + 0.6, f['h']))

    def height(t):
        h = F[0]['h']                        # before the start: the opening's height
        for a, b, hh in levels:
            h = h + (hh - h) * smoother((t - a) / (b - a))
        for f in F:
            if 'popup' in f:
                top = f['popup'][0]
                a, b = f['t0'], f['t1']
                # up over 40 %, a short float, down over 40 %
                u = smoother((t - (a + 0.1 * (b - a))) / (0.35 * (b - a))) * (1 - smoother((t - (a + 0.55 * (b - a))) / (0.35 * (b - a))))
                h += (top - f['h']) * u
        return h

    return curvature, rock, height


T_BEFORE, T_AFTER = 3.0, 3.0        # s of straight flight before the start and after the end


def integrate(dt):
    F, T = figures()
    curvature, rock, height = programs(F)
    x = y = psi = 0.0
    out = []
    n0, n1 = int(round(T_BEFORE / dt)), int(round((T + T_AFTER) / dt))
    for i in range(-n0, n1 + 1):
        t = i * dt
        h = height(t)
        v = math.sqrt(max(1.0, V0 * V0 - 2 * G * (h - H_REF)))
        k = curvature(t)
        dh = (height(t + dt) - height(t - dt)) / (2 * dt)
        bank0 = -math.atan(v * v * curvature(t + BANK_LEAD) / G) + rock(t)
        pitch0 = math.atan2(dh, v) + TRIM_PITCH
        out.append([t, x, y, h, psi, bank0, pitch0, k, v])
        psi += v * k * dt
        x += v * math.cos(psi) * dt
        y += v * math.sin(psi) * dt
    # (a shift meant to put the film's start at the origin moved only the points before it, through an alias:
    # the plane jumped 15 m at t = 0. The points after the start, which every render and simulation used, stay
    # where they were: the path simply starts 15 m from the origin)
    return F, T, out


DT = 1 / (FPS * 8)
FIGURES, END, _base = integrate(DT)


def _flutter(t):
    """A light paper plane is never perfectly still (the jet, its reflection, keeps the steady attitude)."""
    return (math.radians(1.5) * math.sin(2 * math.pi * 1.3 * t + 0.4) + math.radians(0.8) * math.sin(2 * math.pi * 2.9 * t),
            math.radians(0.8) * math.sin(2 * math.pi * 1.1 * t + 1.7),
            0.004 * math.sin(2 * math.pi * 0.9 * t))


def figure_at(t):
    return next((f for f in FIGURES if f['t0'] <= t < f['t1']), FIGURES[-1])


def state(t):
    """Where the plane is at time t (from T_BEFORE before the start to T_AFTER after the end)."""
    u = (t + T_BEFORE) / DT
    i = max(0, min(len(_base) - 2, int(math.floor(u))))
    f = min(1.0, max(0.0, u - i))
    a, b = _base[i], _base[i + 1]
    L = [a[j] + (b[j] - a[j]) * f for j in range(9)]
    psi = L[4]
    db, dp, dz = _flutter(t)
    return {'pos': (L[1], L[2], L[3] + dz), 'heading': psi, 'bank': L[5] + db, 'pitch': L[6] + dp,
            'curvature': L[7], 'bank_steady': L[5], 'pitch_steady': L[6], 'speed': L[8]}


# how far the reflection (the jet at film_scene's scale) reaches below the plane's middle, by bank (degrees),
# measured on the model: the plane must fly higher than this plus 8 mm, or the jet is shrunk to stay dry
JET_DEPTH = {0: 0.0381, 4: 0.0393, 8: 0.0421, 12: 0.0503, 16: 0.0583, 20: 0.0661, 24: 0.0736, 28: 0.0807,
             32: 0.0875, 36: 0.0938, 40: 0.0998}
JET_CLEARANCE = 0.008


def jet_depth(bank):
    b = min(40.0, abs(math.degrees(bank)))
    k0 = int(b // 4) * 4
    k1 = min(40, k0 + 4)
    return JET_DEPTH[k0] + (JET_DEPTH[k1] - JET_DEPTH[k0]) * ((b - k0) / 4 if k1 > k0 else 0)


def frame_of(t):
    return int(round(t * FPS)) + 1


if __name__ == '__main__':
    inside = [o for o in _base if 0 <= o[0] <= END]
    length = sum(math.hypot(b[1] - a[1], b[2] - a[2]) for a, b in zip(inside, inside[1:]))
    xs, ys = [o[1] for o in inside], [o[2] for o in inside]
    print(f'path: {END:.1f} s, {len(FIGURES)} figures, {length:.0f} m, extent {max(xs) - min(xs):.0f} x {max(ys) - min(ys):.0f} m, '
          f'ends heading {math.degrees(inside[-1][4]):.0f} deg')
    for f in FIGURES:
        seg = [o for o in inside if f['t0'] <= o[0] < f['t1']]
        size = min(min(1.0, (o[3] - JET_CLEARANCE) / jet_depth(o[5])) for o in seg)
        print(f"{f['t0']:5.1f}-{f['t1']:5.1f}  {f['label']:42s} h {min(o[3] for o in seg) * 100:4.1f}-{max(o[3] for o in seg) * 100:4.1f} cm  "
              f"bank max {max(abs(math.degrees(o[5])) for o in seg):4.1f}  heading {math.degrees(seg[0][4]):4.0f}->{math.degrees(seg[-1][4]):4.0f}  "
              f"jet size {size * 100:3.0f} %")
    if '--json' in sys.argv:
        path = sys.argv[sys.argv.index('--json') + 1]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        step = int(round(0.05 / DT))
        pts = [dict(t=round(o[0], 3), x=round(o[1], 3), y=round(o[2], 3), h=round(o[3], 4), hd=round(o[4], 4),
                    bank=round(math.degrees(o[5]), 2), v=round(o[8], 3), k=round(o[7], 4)) for o in inside[::step]]
        figs = [dict(name=f['name'], label=f['label'], t0=round(f['t0'], 2), t1=round(f['t1'], 2), note=f['note'], h=f['h'])
                for f in FIGURES]
        with open(path, 'w') as fh:
            json.dump(dict(duration=END, length=length, points=pts, figures=figs), fh)
        print('wrote', path)
