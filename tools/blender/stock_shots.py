"""
The stock of shots filmed on the validated flight (tools/blender/circuit.py, path v2): many cameras on each
figure, to choose from before the edit. Shot as stills first (start, middle, end of each shot), with a coarse
wave simulation; the shots kept are then worked one by one at full quality.

What the research on films and commercials says, and how it is used here:
  - Top Gun: Maverick splits its flying into ground-to-air (cameras on the ground that pan with the jets: they
    give the speed), air-to-air (chase cameras: they give the geography, but the jets seem to float) and
    onboard. Long lenses everywhere, with foreground passing through the frame; backlight whenever possible;
    level, straight flight is dull: bank, climb, turn.  -> reel 1 (from the water) and reel 2 (in flight).
  - FPV drones: low "surfing" chases that match the subject's speed, dives that pull out just over the
    surface, and a slow wide shot after an intense run, to breathe.
  - Airshow panning: pan with the plane, the background smears (motion blur on the water sells speed).
  - The user's rule: the closer to the water, the tighter the shot; the higher, the wider.

Cameras (as in film_data): track follows the plane at an offset (f forward, l left, u up, metres, in the
frame of its heading, `lag` seconds late), aimed at the plane + look; off_end eases the offset to another by
the end of the shot (cranes, dives); orbit turns the offset around the plane (degrees, > 0 to the left);
roll: share of the plane's bank the camera leans with; z: an absolute height. fixed stands still where off
puts it relative to the plane at time tref (z absolute) and pans after the plane. sun_cam: the sun's place,
degrees right of the camera's view at the middle of the shot, and height (cinematographers cheat the sun).
sim: the wave simulation's domain (coarse for the stock); wake: its settings.
"""

TIGHT = dict(size='6.4x6.4', res='512x512')            # 12.5 mm cells, around the plane
WIDE = dict(size='12.8x12.8', res='1024x1024')         # the same cells, a longer trail for the wide shots
COMMON_LOOK = dict(wake_rough=0.08)


def shot(name, label, figure, t0, t1, cam, sun=(15.0, 4.5), sim=TIGHT, behind=2.2, look=None):
    return dict(name=name, label=label, figure=figure, t0=t0, t1=t1, cam=cam, sun_cam=sun, sim=sim,
                wake=dict(gain=6.0, behind=behind), look=dict(COMMON_LOOK, **(look or {})), stock=True)


