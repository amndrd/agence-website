// Feeds a <video> with the intro once (if there is one: intro may be null), then the loop for ever, as one continuous stream (Media Source): the loop is
// appended again and again after itself, so the player never seeks back and there is no hitch at the reprise.
// Without Media Source, the loop alone plays with the browser's own looping.
const TYPE = 'video/mp4; codecs="avc1.640028"';
const AHEAD = 25;    // s kept ready in front of the playhead
const BEHIND = 15;   // s kept behind it, the rest is freed

const load = async (url) => {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.arrayBuffer();
};

export async function playIntroThenLoop(video, intro, loop) {
  const Source = window.ManagedMediaSource ?? window.MediaSource;
  if (!Source?.isTypeSupported(TYPE)) { video.loop = true; video.src = loop.src; return; }

  const files = Promise.all([intro && load(intro.src), load(loop.src)]);
  const media = new Source();
  video.loop = false;
  video.disableRemotePlayback = true;    // asked for by ManagedMediaSource (Safari)
  const opened = new Promise((ok) => media.addEventListener('sourceopen', ok, { once: true }));
  video.src = URL.createObjectURL(media);
  const [[introData, loopData]] = await Promise.all([files, opened]);
  URL.revokeObjectURL(video.src);

  const buffer = media.addSourceBuffer(TYPE);
  const done = () => new Promise((ok, no) => {
    buffer.addEventListener('updateend', ok, { once: true });
    buffer.addEventListener('error', () => no(new Error('the film could not be read')), { once: true });
  });
  const append = async (data, at) => { buffer.timestampOffset = at; const d = done(); buffer.appendBuffer(data); await d; };

  if (intro) await append(introData, 0);
  let end = intro?.duration ?? 0, busy = false;
  const feed = async () => {
    if (busy || media.readyState !== 'open') return;
    busy = true;
    try {
      while (end - video.currentTime < AHEAD) { await append(loopData, end); end += loop.duration; }
      const old = video.currentTime - BEHIND;
      if (buffer.buffered.length && old - buffer.buffered.start(0) > loop.duration) { const d = done(); buffer.remove(0, old); await d; }
    } finally { busy = false; }
  };
  await feed();
  video.addEventListener('timeupdate', () => feed().catch(console.error));
}
