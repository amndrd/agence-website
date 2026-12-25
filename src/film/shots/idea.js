import * as THREE from 'three';
import { Sky } from '../../world/sky.js';
import { MirrorWater, MIRROR_Y } from '../../world/water.js';
import { loadPaperPlane } from '../../props/paperPlane.js';
import { loadJet } from '../../jet/jet.js';
import { LIVERIES } from '../../jet/liveries.js';
import { createStreak } from '../../fx/streak.js';

/**
 * Shot 1 — "The idea".
 * A white paper plane glides low over calm, misty water. Its reflection is
 * not a paper plane: it is the fighter jet it will become.
 */
const MIST = {
  stops: [
    [-1.0, '#21505c'],
    [-0.02, '#6a96a0'],
    [0.0, '#b4cbcf'],
    [0.05, '#a3c0c7'],
    [0.2, '#80a8b5'],
    [0.5, '#53869a'],
    [1.0, '#2e677c'],
  ],
  sunDir: new THREE.Vector3(-0.35, 0.75, 0.55),
  sunColor: '#fff4e6',
  sunGlow: 0.12,
  sunGlowPow: 5,
  haze: 0.25,
  intensity: 1.0,
  env: { groundDesat: 0.2, groundDim: 0.7 },
};

/**
 * Camera angles, all relative to the plane (it flies along +Z, the camera side is -X).
 * Each angle moves from offset a to offset b over the shot; look is the aim point,
 * relative to the plane (below it, so the reflection is in frame).
 */
const V = (x, y, z) => new THREE.Vector3(x, y, z);
export const ANGLES = {
  troisquarts: { label: 'Trois-quarts, un peu au-dessus', a: V(-0.72, 0.18, 0.78), b: V(-1.02, 0.2, -0.12), look: V(0, -0.13, 0.12), fov: 48 },
  plongee: { label: 'Vue du dessus', a: V(-0.42, 1.25, 0.4), b: V(-0.6, 1.2, -0.3), look: V(0, -0.24, 0), fov: 50 },
  profil: { label: 'Profil, à hauteur d\'eau', a: V(-1.15, -0.14, 0.12), b: V(-1.15, -0.14, -0.12), look: V(0, -0.26, 0), fov: 42 },
  rasdeleau: { label: 'Au ras de l\'eau, il passe', a: V(-0.36, -0.215, 1.5), b: V(-0.44, -0.215, -0.4), look: V(0, -0.26, 0), fov: 58 },
  face: { label: 'De face', a: V(0.06, 0.1, 1.3), b: V(0.1, 0.13, 1.05), look: V(0, -0.14, 0), fov: 40 },
  poursuite: { label: 'Poursuite, de derrière', a: V(0.22, 0.32, -1.0), b: V(0.3, 0.36, -0.9), look: V(0, -0.45, 0.3), fov: 52 },
  large: { label: 'Plan large', a: V(-4.6, 0.7, 2.2), b: V(-4.6, 0.75, -1.2), look: V(0, -0.13, 0), fov: 32 },
  grosplan: { label: 'Gros plan', a: V(-0.36, 0.08, 0.22), b: V(-0.38, 0.06, -0.05), look: V(0, -0.12, 0.02), fov: 44 },
};

const smooth = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

