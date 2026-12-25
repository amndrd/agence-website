"""Draws the circuit (circuit.json from tools/blender/circuit.py) as a page: the map seen from above, with the
figures numbered, and the height and bank over time. Writes map.html; render it to a PNG with headless Chrome.
  python3 tools/circuit/map.py captures/blender/circuit/circuit.json captures/blender/circuit/map.html
"""
import json
import math
import sys

src, dst = sys.argv[1], sys.argv[2]
C = json.load(open(src))
P, F = C['points'], C['figures']
SCALE_JET = 1 / 0.0185          # the reflection's scale: 1 m here is 54 m for the real jet

COLORS = ['#7fb8d8', '#5fa2c9', '#e3a95c', '#d9785a', '#c45f7a', '#9a7fd1', '#62b39a', '#e9d27a', '#e06a4e', '#8fb0c8']

xs, ys = [p['x'] for p in P], [p['y'] for p in P]
x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
W = 1600
MAP = dict(x=60, y=150, w=1480, h=int(min(1250, max(700, 1480 * (y1 - y0) / (x1 - x0)))))
H = MAP['y'] + MAP['h'] + 1100
s = min(MAP['w'] / (x1 - x0), MAP['h'] / (y1 - y0)) * 0.82
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2


def mp(x, y):
    return MAP['x'] + MAP['w'] / 2 + (x - cx) * s, MAP['y'] + MAP['h'] / 2 - (y - cy) * s


def fig_of(t):
    return next((i for i, f in enumerate(F) if f['t0'] <= t < f['t1']), len(F) - 1)


