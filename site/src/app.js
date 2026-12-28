'use strict';
{
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const it = document.documentElement.lang === 'it', L = (en, ita) => it ? ita : en;
const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text) e.textContent = text; return e; };

// Lingua: al primo arrivo segue quella del dispositivo, poi la scelta della persona.
let pick = null; try { pick = localStorage.lang; } catch {}
if (!pick && !it && location.pathname === '/' && /^it\b/i.test(navigator.language)) location.replace('/it/' + location.search + location.hash);
$('.lang').addEventListener('click', e => { try { localStorage.lang = e.currentTarget.dataset.lang; } catch {} });

// Niente copia, incolla o tasto destro. Fa eccezione il comando di Homebrew, che va copiato.
['copy', 'cut', 'paste', 'contextmenu', 'dragstart'].forEach(n => document.addEventListener(n, e => {
  const t = e.target.nodeType === 1 ? e.target : e.target.parentElement;
  if (!t?.closest('.brew')) e.preventDefault();
}));

// Misure della pagina: si prendono quando cambia qualcosa, mai mentre si scorre.
const cards = $$('main > section'), root = document.documentElement, clamp = v => Math.max(0, Math.min(1, v));
const board = $('.window'), above = $('.tabs'), tops = [], tall = [];
let view = 0, page = 1, tabsEnd = 0;
function measure() {
  view = innerHeight; let y = 0;
  cards.forEach((s, i) => { tall[i] = s.offsetHeight; tops[i] = y; y += tall[i]; });
  page = Math.max(1, root.scrollHeight - view); tabsEnd = tops[1] + above.offsetTop + above.offsetHeight;
}
// Sezioni impilate: più una carta copre la precedente, più questa arretra e si scurisce.
// Cambiano solo trasformazione e opacità, che la scheda grafica gestisce senza ridisegnare.
const shades = [], cover = [];
function stack(y) {
  if (calm) return;
  cards.forEach((s, i) => {
    const c = i + 1 < cards.length ? Math.round(clamp(1 - (tops[i + 1] - y) / view) * 1000) / 1000 : 0;
    s.classList.toggle('rest', c === 1 || tops[i] > y + view * 1.1);
    if (cover[i] === c) return;
    cover[i] = c;
    s.style.transform = c ? `scale(${1 - .09 * c})` : '';
    s.style.opacity = c === 1 ? 0 : '';
    shades[i].style.opacity = c < .85 ? .62 * c : .527 + (c - .85) / .15 * .473;
  });
  tilt(y);
}
// La finestra dell'app si raddrizza man mano che sale, con un po' di inerzia.
let lean = null, goal = 1, leaning = false;
function tilt(y) {
  goal = 1 - clamp((view - tabsEnd + y) / (view * .62));
  if (leaning || lean === goal) return; leaning = true; board.style.willChange = 'transform';
  const step = () => {
    lean = lean === null || Math.abs(goal - lean) < .003 ? goal : lean + (goal - lean) * .16;
    board.style.transform = lean ? `perspective(1300px) rotateX(${lean * 30}deg) scale(${1 - lean * .14})` : '';
    if (lean !== goal) requestAnimationFrame(step); else { leaning = false; if (!lean) board.style.willChange = ''; }
  };
  step();
}
if (!calm) {
  root.classList.add('flow'); board.style.transformOrigin = '50% 0';
  cards.forEach((s, i) => { shades[i] = el('i', 'shade'); s.append(shades[i]); });
  // Con la tastiera si può tornare su una carta coperta: la riporto in vista.
  $('main').addEventListener('focusin', e => {
    const i = cards.findIndex(s => s.contains(e.target));
    if (i < 0 || !(cover[i] > .02) || !e.target.matches(':focus-visible')) return;
    scrollTo({ top: tops[i] + (e.target.getBoundingClientRect().top - cards[i].getBoundingClientRect().top) / (1 - .09 * cover[i]) - view / 2, behavior: 'instant' });
  });
}

