import * as THREE from 'three';

/**
 * Lighting "looks" — one per family of reference images.
 * Each look sets the sky, the sun light, exposure and a camera framing
 * designed with that light (camera positions are relative to the jet).
 */
export const LOOKS = {
  stratosphere: {
    label: 'Stratosphère (réf. 3, 7, 8, 9)',
    exposure: 1.05,
    sky: {
      stops: [
        [-1.0, '#140726'],
        [-0.34, '#6d0a2c'],
        [-0.16, '#ff1f3d'],
        [-0.06, '#ff9a7a'],
        [0.0, '#fff4ec'],
        [0.06, '#8fd0ff'],
        [0.32, '#1a5cff'],
        [1.0, '#08137a'],
      ],
      sunDir: new THREE.Vector3(-0.45, 0.7, 0.55),
      sunColor: '#fff1dc',
      sunGlow: 0.25,
      sunGlowPow: 8,
      haze: 0.0,
      intensity: 1.0,
      env: { groundDesat: 0.7, groundDim: 0.5 },
    },
    sun: { color: '#fff3e2', intensity: 3.2 },
    fill: { color: '#7fa8ff', intensity: 0.0 },
    // low-angle hero shot looking up at a climbing jet, horizon tilted
    camera: { position: [-22, -1.8, 22], target: [0, 0.6, 0], fov: 32, roll: -0.56 },
    jet: { rotation: [-0.32, 0.25, 0.18] },
  },

  sunset: {
    label: 'Coucher de soleil (réf. 4, 5)',
    exposure: 0.9,
    sky: {
      stops: [
        [-1.0, '#010102'],
        [-0.04, '#050407'],
        [-0.006, '#170806'],
        [0.0, '#ff3d12'],
        [0.025, '#ff8c2e'],
        [0.09, '#d0805a'],
        [0.22, '#3c3a5c'],
        [1.0, '#0a0f2a'],
      ],
      sunDir: new THREE.Vector3(-1, 0.02, -0.25),
      sunColor: '#ff9a4a',
      sunDisk: 0,
      sunGlow: 0.35,
      sunGlowPow: 14,
      haze: 0.5,
      intensity: 1.0,
      env: { groundDesat: 0.3, groundDim: 0.6 },
    },
    sun: { color: '#ff8a3a', intensity: 2.0 },
    fill: { color: '#4a5a8a', intensity: 0.15 },
    // side tracking shot, the sun on the far side of the jet (backlight)
    camera: { position: [26, -2.2, 1.5], target: [0, 0.3, 0.8], fov: 34, roll: 0 },
    jet: { rotation: [0.0, 0, 0.04] },
  },

  space: {
    label: 'Haute altitude (réf. 2, 12, 13)',
    exposure: 1.1,
    sky: {
      stops: [
        [-1.0, '#01030a'],
        [-0.2, '#04112e'],
        [-0.05, '#123a6e'],
        [-0.012, '#7fb6ff'],
        [-0.004, '#e8f4ff'],
        [0.012, '#3a78ff'],
        [0.07, '#081640'],
        [0.25, '#000000'],
      ],
      sunDir: new THREE.Vector3(-0.7, 0.45, -0.3),
      sunColor: '#fff2e0',
      sunDisk: 0,
      sunGlow: 0.2,
      sunGlowPow: 18,
      haze: 0.18,
      stars: 1.0,
      intensity: 1.0,
      env: { groundDesat: 0.2, groundDim: 0.8 },
    },
    sun: { color: '#ffffff', intensity: 4.0 },
    fill: { color: '#2a5cff', intensity: 0.25 },
    // high 3/4 rear view, the curved horizon behind
    camera: { position: [-24, 4.5, -7], target: [0, 0, 0.5], fov: 32, roll: 0.12 },
    jet: { rotation: [-0.04, 0.0, -0.35] },
  },
};
