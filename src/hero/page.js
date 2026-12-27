import '@fontsource-variable/geist/wght.css';
import './page.css';
import { FilmLayer } from './film-layer.js';
import { showBackground } from './background.js';
import { Title } from './title.js';

const params = new URLSearchParams(location.search);
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = (s) => document.querySelector(s);

const film = new FilmLayer($('#film')), title = new Title($('#title'));
await Title.load().catch(() => {});

function layout() {
  film.layout();
  title.draw();
  const { left, top, right, bottom } = title.box;
  film.quiet = [left / film.w, top / film.h, right / film.w, bottom / film.h];
}
layout();
addEventListener('resize', layout);
await showBackground(film, { params, still });

const frame = (now) => {
  film.draw(still ? 0 : now / 1000);
  requestAnimationFrame(frame);
};
requestAnimationFrame(frame);

window.__ready = true;
