import '@fontsource-variable/geist/wght.css';
import './hero.css';
import { FilmLayer } from './film-layer.js';
import { showBackground } from './background.js';

const DESIGNS = { reflection: 'Reflet', cinema: 'Cinéma', centred: 'Centré' };
const params = new URLSearchParams(location.search);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const root = document.documentElement, body = document.body;
const $ = (s) => document.querySelector(s);

if (params.get('design') in DESIGNS) body.dataset.design = params.get('design');
await document.fonts.load('450 64px "Geist Variable"').catch(() => {});

const film = new FilmLayer($('#film'));

function layout() {
  film.layout(body.dataset.design);
  film.setWords(body.dataset.design === 'reflection' ? $('.title__b') : null);
  // the zone where the light is held back: around the title and the text beside it
  const boxes = [...document.querySelectorAll('.title span, .lead, .actions')].map((e) => e.getBoundingClientRect());
  film.quiet = [
    Math.min(...boxes.map((b) => b.left)) / film.w, Math.min(...boxes.map((b) => b.top)) / film.h,
    Math.max(...boxes.map((b) => b.right)) / film.w, Math.max(...boxes.map((b) => b.bottom)) / film.h,
  ];
}
layout();
addEventListener('resize', layout);

const { video } = film;
await showBackground(film, { params, still });

let born = performance.now();
const frame = (now) => {
  const x = still || params.has('t') ? 1 : Math.min(1, Math.max(0, (now - born - 300) / 2600));
  film.arrive = 1 - (1 - x) ** 3;
  film.draw(still ? 0 : now / 1000);
  requestAnimationFrame(frame);
};
requestAnimationFrame(frame);
root.classList.add('is-ready');

// ---- working panel: 1 / 2 / 3 change the composition, E the effects, H hides the panel
const lab = document.createElement('div');
lab.className = 'lab';
lab.hidden = params.has('clean');
const button = (label, on, act) => {
  const b = document.createElement('button');
  b.type = 'button'; b.textContent = label; b.setAttribute('aria-pressed', on); b.onclick = act;
  lab.append(b);
  return b;
};
const picks = Object.entries(DESIGNS).map(([key, label], i) => button(`${i + 1} ${label}`, body.dataset.design === key, () => choose(key)));
lab.append(document.createElement('i'));
const fx = button('Effets', true, () => { film.grade = !film.grade; fx.setAttribute('aria-pressed', film.grade); });
function choose(key) {
  body.dataset.design = key;
  picks.forEach((b, i) => b.setAttribute('aria-pressed', Object.keys(DESIGNS)[i] === key));
  born = performance.now();
  layout();
  const url = new URL(location); url.searchParams.set('design', key); history.replaceState(null, '', url);
}
addEventListener('keydown', (e) => {
  if (e.metaKey || e.ctrlKey || e.altKey) return;
  if ('123'.includes(e.key)) choose(Object.keys(DESIGNS)[e.key - 1]);
  if (e.key === 'e') fx.click();
  if (e.key === 'h') lab.hidden = !lab.hidden;
});
body.append(lab);

// for the capture tools
window.__seek = (t) => new Promise((ok) => { video.pause(); video.addEventListener('seeked', () => setTimeout(ok, 120), { once: true }); video.currentTime = t; });
window.__film = video;
window.__ready = true;
