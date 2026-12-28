import * as THREE from 'three';
import { marked } from 'marked';
import projects from '../content/projects.json';
import content from '../content/laptop.json';
import { esc } from './panels.js';
import { drawElement } from './screenshot.js';
import { formHtml, handleForm } from './contactForm.js';

/** The laptop: a little desktop with a browser, whose pages are about me, projects and contact. */

const WALLPAPER = `
  <svg class="lp-wall" xmlns="http://www.w3.org/2000/svg" width="1280" height="800" viewBox="0 0 1280 800"
    preserveAspectRatio="none" aria-hidden="true">
    <rect width="1280" height="800" fill="#a9c9e8"/><circle cx="1040" cy="210" r="90" fill="#f8e6b8"/>
    <path d="M0 560 C 200 470 420 470 640 560 S 1080 640 1280 520 V800 H0 Z" fill="#93bd99"/>
    <path d="M0 690 C 260 600 480 640 720 690 S 1120 730 1280 640 V800 H0 Z" fill="#74a581"/>
  </svg>`;
const COLORS = ['#e58fa6', '#7fa8d9', '#8cb894', '#e0a85c', '#a993d6'];
const colorOf = (i) => COLORS[i % COLORS.length];

const TABS = {
  about: { title: 'About me', color: COLORS[0] },
  projects: { title: 'Projects', color: COLORS[1] },
  contact: { title: 'Contact', color: COLORS[2] },
};
const FIRST = 'about';

// ---------------------------------------------------------------- pages

/** Markdown for a line of the article, plus [1] footnotes and [citation needed]. */
const line = (s) =>
  marked
    .parseInline(s)
    .replace(/\[(\d+)\]/g, '<sup><a href="#ref-$1">[$1]</a></sup>')
    .replace(/\[citation needed\]/g, '<sup><i>[citation needed]</i></sup>');
const paragraphs = (list) => list.map((t) => `<p>${line(t)}</p>`).join('');