out = []
o = out.append
o(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
o('''<defs><linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1b2836"/><stop offset="1" stop-color="#0d151e"/></linearGradient>
<marker id="arr" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#f4efe6"/></marker></defs>''')
o(f'<rect width="{W}" height="{H}" fill="#0b1118"/>')
o('<style>text{font-family:-apple-system,"Helvetica Neue",Helvetica,Arial,sans-serif;fill:#e9e4da}.dim{fill:#8d97a3}.small{font-size:19px}</style>')
o(f'<text x="60" y="70" font-size="40" font-weight="600">La trajectoire — vue du dessus</text>')
o(f'<text x="60" y="112" font-size="22" class="dim">{C["duration"]:.0f} s, {C["length"]:.0f} m parcourus à 5 m/s · '
  f'pour le jet du reflet : {C["length"] * SCALE_JET / 1000:.0f} km à {5 * SCALE_JET * 3.6:.0f} km/h, entre {0.045 * SCALE_JET:.1f} et {0.45 * SCALE_JET:.0f} m au-dessus de l\'eau</text>'.replace('.', ','))
o(f'<rect x="{MAP["x"]}" y="{MAP["y"]}" width="{MAP["w"]}" height="{MAP["h"]}" rx="18" fill="url(#sea)"/>')

# grid every 10 m
g0x, g0y = math.floor(x0 / 10) * 10 - 10, math.floor(y0 / 10) * 10 - 10
gx = g0x
while gx <= x1 + 10:
    a = mp(gx, y0 - 8); b = mp(gx, y1 + 8)
    if MAP['x'] < a[0] < MAP['x'] + MAP['w']:
        o(f'<line x1="{a[0]:.1f}" y1="{MAP["y"] + 10}" x2="{a[0]:.1f}" y2="{MAP["y"] + MAP["h"] - 10}" stroke="#ffffff" stroke-opacity="0.05"/>')
    gx += 10
gy = g0y
while gy <= y1 + 10:
    a = mp(x0, gy)
    if MAP['y'] < a[1] < MAP['y'] + MAP['h']:
        o(f'<line x1="{MAP["x"] + 10}" y1="{a[1]:.1f}" x2="{MAP["x"] + MAP["w"] - 10}" y2="{a[1]:.1f}" stroke="#ffffff" stroke-opacity="0.05"/>')
    gy += 10

# the path, one stroke per figure; width grows as the plane flies lower (a low pass makes a bigger wake)
for i, f in enumerate(F):
    seg = [p for p in P if f['t0'] - 0.03 <= p['t'] <= f['t1'] + 0.03]
    for a, b in zip(seg, seg[1:]):
        (ax, ay), (bx, by) = mp(a['x'], a['y']), mp(b['x'], b['y'])
        wdt = 4 + 12 * max(0.0, (0.11 - a['h']) / 0.065)
        op = 0.95 if a['h'] < 0.2 else 0.45
        o(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{COLORS[i]}" stroke-width="{wdt:.1f}" stroke-opacity="{op}" stroke-linecap="round"/>')

# direction arrows and time ticks every 5 s
for t5 in range(5, int(C['duration']), 5):
    p = min(P, key=lambda q: abs(q['t'] - t5))
    t = p['t']
    if True:
        x, y = mp(p['x'], p['y'])
        hd = p['hd']
        nx, ny = -math.sin(hd), -math.cos(hd)           # left of the path, in screen coordinates
        ax, ay = x + math.cos(hd) * 10, y - math.sin(hd) * 10
        o(f'<line x1="{x - math.cos(hd) * 10:.1f}" y1="{y + math.sin(hd) * 10:.1f}" x2="{ax:.1f}" y2="{ay:.1f}" stroke="#f4efe6" stroke-width="2.5" marker-end="url(#arr)"/>')
        o(f'<text x="{x + nx * 30:.1f}" y="{y + ny * 30 + 6:.1f}" class="dim small" text-anchor="middle">{t:.0f} s</text>')

# numbered badges at each figure's middle, pushed outward from the circuit's centre
mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
for i, f in enumerate(F):
    tm = (f['t0'] + f['t1']) / 2
    p = min(P, key=lambda q: abs(q['t'] - tm))
    dx, dy = p['x'] - mx, p['y'] - my
    d = math.hypot(dx, dy) or 1
    bx, by = mp(p['x'] + dx / d * 7.5, p['y'] + dy / d * 7.5)
    px, py = mp(p['x'], p['y'])
    o(f'<line x1="{px:.1f}" y1="{py:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="{COLORS[i]}" stroke-width="1.5" stroke-opacity="0.7"/>')
    o(f'<circle cx="{bx:.1f}" cy="{by:.1f}" r="21" fill="{COLORS[i]}"/>')
    o(f'<text x="{bx:.1f}" y="{by + 8:.1f}" text-anchor="middle" font-size="23" font-weight="700" style="fill:#0b1118">{i + 1}</text>')

# start / loop point
sx, sy = mp(P[0]['x'], P[0]['y'])
o(f'<circle cx="{sx:.1f}" cy="{sy:.1f}" r="9" fill="#ffffff"/><text x="{sx:.1f}" y="{sy + 40:.1f}" text-anchor="middle" font-size="20" font-weight="600">départ</text>')
ex, ey = mp(P[-1]['x'], P[-1]['y'])
o(f'<rect x="{ex - 8:.1f}" y="{ey - 8:.1f}" width="16" height="16" fill="#ffffff"/><text x="{ex:.1f}" y="{ey + 40:.1f}" text-anchor="middle" font-size="20" font-weight="600">fin (le film reprend au départ)</text>')
# scale bar
bx0, by0 = MAP['x'] + 40, MAP['y'] + 60
o(f'<line x1="{bx0}" y1="{by0}" x2="{bx0 + 10 * s:.1f}" y2="{by0}" stroke="#e9e4da" stroke-width="3"/>')
o(f'<text x="{bx0}" y="{by0 - 12}" class="small">10 m (540 m pour le jet)</text>')
o(f'<text x="{MAP["x"] + MAP["w"] - 40}" y="{by0}" text-anchor="end" class="dim small">trait épais = plus près de l\'eau · pâle = en hauteur</text>')

# legend: the figures
LY = MAP['y'] + MAP['h'] + 50
o(f'<text x="60" y="{LY}" font-size="28" font-weight="600">Les figures</text>')
for i, f in enumerate(F):
    col, row = i % 2, i // 2
    x, y = 60 + col * 760, LY + 45 + row * 66
    o(f'<circle cx="{x + 18}" cy="{y - 7}" r="17" fill="{COLORS[i]}"/><text x="{x + 18}" y="{y}" text-anchor="middle" font-size="19" font-weight="700" style="fill:#0b1118">{i + 1}</text>')
    o(f'<text x="{x + 48}" y="{y - 4}" font-size="22" font-weight="600">{f["label"]}</text>')
    o(f'<text x="{x + 48 + 0}" y="{y + 22}" class="dim small">{f["t0"]:.0f}–{f["t1"]:.0f} s · {f["note"]}</text>')

# profile: height and bank over time
PY = LY + 45 + 5 * 66 + 30
o(f'<text x="60" y="{PY}" font-size="28" font-weight="600">Hauteur et inclinaison au fil du temps</text>')
CH = dict(x=150, w=1390)
T = C['duration']


def tx(t):
    return CH['x'] + t / T * CH['w']


def band(y, h):
    for i, f in enumerate(F):
        o(f'<rect x="{tx(f["t0"]):.1f}" y="{y}" width="{tx(f["t1"]) - tx(f["t0"]):.1f}" height="{h}" fill="{COLORS[i]}" fill-opacity="0.13"/>')
        o(f'<text x="{(tx(f["t0"]) + tx(f["t1"])) / 2:.1f}" y="{y + 22}" text-anchor="middle" font-size="17" font-weight="700" style="fill:{COLORS[i]}">{i + 1}</text>')


hy, hh = PY + 25, 190
band(hy, hh)
hmax = 0.48
pts = ' '.join(f'{tx(p["t"]):.1f},{hy + hh - p["h"] / hmax * hh:.1f}' for p in P)
for v in (0.05, 0.10, 0.20, 0.45):
    yy = hy + hh - v / hmax * hh
    o(f'<line x1="{CH["x"]}" y1="{yy:.1f}" x2="{CH["x"] + CH["w"]}" y2="{yy:.1f}" stroke="#ffffff" stroke-opacity="0.08"/>')
    o(f'<text x="{CH["x"] - 12}" y="{yy + 6:.1f}" text-anchor="end" class="dim small">{v * 100:.0f} cm</text>')
o(f'<polyline points="{pts}" fill="none" stroke="#f4efe6" stroke-width="3"/>')
o(f'<text x="60" y="{hy + hh / 2:.1f}" class="small" transform="rotate(-90 70 {hy + hh / 2:.1f})" text-anchor="middle">hauteur</text>')

by, bh = hy + hh + 25, 170
band(by, bh)
bmax = 40
mid = by + bh / 2
o(f'<line x1="{CH["x"]}" y1="{mid}" x2="{CH["x"] + CH["w"]}" y2="{mid}" stroke="#ffffff" stroke-opacity="0.2"/>')
for v in (-30, 30):
    yy = mid - v / bmax * bh / 2
    o(f'<line x1="{CH["x"]}" y1="{yy:.1f}" x2="{CH["x"] + CH["w"]}" y2="{yy:.1f}" stroke="#ffffff" stroke-opacity="0.08"/>')
o(f'<text x="{CH["x"] - 12}" y="{mid - 30 / bmax * bh / 2 + 6:.1f}" text-anchor="end" class="dim small">30° g.</text>')
o(f'<text x="{CH["x"] - 12}" y="{mid + 30 / bmax * bh / 2 + 6:.1f}" text-anchor="end" class="dim small">30° d.</text>')
pts = ' '.join(f'{tx(p["t"]):.1f},{mid + p["bank"] / bmax * bh / 2:.1f}' for p in P)   # bank < 0: left wing down, drawn up
o(f'<polyline points="{pts}" fill="none" stroke="#f4efe6" stroke-width="3"/>')
o(f'<text x="60" y="{mid:.1f}" class="small" transform="rotate(-90 70 {mid:.1f})" text-anchor="middle">inclinaison</text>')
for t in range(0, int(T) + 1, 10):
    o(f'<text x="{tx(t):.1f}" y="{by + bh + 30}" text-anchor="middle" class="dim small">{t} s</text>')
o('</svg>')

html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><title>Circuit</title><style>html,body{margin:0;background:#0b1118}</style></head><body>'
        + '\n'.join(out) + '</body></html>')
open(dst, 'w').write(html)
print('wrote', dst, f'{W}x{H}')
