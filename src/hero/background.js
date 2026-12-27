// What lies behind the hero, on the film layer.
import { playIntroThenLoop } from './loop-source.js';

// the plane catches the camera up (once), then flies its loop: made by tools/hero_web.sh, 24 frames per second
export const INTRO = { src: '/film/hero-intro.mp4', duration: 102 / 24 };
export const LOOP = { src: '/film/hero-loop.mp4', duration: 240 / 24 };

// The Full HD loop is there; its intro is still rendering, and the test one is smaller: the loop plays alone until then.
const WITH_INTRO = false;
// ?image in the address: one fixed Full HD frame of the film (the loop's first) instead of the film.
const STILL = '/film/hero-still.png';

export async function showBackground(film, { params, still }) {
  const { video } = film;
  if (params.has('image')) {
    const picture = new Image();
    picture.src = STILL;
    await picture.decode();
    film.setPicture(picture);
    return;
  }
  await playIntroThenLoop(video, WITH_INTRO ? INTRO : null, LOOP);
  await new Promise((ok) => (video.readyState >= 2 ? ok() : video.addEventListener('loadeddata', ok, { once: true })));
  if (still) video.currentTime = WITH_INTRO ? INTRO.duration : 0;   // reduced motion: the plane in its place, not moving
  else if (!params.has('t')) video.play().catch(() => {});
}
