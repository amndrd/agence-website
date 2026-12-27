"""
Coverage (plan B, chosen by the user on 2026-12-25): every camera of the stock films the whole flight, as a film
crew covers a scene from every angle, and the edit is chosen afterwards in post.

One world sun for the whole film, and every side camera on the plane's left: the plane then crosses every frame
the same way. The user wants it to fly toward the right of the frame, so the coverage clips are mirrored at
encoding (a mirrored image is the same film with the world mirrored: the plane and the jet are symmetric).

How each camera covers the flight:
  - follow: a camera that tracks the plane at a fixed offset films the whole flight in one continuous take;
  - cycle: a tracking camera with a move (a crane, a dive, an orbit) plays it forward, then back, and so on;
  - relay: a camera standing still, panning after the plane, is put back in place every `win` seconds (one pass
    each time: the plane comes, passes it, goes on), as a crew moving the camera along the course.
The flight is rendered scene by scene (the wave simulations are made per scene of edit_v2), at proxy quality:
small, few samples, 12 frames a second (every other film frame). The shots chosen are rendered again properly.

  python3 tools/blender/coverage.py          # the cameras and their windows
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

FLIGHT_END = 61.0                    # the edit's end (the flight runs straight on past the path's end, 59.2 s)
SIM_WIDE = dict(size='12.8x12.8', res='1024x1024')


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


# (number, stock shot, how it covers, settings over the stock camera, mirrored to the left, window or move length s,
#  wide simulation)
CAMERAS = [
    # the edit's versions of scene 1 (a boat alongside; the three-quarter view mirrored; the drone ahead, high)
    ('c01', 's01_brume_longue_focale', 'relay', dict(z=0.25, lag=0.0, lead=0.35, drift=4.0, ev=-2.0), False, 4.0, False),
    ('c02', 's02_drone_descente', 'follow', dict(off=(2.8, 1.8, 1.5), look=(0.3, 0.0, 0.05), lag=0.3), False, None, True),
    ('c04', 's04_centre_du_grand_arc', 'relay', {}, False, 4.5, False),
    ('c05', 's05_profil_large_rasant', 'follow', {}, True, None, False),
    ('c06', 's06_face_basse_rasante', 'cycle', {}, False, 5.0, False),
    ('c07', 's07_grue_courbe', 'cycle', {}, True, 5.5, True),
    ('c08', 's08_large_haut_S', 'follow', {}, False, None, True),
    ('c09', 's09_passage_camera', 'relay', {}, True, 3.0, False),
    ('c10', 's10_frole_objectif', 'relay', {}, True, 2.5, False),
    ('c11', 's11_virage_serre_interieur', 'relay', {}, False, 3.0, False),
    ('c12', 's12_plongee_virage', 'relay', {}, True, 3.5, True),
    ('c13', 's13_sortie_soleil', 'relay', {}, False, 4.0, False),
    # the user (2026-12-26): the back-and-forth every 5 s is too repetitive; the camera now drifts slowly and
    # irregularly along the stock move (three-quarter front <-> near profile), the loop closing at 61 s.
    # The cycling take is kept aside (captures/raw/couverture_c14_aller_retour)
    ('c14', 's14_trois_quarts_avant', 'follow', dict(wander=dict(mid=0.5, waves=((0.21, 30.5, 0.0), (0.14, 61.0 / 3, 0.0)))),
     True, None, False),
    ('c15', 's15_profil_descente', 'follow', {}, False, None, False),
    ('c17', 's17_gros_plan_aile', 'follow', {}, True, None, False),
    ('c18', 's18_helico_arc', 'follow', {}, True, None, True),
    ('c19', 's19_face_S', 'follow', {}, False, None, False),
    ('c20', 's20_fpv_plongeon', 'cycle', {}, False, 5.2, False),
    ('c21', 's21_orbite_virage', 'cycle', {}, False, 4.0, False),
    ('c22', 's22_poursuite_sortie', 'follow', {}, False, None, False),
]
# the look's settings a camera keeps from the edit (scene 1's long lens: calm water where its reflection forms)
LOOKS = {'c01': dict(calm_radius=(3.4, 6.0))}


def scenes():
    """The flight cut as the edit's scenes (one wave simulation each): [(number, t0, t1)]."""
    import edit_v2 as E
    out = []
    for k, (_name, shots) in enumerate(E.SCENES):
        out.append((k + 1, min(sh[1] for sh in shots), max(sh[2] for sh in shots)))
    return out


def camera(num):
    import stock_shots as ST
    row = next(r for r in CAMERAS if r[0] == num)
    _n, stock, kind, over, mir, length, wide = row
    st = next(s for s in ST.STOCK if s['name'] == stock)
    cam = dict(st['cam'], **over)
    if mir:
        cam = mirror(cam)
    pass_at = (st['cam']['tref'] - st['t0']) / (st['t1'] - st['t0']) if st['cam']['type'] == 'fixed' else 0.5
    return dict(num=num, stock=stock, kind=kind, cam=cam, length=length, wide=wide, label=st['label'], pass_at=pass_at,
                look=dict(st['look'], **LOOKS.get(num, {})))


def windows(num, scene_no):
    """The shots one camera films in one scene: one take for follow and cycle, one per pass for relay."""
    c = camera(num)
    sc, t0, t1 = next(s for s in scenes() if s[0] == scene_no)
    name = f"{num}_{c['stock'].split('_', 1)[1]}"
    sim = f'scene{scene_no}_large' if c['wide'] else f'scene{scene_no}'
    base = dict(label=c['label'], sun_cam=None, look=c['look'], sim_name=sim, coverage=num, scene_no=scene_no)
    if c['kind'] != 'relay':
        cam = dict(c['cam'])
        if c['kind'] == 'cycle':
            cam.update(cycle=c['length'], cycle_t0=0.0)        # one clock for the whole flight: no jump between scenes
        return [dict(base, name=f'{name}_sc{scene_no}', t0=t0, t1=t1, cam=cam)]
    n = max(1, round((t1 - t0) / c['length']))
    w = (t1 - t0) / n
    out = []
    for k in range(n):
        a, b = t0 + k * w, t0 + (k + 1) * w
        # the plane passes the camera at the same moment of the window as in the stock shot (mostly the middle;
        # the exit's camera sees it pass early, then fly away)
        out.append(dict(base, name=f'{name}_sc{scene_no}_p{k + 1}', t0=a, t1=b, cam=dict(c['cam'], tref=a + c['pass_at'] * w)))
    return out


def shots():
    return [w for num, *_ in CAMERAS for sc, _a, _b in scenes() for w in windows(num, sc)]


def sims():
    """The wide simulations, per scene, for the cameras high up (the close ones use edit_v2's per scene)."""
    return [dict(name=f'scene{sc}_large', t0=a, t1=b, sim=SIM_WIDE, wake=dict(gain=6.0, behind=5.0)) for sc, a, b in scenes()]


if __name__ == '__main__':
    for num, *_ in CAMERAS:
        c = camera(num)
        ws = [w for sc, _a, _b in scenes() for w in windows(num, sc)]
        print(f"{num} {c['kind']:6s} {len(ws):2d} shots  {c['label']}")
    print(len(shots()), 'shots;', [(s['name'], s['t0'], s['t1']) for s in sims()])
