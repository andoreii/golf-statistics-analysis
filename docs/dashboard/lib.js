// Small helpers shared by the four pages. No chart library: every mark is drawn here or in the page's own file.
const G = {};

// A course or hole played fewer times than this is drawn, but never named in a title: one good day would decide it.
G.ENOUGH = 10;

// Elements. Text always goes in as text, never as markup.
G.el = (tag, attrs = {}, ...kids) => {
  const svg = /^(svg|g|path|rect|circle|line|text|tspan|title|polyline|polygon|ellipse|defs|clipPath)$/.test(tag);
  const node = svg ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) node.setAttribute(k, v);
  node.append(...kids.flat().filter(k => k != null && k !== false));
  return node;
};

// Keeps hyphenated words such as up-and-down on one line in titles.
const whole = s => s.replace(/-(?=\w)/g, '-\u2060');

// Page opening: the one finding, and a sentence of context.
G.open = (page, finding, lead) => page.append(G.el('div', { class: 'open' }, G.el('h2', {}, whole(finding)), G.el('p', { class: 'lead' }, lead)));

// A chart with its finding as the title and a plain line on how to read it. Returns the figure to draw into.
G.figure = (parent, title, how, { first = false } = {}) => {
  const fig = G.el('figure', { class: first ? 'first' : 'block' }, G.el('h3', {}, whole(title)), G.el('p', { class: 'how' }, how));
  parent.append(fig);
  return fig;
};

// Two charts side by side on wide screens. Returns the row to pass to G.figure.
G.row = parent => { const r = G.el('div', { class: 'two' }); parent.append(r); return r; };

// An SVG drawn at its real pixel width, and redrawn when that changes, so text never scales.
// draw(svg, width) must return the height it used.
G.chart = (parent, label, draw) => {
  const svg = G.el('svg', { role: 'group', 'aria-label': label });
  parent.append(svg);
  let last = 0;
  const render = () => {
    const w = Math.floor(svg.clientWidth);
    if (!w || w === last) return;
    last = w;
    svg.replaceChildren();
    svg.setAttribute('height', draw(svg, w));
    // One tab stop per chart; arrow keys move between its marks.
    const marks = [...svg.querySelectorAll('[data-tip]')];
    marks.forEach((m, i) => m.setAttribute('tabindex', i ? -1 : 0));
    svg.onkeydown = e => {
      const i = marks.indexOf(document.activeElement), to = marks[i + { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]];
      if (i < 0 || !to) return;
      e.preventDefault(); marks[i].setAttribute('tabindex', -1); to.setAttribute('tabindex', 0); to.focus();
    };
  };
  new ResizeObserver(render).observe(svg);
  render();
  return svg;
};

G.scale = (d0, d1, r0, r1) => v => r0 + (v - d0) / (d1 - d0 || 1) * (r1 - r0);
G.line = pts => 'M' + pts.map(p => p.map(n => n.toFixed(1)).join(' ')).join('L');
G.text = (x, y, str, attrs = {}) => G.el('text', { x, y, ...attrs }, String(str));
G.day = s => { const [y, m, d] = s.split('-').map(Number); return Date.UTC(y, m - 1, d); };
// A bar with a rounded data end and a square baseline.
G.bar = (x, y, w, h, attrs = {}) => {
  const r = Math.min(4, Math.abs(w), h / 2), s = Math.sign(w) || 1;
  return G.el('path', { d: `M${x} ${y}h${w - s * r}q${s * r} 0 ${s * r} ${r}v${h - 2 * r}q0 ${r} ${-s * r} ${r}h${-(w - s * r)}z`, ...attrs });
};

const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
G.fmt = {
  date: s => { const [y, m, d] = s.split('-').map(Number); return `${d} ${months[m - 1]} ${y}`; },
  month: s => { const [y, m] = s.split('-').map(Number); return `${months[m - 1]} ${y}`; },
  n: (v, digits = 0) => v.toLocaleString('en-US', { minimumFractionDigits: digits, maximumFractionDigits: digits }),
  signed: (v, digits = 1) => { const t = Math.abs(v).toFixed(digits); return Number(t) === 0 ? t : (v > 0 ? '+' : '\u2212') + t; },
  pct: v => `${Math.round(v * 100)}%`,
  oneIn: v => { const n = Math.round(1 / v); return Math.abs(v - 1 / n) < .02 ? `1 in ${n}` : `${Math.round(v * 10)} in 10`; },
};

// Details on hover and on keyboard focus: G.tip(node, 'Main value', 'line', 'line')
const tip = G.el('div', { id: 'tip', role: 'tooltip' });
document.body.append(tip);
const place = (x, y) => {
  const b = tip.getBoundingClientRect(), gap = 14;
  tip.style.transform = `translate(${Math.max(8, Math.min(x + gap, innerWidth - b.width - 8))}px,${y + gap + b.height > innerHeight ? y - gap - b.height : y + gap}px)`;
};
G.tip = (node, main, ...lines) => {
  const show = (x, y) => { tip.replaceChildren(G.el('b', {}, main), ...lines.map(l => G.el('div', {}, l))); tip.classList.add('on'); place(x, y); };
  node.setAttribute('data-tip', '');
  node.setAttribute('tabindex', '0');
  node.setAttribute('role', 'img');
  node.setAttribute('aria-label', [main, ...lines].join('. '));
  node.addEventListener('pointermove', e => show(e.clientX, e.clientY));
  node.addEventListener('pointerleave', () => tip.classList.remove('on'));
  node.addEventListener('focus', () => { if (!node.matches(':focus-visible')) return; const b = node.getBoundingClientRect(); show(b.right - 8, b.top); });
  node.addEventListener('blur', () => tip.classList.remove('on'));
  return node;
};

// The same numbers as a table, for anyone who prefers them. columns: [heading, row => value, isNumber]
G.table = (parent, columns, rows) => parent.append(G.el('details', {}, G.el('summary', {}, 'Show the numbers'),
  G.el('div', { class: 'scroll' }, G.el('table', {},
    G.el('thead', {}, G.el('tr', {}, columns.map(([h, , num]) => G.el('th', { class: num && 'num', scope: 'col' }, h)))),
    G.el('tbody', {}, rows.map(r => G.el('tr', {}, columns.map(([, get, num]) => G.el('td', { class: num && 'num' }, String(get(r) ?? 'Not recorded'))))))))));

G.pages = {};