// Barra flottante: si stringe scorrendo, indica la sezione e quanto manca alla fine.
const nav = $('.nav'), links = $$('nav a', nav), glide = $('.glide'), ring = $('#ring');
const parts = cards.map(s => links.find(a => a.hash === '#' + s.dataset.id));
let current = null, asked = false, turned = 1, wide = innerWidth;
const slide = a => {
  if (a) { if (!+glide.style.opacity) { glide.classList.add('still'); } glide.style.width = a.offsetWidth + 'px'; glide.style.transform = `translateX(${a.offsetLeft}px)`; glide.offsetWidth; glide.classList.remove('still'); }
  glide.style.opacity = a && a.offsetWidth ? 1 : 0;
};
// La larghezza finale si misura a parte, così il passaggio tra le due forme è continuo.
function shape(change) {
  const was = nav.className, before = nav.offsetWidth;
  nav.classList.add('still'); change(); nav.style.width = 'max-content';
  const width = nav.classList.contains('top') ? '' : Math.min(nav.offsetWidth, innerWidth - 24) + 'px', now = nav.className.replace(/ ?still/, '');
  nav.className = was + ' still'; nav.style.width = before + 'px'; nav.offsetWidth;
  nav.className = now; nav.style.width = width; slide(current);
}
function read() {
  asked = false;
  const y = Math.max(0, scrollY), top = nav.classList.contains('top') ? y < 60 : y < 20;
  stack(y);
  const turn = 1 - Math.round(clamp(y / page) * 200) / 200; if (turn !== turned) ring.style.strokeDashoffset = turned = turn;
  const here = parts[tops.findLastIndex(t => t - y < view * .4)] || null;
  if (top === nav.classList.contains('top') && here === current) return;
  shape(() => {
    nav.classList.toggle('top', top); current = here;
    links.forEach(a => { a.classList.toggle('on', a === here); if (a === here) a.setAttribute('aria-current', 'location'); else a.removeAttribute('aria-current'); });
  });
}
const ask = () => { if (!asked) { asked = true; requestAnimationFrame(read); } };
addEventListener('scroll', ask, { passive: true });
// Sul telefono la barra degli indirizzi cambia l'altezza di continuo: la barra si rimisura solo se cambia la larghezza.
addEventListener('resize', () => { measure(); if (innerWidth !== wide) { wide = innerWidth; shape(() => {}); } ask(); });
const sizes = new ResizeObserver(() => {
  measure();
  if (!calm) cards.forEach((s, i) => { if (i + 1 < cards.length && s.tall !== tall[i]) s.style.top = `min(0px, 100svh - ${s.tall = tall[i]}px)`; });
  ask();
});
cards.forEach(s => sizes.observe(s));
links.forEach(a => { a.onpointerenter = () => slide(a); a.onfocus = () => slide(a); a.onblur = () => slide(current); });
$('nav', nav).onpointerleave = () => slide(current);
measure(); read();

// Fumetti sullo sfondo.
if (!calm) for (let i = 0, n = innerWidth < 760 ? 5 : 11; i < n; i++) {
  const b = el('i'), w = 34 + Math.random() * 90;
  Object.assign(b.style, { width: w + 'px', height: w * .64 + 'px', left: i * 104 / n + '%', animationDuration: 16 + Math.random() * 20 + 's', animationDelay: -Math.random() * 30 + 's' });
  $('.float').append(b);
}

