import '@fontsource-variable/geist/wght.css';
import './style.css';
import { Film } from './film/film.js';
import { createIdeaShot } from './film/shots/idea.js';

const params = new URLSearchParams(location.search);
const capture = params.has('capture');

// the title font must be there before the first frame is shown (and captured)
await document.fonts.load('450 64px "Geist Variable"').catch(() => {});

const canvas = document.getElementById('film');
const film = new Film(canvas, { capture, maxPixelRatio: capture ? Number(params.get('dpr') ?? 1) : 2 });
await film.load([createIdeaShot], {
  angle: params.get('angle') ?? undefined,
  framing: params.has('notitle') ? 'center' : 'title',
});

// a caption over the frame, for comparison sheets and videos (?caption=...)
if (params.has('caption')) {
  const c = document.createElement('div');
  c.className = 'caption';
  c.textContent = params.get('caption');
  document.body.append(c);
}

if (params.has('t')) film.seek(Number(params.get('t')));
if (capture) document.documentElement.classList.add('is-capture');
if (params.has('notitle')) document.documentElement.classList.add('no-title');

if (params.has('dev')) {
  const { mountDevtools } = await import('./dev/devtools.js');
  mountDevtools(film);
}

film.start();
await film.afterFrames(3);
document.documentElement.classList.add('is-ready');

// hooks for the capture tools
window.__film = film;
window.__seek = async (t) => { film.seek(t); await film.afterFrames(2); };
window.__ready = true;