/** An encyclopedia article. Links to "#page" open a page here; "#section" and "#ref-1" scroll. */
function aboutHtml() {
  const a = content.about;
  const references = a.references ?? []; // optional
  const sections = a.sections.map((s) => ({ ...s, id: `section-${slug(s.title)}` }));
  const contents = references.length ? [...sections, { title: 'References', id: 'section-references' }] : sections;
  return `<div class="wiki">
    <nav class="wiki-side" aria-label="contents">
      <strong>Contents</strong>
      <ol>${contents.map((s) => `<li><a href="#${s.id}">${esc(s.title)}</a></li>`).join('')}</ol>
    </nav>
    <article>
      <h2>${esc(a.title)}</h2>
      <aside class="wiki-box">
        <b>${esc(a.title)}</b>
        <img src="${esc(a.infobox.image)}" alt="" />
        <small>${esc(a.infobox.caption)}</small>
        <table>${a.infobox.rows.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${line(v)}</td></tr>`).join('')}</table>
      </aside>
      ${paragraphs(a.lead)}
      ${sections.map((s) => `<h3 id="${s.id}">${esc(s.title)}</h3>${paragraphs(s.text)}`).join('')}
      ${references.length ? `<h3 id="section-references">References</h3>
      <ol class="wiki-refs">${references.map((r, i) => `<li id="ref-${i + 1}">${line(r)}</li>`).join('')}</ol>` : ''}
    </article>
  </div>`;
}

function projectsHtml() {
  return `<h2>Projects</h2>
    <div class="lp-grid">${projects
      .map((p, i) => `
        <button class="lp-card" data-open="${projectId(p)}" style="--accent:${colorOf(i)}">
          <strong>${esc(p.title)}</strong><span>${esc(p.blurb)}</span>
          <small>${(p.tags ?? []).map(esc).join(' &middot; ')}</small>
        </button>`)
      .join('')}</div>`;
}

function projectHtml(p, i) {
  const links = (p.links ?? [])
    .map((l) => `<a href="${esc(l.href)}" target="_blank" rel="noopener">${esc(l.label)} &rarr;</a>`)
    .join('');
  return `<article class="lp-project" style="--accent:${colorOf(i)}">
      <h2>${esc(p.title)}</h2>
      <p>${esc(p.blurb)}</p>
      <ul class="lp-tags">${(p.tags ?? []).map((t) => `<li>${esc(t)}</li>`).join('')}</ul>
      ${links ? `<div class="lp-links">${links}</div>` : ''}
    </article>
    <button class="lp-all" data-open="projects">&larr; All projects</button>`;
}

function contactHtml() {
  const { heading, formKey, links } = content.contact;
  return `<h2>${esc(heading)}</h2>
    ${formHtml(formKey)}
    <ul class="lp-contact">${links
      .map((l, i) => `<li><a href="${esc(l.href)}" target="_blank" rel="noopener" style="--accent:${colorOf(i)}">
        <strong>${esc(l.label)}</strong><span>${esc(l.text)}</span></a></li>`)
      .join('')}</ul>`;
}

const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-');
const projectId = (p) => `project-${slug(p.title)}`;
const PAGES = {
  about: { tab: 'about', url: 'rachel/about', html: aboutHtml },
  projects: { tab: 'projects', url: 'rachel/projects', html: projectsHtml },
  contact: { tab: 'contact', url: 'rachel/contact', html: contactHtml },
};
projects.forEach((p, i) => {
  PAGES[projectId(p)] = { tab: 'projects', url: `rachel/projects/${slug(p.title)}`, html: () => projectHtml(p, i) };
});

// ---------------------------------------------------------------- the screen

const clockText = () => new Date().toLocaleTimeString('en-SG', { hour: 'numeric', minute: '2-digit' });

/** onExit: called by the window's red button. */
export function laptopPage(onExit) {
  const el = document.createElement('div');
  el.className = 'laptop-page';
  el.innerHTML = `
    ${WALLPAPER}
    <div class="lp-menubar"><b>Browser</b><time></time></div>
    <section class="lp-window">
      <div class="lp-tabs">
        <button class="lp-exit" data-exit aria-label="close the laptop"></button><i></i><i></i>
        <div class="lp-tablist" role="tablist"></div>
      </div>
      <div class="lp-toolbar">
        <button data-go="-1" aria-label="back">&larr;</button>
        <button data-go="1" aria-label="forward">&rarr;</button>
        <span class="lp-url"></span>
      </div>
      <main class="lp-body" role="tabpanel"></main>
    </section>
    <nav class="lp-dock" aria-label="pages">${Object.entries(TABS)
      .map(([id, t]) => `<button data-open="${id}" style="--accent:${t.color}"
        title="${t.title}" aria-label="${t.title}">${t.title[0]}</button>`)
      .join('')}</nav>`;

  const $ = (s) => el.querySelector(s);
  let tabs = Object.keys(TABS);
  let history = [FIRST];
  let at = 0;

  function render() {
    const page = PAGES[history[at]];
    if (!tabs.includes(page.tab)) tabs.push(page.tab); // reopened from the dock or history
    $('.lp-tablist').innerHTML = tabs
      .map((id) => {
        const { title, color } = TABS[id];
        const on = id === page.tab;
        return `<div class="lp-tab ${on ? 'on' : ''}" style="--accent:${color}"><i></i>
          <button role="tab" aria-selected="${on}" data-open="${id}">${title}</button>
          ${tabs.length > 1 ? `<button class="lp-close" data-close="${id}" aria-label="close ${title}">&times;</button>` : ''}
        </div>`;
      })
      .join('');
    $('.lp-url').textContent = page.url;
    $('[data-go="-1"]').disabled = at === 0;
    $('[data-go="1"]').disabled = at === history.length - 1;
    $('.lp-body').innerHTML = page.html();
    $('.lp-body').scrollTop = 0;
  }

  function show(id) {
    if (history[at] !== id) {
      history = [...history.slice(0, at + 1), id];
      at = history.length - 1;
    }
    render();
  }

  function closeTab(id) {
    const i = tabs.indexOf(id);
    const wasActive = PAGES[history[at]].tab === id;
    tabs = tabs.filter((t) => t !== id);
    if (wasActive) show(tabs[Math.min(i, tabs.length - 1)]);
    else render();
  }

  el.addEventListener('click', (e) => {
    const link = e.target.closest('a[href^="#"]');
    if (link) {
      e.preventDefault();
      const id = link.getAttribute('href').slice(1);
      if (PAGES[id]) show(id);
      // not scrollIntoView: that would also scroll the 3d layer around the page
      else if ($(`#${id}`)) $('.lp-body').scrollTop = $(`#${id}`).offsetTop - 16;
      return;
    }
    const b = e.target.closest('button');
    if (!b) return;
    if ('exit' in b.dataset) onExit();
    else if (b.dataset.close) closeTab(b.dataset.close);
    else if (b.dataset.open) show(b.dataset.open);
    else if (b.dataset.go) {
      at += Number(b.dataset.go);
      render();
    }
  });
  handleForm(el, content.contact.formKey);
  const tick = () => ($('time').textContent = clockText());
  tick();
  setInterval(tick, 10_000);
  render();
  return el;
}

/** A picture of the page for the laptop in the room. Call refresh() after the page changes. */
export function pageTexture(page, width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace;
  texture.flipY = false; // glTF UV convention
  texture.anisotropy = 8;
  const refresh = () =>
    drawElement(canvas, page, ['.lp-body']).then(() => (texture.needsUpdate = true));
  return { texture, refresh };
}