// Dal telefono al Mac: si trascina, si tocca o si usa la tastiera.
const MSG = [L('Happy birthday, love!', 'Buon compleanno, amore!'), 'photo', L('See you at eight?', 'Ci vediamo alle otto?'), 'voice', L('We got the house!!', 'La casa è nostra!!')];
const stage = $('#stage'), from = $('#from'), to = $('#to'), mac = $('#mac'), hint = $('#hint'), count = $('#count');
let saved = 0;
const bubble = (m, tag, i) => {
  const e = el(tag, 'msg' + (m === 'photo' ? ' photo' : '') + (i % 2 ? ' mine' : ''));
  if (m === 'photo') e.append(el('span', 'pic'));
  else if (m === 'voice') { const w = el('span', 'wave'); [8, 15, 21, 12, 18, 9, 16, 20, 11, 6].forEach(h => { const i = el('i'); i.style.height = h + 'px'; w.append(i); }); w.append(el('b', '', '0:14')); e.append(w); }
  else e.textContent = m;
  return e;
};
const say = () => {
  count.textContent = saved === MSG.length ? L('All saved. Still on your iPhone, too.', 'Tutto salvato. E resta anche sull’iPhone.') : L(`${saved} of ${MSG.length} saved`, `${saved} di ${MSG.length} salvati`);
  $('#fill').style.transform = `scaleX(${saved / MSG.length})`;
};
const at = (e, o = stage) => { const a = e.getBoundingClientRect(), b = o.getBoundingClientRect(); return { x: a.left - b.left, y: a.top - b.top, w: a.width, h: a.height }; };
function burst() {
  if (calm) return;
  const m = at(mac);
  for (let i = 0; i < 26; i++) {
    const b = el('i', 'bit'), a = Math.PI * (1.08 + .84 * Math.random()), d = 130 + Math.random() * 210;
    b.style.background = ['#F9F871', '#E94560', '#fff', '#3F6FA8'][i % 4]; stage.append(b);
    const x = m.x + m.w / 2, y = m.y + 130, dx = Math.cos(a) * d, dy = Math.sin(a) * d;
    b.animate([{ transform: `translate(${x}px,${y}px) scale(.2)`, opacity: 1 }, { transform: `translate(${x + dx}px,${y + dy}px) rotate(${dx}deg)`, opacity: 1, offset: .55, easing: 'ease-in' }, { transform: `translate(${x + dx * 1.25}px,${y + dy + 260}px) rotate(${dx * 2}deg)`, opacity: 0 }],
      { duration: 1500 + Math.random() * 700, easing: 'cubic-bezier(.1,.7,.4,1)' }).onfinish = () => b.remove();
  }
}
function done() {
  hint.textContent = L('That’s all it takes.', 'Fatto. È tutto qui.'); burst();
  const again = el('button', '', L('Play again', 'Ricomincia')); again.id = 'again'; again.onclick = () => { setup(); $('.msg', from).focus(); }; count.append(' ', again);
}
function land(btn, slot, fly) {
  btn.classList.add('sent'); btn.classList.remove('held', 'first'); btn.setAttribute('aria-disabled', 'true');
  const a = at(btn), z = at(slot), pos = fly ? fly.pos : a;
  if (!fly) { fly = el('div', 'fly'); fly.append(slot.firstChild.cloneNode(true)); stage.append(fly); }
  const end = () => { fly.remove(); slot.classList.add('full'); saved++; say(); if (saved === MSG.length) done(); };
  if (calm) return end();
  const lift = Math.min(90, 24 + Math.abs(z.x - pos.x) / 4);
  fly.animate([{ transform: `translate(${pos.x}px,${pos.y}px)` }, { transform: `translate(${(pos.x + z.x) / 2}px,${Math.min(pos.y, z.y) - lift}px) rotate(7deg) scale(1.08)`, offset: .5 }, { transform: `translate(${z.x}px,${z.y}px)` }],
    { duration: fly.near ? 260 : 620, easing: 'cubic-bezier(.45,.05,.4,1)' }).onfinish = end;
}
function setup() {
  saved = 0; from.replaceChildren(); to.replaceChildren(); $$('.fly', stage).forEach(f => f.remove());
  hint.textContent = hint.dataset.t ||= hint.textContent; say();
  MSG.forEach((m, i) => {
    const btn = bubble(m, 'button', i), slot = el('div', 'slot' + (i % 2 ? ' r' : ''));
    slot.append(bubble(m, 'div', i)); to.append(slot); from.append(btn);
    btn.setAttribute('aria-label', L('Save to the Mac: ', 'Salva sul Mac: ') + (m === 'photo' ? L('photo', 'foto') : m === 'voice' ? L('voice message', 'messaggio vocale') : m));
    if (!i) btn.classList.add('first');
    let drag = null, moved = false;
    // La presa si misura rispetto alla scena, così regge anche se la pagina scorre.
    const track = e => {
      const s = stage.getBoundingClientRect(), x = e.clientX - s.left, y = e.clientY - s.top;
      drag.fly.pos = { x: x - drag.gx, y: y - drag.gy };
      drag.fly.style.transform = `translate(${drag.fly.pos.x}px,${drag.fly.pos.y}px) rotate(${Math.max(-9, Math.min(9, (x - drag.sx) / 22))}deg) scale(1.06)`;
      // Vale se sul Mac c'è il puntatore oppure il centro del fumetto.
      const m = at(mac), on = (px, py) => px > m.x && px < m.x + m.w && py > m.y && py < m.y + m.h + 30;
      drag.over = on(x, y) || on(drag.fly.pos.x + drag.w / 2, drag.fly.pos.y + drag.h / 2);
      mac.classList.toggle('over', drag.over);
    };
    const leave = () => { drag = null; removeEventListener('pointermove', move); removeEventListener('pointerup', drop); removeEventListener('pointercancel', drop); };
    // Col dito: verso il Mac si trascina, altrimenti la pagina scorre come sempre.
    const pulls = p => { const x = p.clientX - drag.cx, y = p.clientY - drag.cy; return Math.abs(x) > Math.abs(y) || (innerWidth <= 560 && y > 0); };
    const move = e => {
      if (!drag || e.pointerId !== drag.id) return;
      if (!drag.fly) {
        if (Math.hypot(e.clientX - drag.cx, e.clientY - drag.cy) < (e.pointerType === 'touch' ? 2 : 6)) return;
        if (e.pointerType === 'touch' && !pulls(e)) return leave();
        moved = true; drag.fly = el('div', 'fly'); drag.fly.append(slot.firstChild.cloneNode(true)); stage.append(drag.fly); btn.classList.add('held'); $('.first', from)?.classList.remove('first');
      }
      track(e);
    };
    const drop = e => {
      if (!drag || e.pointerId !== drag.id) return;
      if (e.type === 'pointerup' && drag.fly) track(e);
      const d = drag; drag = null; mac.classList.remove('over');
      leave(); setTimeout(() => moved = false);
      if (!d.fly) return;
      if (d.over) { d.fly.near = true; land(btn, slot, d.fly); }
      else d.fly.animate([{ transform: d.fly.style.transform }, { transform: `translate(${d.px}px,${d.py}px)` }], { duration: calm ? 0 : 380, easing: 'cubic-bezier(.3,1.4,.5,1)' }).onfinish = () => { d.fly.remove(); btn.classList.remove('held'); };
    };
    btn.onpointerdown = e => {
      if (drag || e.button || btn.matches('.sent,.held')) return;
      const p = at(btn), s = stage.getBoundingClientRect(), x = e.clientX - s.left, y = e.clientY - s.top, z = at(slot);
      // Il fumetto in volo ha la misura del posto che lo aspetta: resta centrato sotto il dito.
      drag = { id: e.pointerId, cx: e.clientX, cy: e.clientY, sx: x, gx: (x - p.x) / p.w * z.w, gy: (y - p.y) / p.h * z.h, w: z.w, h: z.h, px: p.x, py: p.y };
      addEventListener('pointermove', move); addEventListener('pointerup', drop); addEventListener('pointercancel', drop);
    };
    btn.addEventListener('touchmove', e => { if (e.cancelable && drag && (drag.fly || pulls(e.touches[0]))) e.preventDefault(); }, { passive: false });
    btn.ondragstart = e => e.preventDefault();
    btn.onclick = () => { if (!moved && !btn.matches('.sent,.held')) land(btn, slot); };
  });
}
setup();

