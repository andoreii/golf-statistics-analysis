{
  // One golf hole drawn from above. Points are [along the hole, across it], both 0 to 1, so the same
  // shapes can run left to right on wide screens and top to bottom on phones.
  const SHAPES = {
    rough: [[.004, .54], [.018, .33], [.07, .24], [.13, .27], [.19, .21], [.25, .1], [.32, .06], [.38, .09], [.45, .02], [.53, .01], [.59, .07], [.65, .05], [.71, .0], [.78, .04], [.832, .16], [.852, .33], [.848, .5], [.862, .68], [.84, .85], [.79, .97], [.73, .95], [.66, 1], [.57, .99], [.51, .92], [.45, .85], [.38, .87], [.3, .95], [.22, .96], [.15, .89], [.08, .88], [.02, .75]],
    fairway: [[.135, .67], [.142, .55], [.18, .49], [.23, .44], [.285, .33], [.35, .235], [.42, .215], [.48, .28], [.53, .35], [.585, .36], [.635, .315], [.7, .38], [.72, .49], [.7, .61], [.62, .625], [.565, .575], [.51, .575], [.455, .62], [.395, .63], [.33, .66], [.27, .745], [.21, .79], [.16, .78]],
    fringe: [[.689, .5], [.7, .3], [.745, .19], [.8, .25], [.825, .47], [.805, .69], [.757, .79], [.71, .72]],
    green: [[.7, .5], [.711, .33], [.75, .245], [.793, .3], [.812, .48], [.795, .65], [.755, .73], [.718, .67]],
    water: [[.527, .81], [.541, .71], [.58, .725], [.622, .69], [.657, .755], [.652, .865], [.612, .925], [.562, .905]],
    ripple: [[.546, .81], [.556, .765], [.584, .775], [.62, .745], [.638, .785], [.634, .845], [.606, .875], [.568, .86]],
  };
  const TRAPS = [
    [[.452, .13], [.474, .085], [.5, .115], [.53, .1], [.545, .15], [.52, .195], [.494, .17], [.466, .2]],
    [[.676, .16], [.69, .105], [.715, .12], [.712, .18], [.692, .225]],
    [[.77, .85], [.79, .79], [.815, .755], [.822, .81], [.802, .87], [.782, .895]],
  ];
  // Trees along the edges: [along, across, size]
  const TREES = [[.115, .33, 9], [.142, .3, 12], [.168, .34, 8], [.262, .2, 11], [.29, .16, 8], [.6, .165, 9], [.622, .13, 12], [.645, .17, 8], [.25, .87, 9], [.277, .89, 12], [.305, .86, 8], [.4, .77, 10], [.424, .76, 8], [.836, .62, 9], [.83, .72, 11]];
  // Where each shot of a hole played to par comes to rest: two to reach the green, two putts.
  const TEE = [.052, .565], BALLS = [[.405, .4], [.722, .575], [.752, .42], [.782, .38]], UPRIGHT_BALLS = [[.405, .42], [.716, .66], [.742, .5], [.766, .3]];
  const ZONES = [.035, .29, .56, .745, .87];
  const NAMES = ['Getting to the green', 'Penalties', 'Putting'];

  // A smooth closed curve through the points
  const blob = (pts, at) => {
    const p = pts.map(([u, v]) => at(u, v)), n = p.length, f = a => a.map(k => k.toFixed(1)).join(' ');
    return 'M' + f(p[0]) + p.map((b, i) => {
      const a = p[(i - 1 + n) % n], c = p[(i + 1) % n], d = p[(i + 2) % n];
      return `C${f([b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6])} ${f([c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6])} ${f(c)}`;
    }).join('') + 'Z';
  };

  const drawHole = (at, upright) => {
    const g = G.el('g', { 'aria-hidden': 'true' });
    const area = (pts, fill, extra = {}) => { const e = G.el('path', { d: blob(pts, at), fill, ...extra }); g.append(e); return e; };
    area(SHAPES.rough, 'var(--rough)');
    area(SHAPES.fairway, 'var(--fairway)');
    area(SHAPES.fringe, 'var(--fairway)');
    area(SHAPES.green, 'var(--turf)');
    for (const [u, v, r] of TREES) {
      const [x, y] = at(u, v), k = upright ? r * .7 : r, n = r > 10 ? 8 : 6, arc = k * 2 * Math.sin(Math.PI / n) * .62, turn = u * 50;
      const ring = Array.from({ length: n }, (_, i) => {
        const a = turn + i * 2 * Math.PI / n, reach = k * (1 + .14 * Math.sin(i * 4 + turn));
        return [x + reach * Math.cos(a), y + reach * Math.sin(a)].map(c => c.toFixed(1)).join(' ');
      });
      g.append(G.el('path', { d: `M${ring[0]}${[...ring.slice(1), ring[0]].map(c => `A${arc} ${arc} 0 0 1 ${c}`).join('')}Z`, fill: 'var(--fairway)', stroke: 'var(--rough)', 'stroke-width': 1.5 }));
    }
    for (const t of TRAPS) area(t, 'var(--trap)');
    // Water edged with red markers, the way courses stake a penalty area
    area(SHAPES.water, 'var(--paper)');
    area(SHAPES.ripple, 'none', { stroke: 'var(--axis)' });
    area(SHAPES.water, 'none', { stroke: 'var(--red)', 'stroke-width': 3, 'stroke-dasharray': '3 7' });
    for (const [u, v] of [[.03, .43], [.044, .57], [.03, .71]]) {
      const [x, y] = at(u, v), [a, b] = upright ? [15, 9] : [18, 13];
      g.append(G.el('rect', { x: x - a / 2, y: y - b / 2, width: a, height: b, rx: 2, fill: 'var(--turf)' }));
    }
    const stops = [TEE, ...(upright ? UPRIGHT_BALLS : BALLS)].map(([u, v]) => at(u, v));
    stops.slice(1).forEach(([x, y], i) => {
      const [a, b] = stops[i], bend = i < 2 ? .07 : 0;
      g.append(G.el('path', { d: `M${a} ${b}Q${(a + x) / 2 + (y - b) * bend} ${(b + y) / 2 - (x - a) * bend} ${x} ${y}`, fill: 'none', stroke: 'var(--ink)', 'stroke-width': 1.5, 'stroke-dasharray': '5 4' }));
    });
    const [fx, fy] = stops[4];
    g.append(G.el('path', { d: `M${fx} ${fy}V${fy - 44}`, stroke: 'var(--ink)', 'stroke-width': 2 }),
      G.el('path', { d: `M${fx + 1} ${fy - 44}l${upright ? -20 : 22} 7l${upright ? 20 : -22} 8z`, fill: 'var(--ink)' }));
    stops.slice(1).forEach(([x, y], i) => g.append(
      G.el('circle', { cx: x, cy: y, r: 10, fill: 'var(--paper)', stroke: 'var(--ink)', 'stroke-width': 1.5 }),
      G.text(x, y + 4.5, i + 1, { 'text-anchor': 'middle', class: 'small strong' })));
    return g;
  };

  // Text broken into lines that fit; returns how many lines it took
  const wrap = (svg, x, y, str, max, attrs) => {
    let line = G.text(x, y, '', attrs), lines = 1;
    svg.append(line);
    for (const word of str.split(' ')) {
      const was = line.textContent;
      line.textContent = was ? `${was} ${word}` : word;
      if (was && line.getComputedTextLength() > max) {
        line.textContent = was;
        line = G.text(x, y + 18 * lines++, word, attrs);
        svg.append(line);
      }
    }
    return lines;
  };
  // An upright bar between two heights, rounded at the end it moves towards
  const column = (x, from, to, w, attrs) => {
    const h = to - from, s = Math.sign(h) || 1, r = Math.min(4, Math.abs(h));
    return G.el('path', { d: `M${x} ${from}V${to - s * r}q0 ${s * r} ${r} ${s * r}h${w - 2 * r}q${r} 0 ${r} ${-s * r}V${from}z`, ...attrs });
  };
  const tone = v => v > 0 ? 'var(--red)' : 'var(--green)';
  const ticks = (lo, hi) => { const step = hi - lo > 12 ? 5 : hi - lo > 5 ? 2 : 1, out = []; for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) out.push(t); return out; };
  const tick = t => G.fmt.signed(t, 0);
  const over = (v, d = 1) => Number(Math.abs(v).toFixed(d)) === 0 ? 'level with par' : `${Math.abs(v).toFixed(d)} ${v > 0 ? 'over' : 'under'} par`;
  const list = a => a.length > 1 ? `${a.slice(0, -1).join(', ')} and ${a.at(-1)}` : a[0];

  document.head.append(G.el('style', {}, `
#strokes svg .small{font-size:13px}
#strokes svg .name{font-size:15px;font-weight:700}
#strokes svg .big{font-size:32px;font-weight:700;letter-spacing:-.02em}
#strokes svg .mid{font-size:22px;font-weight:700;letter-spacing:-.01em}
#strokes .callout{margin:0 0 18px;max-width:75ch}
#strokes svg .cell{font-weight:500}`));

  G.pages.strokes = (page, data) => {
    const all = NAMES.map(n => data.strokes_split.find(r => r.period === 'all' && r.category === n).strokes_per_18);
    const total = all.reduce((a, b) => a + b, 0);
    // Use enough decimals for the printed numbers to add up
    const sums = d => Math.abs(all.reduce((a, v) => a + Number(v.toFixed(d)), 0) - Number(total.toFixed(d))) < 10 ** -d / 2;
    const digits = sums(1) || !sums(2) ? 1 : 2;
    const amount = v => Math.abs(v).toFixed(digits);
    const [reach, pens, putt] = all, top = all.indexOf(Math.max(...all));
    const first = data.rounds.filter(r => r.penalties != null).map(r => r.played_on).sort()[0], since = first ? ` since ${G.fmt.month(first)}, when I began recording penalties as well as putts` : '';
    const everyHole = ` Covers all ${G.fmt.n(data.summary.total_holes)} holes since ${G.fmt.month(data.summary.first_day)}.`;
    const most = all[top] > all.reduce((a, v) => a + Math.max(v, 0), 0) / 2;

    G.open(page, `${most ? 'Most' : 'The largest share'} of my extra strokes ${['go on getting to the green', 'come from penalties', 'come from putting'][top]}`,
      `Over 18 holes I average ${over(total, digits)}${since}. Par is the number of strokes a hole is meant to take, so every stroke over it was lost somewhere.`);

    // 1. The hole and the bridge
    const hero = G.figure(page, `${NAMES[top]} ${all[top] > 0 ? 'adds' : 'saves'} ${amount(all[top])} strokes a round. ` +
      (top === 2 ? `Penalties add ${amount(pens)}.` : Number(amount(putt)) === 0 ? 'Putting is level with par.' : `Putting ${putt > 0 ? 'adds' : 'gives back'} ${amount(putt)}.`),
      'The numbered balls show a hole played to par: two shots to reach the green, then two putts. Shorter holes allow one shot to the green and longer ones three. The bars count what I add to that over 18 holes.', { first: true });

    const parts = [
      { name: 'Par', value: 0, shown: '0', sub: 'Every green reached in the expected shots, then two putts' },
      { name: NAMES[0], value: reach, sub: 'Extra shots taken before the ball is on the green' },
      { name: NAMES[1], value: pens, sub: 'Strokes added for balls lost, in water or out of bounds' },
      { name: NAMES[2], value: putt, sub: `${putt > 0 ? 'More' : putt < 0 ? 'Fewer' : 'Exactly'} ${putt ? 'than ' : ''}two putts a hole` },
      { name: 'My average', value: total, shown: `= ${total < 0 ? '\u2212' : ''}${amount(total)}`, sub: 'Strokes over par per 18 holes' },
    ];
    let sum = 0;
    for (const p of parts.slice(0, 4)) { p.from = sum; p.to = sum += p.value; p.shown ??= G.fmt.signed(p.value, digits); }
    Object.assign(parts[4], { from: 0, to: total });
    const lo = Math.min(0, ...parts.map(p => p.to)), hi = Math.max(1, ...parts.map(p => p.to));
    const tipFor = (node, p, i) => G.tip(node, `${p.name}: ${p.shown.replace('= ', '')}`, p.sub, ...(i > 0 && i < 4 ? [`Running total: ${over(p.to, digits)}`] : []));
    const paint = (p, i) => i === 4 ? 'var(--ink)' : tone(p.value);

    G.chart(hero, 'A golf hole from tee to green, with the strokes added at each stage', (svg, w) => {
      if (w < 640) {
        const long = 720, across = 104, left = across + 22, X = G.scale(lo, hi, left, w - 6);
        svg.append(drawHole((u, v) => [v * across, u * long], true));
        const last = ZONES[4] * long + 74;
        parts.forEach((p, i) => {
          const y = ZONES[i] * long - 6;
          const g = G.el('g');
          svg.append(g);
          if (i < 4) {
            const ax = [.3, .5, .8, .68][i] * across;
            g.append(G.el('path', { d: `M${ax} ${y + 8}H${left - 7}`, stroke: 'var(--ink)' }), G.el('circle', { cx: ax, cy: y + 8, r: 3, fill: 'var(--ink)' }));
          }
          g.append(G.text(left, y + 13, p.name, { class: 'name' }), G.text(w, y + 15, p.shown, { class: 'mid', 'text-anchor': 'end' }));
          const lines = wrap(g, left, y + 33, p.sub, w - left, { class: 'soft small' });
          const by = y + 33 + 18 * (lines - 1) + 10;
          if (i && i < 4 && p.from) g.append(G.el('rect', { x: Math.min(X(0), X(p.from)), y: by, width: Math.abs(X(p.from) - X(0)), height: 14, fill: 'var(--rule)' }));
          if (i) g.append(G.bar(X(p.from), by, X(p.to) - X(p.from), 14, { fill: paint(p, i) }));
          g.append(G.el('path', { d: `M${X(0)} ${by - 3}v20`, stroke: 'var(--ink)' }));
          g.prepend(G.el('rect', { x: left, y: y - 2, width: w - left, height: by + 18 - y, fill: 'transparent' }));
          tipFor(g, p, i);
          p.end = by + 14;
        });
        const base = Math.max(last, parts[4].end + 10);
        svg.append(G.el('path', { d: `M${X(lo)} ${base}H${X(hi)}`, class: 'axis' }));
        for (const t of ticks(lo, hi)) svg.append(G.el('path', { d: `M${X(t)} ${base}v5`, class: 'axis' }), G.text(X(t), base + 20, tick(t), { class: 'soft small', 'text-anchor': 'middle' }));
        const more = wrap(svg, left, base + 40, 'Strokes over par. Grey is what was already added.', w - left, { class: 'soft small' });
        return base + 30 + 18 * more;
      }

      const tall = Math.max(200, Math.min(230, w * .2)), at = (u, v) => [u * w, 8 + v * tall];
      svg.append(drawHole(at, false));
      const word = (u, v, str) => svg.append(G.text(...at(u, v), str, { class: 'small', 'text-anchor': 'middle' }));
      word(.034, .345, 'Tee'); word(.23, .575, 'Fairway'); word(.5, .28, 'Bunker'); word(.606, .825, 'Water'); word(.735, .325, 'Green');

      const xs = ZONES.map(z => Math.max(34, Math.round(z * w))), head = tall + 46;
      let lines = 1;
      const heads = parts.map((p, i) => {
        const g = G.el('g'), x = xs[i];
        svg.append(g);
        if (i < 4) {
          const y = at(0, [.71, .55, .81, .64][i])[1];
          g.append(G.el('path', { d: `M${x} ${y}V${head - 20}`, stroke: 'var(--ink)' }), G.el('circle', { cx: x, cy: y, r: 3.5, fill: 'var(--ink)' }));
        }
        g.append(G.text(x, head, p.name, { class: 'name' }), G.text(x, head + 34, p.shown, { class: i === 1 + top ? 'big' : 'mid' }));
        lines = Math.max(lines, wrap(g, x, head + 58, p.sub, Math.min(210, (xs[i + 1] ?? w + 14) - x - 14), { class: 'soft small' }));
        return g;
      });
      const y0 = head + 58 + 18 * lines + 14, Y = G.scale(lo, hi, y0 + 190, y0);
      for (const t of ticks(lo, hi)) svg.prepend(G.el('path', { d: `M30 ${Y(t)}H${w}`, class: t ? 'grid' : 'axis' }), G.text(24, Y(t) + 4.5, tick(t), { class: 'soft small', 'text-anchor': 'end' }));
      parts.forEach((p, i) => {
        const x = xs[i], g = heads[i];
        if (i < 4) svg.append(G.el('path', { d: `M${x + (i ? 24 : 0)} ${Y(p.to)}H${xs[i + 1]}`, stroke: 'var(--ink)', 'stroke-width': 1.5 }));
        if (i) g.append(column(x, Y(p.from), Y(p.to), 24, { fill: paint(p, i) }));
        g.prepend(G.el('rect', { x: x - 6, y: head - 16, width: Math.min(210, (xs[i + 1] ?? w) - x), height: Y(lo) - head + 16, fill: 'transparent' }));
        tipFor(g, p, i);
      });
      return Y(lo) + 10;
    });
    hero.append(G.el('p', { class: 'note' }, `This is a simple accounting of strokes, not the "strokes gained" measure used for professionals, which needs the position of every shot. It counts the ${G.fmt.n(data.strokes_split.find(r => r.period === 'all').holes)} holes where I recorded both putts and penalties. A good chip (a short shot onto the green) leaves an easy putt, so it shows up here as better putting.` + (sums(digits) ? '' : ' Figures are rounded, so they may not add up exactly.')));
    G.table(hero, [['Where', p => p.name], ['Strokes per 18 holes', p => p.shown.replace('= ', ''), true]], parts);

    // 2. By quarter
    const quarters = [...new Set(data.strokes_split.map(r => r.period))].filter(p => p !== 'all').sort();
    const cell = (q, n) => data.strokes_split.find(r => r.period === q && r.category === n);
    const months = q => { const [y, n] = q.split('-Q'); return `${['Jan to Mar', 'Apr to Jun', 'Jul to Sep', 'Oct to Dec'][n - 1]} ${y}`; };
    const ends = NAMES.map(n => [cell(quarters[0], n), cell(quarters.at(-1), n)].map(r => r.strokes_per_18));
    const [was, now] = ends[top];
    const trend = G.figure(page, Math.abs(now - was) < 1 ? `${NAMES[top]} has barely changed: ${now.toFixed(1)} strokes a round now, ${was.toFixed(1)} in ${months(quarters[0])}` : `${NAMES[top]} now costs ${now.toFixed(1)} strokes a round, ${now < was ? 'down' : 'up'} from ${was.toFixed(1)} in ${months(quarters[0])}`,
      'Strokes against par per 18 holes, one column for every three months. Red above the line is strokes lost, green below it is strokes saved. All three charts use the same scale.');
    G.chart(trend, 'Strokes lost by quarter in three categories', (svg, w) => {
      const wide = w >= 760, gap = 40, pw = wide ? (w - 2 * gap) / 3 : w, ph = wide ? 210 : 140;
      const vals = quarters.flatMap(q => NAMES.map(n => cell(q, n)?.strokes_per_18 ?? 0));
      const min = Math.min(0, ...vals), max = Math.max(1, ...vals);
      const each = 52 + ph + (wide ? 50 : 72);
      NAMES.forEach((name, k) => {
        const ox = wide ? k * (pw + gap) : 0, oy = wide ? 0 : k * each, Y = G.scale(min, max, oy + 52 + ph, oy + 52);
        const slot = (pw - 32) / quarters.length, bw = Math.min(24, slot - 8);
        svg.append(G.text(ox, oy + 16, name, { class: 'name' }));
        for (const t of ticks(min, max)) svg.append(G.el('path', { d: `M${ox + 30} ${Y(t)}H${ox + pw}`, class: t ? 'grid' : 'axis' }), G.text(ox + 24, Y(t) + 4.5, tick(t), { class: 'soft small', 'text-anchor': 'end' }));
        quarters.forEach((q, i) => {
          const r = cell(q, name);
          if (!r) return;
          const v = r.strokes_per_18, cx = ox + 32 + slot * (i + .5), end = i === 0 || i === quarters.length - 1;
          const g = G.el('g', {}, G.el('rect', { x: cx - slot / 2, y: oy + 30, width: slot, height: ph + 40, fill: 'transparent' }),
            column(cx - bw / 2, Y(0), Y(v), bw, { fill: tone(v) }));
          if (end) g.append(G.text(cx, v >= 0 ? Y(v) - 8 : Y(v) + 18, G.fmt.signed(v), { class: 'strong', 'text-anchor': 'middle' }));
          svg.append(G.tip(g, `${G.fmt.signed(v)} strokes per 18 holes`, name, months(q), `${G.fmt.n(r.holes)} holes`));
        });
        const by = oy + 52 + ph + 38;
        svg.append(G.text(ox + 28, by, months(quarters[0]), { class: 'soft small' }));
        if (quarters.length > 1) svg.append(G.text(ox + pw, by, months(quarters.at(-1)), { class: 'soft small', 'text-anchor': 'end' }));
      });
      return wide ? each : each * 3 - 30;
    });
    G.table(trend, [['Months', months], ...NAMES.map(n => [n, q => { const r = cell(q, n); return r && G.fmt.signed(r.strokes_per_18); }, true]), ['Holes', q => cell(q, NAMES[0])?.holes, true]], quarters);

    // 3. The scorecard
    const holes = data.hole_grid, mean = a => a.reduce((s, r) => s + r.avg_to_par * r.times_played, 0) / a.reduce((s, r) => s + r.times_played, 0);
    const courses = [...new Set(holes.map(r => r.course_name))].map(name => ({ name, rows: holes.filter(r => r.course_name === name) })).sort((a, b) => mean(b.rows) - mean(a.rows));
    const known = holes.filter(r => r.times_played >= G.ENOUGH), few = known.length < holes.length;
    const hard = [...(known.length ? known : holes)].sort((a, b) => b.avg_to_par - a.avg_to_par).slice(0, 3);
    const easiest = Math.min(...holes.map(r => r.avg_to_par)), spread = Math.max(...holes.map(r => r.avg_to_par)) - easiest || 1;
    const grid = G.figure(page, `Hole ${hard[0].hole_number} at ${hard[0].course_name} has been my hardest, ${over(hard[0].avg_to_par)} on average`,
      'Laid out like a scorecard. Each number is my average strokes over par, and the deeper the red, the harder the hole. The top three are outlined, but gaps of 0.1 or 0.2 can be luck.' + (few && known.length ? ` Holes played fewer than ${G.ENOUGH} times are shown but not ranked.` : '') + everyHole);
    grid.append(G.el('p', { class: 'callout' }, `The three hardest: ${list(hard.map(r => `hole ${r.hole_number} at ${r.course_name} (par ${r.par}, ${G.fmt.signed(r.avg_to_par)})`))}.`));
    G.chart(grid, 'Average strokes over par on every hole of every course', (svg, w) => {
      const whole = w >= 900, side = w >= 520, label = side ? (courses.some(c => c.name.length > 20) ? 200 : 160) : 0, split = 12;
      const size = whole ? (w - label - split) / 18 : (w - label) / 9, tall = 38;
      const outlines = [];
      let y = 0;
      const block = (from, to) => {
        const X = n => label + (n - from) * size + (whole && n > 9 ? split : 0);
        const range = Array.from({ length: to - from + 1 }, (_, i) => from + i);
        if (!whole) { svg.append(G.text(0, y + 16, from === 1 ? 'Front nine' : 'Back nine', { class: 'name' })); if (!side) y += 26; }
        if (whole) svg.append(G.text(0, y + 16, 'Hole', { class: 'soft' }));
        for (const n of range) svg.append(G.text(X(n) + size / 2, y + 16, n, { class: 'strong', 'text-anchor': 'middle' }));
        y += 26;
        for (const { name, rows } of courses) {
          svg.append(G.el('path', { d: `M0 ${y}H${w}`, class: 'grid' }));
          if (!side) { svg.append(G.text(0, y + 20, name, { class: 'strong' })); y += 24; }
          else svg.append(G.text(0, y + 17, 'Par', { class: 'soft small' }));
          for (const n of range) {
            const r = rows.find(h => h.hole_number === n);
            if (r) svg.append(G.text(X(n) + size / 2, y + 17, side || n > from ? r.par : `Par ${r.par}`, { class: 'soft small', 'text-anchor': 'middle' }));
          }
          y += 24;
          if (side) wrap(svg, 0, y + 24, name, label - 12, { class: 'strong' });
          for (const n of range) {
            const r = rows.find(h => h.hole_number === n);
            if (!r) continue;
            // From nearly paper on my easiest hole to 82% red on the hardest: past that the ink stops being readable
            const share = 6 + (r.avg_to_par - easiest) / spread * 76, box = { x: X(n) + 1, y, width: size - 2, height: tall, rx: 2 };
            const g = G.el('g', {}, G.el('rect', { ...box, style: `fill:color-mix(in oklab,var(--red) ${share.toFixed(1)}%,var(--paper))` }),
              G.text(X(n) + size / 2, y + tall / 2 + 5, G.fmt.signed(r.avg_to_par).replace('+', ''), { class: 'cell', 'text-anchor': 'middle' }));
            svg.append(G.tip(g, `${G.fmt.signed(r.avg_to_par, 2)} strokes against par`, `Hole ${n}, ${name}`, `Par ${r.par}, ${G.fmt.n(r.yardage)} yards`, `Played ${G.fmt.n(r.times_played)} times`));
            if (hard.includes(r)) outlines.push(G.el('rect', { ...box, fill: 'none', stroke: 'var(--ink)', 'stroke-width': 2.5, 'pointer-events': 'none' }));
          }
          y += tall + 14;
        }
      };
      if (whole) block(1, 18); else { block(1, 9); y += 18; block(10, 18); }
      svg.append(...outlines);
      return y;
    });
    G.table(grid, [['Course', r => r.course_name], ['Hole', r => r.hole_number, true], ['Par', r => r.par, true], ['Yards', r => r.yardage, true], ['Times played', r => r.times_played, true], ['Average over par', r => G.fmt.signed(r.avg_to_par, 2), true]], holes);

    // 4. By par
    const kinds = [...data.by_par].sort((a, b) => a.par - b.par), costly = [...kinds].sort((a, b) => b.avg_to_par - a.avg_to_par);
    const even = costly[0].avg_to_par - costly.at(-1).avg_to_par < .1;
    const lost = kinds.reduce((s, r) => s + r.avg_to_par * r.holes, 0), played = kinds.reduce((s, r) => s + r.holes, 0);
    const bulk = [...kinds].sort((a, b) => b.avg_to_par * b.holes - a.avg_to_par * a.holes)[0];
    const RESULTS = [
      ['birdie_or_better_share', 'Birdie or better', 'Birdie|or better', 'var(--green)'], ['par_share', 'Par', 'Par', 'var(--rest)'],
      ['bogey_share', 'Bogey', 'Bogey', 'color-mix(in oklab,var(--red) 45%,var(--paper))'], ['double_or_worse_share', 'Double bogey or worse', 'Double|or worse', 'var(--red)']];
    const types = G.figure(page, even ? 'Short, medium and long holes cost me about the same' : `Par ${costly[0].par}s cost me the most per hole, ${over(costly[0].avg_to_par, 2)} on average`,
      'Short holes are par 3 and the longest are par 5. A birdie is one stroke under par, a bogey one over and a double bogey two over. Each bar shows how those holes ended.' + everyHole);
    G.chart(types, 'Share of results on par 3, par 4 and par 5 holes', (svg, w) => {
      const wide = w >= 640, x0 = wide ? 110 : 0, bw = wide ? w - x0 - 130 : w, each = wide ? 92 : 130, dy = wide ? 0 : 30;
      kinds.forEach((r, k) => {
        const y = k * each;
        svg.append(G.text(0, wide ? y + 18 : y + 17, `Par ${r.par}`, { class: 'mid' }));
        const avg = G.text(w, wide ? y + 18 : y + 17, '', { 'text-anchor': 'end', class: 'soft' });
        avg.append(G.el('tspan', { class: 'mid', fill: 'var(--ink)' }, G.fmt.signed(r.avg_to_par, 2)));
        if (wide) svg.append(G.text(w, y + 38, 'average', { class: 'soft small', 'text-anchor': 'end' })); else avg.append(' average');
        svg.append(avg);
        let x = x0;
        const labels = RESULTS.map(([key, name, short, fill]) => {
          const len = r[key] * bw, g = G.el('g', {}, G.el('rect', { x, y: y + dy, width: Math.max(0, len - 2), height: 24, fill }));
          svg.append(G.tip(g, `${G.fmt.pct(r[key])} ${name.toLowerCase()}`, `On ${G.fmt.n(r.holes)} par ${r.par} holes`));
          const text = [G.text(0, y + dy + 42, G.fmt.pct(r[key]), { class: 'strong', 'text-anchor': 'middle' }), ...(wide ? [name] : short.split('|')).map((t, i) => G.text(0, y + dy + 59 + 16 * i, t, { class: 'soft small', 'text-anchor': 'middle' }))];
          svg.append(...text);
          const half = Math.max(...text.map(t => t.getComputedTextLength())) / 2, mid = x + len / 2;
          x += len;
          return { text, half, mid };
        });
        // Centre each label under its segment, then nudge any that touch
        let edge = x0;
        for (const l of labels) { l.mid = Math.max(l.mid, edge + l.half); edge = l.mid + l.half + 10; }
        edge = x0 + bw;
        for (const l of labels.reverse()) { l.mid = Math.min(l.mid, edge - l.half); edge = l.mid - l.half - 10; for (const t of l.text) t.setAttribute('x', l.mid); }
      });
      return each * 3 - 22;
    });
    types.append(G.el('p', { class: 'note' }, `Par ${bulk.par}s are ${G.fmt.pct(bulk.holes / played)} of the holes I play` + (lost > 0 ? ` and ${G.fmt.pct(bulk.avg_to_par * bulk.holes / lost)} of all my strokes over par.` : '.')));
    G.table(types, [['Type', r => `Par ${r.par}`], ['Holes', r => r.holes, true], ['Average strokes', r => r.avg_strokes.toFixed(2), true], ['Average over par', r => G.fmt.signed(r.avg_to_par, 2), true], ...RESULTS.map(([key, name]) => [name, r => G.fmt.pct(r[key]), true])], kinds);
  };
}