export async function createIdeaShot({ renderer, angle = 'troisquarts', framing = 'title' }) {
  const params = {
    angle: ANGLES[angle] ? angle : 'troisquarts',
    duration: 9,
    planeHeight: 0.26,
    speed: 2.4,
    jetScale: 1.35,        // reflection jet length, relative to the paper plane
    streaks: 0.55,
    exposure: 1.0,
    fogDensity: 0.011,
    fogColor: '#aec7cb',
  };

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(38, 16 / 9, 0.02, 4000);

  // ---------------------------------------------------------------- sky, light, fog
  const sky = new Sky();
  sky.apply(MIST);
  scene.add(sky.mesh);
  const env = sky.updateEnvironment(renderer);
  scene.environment = env;
  scene.fog = new THREE.FogExp2(params.fogColor, params.fogDensity);

  const sunDir = MIST.sunDir.clone().normalize();
  // key light from high on the far side: lit top surfaces, soft grey folds facing the camera
  const keyDir = new THREE.Vector3(0.5, 0.85, 0.3).normalize();
  const hemi = new THREE.HemisphereLight('#cfe2e7', '#17414c', 0.75);
  const sun = new THREE.DirectionalLight('#fff4e6', 1.75);
  sun.position.copy(keyDir).multiplyScalar(20);
  scene.add(hemi, sun);

  // ---------------------------------------------------------------- water
  const water = new MirrorWater();
  water.uniforms.uFogColor.value.set(params.fogColor);
  water.uniforms.uFogDensity.value = params.fogDensity;
  water.uniforms.uSunDir.value.copy(sunDir);
  water.uniforms.uSunColor.value.set('#fff4e6');
  scene.add(water.mesh);

  // ---------------------------------------------------------------- the paper plane
  const paper = await loadPaperPlane();
  scene.add(paper.group);

  // ---------------------------------------------------------------- the reflection world
  const R = water.reflectionScene;
  R.add(sky.createMirrorMesh());
  R.environment = env;
  R.fog = scene.fog;
  const rHemi = hemi.clone();
  rHemi.position.set(0, -1, 0);          // the sky is below in the mirrored world
  const rSun = sun.clone();
  rSun.position.copy(keyDir).multiplyScalar(20).setY(-keyDir.y * 20);
  R.add(rHemi, rSun);

  const jet = await loadJet();
  jet.setLivery(LIVERIES['black-gloss']);
  const jetHolder = new THREE.Group();
  jetHolder.matrixAutoUpdate = false;
  jetHolder.add(jet.group);
  R.add(jetHolder);

  // speed streaks behind the engines (jet space: metres of the full-size jet)
  const streaks = jet.nozzles.map((n) => {
    const s = createStreak({ length: 16, width: 0.55, color: '#e4f6fa', opacity: params.streaks });
    s.group.position.copy(n);
    jet.group.add(s.group);
    return s;
  });

  // ---------------------------------------------------------------- animation
  const P = new THREE.Vector3();
  const Q = new THREE.Quaternion();
  const E = new THREE.Euler(0, 0, 0, 'YXZ');
  const S = new THREE.Vector3();
  const M = new THREE.Matrix4();
  const off = new THREE.Vector3();
  const target = new THREE.Vector3();
  let aspect = 16 / 9;
  let bufW = 1600, bufH = 900;

  function planePose(t) {
    P.set(0.06 * Math.sin(0.55 * t), params.planeHeight + 0.03 * Math.sin(1.6 * t), params.speed * t);
    E.set(-0.035 + 0.035 * Math.sin(1.6 * t + 1.2), 0.05 * Math.sin(0.45 * t), 0.03 + 0.09 * Math.sin(0.8 * t));
    Q.setFromEuler(E);
  }

  function update(t) {
    planePose(t);
    paper.group.position.copy(P);
    paper.group.quaternion.copy(Q);

    // the reflection takes the plane's exact pose, mirrored across the water
    const k = (paper.length * params.jetScale) / jet.points.length;
    S.setScalar(k);
    M.compose(P, Q, S).premultiply(MIRROR_Y);
    jetHolder.matrix.copy(M);
    jetHolder.matrixWorldNeedsUpdate = true;
    streaks.forEach((s) => {
      s.material.uniforms.uTime.value = t;
      s.material.uniforms.uOpacity.value = params.streaks;
    });

    // camera: the chosen angle moves slowly from a to b, with a breath of handheld drift
    const A = ANGLES[params.angle];
    const u = smooth(0, params.duration, t);
    // portrait screens: step back so the plane is never cut by the narrow frame
    const portrait = Math.min(1, Math.max(0, (1.25 - aspect) / 0.7));
    off.lerpVectors(A.a, A.b, u).multiplyScalar(1 + 0.4 * portrait);
    off.x += 0.03 * Math.sin(t * 0.9);
    off.y += 0.012 * Math.sin(t * 1.3 + 0.5);
    camera.position.set(P.x + off.x, Math.max(0.03, P.y + off.y), P.z + off.z);
    target.copy(P).add(A.look);
    camera.lookAt(target);
    camera.fov = A.fov + 14 * portrait;

    // framing: with the title on the left (computer) or at the bottom (phone), a lens shift
    // moves the subject to the free part of the frame; without a title it stays centred
    const fx = framing === 'title' ? 0.66 - 0.16 * portrait : 0.5;
    const fy = framing === 'title' ? 0.5 - 0.14 * portrait : 0.5;
    camera.setViewOffset(bufW, bufH, (0.5 - fx) * bufW, (0.5 - fy) * bufH, bufW, bufH);
    camera.updateProjectionMatrix();

    water.uniforms.uTime.value = t;
    water.uniforms.uWakePos.value.copy(P);
    water.uniforms.uWake.value = 0.7;
    scene.fog.density = params.fogDensity;
    water.uniforms.uFogDensity.value = params.fogDensity;
  }

  return {
    name: 'idea',
    label: 'Plan 1 — L\'idée',
    get duration() { return params.duration; },
    exposure: () => params.exposure,
    scene,
    camera,
    params,
    water,
    update,
    setSize(w, h) {
      aspect = w / h;
      bufW = w; bufH = h;
      camera.aspect = aspect;
      camera.updateProjectionMatrix();
      water.setSize(w, h);
    },
    beforeRender(r) {
      water.renderReflection(r, camera);
    },
    gui(folder) {
      folder.add(params, 'angle', Object.fromEntries(Object.entries(ANGLES).map(([k, v]) => [v.label, k]))).name('Angle');
      folder.add(params, 'duration', 4, 16, 0.5).name('Durée (s)');
      folder.add(params, 'planeHeight', 0.2, 1.2, 0.01).name('Hauteur avion');
      folder.add(params, 'speed', 0.5, 6, 0.1).name('Vitesse');
      folder.add(params, 'jetScale', 0.8, 2.5, 0.05).name('Taille du reflet');
      folder.add(params, 'streaks', 0, 1.5, 0.01).name('Traînées du reflet');
      folder.add(params, 'fogDensity', 0, 0.05, 0.001).name('Brume');
      folder.add(params, 'exposure', 0.4, 2, 0.01).name('Exposition');
      const w = folder.addFolder('Eau');
      const u = water.uniforms;
      w.add(u.uReflectivity, 'value', 0, 1, 0.01).name('Réflexion');
      w.add(u.uDistortion, 'value', 0, 0.3, 0.005).name('Distorsion');
      w.add(u.uBlur, 'value', 0, 6, 0.1).name('Flou du reflet');
      w.add(u.uWaveStrength, 'value', 0, 3, 0.05).name('Vagues');
      w.add(u.uWaveScale, 'value', 0.2, 4, 0.05).name('Taille des vagues');
      w.add(u.uSpecular, 'value', 0, 1, 0.01).name('Brillance');
      w.addColor({ c: '#' + u.uShallow.value.getHexString() }, 'c').name('Couleur proche').onChange((v) => u.uShallow.value.set(v));
      w.addColor({ c: '#' + u.uDeep.value.getHexString() }, 'c').name('Couleur profonde').onChange((v) => u.uDeep.value.set(v));
    },
  };
}