// Funzioni.
const use = id => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS('http://www.w3.org/2000/svg', 'use'); u.setAttribute('href', '#i-' + id); s.append(u); return s; };
const tabs = $$('[role=tab]'), shot = $('#shot'), shots = $('#shots'), lang = it ? 'it' : 'en';
const photo = t => `/img/${t.dataset.img}-${lang}.jpg`, light = t => [800, 1200, 1600].map(w => `/img/${t.dataset.img}-${lang}-${w}.avif ${w}w`).join(', ');
tabs.forEach((t, i) => {
  const o = $('.orbs', t), orb = (id, c) => { const s = el('span', 'orb ' + c); s.append(use(id)); return s; };
  o.append(orb(t.dataset.a, 'tide')); if (t.dataset.b) o.append(el('u'), el('u'), el('u'), orb(t.dataset.b, t.dataset.k));
  t.onclick = () => show(i, true);
  t.onkeydown = e => { const d = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (d) { e.preventDefault(); const n = (i + d + tabs.length) % tabs.length; show(n, true); tabs[n].focus(); } };
});
function show(i, move) {
  tabs.forEach((t, k) => { t.setAttribute('aria-selected', k === i); t.tabIndex = k === i ? 0 : -1; });
  $('#panel').setAttribute('aria-labelledby', tabs[i].id);
  if (move) { shots.srcset = light(tabs[i]); shot.src = photo(tabs[i]); } shot.alt = L('KeepMyChats: ', 'KeepMyChats: ') + $('b', tabs[i]).textContent;
  if (move && !calm) shot.animate([{ transform: 'translateX(5%) scale(.97)', opacity: .2 }, { transform: 'none', opacity: 1 }], { duration: 420, easing: 'cubic-bezier(.2,.9,.3,1)' });
}
show(0);
// Le altre schermate si scaricano solo quando ci si avvicina, e solo nel formato che serve.
const near = new IntersectionObserver(([x]) => {
  if (!x.isIntersecting) return; near.disconnect();
  const ready = () => tabs.slice(1).forEach(t => { const i = new Image(); if (/avif/.test(shot.currentSrc)) { i.sizes = shots.sizes; i.srcset = light(t); } else i.src = photo(t); });
  if (shot.complete && shot.currentSrc) ready(); else shot.addEventListener('load', ready, { once: true });
}, { rootMargin: '300px' });
near.observe(board);

