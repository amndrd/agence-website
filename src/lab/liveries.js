import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import GUI from 'lil-gui';
import { createRenderer } from '../core/renderer.js';
import { Sky } from '../world/sky.js';
import { LOOKS } from '../world/looks.js';
import { loadJet } from '../jet/jet.js';
import { LIVERIES } from '../jet/liveries.js';
import { createComposer } from '../post/composer.js';

/**
 * Livery test bench: the jet under each lighting look, with each livery.
 * URL: /lab/liveries.html?livery=black-gloss&look=sunset&dist=medium&capture=1
 */
const params = new URLSearchParams(location.search);
const CAPTURE = params.has('capture');
const DIST = { close: 0.62, medium: 1.0, far: 2.8 };

const state = {
  livery: params.get('livery') ?? 'stealth-grey',
  look: params.get('look') ?? 'stratosphere',
  dist: params.get('dist') ?? 'medium',
};

const canvas = document.getElementById('c');
const caption = document.getElementById('caption');
const renderer = createRenderer(canvas, { preserveDrawingBuffer: CAPTURE });
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFShadowMap;

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 5000);
const sky = new Sky();
scene.add(sky.mesh);

const sun = new THREE.DirectionalLight('#ffffff', 3);
sun.castShadow = true;
sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -12, right: 12, top: 12, bottom: -12, near: 1, far: 120 });
sun.shadow.bias = -0.0004;
sun.shadow.normalBias = 0.03;
const fill = new THREE.DirectionalLight('#8899ff', 0);
scene.add(sun, sun.target, fill);

const post = createComposer(renderer, scene, camera);
const jet = await loadJet();
scene.add(jet.group);
if (params.has('noao')) { jet.skin.aoMap = null; jet.skin.needsUpdate = true; }
if (params.has('double')) { jet.skin.side = THREE.DoubleSide; jet.skin.needsUpdate = true; }

let controls = null;

function apply() {
  const look = LOOKS[state.look];
  const livery = LIVERIES[state.livery];
  sky.apply(look.sky);
  scene.environment = sky.updateEnvironment(renderer);
  renderer.toneMappingExposure = look.exposure;

  const sunDir = look.sky.sunDir.clone().normalize();
  sun.color.set(look.sun.color);
  sun.intensity = look.sun.intensity;
  sun.position.copy(sunDir).multiplyScalar(60);
  sun.target.position.set(0, 0, 0);
  fill.color.set(look.fill.color);
  fill.intensity = look.fill.intensity;
  fill.position.copy(sunDir).multiplyScalar(-60).setY(-20);

  jet.group.rotation.set(...look.jet.rotation);
  jet.setLivery(livery);

  const k = DIST[state.dist] ?? 1;
  const target = new THREE.Vector3(...look.camera.target);
  const pos = new THREE.Vector3(...look.camera.position).sub(target).multiplyScalar(k).add(target);
  camera.position.copy(pos);
  camera.fov = look.camera.fov;
  // roll: tilt the camera's up vector around the viewing axis
  const fwd = target.clone().sub(pos).normalize();
  camera.up.set(0, 1, 0).applyAxisAngle(fwd, look.camera.roll ?? 0);
  camera.lookAt(target);
  camera.updateProjectionMatrix();

  if (!CAPTURE) {
    controls?.dispose();
    controls = new OrbitControls(camera, canvas);
    controls.target.copy(target);
    controls.enableDamping = true;
    controls.update();
  }
  caption.innerHTML = `<b>${livery.label}</b><span>${look.label}</span>`;
}

function resize() {
  const w = window.innerWidth, h = window.innerHeight;
  renderer.setSize(w, h, false);
  post.setSize(w, h);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();
apply();

if (!CAPTURE) {
  const gui = new GUI({ title: 'Livrées' });
  gui.add(state, 'livery', Object.fromEntries(Object.entries(LIVERIES).map(([k, v]) => [v.label, k]))).name('Livrée').onChange(apply);
  gui.add(state, 'look', Object.fromEntries(Object.entries(LOOKS).map(([k, v]) => [v.label, k]))).name('Lumière').onChange(apply);
  gui.add(state, 'dist', Object.keys(DIST)).name('Distance').onChange(apply);
  const mat = gui.addFolder('Peinture (réglage fin)');
  mat.addColor(jet.skin, 'color').name('Couleur').listen();
  mat.add(jet.skin, 'metalness', 0, 1, 0.01).name('Métal').listen();
  mat.add(jet.skin, 'roughness', 0, 1, 0.01).name('Rugosité').listen();
  mat.add(jet.skin, 'clearcoat', 0, 1, 0.01).name('Vernis').listen();
  mat.close();
}

const timer = new THREE.Timer();
let frames = 0;
renderer.setAnimationLoop(() => {
  timer.update();
  const t = timer.getElapsed();
  controls?.update();
  // the wingtip lights pulse softly like real position lights
  const blink = 0.85 + 0.15 * Math.sin(t * 3.0);
  jet.navLights.forEach((m) => m.scale.setScalar(blink));
  post.render(t);
  if (++frames === 4) window.__ready = true;
});

// capture hook: switch state without reloading, resolve after a few frames
window.__setState = (next) => new Promise((resolve) => {
  Object.assign(state, next);
  apply();
  const start = frames;
  const wait = () => (frames - start >= 4 ? resolve() : requestAnimationFrame(wait));
  wait();
});
