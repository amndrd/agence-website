// Draws the film behind the hero, graded in a shader:
// - the sun's glare is brought back to a warm gold, and held lower where words sit on it;
// - fine film grain (also hides the banding and softness of the proxy);
// - in the "reflection" composition, the title's second line lies in the water and ripples.
const VERT = `attribute vec2 p; varying vec2 v; void main(){ v = p*.5+.5; v.y = 1.-v.y; gl_Position = vec4(p,0.,1.); }`;
const FRAG = `
precision highp float;
varying vec2 v;
uniform sampler2D film, words;
uniform vec2 size;       // viewport, css px
uniform vec4 rect;       // where the film lies: x, y, w, h (css px)
uniform vec4 textRect;   // where the reflected line lies (css px)
uniform vec4 quiet;      // the words' zone: x0, y0, x1, y1 (0-1)
uniform float time, grade, reflectOn, arrive;
const vec3 DEEP = vec3(.030,.055,.075);
float luma(vec3 c){ return dot(c, vec3(.2126,.7152,.0722)); }
float hash(vec2 p){ p = fract(p*vec2(123.34,456.21)); p += dot(p,p+45.32); return fract(p.x*p.y); }
vec3 at(vec2 px){
  vec2 uv = (px-rect.xy)/rect.zw;
  vec3 c = texture2D(film, clamp(uv, .002, .998)).rgb;
  // past the film's edge, the sea and the sky sink into the page colour
  float out_ = smoothstep(.80,1.0,uv.y)*step(rect.y+rect.w, size.y-1.) + (1.-smoothstep(0.,.42,uv.y))*step(1., rect.y);
  return mix(c, DEEP, clamp(out_,0.,1.));
}
void main(){
  vec2 px = v*size;
  vec3 c = at(px);
  if (grade > .5) {
    float l = luma(c);
    // highlights roll off to gold instead of clipping to white
    float k = smoothstep(.45,1.,l);
    c = mix(c, c*vec3(.95,.87,.75), k);
    // under the words the light is capped, only where it is too strong: no visible veil
    vec2 mid = (quiet.xy+quiet.zw)*.5, half_ = (quiet.zw-quiet.xy)*.5;
    vec2 e = max(abs(v-mid)-half_*.75, 0.)/vec2(.26,.30);
    float zone = exp(-dot(e,e)*1.6);
    l = luma(c);
    float cap = .27 + .20*(1.-exp(-max(l-.27,0.)*1.6));
    c *= mix(1., min(1., cap/max(l,.001)), zone);
    // the navigation's strip
    c *= mix(.62, 1., smoothstep(0., .17, v.y));
  }
  if (reflectOn > .5) {
    float d = (px.y-textRect.y)/textRect.w;           // 0 at the waterline, 1 at the line's foot
    float calm = mix(5., 1., arrive);                  // the water settles as the page opens
    float h = textRect.w, x = px.x/h, y = px.y/h;
    float amp = h*(.004+.016*clamp(d,0.,1.))*calm;     // still at the waterline, looser further down
    float wave = sin(y*15.-time*1.5+sin(x*.9+time*.4)*1.2) + .45*sin(y*27.+time*2.1+x*.7);
    vec2 q = px + vec2(wave*amp, sin(x*2.3+time*1.1)*amp*.4);
    vec2 uv = (q-textRect.xy)/textRect.zw;
    if (uv.x>0.&&uv.x<1.&&uv.y>0.&&uv.y<1.) {
      float t = texture2D(words, uv).a;
      float glint = .95 + .05*sin(y*21.-time*1.8+x*.9);
      vec3 ink = mix(vec3(1.), vec3(.80,.88,.94), smoothstep(.1,.9,d))*glint;
      c = mix(c, ink, t*mix(1.,.62,smoothstep(.35,.95,d))*arrive);
    }
  }
  if (grade > .5) c += (hash(px+fract(time)*vec2(91.7,37.3))-.5)*.032;
  gl_FragColor = vec4(c,1.);
}`;