// Prezzo: si può provare quanto si vuole, resta zero.
const amount = $('#amount'), many = $('#many'), total = $('#total');
amount.oninput = () => {
  const n = Math.round(5000 ** (amount.value / 100)), text = n.toLocaleString(lang, { useGrouping: 'always' }) + (n === 1 ? ' chat' : L(' chats', ' chat'));
  many.textContent = text; amount.setAttribute('aria-valuetext', `${text}: ${total.textContent}`);
  if (!calm) total.animate([{ transform: 'none' }, { transform: `scale(1.09) rotate(${n % 2 ? 5 : -5}deg)` }, { transform: 'none' }], { duration: 320, easing: 'ease-out' });
};
amount.oninput();

// Wi-Fi.
const sw = $('#wswitch'), wt = $('#wtext'); wt.textContent = wt.dataset.on;
sw.onclick = () => { const on = sw.getAttribute('aria-checked') !== 'true'; sw.setAttribute('aria-checked', on); $('.wifi').classList.toggle('dark', !on); wt.textContent = on ? wt.dataset.on : wt.dataset.off; };

// Ricerca.
const CHAT = it ? [[0, 'Hai preso i biglietti per sabato?', '12 mar'], [1, 'Sì, due posti in terza fila', '12 mar'], [0, 'Perfetto, ci vediamo davanti al teatro alle otto', '12 mar'], [1, 'Siamo arrivati in cima prima del tramonto', '3 mag'], [0, 'Che meraviglia! La prossima volta vengo anch’io', '3 mag'], [0, 'La ricetta della nonna: 300 g di farina, 4 uova, niente fretta', '18 giu'], [1, 'La faccio domenica, promesso', '18 giu'], [0, 'Il volo atterra alle 9:40', '2 ago'], [1, 'Ti aspetto agli arrivi, porto il caffè', '2 ago'], [1, 'Abbiamo le chiavi! La casa è nostra', '21 set'], [0, 'Sto piangendo in ufficio', '21 set'], [0, 'Domenica pranzo da mamma, porta il dolce', '9 nov']]
  : [[0, 'Did you get the tickets for Saturday?', '12 Mar'], [1, 'Yes, two seats in the third row', '12 Mar'], [0, 'Perfect, see you outside the theatre at eight', '12 Mar'], [1, 'We reached the top before sunset', '3 May'], [0, 'That’s gorgeous! I’m coming next time', '3 May'], [0, 'Grandma’s recipe: 300 g flour, 4 eggs, no rushing', '18 Jun'], [1, 'Making it on Sunday, promise', '18 Jun'], [0, 'My flight lands at 9:40', '2 Aug'], [1, 'I’ll be at arrivals with coffee', '2 Aug'], [1, 'We have the keys! The house is ours', '21 Sep'], [0, 'I’m crying at my desk', '21 Sep'], [0, 'Lunch at Mum’s on Sunday, bring dessert', '9 Nov']];
