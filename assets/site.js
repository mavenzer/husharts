// Ties the page to the paint: which look shows where, how the canvases turn, the room, the commission maker.
{
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, small = matchMedia('(max-width:860px)');
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x)), ease = t => t * t * (3 - 2 * t);
document.documentElement.classList.add('js');

const marks = $$('[data-look]').map(e => ({e, look: JSON.parse(e.dataset.look)}));
const paint = marks.length ? Paint($('#paint'), marks[0].look) : null;
if (!paint) $('#paint')?.remove();      // no WebGL: the painted sky in the stylesheet stays

// first strokes, once the lotus has lifted
const greet = () => {
  if (!paint || !$('.hero')) return;
  paint.stroke(t => [.04 + t * .96, .35 + .21 * Math.sin(t * 9.4 + .4)], 2.3, .15);
  setTimeout(() => paint.stroke(t => [1 - t * .8, .24 + .17 * Math.sin(t * 7 + 1)], 1.9, .10), 1500);
};
let seen = false; try { seen = sessionStorage.hush; sessionStorage.hush = 1; } catch {}
if (seen) document.documentElement.classList.add('seen');
setTimeout(greet, seen ? 300 : 2000);
// a slow stray stroke now and then, so the paint is never quite still
setInterval(() => { if (!document.hidden && paint && scrollY < innerHeight * 3.5) { const y = .18 + Math.random() * .28, x = Math.random(), s = Math.random() < .5 ? 1 : -1; paint.stroke(t => [x + s * t * .45, y + .16 * Math.sin(t * 5 + x * 6)], 3.4, .08); } }, 7000);

const make = $('.make form'), two = $('.two'), room = $('.room'), pieces = $$('.piece');
let mx = 0, my = 0, active = null;
const words = $$('.two h2');
const frame = () => {
  const vh = innerHeight, mid = vh / 2;
  // blend between the looks of neighbouring sections as their border crosses the screen
  if (paint) {
    let i = marks.findIndex(m => { const r = m.e.getBoundingClientRect(); return r.bottom > mid; }); if (i < 0) i = marks.length - 1;
    const r = marks[i].e.getBoundingClientRect(), w = vh * .42;
    const next = clamp(1 - (r.bottom - mid) / w), back = clamp(1 - (mid - r.top) / w);
    const at = k => marks[k].live?.() ?? marks[k].look;
    if (next > 0 && marks[i + 1]) paint.look(at(i), at(i + 1), ease(next) * .5);
    else if (back > 0 && marks[i - 1]) paint.look(at(i), at(i - 1), ease(back) * .5);
    else paint.look(at(i));
    if (active !== i) { if (active !== null && i > 1) { const s = i % 2 ? 1 : -1; paint.stroke(t => [.5 + s * (t - .5) * 1.1, .5 + .26 * Math.sin(t * 6 + i)], 1.7, .14); } active = i; }
  }
  if (two && !calm) {
    const r = two.getBoundingClientRect(), p = clamp(-r.top / (r.height - vh));
    const show = (h, a, b, c, d) => { const o = Math.min(clamp((p - a) / (b - a)), 1 - clamp((p - c) / (d - c))); h.style.opacity = o; h.style.transform = `translateY(${(1 - o) * (p < b ? 40 : -40)}px)`; };
    show(words[0], .04, .16, .36, .45); show(words[1], .52, .64, 1.2, 1.3);
  }
  for (const s of pieces) {
    const r = s.getBoundingClientRect(); if (r.bottom < -100 || r.top > vh + 100) continue;
    const b = $('.box', s), len = small.matches ? r.height + vh : r.height, p = clamp((vh - r.top) / (len + (small.matches ? 0 : vh * .1)));
    const side = b.dataset.side, turn = calm ? 0 : p < .46 ? -46 * (1 - ease(p / .46)) : p > .74 ? 34 * ease((p - .74) / .26) : 0;
    b.style.setProperty('--ry', (turn * side + mx * 9).toFixed(2) + 'deg'); b.style.setProperty('--rx', (-my * 6).toFixed(2) + 'deg');
  }
  if (room) {
    const r = room.getBoundingClientRect(), p = calm ? 1 : clamp(-r.top / (r.height - vh) / .72);
    $('.stage', room).style.setProperty('--z', (1 + 1.9 * (1 - ease(p)) ).toFixed(4));
    document.body.classList.toggle('day', r.top < 40 && r.bottom > 60);
  }
};
let due = 0;
const made = $('.made'), steps = $$('.made li');
const wipe = () => {
  if (!made) return;
  const r = made.getBoundingClientRect(), p = calm ? 1 : clamp(-r.top / (r.height - innerHeight) / .86) * (steps.length - 1);
  steps.forEach((s, i) => { if (i) { const k = ease(clamp((p - (i - 1) - .22) / .62)); s.style.clipPath = `polygon(0 0,${k * 125}% 0,${k * 125 - 25}% 100%,0 100%)`; } });
}; const ask = () => { if (!due) due = requestAnimationFrame(() => { due = 0; frame(); wipe(); }); };
let was = scrollY;
addEventListener('scroll', () => { const d = scrollY - was; if (Math.abs(d) > 6) { document.body.classList.toggle('down', d > 0 && scrollY > innerHeight * .5); was = scrollY; } ask(); }, {passive: true}); addEventListener('resize', ask);
if (!calm) addEventListener('pointermove', e => { if (e.pointerType === 'mouse') { mx = e.clientX / innerWidth - .5; my = e.clientY / innerHeight - .5; ask(); } }, {passive: true});

