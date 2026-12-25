import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

/**
 * The hero jet: loads public/models/jet.glb (prepared in Blender by
 * tools/blender/prepare_f22.py), applies the baked ambient occlusion and a
 * livery. Units are metres; nose points +Z, up is +Y.
 */

// Seamless object-space noise used to break up the paint (roughness + tone).
const NOISE_GLSL = /* glsl */ `
  float jHash(vec3 p) { p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
  float jNoise(vec3 x) {
    vec3 i = floor(x); vec3 f = fract(x); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(mix(jHash(i + vec3(0,0,0)), jHash(i + vec3(1,0,0)), f.x),
                   mix(jHash(i + vec3(0,1,0)), jHash(i + vec3(1,1,0)), f.x), f.y),
               mix(mix(jHash(i + vec3(0,0,1)), jHash(i + vec3(1,0,1)), f.x),
                   mix(jHash(i + vec3(0,1,1)), jHash(i + vec3(1,1,1)), f.x), f.y), f.z);
  }
  float jFbm(vec3 p) { float a = 0.5, s = 0.0; for (int i = 0; i < 4; i++) { s += a * jNoise(p); p *= 2.03; a *= 0.5; } return s; }
`;

function addPaintDetail(material, uniforms) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vObjPos;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvObjPos = position;');
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', `#include <common>\nvarying vec3 vObjPos;\nuniform float uMottle;\n${NOISE_GLSL}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
        float jn = jFbm(vObjPos * 0.9);
        float jn2 = jFbm(vObjPos * 6.0 + 11.0);
        diffuseColor.rgb *= 1.0 - uMottle * (0.10 * jn + 0.05 * jn2);`)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
        roughnessFactor = clamp(roughnessFactor * (1.0 + uMottle * (0.55 * (jn - 0.5) + 0.25 * (jn2 - 0.5))), 0.03, 1.0);`);
  };
  material.customProgramCacheKey = () => 'jet-paint';
}

const CANOPIES = {
  gold: () => new THREE.MeshPhysicalMaterial({
    color: '#c79a3c', metalness: 1.0, roughness: 0.05, clearcoat: 1.0, clearcoatRoughness: 0.02,
    transparent: true, opacity: 0.92, envMapIntensity: 1.4,
  }),
  smoke: () => new THREE.MeshPhysicalMaterial({
    color: '#0b0d12', metalness: 0.1, roughness: 0.03, clearcoat: 1.0, clearcoatRoughness: 0.02,
    transparent: true, opacity: 0.9, envMapIntensity: 1.6,
  }),
};

let assets = null;

function loadAssets({ url, aoUrl, pointsUrl }) {
  assets ??= Promise.all([
    new GLTFLoader().loadAsync(url),
    new THREE.TextureLoader().loadAsync(aoUrl),
    fetch(pointsUrl).then((r) => r.json()),
  ]).then(([gltf, ao, points]) => {
    ao.flipY = false;            // glTF UV convention
    ao.colorSpace = THREE.NoColorSpace;
    ao.anisotropy = 8;
    return { gltf, ao, points };
  });
  return assets;
}

/** Engine nozzle centres (jet space), found as the rear-most points near the centreline. */
function findNozzles(geometry) {
  const p = geometry.attributes.position;
  let minZ = Infinity;
  for (let i = 0; i < p.count; i++) if (Math.abs(p.getX(i)) < 1.5) minZ = Math.min(minZ, p.getZ(i));
  const sides = { [-1]: [], [1]: [] };
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i);
    if (Math.abs(x) < 1.5 && Math.abs(x) > 0.08 && p.getZ(i) < minZ + 0.3) sides[Math.sign(x)].push(i);
  }
  return [-1, 1].map((s) => {
    const c = new THREE.Vector3();
    sides[s].forEach((i) => c.add(new THREE.Vector3(p.getX(i), p.getY(i), p.getZ(i))));
    return c.divideScalar(Math.max(1, sides[s].length));
  });
}

/** Creates a new jet instance (geometry is shared between instances). */
export async function loadJet({ url = '/models/jet.glb', aoUrl = '/models/jet_ao.png', pointsUrl = '/models/jet_points.json' } = {}) {
  const { gltf: source, ao, points } = await loadAssets({ url, aoUrl, pointsUrl });
  const gltf = { scene: source.scene.clone(true) };

  const group = new THREE.Group();
  group.name = 'Jet';
  const parts = {};
  gltf.scene.traverse((o) => {
    if (o.isMesh) {
      const key = o.name.toLowerCase();
      parts[key] = o;
      o.castShadow = true;
      o.receiveShadow = true;
    }
  });
  group.add(gltf.scene);

  const paintUniforms = { uMottle: { value: 0.3 } };
  const skin = new THREE.MeshPhysicalMaterial({ aoMap: ao, aoMapIntensity: 1.0 });
  addPaintDetail(skin, paintUniforms);
  parts.body.material = skin;

  parts.cockpit.material = new THREE.MeshStandardMaterial({ color: '#16181c', roughness: 0.85, metalness: 0.2 });
  parts.canopy.renderOrder = 2;

  // navigation lights: red on the left (port, +X), green on the right (starboard, -X)
  const navGeo = new THREE.SphereGeometry(0.07, 12, 8);
  const tip = new THREE.Vector3().fromArray(points.wingtipRight);
  const navRed = new THREE.Mesh(navGeo, new THREE.MeshBasicMaterial({ color: new THREE.Color(6, 0.25, 0.2) }));
  const navGreen = new THREE.Mesh(navGeo, new THREE.MeshBasicMaterial({ color: new THREE.Color(0.2, 6, 0.6) }));
  navRed.position.set(Math.abs(tip.x) - 0.12, tip.y + 0.02, tip.z + 0.25);
  navGreen.position.set(-Math.abs(tip.x) + 0.12, tip.y + 0.02, tip.z + 0.25);
  group.add(navRed, navGreen);

  const canopyMaterials = Object.fromEntries(Object.entries(CANOPIES).map(([k, make]) => [k, make()]));

  function setLivery(def) {
    skin.color.set(def.color);
    skin.metalness = def.metalness;
    skin.roughness = def.roughness;
    skin.clearcoat = def.clearcoat ?? 0;
    skin.clearcoatRoughness = def.clearcoatRoughness ?? 0.1;
    paintUniforms.uMottle.value = def.mottle ?? 0.3;
    parts.canopy.material = canopyMaterials[def.canopy] ?? canopyMaterials.gold;
  }

  function setEnvIntensity(v) {
    skin.envMapIntensity = v;
  }

  const nozzles = findNozzles(parts.body.geometry);
  return { group, parts, points, nozzles, skin, setLivery, setEnvIntensity, navLights: [navRed, navGreen] };
}
