import * as THREE from 'three';

/**
 * Procedural sky dome: a colour gradient by elevation (up to 8 stops),
 * a sun with glow and horizon haze, and optional stars.
 * The same material renders the visible background and the reflection
 * environment (PMREM), so the jet always reflects the sky it flies in.
 */
const MAX_STOPS = 8;

const vertexShader = /* glsl */ `
  varying vec3 vDir;
  void main() {
    vDir = normalize((modelMatrix * vec4(position, 0.0)).xyz);
    // rotation-only view: the dome is always centred on the camera, at infinity
    vec4 p = projectionMatrix * vec4(mat3(viewMatrix) * vDir * 10.0, 1.0);
    gl_Position = vec4(p.xy, p.w * 0.99999, p.w);
  }
`;

const fragmentShader = /* glsl */ `
  #define MAX_STOPS ${MAX_STOPS}
  uniform vec3 uColors[MAX_STOPS];
  uniform float uStops[MAX_STOPS];
  uniform int uCount;
  uniform vec3 uSunDir;
  uniform vec3 uSunColor;
  uniform float uSunDisk;     // disk intensity (0 = hidden)
  uniform float uSunSize;     // disk sharpness exponent
  uniform float uSunGlow;     // glow intensity
  uniform float uSunGlowPow;  // glow falloff
  uniform float uHaze;        // horizon haze toward the sun
  uniform float uStars;
  uniform float uIntensity;
  uniform float uGroundDesat; // env only: desaturate below the horizon
  uniform float uGroundDim;
  uniform float uMirror;      // -1 renders the sky upside down (water reflections)
  varying vec3 vDir;

  float hash(vec2 p) { p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }

  vec3 gradient(float e) {
    vec3 c = uColors[0];
    for (int i = 1; i < MAX_STOPS; i++) {
      if (i >= uCount) break;
      float t = smoothstep(uStops[i - 1], uStops[i], e);
      c = mix(c, uColors[i], t);
    }
    return c;
  }

  void main() {
    vec3 d = normalize(vDir);
    d.y *= uMirror;
    float e = asin(clamp(d.y, -1.0, 1.0)) / 1.5707963; // elevation, linear in angle, -1..1
    vec3 col = gradient(e);

    float s = max(dot(d, normalize(uSunDir)), 0.0);
    col += uSunColor * uSunGlow * pow(s, uSunGlowPow);
    col += uSunColor * uHaze * pow(s, 4.0) * exp(-abs(e) * 14.0);
    col += uSunColor * uSunDisk * smoothstep(0.0, 1.0, pow(s, uSunSize) * 4.0);

    float below = smoothstep(0.02, -0.1, e);
    float luma = dot(col, vec3(0.2126, 0.7152, 0.0722));
    col = mix(col, mix(col, vec3(luma), uGroundDesat) * uGroundDim, below);

    if (uStars > 0.0) {
      vec2 uv = vec2(atan(d.z, d.x) * 180.0, e * 160.0);
      vec2 id = floor(uv);
      vec2 f = fract(uv) - 0.5;
      float h = hash(id);
      vec2 o = vec2(hash(id + 3.1), hash(id + 7.7)) - 0.5;
      float star = step(0.992, h) * smoothstep(0.22, 0.0, length(f - o * 0.6));
      col += vec3(star) * uStars * (0.4 + 0.6 * hash(id + 1.3)) * smoothstep(0.0, 0.06, e);
    }
    gl_FragColor = vec4(col * uIntensity, 1.0);
  }
`;

export function createSkyMaterial() {
  return new THREE.ShaderMaterial({
    vertexShader,
    fragmentShader,
    side: THREE.BackSide,
    depthWrite: false,
    depthTest: false,
    fog: false,
    uniforms: {
      uColors: { value: Array.from({ length: MAX_STOPS }, () => new THREE.Color()) },
      uStops: { value: new Array(MAX_STOPS).fill(1) },
      uCount: { value: 2 },
      uSunDir: { value: new THREE.Vector3(0, 1, 0) },
      uSunColor: { value: new THREE.Color(1, 1, 1) },
      uSunDisk: { value: 0 },
      uSunSize: { value: 2000 },
      uSunGlow: { value: 0.3 },
      uSunGlowPow: { value: 12 },
      uHaze: { value: 0 },
      uStars: { value: 0 },
      uIntensity: { value: 1 },
      uGroundDesat: { value: 0 },
      uGroundDim: { value: 1 },
      uMirror: { value: 1 },
    },
  });
}

/** Copy a look's sky settings into a sky material. */
export function applySky(material, sky) {
  const u = material.uniforms;
  sky.stops.forEach(([pos, hex], i) => {
    u.uStops.value[i] = pos;
    u.uColors.value[i].set(hex);
  });
  u.uCount.value = sky.stops.length;
  u.uSunDir.value.copy(sky.sunDir).normalize();
  u.uSunColor.value.set(sky.sunColor ?? '#ffffff');
  u.uSunDisk.value = sky.sunDisk ?? 0;
  u.uSunSize.value = sky.sunSize ?? 2000;
  u.uSunGlow.value = sky.sunGlow ?? 0.3;
  u.uSunGlowPow.value = sky.sunGlowPow ?? 12;
  u.uHaze.value = sky.haze ?? 0;
  u.uStars.value = sky.stars ?? 0;
  u.uIntensity.value = sky.intensity ?? 1;
  u.uGroundDesat.value = sky.groundDesat ?? 0;
  u.uGroundDim.value = sky.groundDim ?? 1;
}

export class Sky {
  constructor() {
    this.material = createSkyMaterial();
    this.mesh = new THREE.Mesh(new THREE.SphereGeometry(1, 64, 32), this.material);
    this.mesh.scale.setScalar(1000);
    this.mesh.frustumCulled = false;
    this.mesh.renderOrder = -1000;
    // a separate small dome for environment capture
    this._envMaterial = createSkyMaterial();
    this._envScene = new THREE.Scene();
    this._envScene.add(new THREE.Mesh(new THREE.SphereGeometry(10, 64, 32), this._envMaterial));
    this._pmrem = null;
    this.envMap = null;
  }

  /** A dome showing this sky mirrored (for planar water reflections); stays in sync. */
  createMirrorMesh() {
    const material = this.material.clone();
    material.uniforms = { ...this.material.uniforms, uMirror: { value: -1 } };
    const mesh = new THREE.Mesh(this.mesh.geometry, material);
    mesh.frustumCulled = false;
    mesh.renderOrder = -1000;
    return mesh;
  }

  apply(sky) {
    applySky(this.material, sky);
    applySky(this._envMaterial, {
      ...sky, sunDisk: Math.min(sky.sunDisk ?? 0, 1), stars: 0,
      groundDesat: sky.env?.groundDesat ?? 0, groundDim: sky.env?.groundDim ?? 1,
    });
  }

  /** Rebuild the reflection environment from the current sky. */
  updateEnvironment(renderer) {
    this._pmrem ??= new THREE.PMREMGenerator(renderer);
    this.envMap?.dispose();
    this.envMap = this._pmrem.fromScene(this._envScene, 0, 0.1, 100).texture;
    return this.envMap;
  }
}