export class FilmLayer {
  constructor(canvas) {
    this.canvas = canvas;
    const gl = this.gl = canvas.getContext('webgl', { antialias: false, alpha: false, powerPreference: 'high-performance' });
    if (!gl) throw new Error('WebGL is not available');
    const prog = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, VERT], [gl.FRAGMENT_SHADER, FRAG]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, text); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(prog, s);
    }
    gl.linkProgram(prog); gl.useProgram(prog);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.bindAttribLocation(prog, 0, 'p');
    gl.vertexAttribPointer(gl.getAttribLocation(prog, 'p'), 2, gl.FLOAT, false, 0, 0);
    this.u = (n) => gl.getUniformLocation(prog, n);
    this.loc = Object.fromEntries(['film', 'words', 'size', 'rect', 'textRect', 'quiet', 'time', 'grade', 'reflectOn', 'arrive'].map((n) => [n, this.u(n)]));
    this.filmTex = this.texture(0); this.wordsTex = this.texture(1);
    gl.uniform1i(this.loc.film, 0); gl.uniform1i(this.loc.words, 1);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);

    this.grade = true;
    this.arrive = 0;
    this.quiet = [0, 0, 0, 0];
    this.textRect = [0, 0, 1, 1];
    this.reflect = false;
    this.video = Object.assign(document.createElement('video'), { muted: true, playsInline: true, preload: 'auto' });
  }

  texture(unit) {
    const gl = this.gl, t = gl.createTexture();
    gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t);
    for (const [k, v] of [[gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE], [gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(4));
    return t;
  }

  // The film's place. Wide screens: it covers the page. Portrait: the whole plane stays in frame, at the top.
  layout(design) {
    const w = this.canvas.clientWidth, h = this.canvas.clientHeight, dpr = Math.min(devicePixelRatio, 2);
    this.w = w; this.h = h; this.dpr = dpr;
    this.canvas.width = Math.round(w * dpr); this.canvas.height = Math.round(h * dpr);
    const ar = 16 / 9;
    if (w <= 720 || w < h) {
      const fw = Math.max(w / 0.40, h * 0.62 * ar), fh = fw / ar;
      this.rect = [w / 2 - fw * 0.665, design === 'centred' ? h - fh * 0.98 : h * 0.02, fw, fh];
    } else {
      const s = Math.max(w / ar, h), fw = s * ar;
      const drop = design === 'centred' ? h * 0.25 : 0;   // the film sinks, the title takes the sky
      this.rect = [(w - fw) * 0.75, (h - s) * 0.45 + drop, fw, s];
    }
  }

  // The reflected line, drawn at the DOM line's exact place and font.
  setWords(el) {
    this.reflect = !!el;
    if (!el) return;
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el), pad = r.height * 0.25;
    const c = document.createElement('canvas'), k = this.dpr;
    c.width = Math.ceil((r.width + pad * 2) * k); c.height = Math.ceil(r.height * k);
    const x = c.getContext('2d');
    x.scale(k, k);
    x.font = `${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
    x.letterSpacing = cs.letterSpacing;
    x.fillStyle = '#fff';
    const m = x.measureText(el.textContent);
    x.fillText(el.textContent, pad, (r.height + m.fontBoundingBoxAscent - m.fontBoundingBoxDescent) / 2);
    this.gl.activeTexture(this.gl.TEXTURE1);
    this.gl.texImage2D(this.gl.TEXTURE_2D, 0, this.gl.RGBA, this.gl.RGBA, this.gl.UNSIGNED_BYTE, c);
    this.textRect = [r.left - pad, r.top, r.width + pad * 2, r.height];
  }

  // A fixed picture in place of the film (sent to the graphics card once; the video stays empty).
  setPicture(img) {
    const gl = this.gl;
    gl.activeTexture(gl.TEXTURE0);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, img);
  }

  draw(t) {
    const { gl, loc, video } = this;
    if (video.readyState >= 2) {
      gl.activeTexture(gl.TEXTURE0);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, video);
    }
    gl.viewport(0, 0, this.canvas.width, this.canvas.height);
    gl.uniform2f(loc.size, this.w, this.h);
    gl.uniform4fv(loc.rect, this.rect); gl.uniform4fv(loc.textRect, this.textRect); gl.uniform4fv(loc.quiet, this.quiet);
    gl.uniform1f(loc.time, t % 1000); gl.uniform1f(loc.grade, this.grade ? 1 : 0);
    gl.uniform1f(loc.reflectOn, this.reflect ? 1 : 0); gl.uniform1f(loc.arrive, this.arrive);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }
}
