import * as THREE from 'three';
import { createRenderer } from '../core/renderer.js';
import { createComposer } from '../post/composer.js';

/**
 * The hero film: a sequence of shots on one renderer, looping forever.
 * Time is the single source of truth: every shot is a pure function of its
 * local time, so the film can be paused, scrubbed and captured frame by frame.
 */
export class Film {
  constructor(canvas, { capture = false, maxPixelRatio = 2 } = {}) {
    this.canvas = canvas;
    this.capture = capture;
    this.renderer = createRenderer(canvas, { maxPixelRatio, preserveDrawingBuffer: capture });
    this.renderer.autoClear = true;
    this.shots = [];
    this.time = 0;
    this.playing = !capture;
    this.listeners = new Set();
    this.post = null;
    this.current = null;
    this.frames = 0;
  }

  async load(factories, options = {}) {
    this.shots = await Promise.all(factories.map((f) => f({ renderer: this.renderer, ...options })));
    const first = this.shots[0];
    this.post = createComposer(this.renderer, first.scene, first.camera);
    this.resize();
    window.addEventListener('resize', () => this.resize());
    return this;
  }

  get duration() {
    return this.shots.reduce((d, s) => d + s.duration, 0);
  }

  /** Which shot plays at film time t, and its local time. */
  locate(t) {
    let start = 0;
    for (const shot of this.shots) {
      if (t < start + shot.duration) return { shot, local: t - start, start };
      start += shot.duration;
    }
    const last = this.shots[this.shots.length - 1];
    return { shot: last, local: last.duration, start: start - last.duration };
  }

  resize() {
    const w = this.canvas.clientWidth || window.innerWidth;
    const h = this.canvas.clientHeight || window.innerHeight;
    this.renderer.setSize(w, h, false);
    this.post?.setSize(w, h);
    // shots get the drawing-buffer size; they derive their framing from the aspect
    const pr = this.renderer.getPixelRatio();
    this.shots.forEach((s) => s.setSize(w * pr, h * pr));
  }

  seek(t) {
    const d = this.duration;
    this.time = ((t % d) + d) % d;
    this.emit();
  }

  renderFrame() {
    const { shot, local } = this.locate(this.time);
    if (shot !== this.current) {
      this.current = shot;
      const pass = this.post.composer.passes[0];
      pass.scene = shot.scene;
      pass.camera = shot.camera;
    }
    shot.update(local);
    this.renderer.toneMappingExposure = shot.exposure?.() ?? 1;
    shot.beforeRender?.(this.renderer);
    this.post.render(this.time);
    this.frames++;
  }

  start() {
    const timer = new THREE.Timer();
    this.renderer.setAnimationLoop(() => {
      timer.update();
      const dt = Math.min(timer.getDelta(), 0.1);
      if (this.playing) this.seek(this.time + dt);
      this.renderFrame();
    });
  }

  onTime(fn) {
    this.listeners.add(fn);
    return () => this.listeners.delete(fn);
  }

  emit() {
    this.listeners.forEach((fn) => fn(this.time));
  }

  /** Resolves after `n` frames have been drawn (used by the capture tools). */
  afterFrames(n = 2) {
    const start = this.frames;
    return new Promise((resolve) => {
      const wait = () => (this.frames - start >= n ? resolve() : requestAnimationFrame(wait));
      wait();
    });
  }
}
