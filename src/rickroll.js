/**
 * What the speaker plays: a little player in the corner. The video comes from YouTube's embed,
 * with our own controls, so nobody is ever sent off the site.
 */
const VIDEO = 'dQw4w9WgXcQ';
const TITLE = 'never gonna give you up &middot; rick astley';

let api;
/** YouTube's player script, fetched when the player is first needed. */
function loadApi() {
  api ??= new Promise((resolve, reject) => {
    window.onYouTubeIframeAPIReady = () => resolve(window.YT);
    const s = document.createElement('script');
    s.src = 'https://www.youtube.com/iframe_api';
    s.onerror = () => {
      api = null; // let the next click try again
      s.remove();
      reject(new Error('could not reach YouTube'));
    };
    document.head.append(s);
  });
  return api;
}

export function createRickroll(el, toast) {
  let player;
  let timer;
  let ready = false;
  let isOpen = false;

  function setOpen(open) {
    isOpen = open;
    el.classList.toggle('offstage', !open);
  }

  function fail() {
    clearInterval(timer);
    player?.destroy();
    player = null;
    ready = false;
    el.replaceChildren();
    el.hidden = true;
    if (isOpen) toast("the speaker can't get a signal");
    isOpen = false;
  }

  function start() {
    setOpen(true);
    // phones only allow sound during a tap, so this can't wait for anything
    if (ready) player.playVideo();
    else if (el.hidden) build();
  }

  function stop() {
    setOpen(false);
    if (!ready) return; // onReady won't play it while it's closed
    player.pauseVideo();
    player.seekTo(0);
  }

  /** Load the player out of sight, so that a tap can start it straight away. */
  function prepare() {
    if (!el.hidden) return;
    setOpen(false);
    build();
  }

  async function build() {
    el.innerHTML = `
      <div class="np-video">
        <div></div>
        <button class="np-cover" data-np="toggle" aria-label="play or pause"><span></span></button>
      </div>
      <div class="np-row">
        <span class="np-icon"><i></i><i></i><i></i></span>
        <span class="np-title">${TITLE}</span>
        <button class="np-toggle" data-np="toggle">pause</button>
        <button data-np="close" aria-label="close the player">&times;</button>
      </div>
      <div class="np-progress"><i></i></div>`;
    el.hidden = false;
    const slot = el.querySelector('.np-video > div');
    let YT;
    try {
      YT = await loadApi();
    } catch {
      fail();
      return;
    }
    player = new YT.Player(slot, {
      videoId: VIDEO,
      host: 'https://www.youtube-nocookie.com',
      playerVars: { controls: 0, disablekb: 1, playsinline: 1, rel: 0, iv_load_policy: 3 },
      events: {
        onReady({ target }) {
          ready = true;
          if (isOpen) target.playVideo();
        },
        onStateChange({ data, target }) {
          if (data === YT.PlayerState.ENDED) {
            target.seekTo(0); // round again, before the end screen's suggestions show
            target.playVideo();
            return;
          }
          const playing = data === YT.PlayerState.PLAYING;
          el.querySelector('.np-icon')?.classList.toggle('on', playing);
          const active = playing || data === YT.PlayerState.BUFFERING;
          // the cover takes every click on the video, and hides YouTube's own buttons when paused
          el.querySelector('.np-cover')?.classList.toggle('paused', !active);
          const b = el.querySelector('.np-toggle');
          if (b) b.textContent = active ? 'pause' : 'play';
        },
        onError: fail,
      },
    });
    const line = el.querySelector('.np-progress i');
    timer = setInterval(() => {
      const total = player?.getDuration?.();
      if (total) line.style.width = `${(player.getCurrentTime() / total) * 100}%`;
    }, 250);
  }

  el.addEventListener('click', (e) => {
    const action = e.target.closest('button')?.dataset.np;
    if (action === 'close') stop();
    if (action === 'toggle' && ready) {
      if (player.getPlayerState() === window.YT.PlayerState.PLAYING) player.pauseVideo();
      else player.playVideo();
    }
  });

  return { prepare, toggle: () => (isOpen ? stop() : start()) };
}