STOCK = [
    # ------------------------------------------------------------ reel 1: from the water, and wide
    shot('s01_brume_longue_focale', 'Longue focale depuis le côté : il traverse la brume', 1, 0.5, 5.5,
         dict(type='fixed', tref=3.0, off=(0.0, 8.0), z=0.10, lag=0.3, lens=180, fstop=4.0, shake=0.05),
         sun=(35.0, 4.5)),
    shot('s02_drone_descente', 'Drone haut : il descend, le sillage naît', 2, 6.5, 11.5,
         dict(type='track', off=(-3.0, 2.0, 2.2), look=(1.5, 0.0, 0.0), lag=0.4, lens=35, fstop=8.0, shake=0.05),
         sim=WIDE, behind=5.0),
    shot('s03_vertical_slalom', 'Vue verticale : le slalom dessine ses S', 3, 11.5, 17.5,
         dict(type='track', off=(-0.85, 0.0, 3.2), look=(-0.8, 0.0, 0.0), lag=0.3, lens=28, fstop=8.0, shake=0.03),
         sun=(60.0, 6.0)),
    shot('s04_centre_du_grand_arc', 'Au centre du grand arc : il tourne autour de nous', 4, 19.5, 25.0,
         dict(type='fixed', tref=22.2, off=(0.0, 6.0), z=0.10, lag=0.25, lens=100, fstop=4.0, shake=0.05),
         sun=(40.0, 4.5)),
    # (figure 5 was a pop-up; the user chose to stay low, and these two cameras now film the low line)
    shot('s05_profil_large_rasant', 'Profil large : il file au ras de l\'eau, son sillage derrière lui', 5, 26.6, 31.8,
         dict(type='track', off=(0.3, -3.5, 0.25), z=0.15, look=(0.0, 0.0, 0.0), lag=0.2, lens=40, fstop=5.6, shake=0.05)),
    shot('s06_face_basse_rasante', 'De face, caméra basse : il fonce sur nous au ras de l\'eau', 5, 26.5, 31.5,
         dict(type='track', off=(2.4, 0.35, 0.0), off_end=(0.9, 0.2, 0.0), z=0.04, look=(0.0, 0.0, 0.0), lag=0.15, lens=32,
              fstop=2.8, shake=0.15)),
    shot('s07_grue_courbe', 'Grue : du reflet au plan large', 6, 32.5, 38.0,
         dict(type='track', off=(0.5, -0.6, 0.02), off_end=(-1.2, -1.2, 1.4), look=(0.2, 0.0, -0.03), lag=0.25,
              lens=28, fstop=4.0, shake=0.05),
         sim=WIDE, behind=4.0),
    shot('s08_large_haut_S', 'Hélico large : il trace son S sur l\'eau', 7, 38.5, 44.5,
         dict(type='track', off=(-3.5, 2.5, 3.0), look=(1.0, 0.0, 0.0), lag=0.5, lens=30, fstop=8.0, shake=0.04),
         sim=WIDE, behind=5.0),
    shot('s09_passage_camera', 'Passage caméra : il fonce et la caméra pivote', 8, 47.0, 51.0,
         dict(type='fixed', tref=48.8, off=(0.0, -0.35), z=0.05, lag=0.05, lens=35, fstop=4.0, shake=0.6, near=0.6)),
    shot('s10_frole_objectif', 'Il frôle l\'objectif, au ras de l\'eau', 8, 48.9, 52.5,
         dict(type='fixed', tref=50.6, off=(0.0, -0.15), z=0.025, lag=0.03, lens=20, fstop=4.0, shake=0.7, near=0.5)),
    shot('s11_virage_serre_interieur', 'Virage serré vu de l\'intérieur', 9, 51.4, 55.9,
         dict(type='fixed', tref=53.3, off=(0.0, 2.5), z=0.15, lag=0.2, lens=40, fstop=4.0, shake=0.1)),
    shot('s12_plongee_virage', 'Plongée depuis 2 m sur le virage serré', 9, 51.2, 56.0,
         dict(type='fixed', tref=53.3, off=(0.0, -1.5), z=2.0, lag=0.3, lens=35, fstop=8.0, shake=0.03),
         sim=WIDE, behind=4.0, sun=(70.0, 6.0)),
    shot('s13_sortie_soleil', 'Sortie : il file vers le soleil en saluant', 10, 54.6, 59.2,
         dict(type='fixed', tref=55.0, off=(-1.5, 0.1), z=0.08, lag=0.25, lens=85, fstop=4.0, shake=0.05, ev=-1.6),
         sun=(3.0, 7.0)),
    # ------------------------------------------------------------ reel 2: in flight, close
    shot('s14_trois_quarts_avant', 'Trois-quarts avant (le plan validé)', 1, 0.4, 5.4,
         dict(type='track', off=(0.62, -0.55, 0.10), off_end=(-0.10, -0.78, 0.11), look=(0.10, 0.0, -0.09),
              lag=0.1, lens=26.4, fstop=2.0, shake=0.1, shift=(-0.27, 0.0225)),
         sun=(13.0, 4.5)),
    shot('s15_profil_descente', 'Profil : la descente au ras de l\'eau', 2, 6.8, 11.3,
         dict(type='track', off=(0.05, 0.7, 0.02), look=(0.05, 0.0, -0.01), lag=0.12, lens=32, fstop=2.8, shake=0.15)),
    shot('s16_fpv_slalom', 'Drone FPV dans le slalom', 3, 11.5, 17.0,
         dict(type='track', off=(-0.75, 0.0, 0.08), look=(0.4, 0.0, -0.02), lag=0.12, roll=0.8, lens=20, fstop=4.0,
              shake=0.35)),
    shot('s17_gros_plan_aile', 'Gros plan : le bout d\'aile et son reflet', 3, 12.0, 16.5,
         dict(type='track', off=(-0.35, -0.55, 0.0), z=0.02, look=(0.0, -0.05, -0.07), lag=0.08, lens=50, fstop=2.0,
              shake=0.2)),
    shot('s18_helico_arc', 'Hélico trois-quarts arrière : le sillage courbe', 4, 19.0, 25.0,
         dict(type='track', off=(-1.6, -1.2, 1.0), look=(0.5, 0.3, 0.0), lag=0.35, lens=40, fstop=5.6, shake=0.05),
         sim=WIDE, behind=4.0),
    shot('s19_face_S', 'De face, la caméra recule : le S', 7, 38.6, 44.2,
         dict(type='track', off=(1.1, 0.15, 0.03), look=(0.0, 0.0, -0.02), lag=0.15, roll=0.3, lens=40, fstop=2.8,
              shake=0.15)),
    shot('s20_fpv_plongeon', 'Drone FPV : il plonge et se cale derrière lui', 8, 45.4, 50.6,
         dict(type='track', off=(0.6, 1.0, 1.0), off_end=(-0.7, 0.05, 0.06), look=(0.3, 0.0, 0.0), lag=0.1, roll=0.5,
              lens=22, fstop=4.0, shake=0.3)),
    shot('s21_orbite_virage', 'Orbite autour de lui dans le virage serré', 9, 51.6, 55.6,
         dict(type='track', off=(0.8, 0.6, 0.15), orbit=-150.0, look=(0.0, 0.0, 0.0), lag=0.05, lens=35, fstop=2.8,
              shake=0.1)),
    shot('s22_poursuite_sortie', 'Poursuite basse : le salut, à contre-jour', 10, 54.6, 59.2,
         dict(type='track', off=(-0.9, 0.12, 0.0), z=0.05, look=(0.3, 0.0, 0.0), lag=0.2, roll=0.2, lens=35, fstop=2.8,
              shake=0.25, ev=-1.4),
         sun=(8.0, 7.0)),
]
