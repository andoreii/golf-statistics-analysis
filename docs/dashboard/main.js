{
  const { summary: s } = GOLF;
  document.getElementById('about').textContent =
    `${G.fmt.n(s.total_rounds)} rounds and ${G.fmt.n(s.total_holes)} holes, ${G.fmt.month(s.first_day)} to ${G.fmt.month(s.last_day)}.` +
    (s.is_made_up ? ' These are made-up sample rounds, used to build the dashboard until my own are loaded.' : '');
  const drawn = new Set();
  const show = () => {
    const id = G.pages[location.hash.slice(1)] ? location.hash.slice(1) : 'scoring';
    for (const a of document.querySelectorAll('article')) a.classList.toggle('on', a.id === id);
    for (const a of document.querySelectorAll('nav a')) a.hash === `#${id}` ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current');
    if (!drawn.has(id)) { drawn.add(id); G.pages[id](document.getElementById(id), GOLF); }
  };
  addEventListener('hashchange', () => { show(); scrollTo(0, 0); });
  show();
}
