import * as THREE from 'three';

/**
 * A soft light streak trailing behind a point (e.g. a jet nozzle), made of two
 * crossed quads so it reads from any angle. Local axis: starts at the origin
 * and extends along -Z for `length`.
 */
const vertexShader = /* glsl */ `
  varying vec2 vUv;
  void main() {
    vUv = uv;
    gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
  }
`;

const fragmentShader = /* glsl */ `
  uniform vec3 uColor;
  uniform float uOpacity;
  uniform float uTime;
  varying vec2 vUv;
  void main() {
    float along = 1.0 - vUv.y;                // 0 at the nozzle, 1 at the tail end
    float across = abs(vUv.x - 0.5) * 2.0;
    float core = exp(-across * across * 9.0);
    float fade = pow(1.0 - along, 1.6) * smoothstep(0.0, 0.03, along);
    float flicker = 0.9 + 0.1 * sin(along * 40.0 - uTime * 30.0);
    gl_FragColor = vec4(uColor * core * fade * flicker * uOpacity, 1.0);
  }
`;

export function createStreak({ length = 1, width = 0.1, color = '#ffffff', opacity = 1 } = {}) {
  const material = new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    uniforms: {
      uColor: { value: new THREE.Color(color) },
      uOpacity: { value: opacity },
      uTime: { value: 0 },
    },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
  });
  const quad = new THREE.PlaneGeometry(width, length);
  quad.translate(0, -length / 2, 0);   // uv.y = 1 at the origin, 0 at the far end
  quad.rotateX(Math.PI / 2);           // lay along -Z
  const a = new THREE.Mesh(quad, material);
  const b = new THREE.Mesh(quad, material);
  b.rotation.z = Math.PI / 2;
  const group = new THREE.Group();
  group.add(a, b);
  return { group, material };
}
