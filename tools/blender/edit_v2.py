"""
The edit (v2, proposed 2026-12-25): the 21 shots of the stock kept by the user (all but s03), cut along the one
continuous flight of path v2, in five scenes. Each entry: shot name, start and end (film time = flight time,
seconds), and the fixed cameras' tref moved so the pass happens inside the new window. The flight runs on
past the path's end (straight, wings level) for the last shot; the loop cuts from the sun back to the mist.

  python3 tools/blender/edit_v2.py [--sheet captures/blender/stock/montage_v1.png]
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

SCENES = [
    ("L'arrivée", [
        # v1 panned 80 deg from a fixed point: the plane slid out of frame (lag) and the mist went white then blue;
        # now a boat at 4 m/s alongside: 10 deg of pan, the plane held with room ahead
        ('s01_brume_longue_focale', 0.0, 2.8, dict(tref=1.4, z=0.25, lag=0.0, lead=0.35, drift=4.0, ev=-2.0,
                                                  # the reflection forms 3 m to the side: keep the cat's paws off it
                                                  water=dict(calm_radius=(3.4, 6.0)))),
        # mirrored to the plane's left, as all the scene's side cameras: it flies right to left in every shot
        ('s14_trois_quarts_avant', 2.8, 6.2, dict(off=(0.62, 0.55, 0.10), off_end=(-0.10, 0.78, 0.11), shift=(0.27, 0.0225))),
        # from behind it looked away from the sun (dark blue water, unlike the rest): now from ahead and to the left,
        # high, the plane coming at us with its trail on the light behind it
        ('s02_drone_descente', 6.2, 8.4, dict(off=(2.8, 1.8, 1.5), look=(0.3, 0.0, 0.05), lag=0.3)),
        ('s15_profil_descente', 8.4, 12.8, {}),
    ]),
    ('Le slalom et le grand arc', [
        ('s17_gros_plan_aile', 12.8, 18.4, {}),          # the FPV in the slalom (s16) was taken out by the user
        ('s18_helico_arc', 18.4, 22.0, {}),
        ('s04_centre_du_grand_arc', 22.0, 26.4, dict(tref=24.0)),
    ]),
    ("La ligne rasante", [                                 # (the pop-up, taken out by the user)
        ('s06_face_basse_rasante', 26.4, 29.0, {}),
        ('s05_profil_large_rasant', 29.0, 32.2, {}),
        ('s07_grue_courbe', 32.2, 37.8, {}),
    ]),
    ('Le S et les passages caméra', [
        ('s19_face_S', 37.8, 41.4, {}),
        ('s08_large_haut_S', 41.4, 45.0, {}),
        ('s20_fpv_plongeon', 45.0, 48.0, {}),
        ('s09_passage_camera', 48.0, 50.0, {}),
        ('s10_frole_objectif', 50.0, 51.8, {}),
    ]),
    ('Le virage serré et la sortie', [
        ('s11_virage_serre_interieur', 51.8, 53.0, dict(tref=52.5)),
        ('s12_plongee_virage', 53.0, 54.0, dict(tref=53.5)),
        # it swept -150 deg past the nose to the plane's right: the flight flipped on screen mid-shot. Now the other
        # way, front-left to rear-left, ending behind the plane as the chase that follows
        ('s21_orbite_virage', 54.0, 56.0, dict(orbit=130.0)),
        ('s22_poursuite_sortie', 56.0, 58.6, {}),
        ('s13_sortie_soleil', 58.6, 61.0, dict(tref=58.8)),
    ]),
]


# the user (2026-12-26): the whole film with the plane flying toward the right of the frame in every shot. The
# film is rendered with every side camera on the plane's left (it then flies right to left), and the film is
# mirrored at encoding, as the coverage is. These stock cameras stood on the plane's right: they are mirrored
MIRRORED = {'s17_gros_plan_aile', 's18_helico_arc', 's05_profil_large_rasant', 's07_grue_courbe', 's09_passage_camera',
            's10_frole_objectif', 's12_plongee_virage'}


def mirror(cam):
    """The same camera on the plane's other side (left <-> right)."""
    c = dict(cam)
    for k in ('off', 'off_end', 'look'):
        if c.get(k) is not None:
            v = list(c[k])
            v[1] = -v[1]
            c[k] = tuple(v)
    if 'shift' in c:
        c['shift'] = (-c['shift'][0], c['shift'][1])
    if 'orbit' in c:
        c['orbit'] = -c['orbit']
    return c


# the wave simulations of the edit: one per scene for the close shots (the wake is one, whatever the camera),
# finer than the stock's; the wide shots from high up get their own, larger and coarser
SIM_FINE = dict(size='6.4x6.4', res='2048x2048')        # 3.1 mm cells
SIM_WIDE = dict(size='12.8x12.8', res='1024x1024')      # 12.5 mm: seen from metres up
WIDE_SHOTS = {'s02_drone_descente', 's08_large_haut_S', 's18_helico_arc', 's12_plongee_virage'}


def short(name):
    return name.split('_', 1)[1]


# one sun for the whole film, fixed in the world (film_scene's own: low, ahead of the plane on its way out),
# so that the light stays one from cut to cut; the stock placed it for each camera, and the shots read as
# different places (the user: one sun, and a flight that never flips direction from a shot to the next)
WORLD_SUN = True


