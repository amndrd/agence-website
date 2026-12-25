import GUI from 'lil-gui';

/**
 * Editing bench for the film (only with ?dev in the URL):
 * a timeline to play / pause / scrub, and live settings for each shot.
 */
export function mountDevtools(film) {
  const bar = document.createElement('div');
  bar.className = 'dev-timeline';
  bar.innerHTML = `
    <button type="button" data-play aria-label="Lecture / pause">❚❚</button>
    <input type="range" min="0" max="${film.duration}" step="0.01" value="0" aria-label="Temps" />
    <output>0.00 s</output>
  `;
  document.body.appendChild(bar);
  const style = document.createElement('style');
  style.textContent = `
    .dev-timeline { position: fixed; left: 16px; right: 16px; bottom: 14px; z-index: 50; display: flex; gap: 12px;
      align-items: center; padding: 8px 12px; border-radius: 10px; background: rgba(8, 12, 18, 0.62);
      backdrop-filter: blur(8px); color: #e8eef5; font: 12px/1 ui-monospace, SFMono-Regular, Menlo, monospace; }
    .dev-timeline button { all: unset; cursor: pointer; width: 22px; text-align: center; font-size: 13px; }
    .dev-timeline input { flex: 1; accent-color: #9fc4ff; }
    .dev-timeline output { min-width: 64px; text-align: right; }
  `;
  document.head.appendChild(style);

  const play = bar.querySelector('[data-play]');
  const range = bar.querySelector('input');
  const out = bar.querySelector('output');
  const sync = () => { play.textContent = film.playing ? '❚❚' : '▶'; };
  play.addEventListener('click', () => { film.playing = !film.playing; sync(); });
  range.addEventListener('input', () => { film.playing = false; sync(); film.seek(Number(range.value)); });
  film.onTime((t) => {
    range.max = film.duration;
    if (document.activeElement !== range) range.value = t;
    out.textContent = `${t.toFixed(2)} s`;
  });
  window.addEventListener('keydown', (e) => {
    if (e.code === 'Space' && e.target === document.body) { e.preventDefault(); film.playing = !film.playing; sync(); }
  });

  const gui = new GUI({ title: 'Banc de montage' });
  film.shots.forEach((shot, i) => {
    const folder = gui.addFolder(shot.label ?? `Plan ${i + 1}`);
    shot.gui?.(folder);
  });
  const post = gui.addFolder('Post-production');
  post.add(film.post.bloomPass, 'strength', 0, 2, 0.01).name('Halo (bloom)');
  post.add(film.post.bloomPass, 'threshold', 0, 2, 0.01).name('Seuil du halo');
  post.add(film.post.film.uniforms.uVignette, 'value', 0, 1, 0.01).name('Vignettage');
  post.add(film.post.film.uniforms.uGrain, 'value', 0, 0.2, 0.001).name('Grain');
  post.add(film.post.film.uniforms.uAberration, 'value', 0, 0.01, 0.0001).name('Aberration');
  post.close();
  return { gui, bar };
}
