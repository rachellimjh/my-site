/**
 * Draws a live element onto a canvas, so the laptop in the 3D room can show the very page you
 * see when you sit down at it. Covers what that page uses: backgrounds, borders, rounded
 * corners, clipping, inline svg, images and text.
 */
export async function drawElement(canvas, source, scrollers) {
  const { width, height } = canvas;
  // lay a copy out flat and out of sight: the original may be 3d-transformed or not in the page
  const host = document.createElement('div');
  host.style.cssText = 'position:fixed;left:-10000px;top:0;visibility:hidden;pointer-events:none';
  const copy = source.cloneNode(true);
  copy.style.cssText = `position:relative;width:${width}px;height:${height}px`;
  host.append(copy);
  document.body.append(host);
  try {
    for (const s of scrollers) copy.querySelector(s).scrollTop = source.querySelector(s).scrollTop;
    const pictures = new Map();
    await Promise.all(
      [...copy.querySelectorAll('img, svg')].map(async (el) => {
        const img = new Image();
        img.src = el.tagName === 'IMG'
          ? el.src
          : `data:image/svg+xml,${encodeURIComponent(new XMLSerializer().serializeToString(el))}`;
        await img.decode().then(() => pictures.set(el, img), () => {});
      }),
    );
    const g = canvas.getContext('2d');
    g.clearRect(0, 0, width, height);
    paint(g, copy, copy.getBoundingClientRect(), pictures);
  } finally {
    host.remove();
  }
}

const px = parseFloat;
const seeThrough = (c) => c === 'transparent' || c === 'rgba(0, 0, 0, 0)';

function paint(g, el, origin, pictures) {
  const cs = getComputedStyle(el);
  if (cs.display === 'none') return;
  const r = el.getBoundingClientRect();
  const [x, y, w, h] = [r.left - origin.left, r.top - origin.top, r.width, r.height];
  const radii = [cs.borderTopLeftRadius, cs.borderTopRightRadius, cs.borderBottomRightRadius, cs.borderBottomLeftRadius]
    .map((v) => Math.min(v.endsWith('%') ? (px(v) / 100) * w : px(v), w / 2, h / 2));
  const outline = () => {
    g.beginPath();
    g.roundRect(x, y, w, h, radii);
  };

  g.save();
  if (!seeThrough(cs.backgroundColor)) {
    outline();
    g.fillStyle = cs.backgroundColor;
    g.fill();
  }
  const sides = { Top: [x, y, w, 0], Bottom: [x, y + h, w, 0], Left: [x, y, 0, h], Right: [x + w, y, 0, h] };
  g.save();
  outline();
  g.clip();
  for (const [side, [sx, sy, sw, sh]] of Object.entries(sides)) {
    const t = px(cs[`border${side}Width`]);
    if (!t || cs[`border${side}Style`] === 'none') continue;
    g.fillStyle = cs[`border${side}Color`];
    g.fillRect(side === 'Right' ? sx - t : sx, side === 'Bottom' ? sy - t : sy, sw || t, sh || t);
  }
  g.restore();
  if (cs.overflowY !== 'visible') {
    outline();
    g.clip();
  }

  if (pictures.has(el)) g.drawImage(pictures.get(el), x, y, w, h);
  else if (el.tagName !== 'svg') {
    for (const child of el.childNodes) {
      if (child.nodeType === Node.ELEMENT_NODE) paint(g, child, origin, pictures);
      else if (child.nodeType === Node.TEXT_NODE) paintText(g, child, cs, origin);
    }
  }
  g.restore();
}

function paintText(g, node, cs, origin) {
  g.font = `${cs.fontStyle} ${cs.fontWeight} ${cs.fontSize} ${cs.fontFamily}`;
  g.fillStyle = cs.color;
  g.textAlign = 'left';
  g.textBaseline = 'alphabetic';
  const ascent = g.measureText('x').fontBoundingBoxAscent;
  const range = document.createRange();
  for (const m of node.data.matchAll(/\S+/g)) {
    range.setStart(node, m.index);
    range.setEnd(node, m.index + m[0].length);
    const r = range.getBoundingClientRect();
    if (r.width) g.fillText(m[0], r.left - origin.left, r.top - origin.top + ascent);
  }
}