const q = $('#q'), thread = $('#thread'), plain = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
const chips = (it ? ['ricetta', 'biglietti', 'domenica', 'casa'] : ['recipe', 'tickets', 'Sunday', 'house']).map(w => { const b = el('button', '', w); b.onclick = () => { q.value = q.value === w ? '' : w; find(); }; $('#chips').append(b); return b; });
function find() {
  const w = plain(q.value.trim()), hit = CHAT.filter(m => plain(m[1]).includes(w));
  chips.forEach(c => c.setAttribute('aria-pressed', plain(c.textContent) === w));
  $('#hits').textContent = !w ? L(`${CHAT.length} messages`, `${CHAT.length} messaggi`) : hit.length === 1 ? L('1 message found', '1 messaggio trovato') : hit.length ? L(`${hit.length} messages found`, `${hit.length} messaggi trovati`) : L('Nothing found. Try another word.', 'Nessun risultato. Prova un’altra parola.');
  thread.classList.toggle('all', !w);
  thread.replaceChildren(...hit.map(([me, text, day]) => {
    const p = el('p', me ? 'me' : ''), i = w ? plain(text).indexOf(w) : -1;
    if (i < 0) p.append(text); else p.append(text.slice(0, i), el('mark', '', text.slice(i, i + w.length)), text.slice(i + w.length));
    p.append(el('small', '', day)); return p;
  }));
}
q.oninput = find; find();

// Nuovo iPhone.
const steps = $$('#steps button');
steps.forEach(b => b.onclick = () => { b.setAttribute('aria-pressed', b.getAttribute('aria-pressed') !== 'true'); const n = steps.filter(s => s.getAttribute('aria-pressed') === 'true').length / steps.length; $('#walk').style.transform = `translateX(calc(${n * 100}cqw - ${n * 78}px))`; });