def edit_shots():
    """The edit's shots as film shots (names m01_..., the edit's times), each with the simulation it uses."""
    out = []
    for i, s in enumerate(edit()):
        scene_no = next(k for k, (sc, _) in enumerate(SCENES) if sc == s['scene']) + 1
        sim = f"{s['name']}_large" if s['name'] in WIDE_SHOTS else f'scene{scene_no}'
        out.append(dict(s, name=f"m{i + 1:02d}_{short(s['name'])}", stock_name=s['name'], scene_no=scene_no, sim_name=sim,
                        sun_cam=None if WORLD_SUN else s.get('sun_cam')))
    return out


def sims():
    """The simulations as pseudo-shots for tools/blender/wake_sim.py (time range, domain, settings)."""
    out = []
    for k, (scene, shots) in enumerate(SCENES):
        close = [sh for sh in shots if sh[0] not in WIDE_SHOTS]
        if close:
            out.append(dict(name=f'scene{k + 1}', t0=min(sh[1] for sh in close), t1=max(sh[2] for sh in close),
                            sim=SIM_FINE, wake=dict(gain=6.0, behind=2.2)))
        for name, t0, t1, _ in shots:
            if name in WIDE_SHOTS:
                out.append(dict(name=f'{name}_large', t0=t0, t1=t1, sim=SIM_WIDE, wake=dict(gain=6.0, behind=5.0)))
    return out


def edit():
    """The edit as a flat list of shots (stock dicts with the edit's times)."""
    import stock_shots as ST
    by = {s['name']: s for s in ST.STOCK}
    out = []
    for scene, shots in SCENES:
        for name, t0, t1, cam in shots:
            s = dict(by[name], t0=t0, t1=t1, scene=scene)
            cam = dict(cam)
            if 'sun' in cam:                          # the sun is the shot's, not the camera's
                s['sun_cam'] = cam.pop('sun')
            if 'water' in cam:                        # so are the look's settings (water, light)
                s['look'] = dict(s['look'], **cam.pop('water'))
            s['cam'] = dict(s['cam'], **cam)
            if name in MIRRORED:
                s['cam'] = mirror(s['cam'])
            out.append(s)
    return out


if __name__ == '__main__':
    # the storyboard: the key still of each shot (from the stock), in the edit's order, scene by scene
    import stock_shots as ST
    import film_data as FD
    by = {s['name']: s for s in ST.STOCK}

    def key_frame(s):
        d = s['t1'] - s['t0']
        key = s['cam'].get('tref', 0.5 * (s['t0'] + s['t1'])) if s['cam']['type'] == 'fixed' else 0.5 * (s['t0'] + s['t1'])
        return FD.frame_of(min(s['t1'] - 0.2 * d, max(s['t0'] + 0.2 * d, key)))

    FAV = {'s14', 's15', 's17'}
    blocks, n, total = [], 0, 0.0
    for i, (scene, shots) in enumerate(SCENES):
        cards = []
        for name, t0, t1, _cam in shots:
            n += 1
            st = by[name]
            img = f"file://{ROOT}/captures/raw/stock/{name}/f{key_frame(st):04d}.png"
            star = ' ★' if name.split('_')[0] in FAV else ''
            cards.append(f'<div class="card"><img src="{img}"><div class="t"><b>{n}</b><span class="d">{t1 - t0:.1f} s</span></div>'
                         f'<div class="l">{st["label"]}{star}</div><div class="c">plan {int(name[1:3])} du stock · {t0:.1f}–{t1:.1f} s</div></div>')
            total = max(total, t1)
        dur = shots[-1][2] - shots[0][1]
        blocks.append(f'<div class="scene"><h2>Scène {i + 1} — {scene} <span>{shots[0][1]:.0f}–{shots[-1][2]:.0f} s · {dur:.0f} s · '
                      f'{len(shots)} plans</span></h2><div class="row">{"".join(cards)}</div></div>')
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
body{{margin:0;background:#0b1118;color:#e9e4da;font-family:-apple-system,Helvetica,Arial,sans-serif;padding:28px 30px}}
h1{{font-size:36px;margin:0 0 6px}} .sub{{color:#8d97a3;font-size:20px;margin-bottom:26px}}
.scene{{margin-bottom:26px}} h2{{font-size:25px;margin:0 0 10px}} h2 span{{color:#8d97a3;font-weight:400;font-size:19px}}
.row{{display:flex;gap:10px}} .card{{width:296px}} img{{width:296px;height:166px;border-radius:5px;display:block}}
.t{{display:flex;justify-content:space-between;margin-top:6px;font-size:19px}}
.t b{{background:#e9d27a;color:#0b1118;border-radius:12px;padding:0 9px}} .d{{color:#e9d27a;font-weight:600}}
.l{{font-size:17px;margin-top:4px;line-height:1.25}} .c{{font-size:14px;color:#8d97a3;margin-top:3px}}
</style></head><body><h1>Proposition de montage</h1>
<div class="sub">{n} plans, {total:.0f} s, dans l'ordre du vol · la boucle repart du soleil vers la brume · ★ tes préférés</div>
{"".join(blocks)}</body></html>"""
    out = sys.argv[sys.argv.index('--sheet') + 1] if '--sheet' in sys.argv else 'captures/blender/stock/montage_v1.png'
    page = os.path.join(ROOT, out.replace('.png', '.html'))
    open(page, 'w').write(html)
    subprocess.run(['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', '--headless=new', '--disable-gpu',
                    '--hide-scrollbars', '--allow-file-access-from-files',
                    '--user-data-dir=/private/tmp/claude-501/s/558647365839/scratchpad/chrome-headless',
                    '--window-size=1620,1790', f'--screenshot={os.path.join(ROOT, out)}', f'file://{page}'],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print('wrote', out)
