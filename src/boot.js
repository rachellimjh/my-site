/** The loading screen: a computer starting up. */
const BLOCKS = 18;
const STEP_MS = 85; // a cached room loads instantly: still let the bar fill up block by block
const STATUS = [
  'starting up',
  'watering the plants',
  'choping a seat with tissue',
  'opening the blinds',
  'plugging in the laptop',
];

/** titles: one is picked at random for each visit. */
export function createBoot(loader, titles) {
  loader.querySelector('.boot-title').textContent = titles[Math.floor(Math.random() * titles.length)];
  const bar = loader.querySelector('#boot-bar');
  const status = loader.querySelector('#boot-status');
  const blocks = Array.from({ length: BLOCKS }, () => bar.appendChild(document.createElement('i')));
  let target = 0; // blocks the download has earned
  let shown = 0;
  let onDone = null;

  const timer = setInterval(() => {
    if (shown < target) {
      blocks[shown++].classList.add('on');
      bar.setAttribute('aria-valuenow', Math.round((shown / BLOCKS) * 100));
      status.textContent = STATUS[Math.min(STATUS.length - 1, Math.floor((shown / BLOCKS) * STATUS.length))];
    } else if (onDone) {
      clearInterval(timer);
      loader.classList.add('gone');
      setTimeout(() => loader.remove(), 900);
      onDone();
    }
  }, STEP_MS);

  return {
    /** p: 0..1. The last block waits for finish(). */
    progress(p) {
      target = Math.max(target, Math.floor(p * (BLOCKS - 1)));
    },
    /** Fill the rest of the bar, clear the screen, then call back. */
    finish(callback) {
      target = BLOCKS;
      onDone = callback;
    },
    fail(message) {
      clearInterval(timer);
      status.textContent = message;
    },
  };
}
