// The title of the jellyfish hero (Desktop/hero section/prototype, js/titre-texte.js), reproduced with its chosen settings:
// Geist 450, plain white, two lines on the left, laid on an 8 px grid; in the lower part of the screen on a phone.
// It is simply there, without its entrance out of the pixels (removed at the user's request).
const LINES = ['You imagine it.', 'We build it.'];
const FAMILY = '"Geist Variable"', WEIGHT = 450, TRACKING = -0.035, LEADING = 1.04, SIZE = 0.95;
const CELL = 8;             // css px
const PHONE_MIDDLE = 0.73;  // the title's middle, as a share of the height (0.5 elsewhere)

const font = (px) => `${WEIGHT} ${px}px ${FAMILY}`;

export class Title {
  // canvas: where it is drawn, over the film. The page's real <h1> carries the text for screen readers.
  constructor(canvas) { this.canvas = canvas; }
  static load() { return document.fonts.load(font(48), LINES.join(' ')); }

  draw() {
    const { canvas } = this, g = canvas.getContext('2d'), dpr = Math.min(devicePixelRatio || 1, 2);
    const L = canvas.width = Math.round(canvas.clientWidth * dpr), T = canvas.height = Math.round(canvas.clientHeight * dpr);
    const px = Math.max(2, Math.round(CELL * dpr)), phone = Math.ceil(L / px) < 60;

    // about 7 % of the width, smaller if the longest line would not fit
    const set = (f) => { g.font = font(f); g.letterSpacing = `${TRACKING * f}px`; };
    const widest = (f) => { set(f); return Math.max(...LINES.map((l) => g.measureText(l).width)); };
    let fs = (phone ? L * 0.11 : Math.min(L * 0.068, T * 0.15)) * SIZE;
    fs = Math.max(12 * dpr, Math.round(Math.min(fs, fs * (phone ? L - 6 * px : L * 0.56) / widest(fs))));
    const width = widest(fs);
    const cap = g.measureText('H').actualBoundingBoxAscent, step = Math.round(fs * LEADING), block = cap + step;
    const x = Math.round((phone ? 3 : Math.round(L * 0.07 / px)) * px);
    const top = Math.round((T * (phone ? PHONE_MIDDLE : 0.5) - block / 2) / px) * px;

    g.fillStyle = '#fff';
    LINES.forEach((l, k) => g.fillText(l, x, top + cap + k * step));
    // for the film layer, which holds the light back behind the words (css px)
    this.box = { left: x / dpr, top: top / dpr, right: (x + width) / dpr, bottom: (top + block) / dpr };
  }
}
