import * as THREE from 'three';

/**
 * Calm water with a planar reflection that can show *something else* than
 * the scene above it: whatever is placed in `reflectionScene` (mirrored
 * below y = 0) is what the water reflects. That is how the paper plane
 * gets a fighter jet as its reflection.
 *
 * Each frame: call renderReflection(renderer, camera) before the main render.
 */
const vertexShader = /* glsl */ `
  varying vec3 vWorldPos;
  varying vec4 vClip;
  void main() {
    vec4 wp = modelMatrix * vec4(position, 1.0);
    vWorldPos = wp.xyz;
    vClip = projectionMatrix * viewMatrix * wp;
    gl_Position = vClip;
  }
`;

const fragmentShader = /* glsl */ `
  uniform sampler2D tReflection;
  uniform float uTime;
  uniform vec3 uShallow;
  uniform vec3 uDeep;
  uniform vec3 uFogColor;
  uniform float uFogDensity;
  uniform vec3 uSunDir;
  uniform vec3 uSunColor;
  uniform float uSpecular;
  uniform float uReflectivity;
  uniform float uDistortion;
  uniform float uBlur;
  uniform float uWaveStrength;
  uniform float uWaveScale;
  uniform vec3 uWakePos;      // a point disturbing the surface (the plane above it)
  uniform float uWake;
  varying vec3 vWorldPos;
  varying vec4 vClip;

  // Sum of deep-water waves (directions spread by the golden angle), with
  // analytic slopes. Waves too small for the pixel footprint fade out.
  vec2 slopes(vec2 p, float dist) {
    vec2 g = vec2(0.0);
    float wl = 4.2 * uWaveScale;
    for (int i = 0; i < 14; i++) {
      float fi = float(i);
      float ang = fi * 2.39996 + 0.35;
      vec2 dir = vec2(cos(ang), sin(ang));
      float k = 6.2831853 / wl;
      float w = sqrt(9.81 * k);
      float steep = 0.022 * (1.0 + 0.35 * sin(fi * 1.7));
      float aa = clamp(wl * 90.0 / max(dist, 0.001) - 0.5, 0.0, 1.0);
      g += dir * steep * cos(dot(dir, p) * k - w * uTime + fi * 1.3) * aa;
      wl *= 0.74;
    }
    return g * uWaveStrength;
  }

  void main() {
    vec3 toCam = cameraPosition - vWorldPos;
    float dist = length(toCam);
    vec3 V = toCam / dist;

    vec2 g = slopes(vWorldPos.xz, dist);

    // small rings pushed by the air flow under the plane
    if (uWake > 0.0) {
      vec2 d = vWorldPos.xz - uWakePos.xz;
      float r = length(d);
      float ring = sin(r * 38.0 - uTime * 9.0) * exp(-r * 2.2) * smoothstep(0.0, 0.08, r);
      g += (d / max(r, 1e-3)) * ring * 0.05 * uWake;
    }

    vec3 n = normalize(vec3(-g.x, 1.0, -g.y));

    // reflection: screen-space lookup, distorted by the waves, blurred by mip level
    vec2 suv = (vClip.xy / vClip.w) * 0.5 + 0.5;
    vec2 duv = n.xz * (0.0015 + 1.0 / max(dist, 0.5)) * uDistortion;
    vec2 uv = suv + duv;
    float r = 0.0025 * exp2(uBlur * 0.6);
    vec3 refl = textureLod(tReflection, uv, uBlur).rgb * 0.36;
    refl += textureLod(tReflection, uv + vec2( r, 0.0), uBlur).rgb * 0.16;
    refl += textureLod(tReflection, uv + vec2(-r, 0.0), uBlur).rgb * 0.16;
    refl += textureLod(tReflection, uv + vec2(0.0,  r), uBlur).rgb * 0.16;
    refl += textureLod(tReflection, uv + vec2(0.0, -r), uBlur).rgb * 0.16;

    float cosT = clamp(dot(n, V), 0.0, 1.0);
    float fresnel = 0.02 + 0.98 * pow(1.0 - cosT, 5.0);
    float R = clamp(uReflectivity + (1.0 - uReflectivity) * fresnel, 0.0, 1.0);

    vec3 body = mix(uDeep, uShallow, pow(cosT, 0.6));
    vec3 col = mix(body, refl, R);

    // broad, soft sun sheen (overcast light)
    vec3 H = normalize(normalize(uSunDir) + V);
    col += uSunColor * uSpecular * pow(max(dot(n, H), 0.0), 60.0);

    float fog = 1.0 - exp(-pow(uFogDensity * dist, 1.6));
    col = mix(col, uFogColor, fog);
    gl_FragColor = vec4(col, 1.0);
  }
`;

export class MirrorWater {
  constructor({ size = 6000, resolutionScale = 0.5 } = {}) {
    this.resolutionScale = resolutionScale;
    this.target = new THREE.WebGLRenderTarget(2, 2, {
      type: THREE.HalfFloatType,
      generateMipmaps: true,
      minFilter: THREE.LinearMipmapLinearFilter,
      magFilter: THREE.LinearFilter,
    });
    this.reflectionScene = new THREE.Scene();

    this.uniforms = {
      tReflection: { value: this.target.texture },
      uTime: { value: 0 },
      uShallow: { value: new THREE.Color('#1f5a68') },
      uDeep: { value: new THREE.Color('#0e3540') },
      uFogColor: { value: new THREE.Color('#a8c3c8') },
      uFogDensity: { value: 0.012 },
      uSunDir: { value: new THREE.Vector3(0, 1, 0) },
      uSunColor: { value: new THREE.Color('#ffffff') },
      uSpecular: { value: 0.12 },
      uReflectivity: { value: 0.32 },
      uDistortion: { value: 0.06 },
      uBlur: { value: 1.8 },
      uWaveStrength: { value: 1.0 },
      uWaveScale: { value: 1.0 },
      uWakePos: { value: new THREE.Vector3() },
      uWake: { value: 0 },
    };
    this.material = new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms: this.uniforms });
    const geo = new THREE.PlaneGeometry(size, size);
    geo.rotateX(-Math.PI / 2);
    this.mesh = new THREE.Mesh(geo, this.material);
    this.mesh.frustumCulled = false;
  }

  setSize(width, height) {
    this.target.setSize(
      Math.max(2, Math.round(width * this.resolutionScale)),
      Math.max(2, Math.round(height * this.resolutionScale)),
    );
  }

  /** Render what the water reflects, seen by the main camera (objects are pre-mirrored). */
  renderReflection(renderer, camera) {
    const prev = renderer.getRenderTarget();
    renderer.setRenderTarget(this.target);
    renderer.clear();
    renderer.render(this.reflectionScene, camera);
    renderer.setRenderTarget(prev);
  }
}

/** Matrix that mirrors world space across the water plane y = 0. */
export const MIRROR_Y = new THREE.Matrix4().makeScale(1, -1, 1);
