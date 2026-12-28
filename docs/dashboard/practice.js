// What to practise: the ranked answer, why it ranks that way, and how far to trust it.
{
  const FIXED = .25; // share of each mistake the simulator removes, as in ml/simulate.py

  // Plain words for each scenario: action, how the headline says it, what the mistake is called and what the fix means.
  const WORDS = {
    'more greens hit': ['Hit more greens', 'Hitting more greens', 'Missed greens', 'Reach the green with two putts left for par'],
    'more up-and-downs': ['More up-and-downs', 'Getting up and down more often', 'Failed up-and-downs', 'Miss the green, but still make par'],
    'fewer penalties': ['Fewer penalty strokes', 'Taking fewer penalty strokes', 'Penalty strokes', 'Fewer balls lost, in water or out of bounds'],
    'fewer three-putts': ['Fewer three-putts', 'Three-putting less often', 'Three-putts', 'Fewer greens that take three or more putts'],
    'more fairways hit': ['Hit more fairways', 'Hitting more fairways', 'Missed fairways', 'First shot lands on the short grass (par 4s and 5s)'],
  };

  document.head.append(G.el('style', {}, `
    #practice .check{display:grid;grid-template-columns:minmax(0,5fr) minmax(0,7fr);gap:8px 56px;align-items:center;padding-block:26px;border-top:1px solid var(--rule)}
    #practice .check:first-of-type{margin-top:22px}
    #practice details .check:first-of-type{margin-top:8px}
    #practice h4{font-size:17px;line-height:1.3;font-weight:700;margin:0;text-wrap:balance}
    #practice .check p{margin:5px 0 0;color:var(--soft);font-size:15px;max-width:58ch}
    @media(max-width:860px){#practice .check{grid-template-columns:minmax(0,1fr);gap:18px}}`));

  const one = v => G.fmt.n(v, 1);
  const short = v => one(v).replace('.0', '');
  const strokes = v => { const t = v < .95 ? G.fmt.n(v, 2) : short(v); return `${t} stroke${t === '1' ? '' : 's'}`; };
  const lower = s => s[0].toLowerCase() + s.slice(1);
  const hit = (x, y, w, h) => G.el('rect', { x, y, width: w, height: h, fill: 'transparent' });

  G.pages.practice = (page, data) => {
    const metric = (name, m) => data.model_metrics.find(r => r.model_name === name && r.metric === m);
    const average = metric('round_simulator', 'average_to_par'), spread = metric('round_simulator', 'score_spread');
    const now = average.baseline_value;
    const fixes = data.practice.map(p => {
      const [name, doing, mistake, meaning] = WORDS[p.scenario];
      const often = data.mistakes.find(m => m.scenario === p.scenario).per_18;
      return { ...p, name, doing, mistake, meaning, often, left: often * (1 - FIXED), cost: often ? p.strokes_saved / (often * FIXED) : 0, after: now - p.strokes_saved };
    }).sort((a, b) => b.strokes_saved - a.strokes_saved);
    const [top, second] = fixes, tied = second.saved_high >= top.saved_low; // ranges overlap: too close to call
    const leads = f => f === top || (tied && f === second);

    G.open(page, tied ? `${top.mistake} and ${lower(second.mistake)} cost me the most`
      : `${top.doing} would save me the most: about ${one(top.strokes_saved)} strokes a round`,
      (tied ? `Fixing one in four of either would save about ${one(second.strokes_saved)} strokes a round, and the two are too close to call. ` : `That is if one in four of my ${lower(top.mistake)} went away. `) + 'An up-and-down is missing the green but still making par.');

    // 1. The ranked answer
    const big = fixes.filter(f => f.strokes_saved >= top.strokes_saved / 2), rest = fixes.slice(big.length);
    const times = rest.length ? Math.floor(big.at(-1).strokes_saved / rest[0].strokes_saved) : 0;
    const title = times < 2 ? `The fixes range from ${one(top.strokes_saved)} strokes a round down to ${one(fixes.at(-1).strokes_saved)}`
      : big.length === 1 ? `Nothing else saves even half as much`
      : `The top ${['', '', 'two', 'three', 'four'][big.length]} each save at least ${times} times as much as any other fix`;
    const hero = G.figure(page, title,
      'Strokes saved per 18 holes if one in four of these mistakes went away. The thin line shows how far the answer could move with a different set of rounds.', { first: true });
    G.chart(hero, 'Strokes saved per round by each fix', (svg, w) => {
      const wide = w >= 640, x0 = wide ? Math.min(330, w * .46) : 0, x1 = w - (wide ? 190 : 44);
      const most = Math.max(...fixes.map(f => f.saved_high)), x = G.scale(0, most, x0, x1);
      const pitch = wide ? 62 : 114, y0 = wide ? 46 : 0, bottom = y0 + pitch * fixes.length;
      if (wide) {
        svg.append(G.text(x0, 14, 'Strokes saved', { class: 'soft' }), G.text(w, 14, 'My average score after', { class: 'soft', 'text-anchor': 'end' }),
          G.text(w, 33, `(${one(now)} over par now)`, { class: 'soft', 'text-anchor': 'end' }));
      }
      fixes.forEach((f, i) => {
        const y = y0 + i * pitch, bar = wide ? y + 14 : y + 48, mid = bar + 11, isTop = leads(f);
        const g = G.el('g', {}, hit(0, y, w, pitch - 4),
          G.text(0, y + (wide ? 22 : 16), f.name, { style: 'font-size:16px', class: 'strong' }),
          G.text(0, y + (wide ? 42 : 36), x0 < 325 ? f.meaning.replace(/ \(.*/, '') : f.meaning, { class: 'soft' }),
          G.bar(x0, bar, Math.max(1, x(f.strokes_saved) - x0), 22, { fill: isTop ? 'var(--ink)' : 'var(--rest)' }),
          G.el('path', { d: `M${x(f.saved_low)} ${mid}H${x(f.saved_high)}M${x(f.saved_high)} ${mid - 5}v10`, stroke: 'var(--ink)', 'stroke-width': 1.5, fill: 'none' }),
          G.el('path', { d: `M${x(f.saved_low)} ${mid - 5}v10${isTop ? `M${x(f.saved_low)} ${mid}H${x(f.strokes_saved)}` : ''}`, stroke: isTop ? 'var(--paper)' : 'var(--ink)', 'stroke-width': 1.5, fill: 'none' }),
          G.text(x(f.saved_high) + 9, mid + 5.5, one(f.strokes_saved), { class: 'strong', style: 'font-size:16px' }),
          wide ? G.text(w, mid + 5, `${one(f.after)} over par`, { 'text-anchor': 'end' })
            : G.text(0, bar + 40, `Average score: ${one(now)} over par now, ${one(f.after)} after`, { class: 'soft' }));
        svg.append(G.tip(g, `${f.name}: ${one(f.strokes_saved)} strokes a round`, `Likely between ${G.fmt.n(f.saved_low, 2)} and ${G.fmt.n(f.saved_high, 2)}`,
          `Average score goes from ${one(now)} to ${one(f.after)} over par`));
      });
      if (wide) svg.append(G.el('line', { x1: x0, x2: x0, y1: y0 + 6, y2: bottom - 8, class: 'axis' }));
      return bottom;
    });
    hero.append(G.el('p', { class: 'note' }, `Over par means strokes above the score the course expects. My ${one(now)} covers only the rounds where I recorded every detail, so it differs from the average on the Scoring page. ` +
      'Each row is one fix on its own. They overlap, because every failed up-and-down is also a missed green, so the savings can’t be added together.'));
    G.table(hero, [['Fix', f => f.name], ['The mistake', f => f.mistake], ['Strokes saved per 18', f => G.fmt.n(f.strokes_saved, 2), true],
      ['Low (95% range)', f => G.fmt.n(f.saved_low, 2), true], ['High (95% range)', f => G.fmt.n(f.saved_high, 2), true],
      ['Average now, over par', () => one(now), true], ['Average after', f => one(f.after), true]], fixes);

    // 2. How often each mistake happens and what it costs. Width counts, height is cost, so area is strokes.
    const seen = fixes.filter(f => f.often > 0);
    const why = G.figure(page, `${top.mistake} happen about ${short(top.often)} times a round and cost about ${strokes(top.cost)} each`,
      'One block is one mistake in an average round. Taller blocks cost more strokes. The outlined blocks are the one in four that gets fixed, so their size is the saving.');
    G.chart(why, 'Mistakes per round, before and after fixing one in four', (svg, w) => {
      const wide = w >= 640, x0 = wide ? Math.min(330, w * .34) : 0, stroke = 24, gap = 2;
      const unit = Math.min(44, (w - x0 - (wide ? 150 : 0)) / Math.max(...seen.map(f => f.often)));
      const tall = Math.max(...seen.map(f => f.cost)) * stroke;
      let y = 0;
      for (const f of seen) {
        const h = Math.max(0, f.cost) * stroke, pitch = wide ? tall + 34 : h + 70, base = y + pitch - (wide ? 17 : 24), end = x0 + f.often * unit;
        const g = G.el('g', {}, hit(0, y, w, pitch - 4));
        for (const [from, to, fixed] of [[0, f.left, false], [f.left, f.often, true]]) for (let k = from; k < to; k++) {
          const width = (Math.min(k + 1, to) - k) * unit - gap, inset = fixed ? .75 : 0;
          if (width < 1) continue;
          g.append(G.el('rect', { x: x0 + k * unit + inset, y: base - h + inset, width: Math.max(.5, width - 2 * inset), height: Math.max(.5, h - 2 * inset),
            fill: fixed ? 'none' : 'var(--red)', stroke: fixed && 'var(--red)', 'stroke-width': fixed && 1.5 }));
        }
        const count = `${short(f.often)} now, ${short(f.left)} after`, cost = `${strokes(f.cost)} each`;
        g.append(...wide ? [
          G.text(0, base - 20, f.mistake, { class: 'strong', style: 'font-size:16px' }), G.text(0, base, cost, { class: 'soft' }),
          G.text(end + 10, base, count),
        ] : [G.text(0, y + 16, f.mistake, { class: 'strong', style: 'font-size:16px' }), G.text(0, y + 36, `${count}. ${cost}`, { class: 'soft' })]);
        svg.append(G.tip(g, `${f.mistake}: ${one(f.often)} a round`, `${one(f.left)} after fixing one in four`, `Each costs about ${G.fmt.n(f.cost, 2)} strokes`,
          `${one(f.often - f.left)} fixed \u00d7 ${G.fmt.n(f.cost, 2)} = ${one(f.strokes_saved)} strokes saved`));
        y += pitch;
      }
      return y;
    });
    // A mistake that happens more often than a higher-ranked one, but still saves less.
    const cheap = seen.findLast((f, i) => seen.slice(0, i).some(g => g.often < f.often));
    if (cheap) why.append(G.el('p', { class: 'note' },
      `Often isn’t enough. ${cheap.mistake} happen ${short(cheap.often)} times a round, ${cheap.cost > .05 ? `but each costs only about ${strokes(cheap.cost)}, so fixing them saves less` : 'but they have barely changed my score'}.`));
    G.table(why, [['Mistake', f => f.mistake], ['Per 18 now', f => one(f.often), true], ['Per 18 after', f => one(f.left), true],
      ['Strokes each one costs', f => G.fmt.n(f.cost, 2), true], ['Strokes saved', f => G.fmt.n(f.strokes_saved, 2), true]], fixes);

    // 3. How far to trust it
    const trust = G.figure(page, 'This shows where my strokes are, not what practice guarantees',
      'For greens and fairways, the cost is the gap between my holes with the mistake and my own holes without it. The other three count the extra strokes directly, and penalty strokes count only in their own row. ' +
      'None of this says how much practice it takes to fix one in four. The ranking comes straight from my recorded holes.');
    const more = G.el('details', {}, G.el('summary', {}, 'How I checked the predictions'));
    trust.append(more);
    const kind = data.summary.is_made_up ? 'sample' : 'real';
    const check = (heading, text, label, draw) => {
      const right = G.el('div', {});
      more.append(G.el('div', { class: 'check' }, G.el('div', {}, G.el('h4', {}, heading), G.el('p', {}, text)), right));
      G.chart(right, label, draw);
    };
    // Two bars from zero, the one in use in ink
    const versus = (rows, digits, unit) => (svg, w) => {
      const wide = w >= 480, x0 = wide ? 190 : 0, x = G.scale(0, Math.max(...rows.map(r => r.value)), 0, w - x0 - (unit ? 130 : 50)), pitch = wide ? 40 : 58;
      rows.forEach((r, i) => {
        const y = i * pitch + (wide ? 8 : 26);
        svg.append(G.tip(G.el('g', {}, hit(0, i * pitch, w, pitch - 2), G.text(0, wide ? y + 16 : y - 8, r.name, { class: r.used ? 'strong' : '' }),
          G.bar(x0, y, x(r.value), 22, { fill: r.used ? 'var(--ink)' : 'var(--rest)' }),
          G.text(x0 + x(r.value) + 8, y + 16, G.fmt.n(r.value, digits) + unit, { class: r.used ? 'strong' : '' })),
        `${r.name}: ${G.fmt.n(r.value, 3)}${unit}`, r.used ? 'This is the one used' : 'Not used'));
      });
      return pitch * rows.length;
    };
    // The model in use, or the closest challenger when the simple average is in use.
    const pick = (question, m) => {
      const rows = data.model_metrics.filter(r => r.model_name.startsWith(question + '/') && r.metric === m), base = rows.find(r => r.model_name.endsWith('/baseline'));
      const models = rows.filter(r => r !== base).sort((a, b) => a.value - b.value);
      return { base, model: models.find(r => r.is_used) || models[0] };
    };

    const green = pick('green_hit', 'log_loss'), gain = 1 - green.model.value / green.base.value;
    check(green.model.is_used ? `Distance and club predict a green ${gain < .1 ? 'slightly' : 'clearly'} better than guessing my average`
      : 'Distance and club don’t predict a green better than guessing my average',
    'The score is how wrong the predicted chances were on later rounds the model had never seen. Lower is better, 0 is perfect, and saying fifty-fifty every time scores 0.69.' +
      (green.model.is_used ? ` The model’s score is ${G.fmt.pct(gain)} lower.` : ' So the average is used.'),
    'Error when predicting greens', versus([{ name: 'Distance and club', value: green.model.value, used: green.model.is_used },
      { name: 'Guessing my average', value: green.base.value, used: green.base.is_used }], 2, ''));

    const hole = pick('hole_score', 'mean_absolute_error');
    check(hole.model.is_used ? 'Hole details predict my score better than my average does' : 'For predicting my score on a hole, the simple average won and is used',
      `How far off each guess was on later rounds, on average. Lower is better. The model knows the hole’s length, its difficulty and my recent form. The average knows only the hole’s par` +
      (hole.model.is_used ? '.' : `, and the extra detail did not help${hole.model.value / hole.base.value < 1.02 ? ': the two are nearly level' : ''}.`),
      'Average miss when predicting a hole', versus([{ name: 'My average by par', value: hole.base.value, used: hole.base.is_used },
        { name: 'Model with hole details', value: hole.model.value, used: hole.model.is_used }], 3, ' strokes off'));

    const worst = Math.max(...[average, spread].map(m => Math.abs(m.value - m.baseline_value)));
    const real = data.rounds.filter(r => r.tracking_level === 'full').map(r => r.to_par);
    const lines = [{ name: `My ${kind} rounds`, mean: average.baseline_value, sd: spread.baseline_value }, { name: 'Simulated rounds', mean: average.value, sd: spread.value }];
    const inside = real.filter(v => Math.abs(v - lines[0].mean) <= lines[0].sd).length;
    if (real.length) check(worst < .5 ? `Simulated rounds match my ${kind} ones, in average and spread, to within ${one(Math.ceil(worst * 10) / 10)} strokes` : `Simulated rounds miss my ${kind} ones by up to ${one(worst)} strokes`,
      `The simulator builds 10,000 rounds by drawing holes at random from the ones I played. Each dot is an average score, and its line is the usual range: ${inside} of my ${real.length} ${kind} rounds fell inside it. The columns count those ${kind} rounds.`,
      'Played and simulated scores over par', (svg, w) => {
        const lo = Math.min(...real), hi = Math.max(...real), wide = w >= 480, x0 = wide ? 150 : 0, x = G.scale(lo - .5, hi + .5, x0, w), step = x(1) - x(0);
        const counts = new Map(); real.forEach(v => counts.set(v, (counts.get(v) || 0) + 1));
        const tallest = Math.max(...counts.values()), floor = 74;
        for (const [v, n] of counts) {
          const h = n / tallest * 66;
          svg.append(G.tip(G.el('g', {}, hit(x(v) - step / 2, 0, step, floor), G.el('rect', { x: x(v) - step / 2 + 1, y: floor - h, width: Math.min(24, step - 2), height: h, fill: 'var(--rest)' })),
            `${n} ${kind} round${n === 1 ? '' : 's'}`, `${G.fmt.signed(v, 0)} to par`));
        }
        svg.append(G.el('line', { x1: x0, x2: w, y1: floor, y2: floor, class: 'axis' }));
        for (let t = Math.ceil(lo / 5) * 5; t <= hi; t += 5) svg.append(G.text(x(t), floor + 18, t === 0 ? 'Par' : G.fmt.signed(t, 0), { class: 'soft', 'text-anchor': 'middle', style: 'font-size:13px' }));
        const pitch = wide ? 40 : 58, first = floor + 36;
        lines.forEach((l, i) => {
          const y = first + i * pitch + (wide ? 18 : 40), a = x(l.mean - l.sd), b = x(l.mean + l.sd);
          svg.append(G.tip(G.el('g', {}, hit(0, y - (wide ? 20 : 40), w, pitch - 4), G.text(0, wide ? y + 5 : y - 22, l.name),
            G.el('path', { d: `M${a} ${y}H${b}M${a} ${y - 5}v10M${b} ${y - 5}v10`, stroke: 'var(--ink)', 'stroke-width': 2, fill: 'none' }),
            G.el('circle', { cx: x(l.mean), cy: y, r: 5, fill: 'var(--ink)', stroke: 'var(--paper)', 'stroke-width': 2 }),
            G.text(x(l.mean), y - 10, G.fmt.signed(l.mean), { class: 'strong', 'text-anchor': 'middle' }),
            G.text(a - 7, y + 5, G.fmt.signed(l.mean - l.sd), { class: 'soft', 'text-anchor': 'end' }), G.text(b + 7, y + 5, G.fmt.signed(l.mean + l.sd), { class: 'soft' })),
          `${l.name}: ${G.fmt.signed(l.mean)} on average`, `Usual range ${G.fmt.signed(l.mean - l.sd)} to ${G.fmt.signed(l.mean + l.sd)}`));
        });
        return first + pitch * 2;
      });
    G.table(more, [['Check', r => r[0]], ['Result', r => G.fmt.n(r[1], 3), true], ['Compared with', r => G.fmt.n(r[2], 3), true], ['Used', r => r[3]]], [
      ['Predicting greens: error against guessing my average', green.model.value, green.base.value, green.model.is_used ? 'Model' : 'Average'],
      ['Predicting a hole: strokes off, against my average by par', hole.model.value, hole.base.value, hole.model.is_used ? 'Model' : 'Average'],
      [`Average score over par: simulated against ${kind}`, average.value, average.baseline_value, ''],
      [`Spread of scores: simulated against ${kind}`, spread.value, spread.baseline_value, '']]);
  };
}
