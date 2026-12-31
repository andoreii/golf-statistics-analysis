// Scoring page: am I getting better?
{
  document.head.append(G.el('style', {}, `
    #scoring .halo{paint-order:stroke;stroke:var(--paper);stroke-width:5px;stroke-linejoin:round}
    #scoring .pen{fill:none;stroke:var(--ink);stroke-width:1.75}
    #scoring .avg{fill:none;stroke:var(--ink);stroke-width:2.5;stroke-linejoin:round;stroke-linecap:round}
    #scoring .hit{fill:transparent}
    #scoring g[data-tip]:hover .dot,#scoring g[data-tip]:focus .dot{fill:var(--ink)}
    #scoring .hole{font-size:17px;font-weight:500}`));

  const YEAR = 365.25 * 864e5;
  const mean = list => list.reduce((a, b) => a + b, 0) / list.length;
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const overPar = v => { const t = Math.round(v); return t === 0 ? 'level par' : `${Math.abs(t)} ${t > 0 ? 'over' : 'under'} par`; };

  // Month ticks along the bottom: January carries the year.
  const timeAxis = (svg, x, from, to, top, bottom, w) => {
    const names = { 0: '', 3: 'Apr', 6: 'Jul', 9: 'Oct' }, a = new Date(from);
    for (let m = Math.ceil(a.getUTCMonth() / 3) * 3, y = a.getUTCFullYear(); ; m += 3) {
      const t = Date.UTC(y, m, 1), d = new Date(t);
      if (t > to) break;
      const month = d.getUTCMonth();
      if (t < from || (w < 620 && month % 6)) continue;
      svg.append(G.el('line', { class: 'axis', x1: x(t), x2: x(t), y1: bottom, y2: bottom + 5 }),
        G.text(x(t), bottom + 21, names[month] || d.getUTCFullYear(), { 'text-anchor': 'middle', class: month ? 'soft' : 'strong' }));
    }
  };

  const drawRounds = (rounds, best) => (svg, w) => {
    const wide = w >= 700, h = wide ? 440 : 400, left = 46, right = wide ? 132 : 14, top = 66, bottom = h - 32;
    const t = rounds.map(r => G.day(r.played_on));
    const lo = Math.min(0, ...rounds.map(r => r.to_par)), hi = Math.max(...rounds.map(r => r.to_par));
    const x = G.scale(t[0], t[t.length - 1], left + 10, w - right - 6), y = G.scale(lo < 0 ? lo - 2 : 0, hi + 1, bottom, top);
    for (let v = 0; v <= hi; v += 10) svg.append(
      G.el('line', { class: v ? 'grid' : '', stroke: v ? null : 'var(--ink)', x1: left, x2: w - right, y1: y(v), y2: y(v) }),
      G.text(left - 8, y(v) + 5, v ? `+${v}` : 'Par', { 'text-anchor': 'end', class: v ? 'soft num' : 'strong' }));
    timeAxis(svg, x, t[0], t[t.length - 1], top, bottom, w);

    const dots = rounds.map((r, i) => {
      const cx = x(t[i]), cy = y(r.to_par);
      return G.tip(G.el('g', {}, G.el('circle', { class: 'hit', cx, cy, r: 12 }),
        G.el('circle', { class: 'dot', cx, cy, r: r === best ? 6 : 4.5, fill: r === best ? 'var(--ink)' : 'var(--rest)', stroke: 'var(--paper)', 'stroke-width': 1.5 })),
      `${r.strokes} strokes, ${overPar(r.to_par)}`, `${r.course_name}, ${r.tee_name} tees`, G.fmt.date(r.played_on));
    });
    svg.append(...dots);

    const avg = rounds.map((r, i) => [x(t[i]), r.average_last_10 == null ? null : y(r.average_last_10), r.average_last_10]).filter(p => p[1] != null);
    if (avg.length) {
      const [first, last] = [avg[0], avg[avg.length - 1]];
      svg.append(G.el('path', { class: 'avg', d: G.line(avg.map(p => p.slice(0, 2))), 'pointer-events': 'none' }),
        ...[first, last].map(p => G.el('circle', { cx: p[0], cy: p[1], r: 5, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2, 'pointer-events': 'none' })));
      const label = (px, py, value, note, anchor) => svg.append(
        G.text(px, py, value, { class: 'strong halo', 'text-anchor': anchor, style: 'font-size:20px' }),
        G.text(px, py + 18, note, { class: 'halo', 'text-anchor': anchor }));
      // Labels sit in the clear space above the dots, tied to the line by a hairline.
      const leader = p => svg.insertBefore(G.el('path', { d: `M${p[0]} 44V${p[1]}`, stroke: 'var(--axis)', fill: 'none' }), dots[0]);
      leader(first);
      label(first[0] - 1, 18, G.fmt.signed(first[2]), 'first 10 rounds', 'start');
      if (wide) label(last[0] + 14, last[1] + 3, G.fmt.signed(last[2]), 'latest 10 rounds', 'start');
      else { leader(last); label(last[0] + 1, 18, G.fmt.signed(last[2]), 'latest 10 rounds', 'end'); }
    }

    // The best round, named in the empty space between it and par.
    const bx = x(G.day(best.played_on)), by = Math.min(y(best.to_par), y(0) - 26), toLeft = bx > w * .55, tx = bx + (toLeft ? -13 : 13);
    const words = [G.text(tx, by + 4, `Best round: ${best.strokes}, ${overPar(best.to_par)}`, { class: 'strong halo' }),
      G.text(tx, by + 22, `${best.course_name}, ${G.fmt.month(best.played_on)}`, { class: 'halo' })];
    svg.append(...words);
    for (const line of words) { // beside the dot, but never off the page
      const wide = line.getComputedTextLength();
      line.setAttribute('x', Math.max(0, Math.min(toLeft ? tx - wide : tx, w - wide)));
    }
    if (lo >= 0 && (wide || (y(0) - y(10) > 66 && words.every(t => t.getAttribute('x') > left)))) { // on a phone, only if it clears the +10
      const ax = wide ? left + 14 : left - 23;
      svg.append(G.el('path', { d: `M${ax} ${y(0) - 34}v24m-5 -6l5 6l5 -6`, stroke: 'var(--ink)', 'stroke-width': 1.5, fill: 'none', transform: wide ? null : 'translate(0 -6)' }),
        wide ? G.text(ax + 13, y(0) - 15, 'Closer to par is better', { class: 'halo' }) : G.text(left - 6, y(0) - 48, 'Better', { 'text-anchor': 'end' }));
    }
    return h;
  };

  // Scorecard notation, written as if the hole were a par 4.
  const KINDS = {
    'Birdie or better': { number: 3, one: 'birdie', many: 'birdies', means: '1 under', change: ['hole under par', 'holes under par'] },
    Par: { number: 4, one: 'par', many: 'pars', means: 'the expected score', change: ['par', 'pars'] },
    Bogey: { number: 5, one: 'bogey', many: 'bogeys', means: '1 over par', change: ['bogey', 'bogeys'] },
    'Double bogey or worse': { number: 6, one: 'double bogey or worse', many: 'double bogeys or worse', means: '2 or more over par', change: ['hole two or more over par', 'holes two or more over par'] },
  };
  const mark = (kind, cx, cy, s) => {
    const n = KINDS[kind].number, box = size => G.el('rect', { class: 'pen', x: cx - size / 2, y: cy - size / 2, width: size, height: size });
    return [n === 3 && G.el('circle', { class: 'pen', cx, cy, r: s / 2 }), n >= 5 && box(n === 6 ? s * .78 : s * .9), n === 6 && box(s * 1.04),
      G.text(cx, cy + (s > 30 ? 6 : 5), n === 6 ? '6+' : n, { class: 'hole num', 'text-anchor': 'middle', style: s > 30 ? null : 'font-size:14px' })];
  };

  // Whole holes that total 18 in both rows. Rounding each row alone can invent or hide a change,
  // so the pair is chosen to stay closest to both rows and to the difference between them.
  const wholeHoles = (a, b) => {
    const options = rows => rows.reduce((list, r) => list.flatMap(o => [...new Set([Math.floor(r.per_18), Math.ceil(r.per_18)])].map(n => [...o, n])), [[]])
      .filter(o => o.reduce((x, y) => x + y, 0) === 18);
    const cost = (p, q) => a.reduce((sum, r, i) => sum + Math.abs(p[i] - r.per_18) + Math.abs(q[i] - b[i].per_18) + Math.abs(q[i] - p[i] - (b[i].per_18 - r.per_18)), 0);
    const [p, q] = options(a).flatMap(p => options(b).map(q => [p, q])).reduce((m, o) => cost(...o) < cost(...m) ? o : m);
    const shape = (rows, holes) => rows.map((r, i) => ({ kind: r.result, holes: holes[i], per18: r.per_18 }));
    return [shape(a, p), shape(b, q)];
  };

  const drawCards = cards => (svg, w) => {
    const wide = w >= 1000;
    let y = 0;
    cards.forEach(card => {
      const groups = card.groups.filter(g => g.holes);
      const name = g => KINDS[g.kind][g.holes === 1 ? 'one' : 'many'];
      const total = `${card.name}: ${groups.map(g => `${g.holes} ${name(g)}`).join(', ')}`;
      const box = G.el('g', { role: 'img', 'aria-label': total });
      svg.append(box);
      box.append(G.text(0, y + 15, card.name, { class: 'strong', style: 'font-size:16px' }));
      y += 28;
      if (wide) {
        const cell = w / 18, high = 60;
        let i = 0;
        box.append(G.el('line', { class: 'axis', x1: 0, x2: w, y1: y, y2: y }), G.el('line', { class: 'axis', x1: 0, x2: w, y1: y + high, y2: y + high }));
        for (let c = 0; c <= 18; c++) box.append(G.el('line', { class: 'grid', x1: c * cell, x2: c * cell, y1: y, y2: y + high }));
        groups.forEach((g, gi) => {
          for (let k = 0; k < g.holes; k++) box.append(...mark(g.kind, (i + k + .5) * cell, y + high / 2, 36).filter(Boolean));
          const x0 = i * cell + 5, x1 = (i + g.holes) * cell - 5, end = gi === groups.length - 1 && gi > 0;
          box.append(G.el('path', { d: `M${x0} ${y + high + 7}v6H${x1}v-6`, fill: 'none', stroke: 'var(--ink)' }),
            G.text(end ? x1 : x0, y + high + 32, `${g.holes} ${name(g)}`, { class: 'strong', 'text-anchor': end ? 'end' : 'start' }),
            G.text(end ? x1 : x0, y + high + 50, KINDS[g.kind].means, { class: 'soft', 'text-anchor': end ? 'end' : 'start' }));
          i += g.holes;
        });
        y += high + 84;
      } else {
        const col = w < 520 ? 126 : 210, cell = w < 520 ? 29 : 36, s = w < 520 ? 22 : 27, per = Math.floor((w - col) / cell);
        groups.forEach(g => {
          const lines = Math.ceil(g.holes / per), high = Math.max(48, lines * (cell + 4) + 12);
          const short = g.kind === 'Double bogey or worse' && w < 520 ? (g.holes === 1 ? 'double' : 'doubles') : name(g);
          box.append(G.el('line', { class: 'grid', x1: 0, x2: w, y1: y, y2: y }),
            G.text(0, y + 20, `${g.holes} ${short}`, { class: 'strong' }),
            G.text(0, y + 38, w < 520 && g.kind === 'Double bogey or worse' ? '2 or more over' : KINDS[g.kind].means, { class: 'soft' }));
          for (let k = 0; k < g.holes; k++) box.append(...mark(g.kind, col + (k % per + .5) * cell, y + 24 + Math.floor(k / per) * (cell + 4), s).filter(Boolean));
          y += high;
        });
        box.append(G.el('line', { class: 'grid', x1: 0, x2: w, y1: y, y2: y }));
        y += 34;
      }
    });
    return y - 20;
  };

  // Names the biggest changes, but only those the drawing and the exact numbers agree on.
  const mixTitle = (was, now) => {
    const changes = now.map((g, i) => ({ kind: g.kind, by: g.holes - was[i].holes, exact: g.per18 - was[i].per18 }))
      .filter(c => c.by && Math.sign(c.by) === Math.sign(c.exact) && Math.abs(c.exact) >= .5)
      .sort((a, b) => Math.abs(b.exact) - Math.abs(a.exact)).slice(0, 2);
    if (!changes.length) return 'A typical round looks much the same as it did at the start';
    const say = c => `${Math.abs(c.by)} ${c.by > 0 ? 'more' : 'fewer'} ${KINDS[c.kind].change[Math.abs(c.by) === 1 ? 0 : 1]}`;
    return `A typical round now has about ${changes.map(say).join(' and ')}`;
  };

  const drawHandicap = rows => (svg, w) => {
    const h = 330, left = 34, right = 62, top = 56, bottom = h - 32;
    const t = rows.map(r => G.day(r.played_on)), v = rows.map(r => r.handicap_index), end = rows.length - 1;
    // The label under my best handicap is 46px tall, so the axis starts low enough to keep it off the dates
    const room = (Math.max(...v) - Math.min(...v) + 2) * 46 / (bottom - top - 46);
    const lo = Math.floor((Math.min(...v) - Math.max(1.5, room)) / 2) * 2, hi = Math.ceil((Math.max(...v) + .5) / 2) * 2, step = hi - lo > 12 ? 4 : 2;
    const x = G.scale(t[0], t[end], left + 8, w - right), y = G.scale(lo, hi, bottom, top);
    for (let k = Math.ceil(lo / step) * step; k <= hi; k += step) svg.append(G.el('line', { class: 'grid', x1: left, x2: w - right, y1: y(k), y2: y(k) }),
      G.text(left - 8, y(k) + 5, k, { class: 'soft num', 'text-anchor': 'end' }));
    timeAxis(svg, x, t[0], t[end], top, bottom, w);
    svg.append(G.el('path', { class: 'avg', d: v.map((k, i) => i ? `H${x(t[i])}V${y(k)}` : `M${x(t[0])} ${y(k)}`).join('') }));
    const best = v.indexOf(Math.min(...v));
    const point = (i, note, px, py, anchor) => svg.append(
      G.el('circle', { cx: x(t[i]), cy: y(v[i]), r: 5, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2 }),
      G.text(px, py, G.fmt.n(v[i], 1), { class: 'strong halo', 'text-anchor': anchor, style: 'font-size:18px' }),
      G.text(px, py + 17, note, { class: 'halo', 'text-anchor': anchor }));
    svg.append(G.el('path', { d: `M${x(t[0])} 40V${y(v[0])}`, stroke: 'var(--axis)' }));
    point(0, 'at the start', x(t[0]) - 1, 16, 'start');
    point(end, best === end ? 'best, now' : 'now', x(t[end]) + 10, y(v[end]) + 2, 'start');
    if (best !== end) point(best, `best, ${G.fmt.month(rows[best].played_on)}`, x(t[best]) - 4, y(v[best]) + 24, x(t[best]) > w * .5 ? 'end' : 'start');
    const hits = rows.map((r, i) => {
      const x0 = x(t[i]), x1 = i < end ? x(t[i + 1]) : x0 + 12;
      return G.tip(G.el('rect', { class: 'hit', x: x0, y: top, width: Math.max(1, x1 - x0), height: bottom - top }),
        `Handicap ${G.fmt.n(r.handicap_index, 1)}`, `After the round on ${G.fmt.date(r.played_on)}`);
    });
    svg.append(...hits);
    return h;
  };

  const drawCourses = rows => (svg, w) => {
    const long = r => (r.course_name + r.tee_name).length > w / 12, two = rows.some(long) ? 20 : 0; // long names push the round count onto its own line
    const row = 58 + two, top = 6, x = G.scale(0, Math.max(...rows.map(r => r.avg_to_par)), 0, w - 58);
    rows.forEach((r, i) => {
      const y = top + i * row;
      const name = G.text(0, y + 14, r.course_name, { class: 'strong' });
      name.append(G.el('tspan', { class: 'soft', style: 'font-weight:400' }, `  ${r.tee_name} tees`));
      svg.append(G.tip(G.el('g', {}, G.el('rect', { class: 'hit', x: 0, y, width: w, height: row - 8 }), name,
        G.text(two ? 0 : w, y + 14 + two, `${plural(r.rounds, 'round')}, best ${G.fmt.signed(r.best_to_par, 0)}`, { class: 'soft', 'text-anchor': two ? 'start' : 'end' }),
        G.bar(0, y + 23 + two, Math.max(2, x(r.avg_to_par)), 16, { fill: 'var(--rest)' }),
        r.best_to_par >= 0 && G.el('circle', { cx: Math.max(6, x(r.best_to_par)), cy: y + 31 + two, r: 5, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2 }),
        G.text(Math.max(2, x(r.avg_to_par)) + 8, y + 36 + two, G.fmt.signed(r.avg_to_par), { class: 'strong' }),
        G.el('line', { stroke: 'var(--ink)', x1: 0, x2: 0, y1: y + 19 + two, y2: y + 43 + two })),
      `${r.course_name}, ${r.tee_name} tees`, `Average ${G.fmt.n(r.avg_to_par, 1)} strokes over par in ${plural(r.rounds, 'round')}`, `Best round: ${overPar(r.best_to_par)}`));
    });
    const bottom = top + rows.length * row;
    svg.append(G.text(0, bottom + 6, 'Par', { class: 'strong' }));
    return bottom + 14;
  };

  G.pages.scoring = (page, data) => {
    const rounds = [...data.rounds].sort((a, b) => a.played_on < b.played_on ? -1 : 1);
    const start = G.day(rounds[0].played_on), finish = G.day(rounds[rounds.length - 1].played_on);
    const early = rounds.filter(r => G.day(r.played_on) < start + YEAR), late = rounds.filter(r => G.day(r.played_on) > finish - YEAR);
    const was = Math.round(mean(early.map(r => r.to_par))), now = Math.round(mean(late.map(r => r.to_par))), change = was - now, n = Math.abs(change);
    G.open(page, n ? `I now take about ${plural(n, change > 0 ? 'fewer stroke' : 'more stroke')} a round than when I started` : 'My scores are about the same as when I started',
      `My finished 18-hole rounds averaged ${overPar(was)} in the first 12 months and ${overPar(now)} in the last 12. Par is the number of strokes a hole is meant to take, so lower is better.`);

    const best = rounds.reduce((a, r) => r.to_par < a.to_par ? r : a);
    const avgs = rounds.filter(r => r.average_last_10 != null);
    // The trend follows the yearly averages, because two sets of 10 rounds can differ by luck.
    const trend = n ? `the trend is slowly ${change > 0 ? 'down' : 'up'}` : 'the trend is flat';
    const hero = G.figure(page, avgs.length ? `Single rounds jump around, but ${trend}` : `My best round so far is ${overPar(best.to_par)}`,
      'Each grey dot is one finished 18-hole round. The line is the average of the 10 rounds up to that point.', { first: true });
    G.chart(hero, 'Strokes over par for every round, with the 10-round average', drawRounds(rounds, best));
    G.table(hero, [['Date', r => G.fmt.date(r.played_on)], ['Course', r => r.course_name], ['Tees', r => r.tee_name], ['Strokes', r => r.strokes, true],
      ['Over par', r => G.fmt.signed(r.to_par, 0), true], ['10-round average', r => r.average_last_10 == null ? 'Fewer than 10 so far' : G.fmt.signed(r.average_last_10), true]], [...rounds].reverse());

    const period = p => data.score_mix.filter(r => r.period === p).sort((a, b) => a.sort_order - b.sort_order);
    const [first, last] = wholeHoles(period('first_12_months'), period('last_12_months'));
    const mix = G.figure(page, mixTitle(first, last),
      'An average round, rounded to 18 whole holes and sorted from best to worst. The marks are the ones golfers use on a scorecard, with the strokes written as if every hole were a par 4. 6+ means 6 or more.');
    G.chart(mix, 'A typical round in the first and last 12 months', drawCards([
      { name: 'First 12 months', groups: first }, { name: 'Last 12 months', groups: last }]));
    G.table(mix, [['Result', r => r.kind], ['Holes per round, first 12 months', r => G.fmt.n(r.per18, 1), true],
      ['Holes per round, last 12 months', r => G.fmt.n(last.find(l => l.kind === r.kind).per18, 1), true]], first);

    const row = G.row(page);
    // A handicap uses the latest 20 rounds. Before that it swings on a handful of scores, so the line starts at round 20.
    const scored = [...data.handicap].sort((a, b) => a.played_on < b.played_on ? -1 : 1), settled = scored.length >= 20;
    const hcp = (settled ? scored.slice(19) : scored).filter(r => r.handicap_index != null);
    if (hcp.length) {
      const h1 = hcp[hcp.length - 1].handicap_index, all = hcp.map(r => r.handicap_index), low = Math.min(...all), high = Math.max(...all);
      const fig = G.figure(row, `My handicap is ${G.fmt.n(h1, 1)}` + (low < high ? `, and has moved between ${G.fmt.n(low, 1)} and ${G.fmt.n(high, 1)}` : ''),
        'A handicap is roughly how many strokes over par a player\'s better rounds are, so lower is better. This one is my own estimate, not an official one.' + (settled ? ' The line starts at my 20th round, when there are enough scores to trust it.' : ' With fewer than 20 rounds it still swings a lot.'));
      G.chart(fig, 'Handicap after each round', drawHandicap(hcp));
      G.table(fig, [['After the round on', r => G.fmt.date(r.played_on)], ['Handicap', r => G.fmt.n(r.handicap_index, 1), true]], [...hcp].reverse());
    }

    const courses = [...data.courses].sort((a, b) => a.avg_to_par - b.avg_to_par), usual = courses.reduce((a, c) => c.rounds > a.rounds ? c : a);
    const known = courses.filter(c => c.rounds >= G.ENOUGH);
    // Some tees are longer than others, so the title compares courses from the tees I play most.
    const tees = [...new Set(known.map(c => c.tee_name))].map(tee => known.filter(c => c.tee_name === tee)).filter(list => list.length > 1)
      .sort((a, b) => b.reduce((s, c) => s + c.rounds, 0) - a.reduce((s, c) => s + c.rounds, 0))[0];
    const gap = tees && Math.round(tees.at(-1).avg_to_par - tees[0].avg_to_par);
    const fig = G.figure(row, !tees ? `From the ${usual.tee_name} tees at ${usual.course_name}, which I play most, I average ${overPar(usual.avg_to_par)}` : gap ? `From the ${tees[0].tee_name} tees, I score best at ${tees[0].course_name}, about ${plural(gap, 'stroke')} better than at ${tees.at(-1).course_name}` : `From the ${tees[0].tee_name} tees, I score about the same everywhere`,
      'The bar is my average strokes over par and the dot is my best round there. Shorter is better. Tees are the starting points, and some make a course longer and harder.' + (known.length < courses.length ? ` With fewer than ${G.ENOUGH} rounds, an average can be luck.` : ''));
    G.chart(fig, 'Average strokes over par at each course', drawCourses(courses));
    G.table(fig, [['Course', r => r.course_name], ['Tees', r => r.tee_name], ['Rounds', r => r.rounds, true], ['Average over par', r => G.fmt.signed(r.avg_to_par), true], ['Best over par', r => G.fmt.signed(r.best_to_par, 0), true]], courses);
  };
}
