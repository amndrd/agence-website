# Turn your ideas into reality.

The website of an online creation agency: websites, software, games, concepts, any project that needs code.

Its hero is a short film that loops behind the title. A white paper plane skims a misty sea at dawn, and its
reflection in the water is a real fighter jet: the idea, and the project it becomes. The film is made of many
shots, with a nervous rhythm, a wave simulation that reacts to the plane, and no slow motion.

## How it is made

- **Real-time prototype** (`src/`, `lab/`): Vite and three.js. The hero page, the jet and its liveries, the
  paper plane, sky, water and post-processing. It was the first version of the film; the final film is
  pre-rendered.
- **The film, in Blender** (`tools/blender/`), driven by Python scripts and rendered with Cycles:
  - `circuit.py`: the flight path, an open course over the sea with turns, a slalom, a wide arc and low passes;
  - `wake_sim.py`: the plane's wake, simulated as linear capillary-gravity waves in Fourier space, in a domain
    that follows the plane (heights, horizontal displacement, blown air, spray droplets);
  - `film_scene.py`: the scene (dawn mist, near-black mirror water, the paper plane, the jet seen only in the
    reflection, spray), the cameras and the render;
  - `stock_shots.py`: a stock of 22 camera shots filmed on the course;
  - `edit_v2.py`: an edit in five scenes, with one sun for the whole film;
  - `coverage.py`, `coverage_run.py`: every camera films the whole flight, as a film crew covers a scene, and
    the edit is chosen afterwards.
- **Captures** (`captures/`): stills, clips and contact sheets made along the way.

## Running it

```sh
npm install
npm run dev                # the real-time prototype
```

The Blender scripts run headless with Blender 4.5. Run them from the project root:

```sh
/Applications/Blender.app/Contents/Resources/4.5/python/bin/python3.11 tools/blender/wake_sim.py --shot scene1
python3 tools/blender/scene_run.py --scene 1
python3 tools/blender/coverage_run.py --cams c14,c15
```

The source models are not in this repository. To rebuild the prepared models, download them from Sketchfab
(see the credits) into `assets-src/sources/<name>/`. The wave simulations (`assets-src/sim/`) and the raw frames
(`captures/raw/`) are generated, and too large to keep here.

## Credits

3D models from Sketchfab, licensed under [CC BY 4.0](http://creativecommons.org/licenses/by/4.0/), modified for
this project (the models in `public/models/` are derived from them):

- "[FREE - Fighter Jet Collection - Low Poly](https://sketchfab.com/3d-models/free-fighter-jet-collection-low-poly-cb5966c988d9403895be89b364c2252f)"
  by [bohmerang](https://sketchfab.com/bohmerang): the F-22, with no insignia, in a black gloss livery.
- "[#Other - Origami Paper Plane](https://sketchfab.com/3d-models/other-origami-paper-plane-129daabbb4b741b99e2eb8ac4fddc70d)"
  and "[#Other - Origami Paper Plane Animation](https://sketchfab.com/3d-models/other-origami-paper-plane-animation-4a773f039eb54db0a78fce8bfdea66ec)"
  by [SH3D | KUB](https://sketchfab.com/itskub): the paper plane.
- "[Paper Plane](https://sketchfab.com/3d-models/paper-plane-e4b05154e6e4498993d6316d72867b3f)"
  by [Marcy_BeamNG_Lover](https://sketchfab.com/marcymac): the first paper plane of the prototype.

Font: [Geist](https://vercel.com/font) (SIL Open Font License).
