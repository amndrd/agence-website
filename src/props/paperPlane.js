import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

/**
 * The paper plane (model: "Paper Plane" by Marcy_BeamNG_Lover, CC BY 4.0),
 * prepared by tools/blender/prepare_paper_plane.py: 0.28 m long, nose +Z.
 */
let cache = null;

export async function loadPaperPlane() {
  cache ??= new GLTFLoader().loadAsync('/models/paper_plane.glb');
  const gltf = await cache;
  const group = new THREE.Group();
  group.name = 'PaperPlane';
  const material = new THREE.MeshStandardMaterial({
    color: '#f3f3ef',
    roughness: 0.86,
    metalness: 0.0,
    side: THREE.DoubleSide,
    flatShading: true,
    // paper lets a little light through: lift the shadowed folds slightly
    emissive: new THREE.Color('#c9d6da'),
    emissiveIntensity: 0.08,
  });
  const model = gltf.scene.clone(true);
  model.traverse((o) => {
    if (o.isMesh) {
      o.material = material;
      o.castShadow = true;
    }
  });
  group.add(model);
  const box = new THREE.Box3().setFromObject(model);
  return { group, material, length: box.max.z - box.min.z, box };
}
