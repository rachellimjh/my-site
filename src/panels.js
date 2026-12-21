import { marked } from 'marked';
import projects from '../content/projects.json';
import reading from '../content/reading.json';

const esc = (s = '') =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

// ---------------------------------------------------------------- projects (on the laptop)

/** The page shown on the laptop screen (a CSS3D element, 1280x800 css px). */
export function projectsPage() {
  const el = document.createElement('div');
  el.className = 'laptop-page';
  el.innerHTML = `
    <header class="lp-bar">
      <span class="lp-dots"><i></i><i></i><i></i></span>
      <span class="lp-url">~/projects</span>
    </header>
    <main class="lp-body">
      <h2>things i've made</h2>
      <div class="lp-grid">
        ${projects
          .map(
            (p) => `
          <article class="lp-card">
            <h3>${esc(p.title)}</h3>
            <p>${esc(p.blurb)}</p>
            <ul class="lp-tags">${(p.tags ?? []).map((t) => `<li>${esc(t)}</li>`).join('')}</ul>
            ${(p.links ?? [])
              .map((l) => `<a href="${esc(l.href)}" target="_blank" rel="noopener">${esc(l.label)} &rarr;</a>`)
              .join(' ')}
          </article>`,
          )
          .join('')}
      </div>
    </main>`;
  return el;
}

// ---------------------------------------------------------------- blog (the notebook)

function parsePost(path, raw) {
  const m = raw.match(/^---\s*\n([\s\S]*?)\n---\s*\n?([\s\S]*)$/);
  const meta = {};
  let body = raw;
  if (m) {
    for (const line of m[1].split('\n')) {
      const i = line.indexOf(':');
      if (i > 0) meta[line.slice(0, i).trim()] = line.slice(i + 1).trim().replace(/^["']|["']$/g, '');
    }
    body = m[2];
  }
  const slug = path.split('/').pop().replace(/\.md$/, '');
  return { slug, title: meta.title ?? slug, date: meta.date ?? slug.slice(0, 10), body };
}

const posts = Object.entries(
  import.meta.glob('../content/blog/*.md', { query: '?raw', import: 'default', eager: true }),
)
  .map(([path, raw]) => parsePost(path, raw))
  .sort((a, b) => (a.date < b.date ? 1 : -1));

const fmtDate = (d) => {
  const t = new Date(d);
  return isNaN(t) ? d : t.toLocaleDateString('en-SG', { day: 'numeric', month: 'short', year: 'numeric' });
};

export function blogPanel() {
  const el = document.createElement('div');
  el.className = 'panel notebook';
  const list = () => `
    <h2>notebook</h2>
    <p class="nb-sub">thoughts, notes and the occasional ramble</p>
    <ol class="nb-list">
      ${posts
        .map(
          (p) => `<li><button data-slug="${esc(p.slug)}"><span>${esc(p.title)}</span>
                  <time>${esc(fmtDate(p.date))}</time></button></li>`,
        )
        .join('')}
    </ol>
    ${posts.length ? '' : '<p class="nb-empty">no posts yet</p>'}`;
  const post = (p) => `
    <button class="nb-back" data-back>&larr; all posts</button>
    <article class="nb-post">
      <time>${esc(fmtDate(p.date))}</time>
      <h2>${esc(p.title)}</h2>
      ${marked.parse(p.body)}
    </article>`;
  const show = (html) => {
    el.innerHTML = `<div class="nb-page">${html}</div>`;
    el.scrollTop = 0;
  };
  el.addEventListener('click', (e) => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.slug) show(post(posts.find((p) => p.slug === b.dataset.slug)));
    if ('back' in b.dataset) show(list());
  });
  show(list());
  return el;
}

// ---------------------------------------------------------------- reading list (the kobo)

export function readingPanel() {
  const el = document.createElement('div');
  el.className = 'panel kobo';
  const book = (b, extra = '') => `
    <li>
      <span class="kb-title">${esc(b.title)}</span>
      <span class="kb-author">${esc(b.author)}</span>
      ${extra}
      ${b.note ? `<p class="kb-note">${esc(b.note)}</p>` : ''}
    </li>`;
  const section = (title, items, extra) =>
    items?.length ? `<h3>${title}</h3><ul>${items.map((b) => book(b, extra?.(b))).join('')}</ul>` : '';
  el.innerHTML = `
    <div class="kb-screen">
      <header><span>reading list</span><span class="kb-batt"></span></header>
      ${section('currently reading', reading.reading, (b) =>
        b.progress != null
          ? `<span class="kb-progress"><i style="width:${Math.round(b.progress * 100)}%"></i></span>
             <span class="kb-pct">${Math.round(b.progress * 100)}%</span>`
          : '',
      )}
      ${section('finished', reading.finished)}
      ${section('up next', reading.next)}
    </div>`;
  return el;
}