// room: swap which painting hangs on the wall
const hung = $('.hung');
for (const b of $$('.pick button')) b.onclick = () => {
  $('.pick [aria-pressed=true]').ariaPressed = 'false'; b.ariaPressed = 'true';
  hung.style.setProperty('--w', b.dataset.w); hung.width = b.dataset.pw; hung.height = b.dataset.ph; hung.src = b.dataset.src; hung.alt = b.dataset.alt;
  $('.now').textContent = b.dataset.now;
};

// commission maker: every choice repaints the screen and rewrites the message
if (make) {
  const tones = JSON.parse(make.dataset.tones), m = marks.find(x => x.e.contains(make)), out = $('output', make), mail = $('.mail', make);
  const val = n => $(`[name=${n}]:checked`, make).value;
  const say = () => `Hi Priyanka, I'd like a ${val('style')} painting in ${val('tone')}, ${val('size')}. Could you tell me what it would cost and how long it takes?`;
  const upd = first => {
    const t = tones[val('tone')];
    m.look = {stops: t.stops, accent: t.accent, relief: val('style') === 'textured' ? 1 : 0, dim: .95, eye: [.74, .45], stars: 0};
    out.textContent = say(); mail.href = `mailto:${make.dataset.mail}?subject=${encodeURIComponent('A painting for my wall')}&body=${encodeURIComponent(say())}`;
    if (first !== true && paint) paint.stroke(t => [.42 + t * .6, .5 + .3 * Math.sin(t * 9)], 1.5, .14);
    ask();
  };
  make.addEventListener('change', upd); make.addEventListener('submit', e => e.preventDefault()); upd(true);
  $('.dm', make).addEventListener('click', e => { const a = e.currentTarget, old = a.textContent; navigator.clipboard?.writeText(say()).then(() => { a.textContent = 'Copied. Paste it in the chat'; setTimeout(() => a.textContent = old, 4000); }).catch(() => {}); });
}

// painting page: click to see it up close
for (const b of $$('.zoom')) {
  const i = $('img', b), at = e => { const r = b.getBoundingClientRect(); if (e.clientX || e.clientY) i.style.transformOrigin = `${(e.clientX - r.left) / r.width * 100}% ${(e.clientY - r.top) / r.height * 100}%`; };
  b.onclick = e => { if (!b.classList.contains('in')) at(e); b.classList.toggle('in'); };
  b.onpointermove = e => { if (e.pointerType === 'mouse' && b.classList.contains('in')) at(e); };
}
frame(); wipe();
}
