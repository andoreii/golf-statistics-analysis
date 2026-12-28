// Shots and clubs: where the ball goes, and which clubs find the target.
{
  document.head.append(G.el('style', {}, `
    #shots .hole{margin:0 0 8px;font-weight:700}
    #shots .hole span{display:block;font-weight:400;color:var(--soft)}
    #shots .holes{gap:36px 56px}
    #shots svg .big{font-size:34px;font-weight:700;letter-spacing:-.02em}
    #shots svg .big.small{font-size:27px}
    #shots svg .key{font-weight:500}
    #shots .side:is(:hover,:focus-visible) circle:not(.near){stroke:var(--ink)}
    #shots .side .big{font-size:24px}#shots .side .big.small{font-size:21px}#shots .side.main .big{font-size:34px}#shots .side.main .big.small{font-size:27px}
    #shots .row{fill:transparent}
    #shots .row:hover{fill:var(--wash)}
  `));

  const { pct, n, oneIn } = G.fmt;
  const LANDED = {
    good: { fill: 'var(--green)' },
    rough: { fill: 'var(--soft)', name: 'in rough or similar' },
    bunker: { fill: 'var(--sand)', name: 'in sand' },
    out: { fill: 'var(--red)', name: 'out of play' },
  };
  const FEW = 30, HIDE = 10; // shots needed to judge a club, and to draw a distance
  const list = a => a.length < 2 ? a.join('') : `${a.slice(0, -1).join(', ')} and ${a.at(-1)}`;

  // Whole numbers that add up to exactly `total`, as close as possible to the real shares.
  const allot = (values, total) => {
    const sum = values.reduce((a, b) => a + b, 0) || 1;
    const exact = values.map(v => v / sum * total), out = exact.map(Math.floor);
    const order = exact.map((v, i) => [v - out[i], i]).sort((a, b) => b[0] - a[0]);
    for (let i = 0, left = total - out.reduce((a, b) => a + b, 0); i < left; i++) out[order[i][1]]++;
    return out;
  };

  // A closed curve through the points, returned as a fine polygon: drawn, and used to test where dots may sit.
  const curve = pts => pts.flatMap((p1, i) => {
    const at = k => pts[(i + k + pts.length) % pts.length], p0 = at(-1), p2 = at(1), p3 = at(2);
    return Array.from({ length: 10 }, (_, s) => {
      const t = s / 10;
      return [0, 1].map(k => .5 * (2 * p1[k] + (p2[k] - p0[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t + (3 * p1[k] - p0[k] - 3 * p2[k] + p3[k]) * t ** 3));
    });
  });
  // Distance from the edge of a shape: positive inside, negative outside.
  const inside = (poly, x, y) => {
    let hit = false, near = Infinity;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [ax, ay] = poly[j], [bx, by] = poly[i], dx = bx - ax, dy = by - ay;
      if (ay > y !== by > y && x < dx * (y - ay) / dy + ax) hit = !hit;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      near = Math.min(near, Math.hypot(x - ax - t * dx, y - ay - t * dy));
    }
    return hit ? near : -near;
  };

  // The two drawings, in percent of the drawing's width and height. The ball is played from the bottom up.
  const HOLES = {
    tee: {
      rough: [[10, 10], [28, 3], [50, 4], [68, 3], [80, 9], [79, 20], [89, 32], [91, 48], [88, 62], [91, 77], [84, 92], [66, 97], [50, 96], [30, 97], [13, 91], [9, 75], [12, 60], [8, 44], [11, 26]],
      areas: [
        ['--fairway', [[42, 33], [54, 30], [65, 35], [68, 46], [65, 57], [67, 67], [58, 73], [44, 73], [34, 67], [35, 56], [32, 45], [35, 37]]],
        ['--turf', [[41, 9], [50, 6], [59, 9], [60, 14], [51, 17], [41, 15]]],
        ['--turf', [[45, 91], [50, 90.5], [55, 91], [55.5, 93], [50, 93.5], [44.5, 93]]],
      ],
      flag: [50, 12],
      side: (x, y) => y > 75 ? 'short' : y < 28 ? 'long' : x < 50 ? 'left' : 'right',
      traps: { left: [25, 36, 70], right: [76, 66, -60], short: [30, 82, 15], long: [68, 21, 160] },
      labels: { on_target: [50, 50, 'on the fairway'], left: [21.5, 50, 'left'], right: [78.5, 46, 'right'], short: [50, 81, 'too short'], long: [38, 22, 'too long'] },
      names: [['Rough', 21, 69], ['Green', 69, 12], ['Tee', 60, 93]],
      sand: ['short', -1], outside: [91, 12],
    },
    green: {
      rough: [[12, 8], [30, 3], [50, 5], [68, 3], [80, 9], [80, 20], [90, 32], [92, 50], [89, 66], [91, 80], [83, 93], [64, 97], [50, 95], [32, 97], [14, 92], [8, 76], [11, 58], [8, 40], [11, 24]],
      areas: [
        ['--fairway', [[50, 24], [66, 27], [74, 38], [74, 51], [68, 62], [61, 70], [60, 84], [63, 98], [50, 99], [37, 98], [40, 84], [39, 70], [32, 63], [26, 52], [27, 36], [36, 27]]],
        ['--turf', [[49, 27], [63, 30], [71, 40], [70, 51], [62, 60], [50, 63], [38, 60], [30, 51], [31, 38], [38, 30]]],
      ],
      flag: [56, 39],
      side: (x, y) => { const dx = (x - 50) / 24, dy = (y - 45) / 19; return Math.abs(dx) > Math.abs(dy) * .8 ? (dx < 0 ? 'left' : 'right') : dy > 0 ? 'short' : 'long'; },
      traps: { left: [22, 30, -50], right: [79, 62, 80], short: [30, 73, 35], long: [66, 19, 170] },
      labels: { on_target: [50, 50, 'on the green'], left: [18.5, 47, 'left'], right: [83, 43, 'right'], short: [50, 77, 'too short'], long: [42, 13, 'too long'] },
      names: [['Rough', 20, 62]],
      sand: ['right', -1], outside: [91, 12], from: true,
    },
  };

  const drawHole = (key, rows) => (svg, w) => {
    const H = Math.max(500, Math.min(600, w * 1.1)), narrow = w < 460, r = narrow ? 4.5 : 5.5;
    const map = HOLES[key], px = ([x, y]) => [x / 100 * w, y / 100 * H], poly = pts => curve(pts.map(px));
    const shape = (p, fill) => svg.append(G.el('path', { d: G.line(p) + 'Z', fill: `var(${fill})` }));
    const sides = Object.keys(map.labels), share = {}, shots = {};
    for (const d of sides) { const of = rows.filter(q => q.direction === d); share[d] = of.reduce((a, q) => a + q.share, 0); shots[d] = of.reduce((a, q) => a + q.shots, 0); }
    const total = Object.values(shots).reduce((a, b) => a + b, 0), perSide = allot(sides.map(d => share[d]), 100);
    const kinds = Object.keys(LANDED), dots = Object.fromEntries(sides.map((d, i) =>
      [d, allot(kinds.map(k => rows.find(q => q.direction === d && q.landing === k)?.shots ?? 0), perSide[i])]));

    const rough = poly(map.rough), areas = map.areas.map(([fill, p]) => [fill, poly(p)]);
    shape(rough, '--rough');
    for (const [fill, p] of areas) shape(p, fill);
    // Bunkers are kidney shapes, just big enough for the dots that belong in them.
    const traps = Object.fromEntries(Object.entries(map.traps).map(([d, c]) => {
      const [cx, cy] = px(c), s = Math.max(15, r * 2.2 * Math.sqrt(dots[d][2] + 1)) * 1.15;
      const p = curve([[-1.1, -.15], [-.65, -.75], [.1, -.85], [.85, -.6], [1.15, .1], [.7, .75], [.05, .55], [-.65, .7]].map(([x, y]) => { const a = c[2] * Math.PI / 180; return [cx + (x * Math.cos(a) - y * Math.sin(a)) * s, cy + (x * Math.sin(a) + y * Math.cos(a)) * s]; }));
      shape(p, '--trap');
      return [d, { p, cx, cy, s }];
    }));

    // Words first, so the dots can keep clear of them.
    const keep = [], words = G.el('g');
    const say = (x, y, str, attrs, size) => {
      const wide = str.length * size * (size > 20 ? .76 : .58), left = attrs['text-anchor'] === 'middle' ? x - wide / 2 : attrs['text-anchor'] === 'end' ? x - wide : x;
      keep.push([left - r - 2, y - size * .8 - r - 1, left + wide + r + 2, y + size * .25 + r + 1]);
      return G.text(x, y, str, attrs);
    };
    const groups = Object.fromEntries(sides.map(d => {
      const [x, y] = px(map.labels[d]), g = G.el('g', { class: d === 'on_target' || share[d] === Math.max(...sides.filter(k => k !== 'on_target').map(k => share[k])) ? 'side main' : 'side' }), mid = { 'text-anchor': 'middle' };
      g.append(say(x, y, pct(share[d]), { class: narrow ? 'big small' : 'big', ...mid }, narrow ? 27 : 34),
        say(x, y + 19, (narrow || !/^(left|right)$/.test(d) ? '' : 'missed ') + map.labels[d][2], { class: 'key', ...mid }, 14));
      return [d, g];
    }));
    for (const [str, x, y] of map.names) words.append(say(...px([x, y]), str, { class: 'soft', 'text-anchor': 'middle' }, 13));
    const [sandSide, dir] = map.sand, trap = traps[sandSide];
    words.append(narrow ? say(trap.cx, trap.cy + trap.s + 15, 'Sand', { class: 'soft', 'text-anchor': 'middle' }, 13)
      : say(trap.cx + dir * (trap.s * 1.2 + 6), trap.cy + 5, 'Sand', { class: 'soft', 'text-anchor': dir < 0 ? 'end' : 'start' }, 13));
    const [ox, oy] = px(map.outside);
    words.append(say(ox, oy, 'Out of', { class: 'soft', 'text-anchor': 'middle' }, 13), say(ox, oy + 16, 'play', { class: 'soft', 'text-anchor': 'middle' }, 13));
    if (map.from) words.append(say(w / 2, H * .93, 'Hit from this end', { 'text-anchor': 'middle' }, 13));
    const [fx, fy] = px(map.flag);
    words.append(G.el('path', { d: `M${fx} ${fy}v-26l15 5l-15 5`, fill: 'var(--ink)', stroke: 'var(--ink)', 'stroke-width': 1.5, 'stroke-linejoin': 'round' }));
    keep.push([fx - r - 3, fy - 28 - r, fx + 16 + r, fy + r + 2]);

    // The same made-to-repeat scatter every time: a fixed seed, and dots that never touch.
    let seed = 7;
    const rand = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
    const placed = [], target = areas[key === 'tee' ? 0 : 1][1], gap = r + 2;
    const allowed = {
      good: (x, y) => inside(target, x, y) > gap,
      bunker: (x, y, d) => inside(traps[d].p, x, y) > r * .8,
      out: (x, y) => { const e = inside(rough, x, y); return e < -gap && e > -gap - 22; },
      rough: (x, y) => inside(rough, x, y) > gap && areas.every(([, p]) => inside(p, x, y) < -gap) && Object.values(traps).every(t => inside(t.p, x, y) < -gap),
    };
    for (const d of sides) kinds.forEach((kind, k) => {
      for (let i = 0; i < dots[d][k]; i++) {
        let spot, room = r * 6;
        for (let tries = 1; !spot && tries < 15000; tries++) {
          if (tries % 400 === 0) room = Math.max(room * .92, tries > 12000 ? 0 : r * 2.2);
          const x = r + rand() * (w - 2 * r), y = r + rand() * (H - 2 * r);
          if (d !== 'on_target' && map.side(x / w * 100, y / H * 100) !== d) continue;
          if (placed.some(p => Math.hypot(p[0] - x, p[1] - y) < room) || keep.some(b => x > b[0] && x < b[2] && y > b[1] && y < b[3])) continue;
          if (allowed[kind](x, y, d)) spot = [x, y];
        }
        if (!spot) spot = px(map.labels[d]);
        placed.push(spot);
        groups[d].append(G.el('circle', { class: 'near', cx: spot[0], cy: spot[1], r: 10, fill: 'transparent' }), G.el('circle', { cx: spot[0].toFixed(1), cy: spot[1].toFixed(1), r, fill: LANDED[kind].fill, stroke: 'var(--paper)', 'stroke-width': 1.5 }));
      }
    });
    svg.append(words);
    for (const d of sides) {
      const parts = rows.filter(q => q.direction === d && q.landing !== 'good' && q.shots).map(q => `${pct(q.share)} ${LANDED[q.landing].name}`);
      svg.append(G.tip(groups[d], `${pct(share[d])} ${d === 'on_target' ? map.labels[d][2] : `missed ${d}`}`, parts.length ? `Of all shots: ${list(parts)}` : 'On target', `${n(shots[d])} of ${n(total)} shots`));
    }
    return H;
  };

  G.pages.shots = (page, data) => {
    const onto = shot => data.misses.filter(q => q.shot === shot && q.direction === 'on_target').reduce((a, q) => a + q.share, 0);
    const worst = shot => {
      const by = {};
      for (const q of data.misses) if (q.shot === shot && q.direction !== 'on_target') by[q.direction] = (by[q.direction] ?? 0) + q.share;
      return Object.entries(by).sort((a, b) => b[1] - a[1])[0];
    };
    const [teeSide, teeMiss] = worst('tee'), [greenSide, greenMiss] = worst('green');
    const goes = { left: 'goes left', right: 'goes right', short: 'comes up short', long: 'goes too long' };
    const used = data.clubs.filter(c => c.role === 'green').sort((a, b) => b.typical_yards - a.typical_yards);
    const enough = used.filter(c => c.shots >= FEW), judged = enough.length ? enough : used, ranked = [...judged].sort((a, b) => b.hit_rate - a.hit_rate);
    const best = ranked[0], least = ranked.at(-1);
    const my = c => `my ${c.club_name.toLowerCase()}`;

    G.open(page, teeSide === greenSide ? `My most common miss ${goes[teeSide]}` : `My tee shots miss ${teeSide} most, my shots at the green ${greenSide}`,
      `${teeSide === greenSide ? 'It is the biggest single miss on both kinds of shot:' : 'That is'} ${pct(teeMiss)} of tee shots and ${pct(greenMiss)} of shots at the green.` +
      (enough.length ? ` I find the green most often with ${my(best)}, which I usually hit from about ${n(best.typical_yards)} yards.` : ''));

    // 1. Where the ball finishes
    const tee = onto('tee'), green = onto('green');
    const hero = G.figure(page, `${Math.round(tee * 100)} of every 100 tee shots reach the fairway${green < tee ? ', but only' : ', and'} ${Math.round(green * 100)} of every 100 shots at the green land on it`,
      'Each dot is 1 shot in every 100. Its place shows which side the ball went and what it landed in, not the exact spot. Out of play means lost, in water or off the course.', { first: true });
    const row = G.row(hero);
    row.classList.add('holes');
    for (const [key, name, rest] of [['tee', 'Tee shots', 'First shot on a longer hole, aimed at the fairway (the mown strip)'], ['green', 'Shots at the green', 'Aimed at the green, the short grass around the flag']]) {
      const cell = G.el('div', {}, G.el('p', { class: 'hole' }, name, G.el('span', {}, rest)));
      row.append(cell);
      G.chart(cell, `${name}: share finishing on target, left, right, short and long`, drawHole(key, data.misses.filter(q => q.shot === key)));
    }
    hero.append(G.el('p', { class: 'note' }, 'Percentages are rounded, so a number can differ by one from its count of dots.'));
    const LAND = { good: 'On target', rough: 'Rough', bunker: 'Sand', out: 'Out of play' };
    G.table(hero, [['Shot', q => q.shot === 'tee' ? 'Tee shot' : 'At the green'], ['Went', q => q.direction === 'on_target' ? 'On target' : q.direction[0].toUpperCase() + q.direction.slice(1)],
      ['Landed', q => LAND[q.landing]], ['Shots', q => n(q.shots), 1], ['Share', q => `${(q.share * 100).toFixed(1)}%`, 1]],
      [...data.misses].sort((a, b) => b.shot.localeCompare(a.shot) || b.shots - a.shots));

    // 2. Distance to the green
    const at = {};
    for (const m of data.green_model) { const a = at[m.distance_yds] ??= [0, 0]; a[0] += m.green_probability * m.shots_observed; a[1] += m.shots_observed; }
    const fit = Object.entries(at).filter(([, a]) => a[1]).map(([d, a]) => [Number(d), a[0] / a[1]]).sort((a, b) => a[0] - b[0]);
    const near = goal => fit.reduce((a, b) => Math.abs(b[0] - goal) < Math.abs(a[0] - goal) ? b : a);
    const allBands = [...data.green_by_distance].sort((a, b) => a.from_yards - b.from_yards), bands = allBands.filter(b => b.shots >= HIDE);
    const [close, far] = [near(50), near(200)];
    const dist = G.figure(page, `From ${close[0]} yards, about ${oneIn(close[1])} of my shots hit the green. From ${far[0]} yards, about ${oneIn(far[1])}`,
      'Each dot is the share of shots that landed on the green from that distance. Higher is better. The thin upright line shows how sure the number is: a longer line means fewer shots, so more guesswork.');
    G.chart(dist, 'Share of shots that hit the green, by distance', (svg, w) => {
      const narrow = w < 600, h = narrow ? 330 : 380, L = 44, B = h - 46, T = 14;
      const lo = Math.min(bands[0].from_yards, fit[0][0] - 10), hi = Math.max(bands.at(-1).from_yards + 20, fit.at(-1)[0]);
      const x = G.scale(lo, hi, L + 8, w - 8), y = G.scale(0, 1, B, T);
      for (const v of [0, .25, .5, .75, 1]) svg.append(G.el('line', { x1: L, x2: w, y1: y(v), y2: y(v), class: v ? 'grid' : 'axis' }), G.text(L - 8, y(v) + 5, pct(v), { 'text-anchor': 'end', class: 'soft num' }));
      for (let v = Math.ceil(lo / 50) * 50; v <= hi; v += 50) svg.append(G.text(x(v), B + 21, v, { 'text-anchor': 'middle', class: 'soft num' }));
      svg.append(G.text((L + w) / 2, B + 41, 'Yards from the hole', { 'text-anchor': 'middle', class: 'soft' }));
      svg.append(G.el('path', { d: G.line(fit.map(([d, p]) => [x(d), y(p)])), fill: 'none', stroke: 'var(--rest)', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
      const [td, tp] = near(120);
      svg.append(G.el('line', { x1: x(td), x2: x(td), y1: y(tp) + 4, y2: y(tp) + 26, class: 'axis' }), G.text(x(td) + (narrow ? 6 : 0), y(tp) + 41, 'Overall trend', { class: 'soft', 'text-anchor': narrow ? 'end' : 'middle' }));
      for (const b of bands) {
        const cx = x(b.from_yards + 10), g = G.el('g');
        g.append(G.el('rect', { x: cx - 14, y: y(b.high) - 6, width: 28, height: y(b.low) - y(b.high) + 12, fill: 'transparent' }),
          G.el('line', { x1: cx, x2: cx, y1: y(b.high), y2: y(b.low), stroke: 'var(--green)', 'stroke-width': 1.5 }),
          G.el('circle', { cx, cy: y(b.hit_rate), r: 6, fill: 'var(--green)', stroke: 'var(--paper)', 'stroke-width': 2 }));
        svg.append(G.tip(g, `${pct(b.hit_rate)} hit the green`, `${b.label} yards`, `${n(b.greens_hit)} of ${n(b.shots)} shots`, `Likely between ${pct(b.low)} and ${pct(b.high)}`));
      }
      // Words for a few distances, read off the trend line
      const goals = [...new Set((narrow ? [100, 200] : [100, 150, 200]).map(v => near(v)))];
      goals.forEach(([d, p]) => {
        const high = Math.max(p, ...bands.filter(b => Math.abs(b.from_yards + 10 - d) < 24).map(b => b.high)), ly = y(high) - 46, lx = x(d);
        svg.append(G.el('line', { x1: lx, x2: lx, y1: ly + 26, y2: y(p) - 3, stroke: 'var(--axis)', 'stroke-width': 1 }),
          G.text(lx, ly, `From ${d} yards,`, { 'text-anchor': lx > w - 60 ? 'end' : 'middle' }), G.text(lx, ly + 18, `about ${oneIn(p)}`, { class: 'strong', 'text-anchor': lx > w - 60 ? 'end' : 'middle' }));
      });
      return h;
    });
    dist.append(G.el('p', { class: 'note' }, 'The grey line is the overall trend, worked out from every shot at once. A yard is a little under a metre.' + (bands.length < allBands.length ? ` Distances with fewer than ${HIDE} shots are left out of the drawing.` : '')));
    G.table(dist, [['Yards', b => b.label], ['Shots', b => n(b.shots), 1], ['Greens hit', b => n(b.greens_hit), 1], ['Hit rate', b => pct(b.hit_rate), 1], ['Likely range', b => `${pct(b.low)} to ${pct(b.high)}`, 1]], allBands);

    // 3. Club by club
    const clubs = G.figure(page, !enough.length ? `No club has ${FEW} shots at the green yet, too few to judge` : best === least ? `${best.club_name}: on the green ${pct(best.hit_rate)} of the time` : `I find the green ${pct(best.hit_rate)} of the time with ${my(best)}, but only ${pct(least.hit_rate)} with ${my(least)}`,
      'Clubs used for shots at the green, longest first. A longer green bar is better. On the right, the grey bars show which side the misses go.');
    const reach = Math.ceil(Math.max(.1, ...judged.flatMap(c => [c.left_share, c.right_share])) * 10) * 10;
    G.chart(clubs, 'Each club: usual distance, shots, share that hit the green, and share missed left and right', (svg, w) => {
      const wide = w >= 640, rowH = wide ? 36 : 58, top = wide ? 52 : 44, bar = 14, x0 = wide ? 272 : 0;
      const k = (w - x0 - (wide ? 132 : 122)) / (100 + 2 * reach), hx = x0, mid = w - 34 - reach * k, h = top + used.length * rowH;
      const heads = wide ? [['Club', 0], ['Usual distance', 186, 'end'], ['Shots', 240, 'end']] : [];
      for (const [t, x, a] of heads) svg.append(G.text(x, 16, t, { class: 'soft', 'text-anchor': a }));
      svg.append(G.text(hx, 16, 'Hit the green', { class: 'soft' }), G.text(mid - 8, 16, wide ? 'Missed left' : 'Left', { class: 'soft', 'text-anchor': 'end' }), G.text(mid + 8, 16, wide ? 'Missed right' : 'Right', { class: 'soft' }));
      for (const v of [0, 50, 100]) svg.append(G.text(hx + v * k, 36, `${v}%`, { class: 'soft num', 'text-anchor': v ? 'middle' : 'start' }));
      used.forEach((c, i) => {
        const y = top + i * rowH, by = wide ? y + (rowH - bar) / 2 : y + 32, few = c.shots < FEW, ty = by + bar - 2, g = G.el('g');
        g.append(G.el('rect', { class: 'row', x: 0, y, width: w, height: rowH }), G.el('line', { x1: 0, x2: w, y1: y, y2: y, class: 'grid' }));
        g.append(G.text(0, wide ? ty : y + 20, c.club_name, { class: 'strong' }));
        if (wide) g.append(G.text(186, ty, `${n(c.typical_yards)} yards`, { class: 'num', 'text-anchor': 'end' }), G.text(240, ty, n(c.shots), { class: 'num', 'text-anchor': 'end' }));
        else g.append(G.text(w, y + 20, `${n(c.typical_yards)} yards, ${n(c.shots)} shots`, { class: 'soft', 'text-anchor': 'end' }));
        if (few) g.append(G.text(hx, ty, 'Too few shots to judge', { class: 'soft' }));
        else {
          g.append(G.el('rect', { x: hx, y: by, width: 100 * k, height: bar, fill: 'var(--wash)' }), G.bar(hx, by, c.hit_rate * 100 * k, bar, { fill: 'var(--green)' }),
            G.text(hx + c.hit_rate * 100 * k + 7, ty, pct(c.hit_rate), { class: 'strong num' }));
          for (const [s, v, other] of [[-1, c.left_share, c.right_share], [1, c.right_share, c.left_share]]) {
            const len = v * 100 * k;
            if (len >= 1) g.append(G.bar(mid + s, by, s * len, bar, { fill: 'var(--rest)' }));
            g.append(G.text(mid + s * (len + 7), ty, pct(v), { class: v > other ? 'strong num' : 'soft num', 'text-anchor': s < 0 ? 'end' : 'start' }));
          }
        }
        g.append(G.el('line', { x1: mid, x2: mid, y1: few ? y : by - 5, y2: few ? y : by + bar + 5, class: 'axis' }));
        svg.append(G.tip(g, few ? `${c.club_name}: too few shots to judge` : `${c.club_name}: ${pct(c.hit_rate)} hit the green`, `Usually from ${n(c.typical_yards)} yards, ${n(c.shots)} shots`,
          `Missed: ${pct(c.left_share)} left, ${pct(c.right_share)} right, ${pct(c.short_share)} short, ${pct(c.long_share)} long`, `${pct(c.out_share)} went out of play`));
      });
      return h + 2;
    });
    clubs.append(G.el('p', { class: 'note' }, `Short clubs are used closer to the hole, so part of their lead is simply an easier shot. A club needs ${FEW} shots before it is judged.`));
    G.table(clubs, [['Club', c => c.club_name], ['Usual yards', c => n(c.typical_yards), 1], ['Shots', c => n(c.shots), 1], ['Hit the green', c => pct(c.hit_rate), 1], ['Left', c => pct(c.left_share), 1],
      ['Right', c => pct(c.right_share), 1], ['Short', c => pct(c.short_share), 1], ['Long', c => pct(c.long_share), 1], ['Out of play', c => pct(c.out_share), 1]], used);

    // Tee clubs, beside putting
    const pair = G.row(page);
    const tees = data.clubs.filter(c => c.role === 'tee').sort((a, b) => a.sort_order - b.sort_order), fair = tees.filter(c => c.shots >= FEW).sort((a, b) => b.hit_rate - a.hit_rate);
    let teeTitle = 'How often each club finds the fairway';
    if (fair.length > 1) {
      const [a, b] = [fair[0], fair.at(-1)], all = (a.hits + b.hits) / (a.shots + b.shots);
      const sure = a.hit_rate - b.hit_rate > 1.96 * Math.sqrt(all * (1 - all) * (1 / a.shots + 1 / b.shots));
      teeTitle = sure ? `From the tee, ${my(a)} finds the fairway more often than ${my(b)}` : `From the tee, no club is clearly safer: ${my(fair[0])} and ${my(fair.at(-1))} find the fairway about equally often`;
    }
    const teeFig = G.figure(pair, teeTitle, 'Out of 100 tee shots with each club. A longer green bar and a shorter red bar are better.');
    G.chart(teeFig, 'Tee clubs: share on the fairway and share out of play', (svg, w) => {
      const x = G.scale(0, 1, 104, w - 44), bar = 16;
      let y = 6;
      for (const c of tees) {
        const g = G.el('g', {}, G.el('rect', { class: 'row', x: 0, y, width: w, height: 96 }), G.text(0, y + 18, c.club_name, { class: 'strong' }), G.text(w, y + 18, `${n(c.shots)} shots`, { class: 'soft', 'text-anchor': 'end' }));
        if (c.shots < FEW) g.append(G.text(104, y + 46, 'Too few shots to judge', { class: 'soft' }));
        else [['Fairway hit', c.hit_rate, '--green'], ['Out of play', c.out_share, '--red']].forEach(([name, v, fill], i) => {
          const by = y + 32 + i * 28;
          g.append(G.text(0, by + 13, name, { class: 'soft' }), G.el('rect', { x: x(0), y: by, width: x(1) - x(0), height: bar, fill: 'var(--wash)' }),
            G.bar(x(0), by, x(v) - x(0), bar, { fill: `var(${fill})` }), G.text(x(v) + 7, by + 13, pct(v), { class: 'strong num' }));
        });
        svg.append(G.tip(g, `${c.club_name}: ${pct(c.hit_rate)} on the fairway`, `${pct(c.out_share)} went out of play`, `Missed: ${pct(c.left_share)} left, ${pct(c.right_share)} right, ${pct(c.short_share)} short, ${pct(c.long_share)} long`));
        y += 108;
      }
      return y;
    });
    G.table(teeFig, [['Club', c => c.club_name], ['Shots', c => n(c.shots), 1], ['Fairway hit', c => pct(c.hit_rate), 1], ['Out of play', c => pct(c.out_share), 1], ['Left', c => pct(c.left_share), 1], ['Right', c => pct(c.right_share), 1]], tees);

    // 4. Putting
    if (!data.putting.length) return; // first putt distance is optional
    const putts = [...data.putting].sort((a, b) => a.sort_order - b.sort_order), even = putts.findLastIndex(p => p.three_plus_share <= p.one_putt_share) + 1, flip = putts[even];
    const puttFig = G.figure(pair, flip && even ? `From ${flip.band.match(/\d+/)[0]} feet or more, I need three putts more often than one` : flip ? 'From every distance, I need three putts more often than one' : `Even from the longest distance, I take one putt at least as often as three`,
      'How many putts it took to finish the hole, by the length of the first putt. More green is better.');
    G.chart(puttFig, 'Share of holes finished in one, two, and three or more putts, by first putt distance', (svg, w) => {
      const L = 42, R = w - 42, bar = 20, rowH = 54, top = 26;
      putts.forEach((p, i) => {
        const y = top + i * rowH, g = G.el('g', {}, G.el('rect', { class: 'row', x: 0, y, width: w, height: rowH - 4 }), G.text(L, y + 16, p.band, { class: 'strong' }), G.text(R, y + 16, `${n(p.holes)} holes`, { class: 'soft num', 'text-anchor': 'end' }));
        let x = L;
        g.append(G.text(L - 7, y + 39, pct(p.one_putt_share), { class: 'strong num', 'text-anchor': 'end' }));
        [[p.one_putt_share, '--green'], [p.two_putt_share, '--rest'], [p.three_plus_share, '--red']].forEach(([v, fill], j) => {
          const len = v * (R - L);
          if (len > 2) g.append(G.el('rect', { x, y: y + 24, width: len - (j < 2 ? 2 : 0), height: bar, fill: `var(${fill})` }));
          if (j === 1 && len > 110) g.append(G.text(x + len / 2, y + 39, `${pct(v)} two putts`, { 'text-anchor': 'middle' }));
          x += len;
        });
        g.append(G.text(R + 7, y + 39, pct(p.three_plus_share), { class: 'strong num' }));
        svg.append(G.tip(g, `First putt ${p.band}`, `One putt ${pct(p.one_putt_share)}, two putts ${pct(p.two_putt_share)}, three or more ${pct(p.three_plus_share)}`, `Average ${n(p.avg_putts, 2)} putts over ${n(p.holes)} holes`));
      });
      svg.append(G.text(0, 14, 'One putt', { class: 'soft' }), G.text(w, 14, 'Three or more', { class: 'soft', 'text-anchor': 'end' }));
      return top + putts.length * rowH;
    });
    puttFig.append(G.el('p', { class: 'note' }, `Covers only the ${n(putts.reduce((a, p) => a + p.holes, 0))} holes, out of ${n(data.summary.total_holes)}, where the first putt distance was recorded.`));
    G.table(puttFig, [['First putt', p => p.band], ['Holes', p => n(p.holes), 1], ['One', p => pct(p.one_putt_share), 1], ['Two', p => pct(p.two_putt_share), 1], ['Three or more', p => pct(p.three_plus_share), 1], ['Average', p => n(p.avg_putts, 2), 1]], putts);
  };
}
