import site from '../content/site.json';

/** Speaker playlist. Songs live in public/music and are listed in content/site.json. */
export function createMusic({ onChange, toast }) {
  const songs = site.music ?? [];
  const audio = new Audio();
  audio.preload = 'none';
  audio.volume = 0.6;
  let index = 0;

  const current = () => songs[index];
  const load = () => {
    audio.src = current().src;
  };
  audio.addEventListener('ended', () => {
    index = (index + 1) % songs.length;
    load();
    audio.play();
  });
  audio.addEventListener('play', () => onChange(true, current()));
  audio.addEventListener('pause', () => onChange(false, current()));

  return {
    toggle() {
      if (!songs.length) {
        toast('the speaker is quiet: no songs added yet');
        return;
      }
      if (!audio.src) load();
      if (audio.paused) audio.play().catch(() => toast("couldn't play that song"));
      else audio.pause();
    },
    next() {
      if (!songs.length) return;
      index = (index + 1) % songs.length;
      load();
      audio.play();
    },
    get playing() {
      return !audio.paused;
    },
  };
}