// Scarica. Da telefono e tablet il file non serve: si manda il link al Mac.
if (navigator.maxTouchPoints > 0 && matchMedia('(pointer: coarse)').matches) $$('[data-get]').forEach(a => {
  const label = $('span', a), text = label.textContent = L('Send it to your Mac, free', 'Mandalo al Mac, è gratis'), url = location.origin + location.pathname;
  a.setAttribute('role', 'button');
  a.onclick = async e => {
    e.preventDefault(); window.stat?.('share', { method: 'mac', content_type: 'link', item_id: 'keepmychats' });
    try { if (navigator.share) await navigator.share({ title: 'KeepMyChats', url }); else { await navigator.clipboard.writeText(url); label.textContent = L('Link copied', 'Link copiato'); setTimeout(() => label.textContent = text, 1800); } } catch {}
  };
});
$$('[data-os]').forEach(b => b.onclick = () => { $$('[data-os]').forEach(x => x.setAttribute('aria-pressed', x === b)); $$('[data-for]').forEach(o => o.hidden = o.dataset.for !== b.dataset.os); });
if (!/Mac/.test(navigator.platform) || navigator.maxTouchPoints > 1) $('#away').hidden = false;
$$('[data-copy]').forEach(b => b.onclick = async () => { const t = b.textContent; if (/^brew/.test(b.dataset.copy)) window.stat?.('copy_homebrew'); try { await navigator.clipboard.writeText(b.dataset.copy); b.textContent = L('Copied', 'Copiato'); } catch { b.textContent = L('Select and copy it', 'Selezionalo e copialo'); } setTimeout(() => b.textContent = t, 1800); });

// Entrate: ogni cosa arriva quando la si raggiunge, una volta sola.
if (!calm) {
  const spring = 'cubic-bezier(.2,1.25,.35,1)', soft = 'cubic-bezier(.16,1,.3,1)', enter = new Map();
  const add = (sel, frames, options = {}) => $$(sel).forEach(e => { if (e.getBoundingClientRect().top < innerHeight) return; enter.set(e, [frames, options]); e.style.opacity = 0; watch.observe(e); });
  const watch = new IntersectionObserver(list => {
    list.filter(x => x.isIntersecting).forEach(({ target: e }, i) => {
      watch.unobserve(e); e.style.opacity = '';
      const [frames, o] = enter.get(e), run = (t, f, n, ms, easing) => t.animate([f, { opacity: 1, transform: 'none', ...o.to }], { duration: ms, delay: n, easing, fill: 'backwards' });
      if (o.each) [...e.querySelectorAll(o.each)].forEach((t, k) => run(t, frames, k * (o.gap || 60), o.ms || 800, o.ease || soft));
      else run(e, frames, i * 80, o.ms || 850, o.ease || spring);
    });
  }, { threshold: .12, rootMargin: '0px 0px -7% 0px' });
  // I titoli salgono parola per parola.
  $$('main h2').forEach(h => h.replaceChildren(...h.textContent.trim().split(/\s+/).flatMap((word, i) => {
    const w = el('span', 'w'); w.append(el('span', '', word)); return i ? [' ', w] : [w];
  })));
  add('main h2', { transform: 'translateY(115%) rotate(9deg)' }, { each: '.w>span', gap: 75, ms: 950 });
  const rise = { opacity: 0, transform: 'translateY(70px) scale(.94)' };
  add('.tabs button', rise); add('#steps li', { opacity: 0, transform: 'translateY(90px) rotate(5deg)' });
  add('.wifi p, .switch, .price>div:first-child>:not(h2), .find>div:first-child>:not(h2), .move>.fine, .get>div:first-child>:not(h2)', { opacity: 0, transform: 'translateY(38px)' }, { ease: soft });
  add('.bill', { opacity: 0, transform: 'translateY(110px) rotate(-5deg)' });
  add('.wire', { opacity: 0, transform: 'translateX(120px)' }); add('.gate', { opacity: 0, transform: 'translateY(90px) rotate(4deg)' });
  add('.thread', { opacity: 0, transform: 'translateY(40px) scale(.5)' }, { each: '#thread p', gap: 90, ms: 620, ease: spring });
  add('.trip', { clipPath: 'inset(-30px 100% -30px -10px)' }, { to: { clipPath: 'inset(-30px -10px -30px -10px)' }, ms: 1500, ease: soft });
  add('.faq details', { opacity: 0, transform: 'translateX(70px)' }, { ease: soft });
}
}
