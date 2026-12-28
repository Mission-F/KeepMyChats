'use strict';
// Statistiche: Google Analytics si carica solo dopo un sì. Senza risposta, o con un no, non parte nessuna richiesta.
{
const ID = 'G-HLFMX2DPNG', box = document.querySelector('.ask'), own = /(^|\.)keepmychats\.eu$/.test(location.hostname);
const get = () => { try { return localStorage.stats; } catch { return null; } }, set = v => { try { localStorage.stats = v; } catch {} };
const it = document.documentElement.lang === 'it';
let on = false;
window.stat = (name, data) => { if (on) gtag('event', name, data); };
window.gtag = function () { dataLayer.push(arguments); };
function start() {
  if (on || !own) return; on = true;
  window.dataLayer = window.dataLayer || [];
  gtag('consent', 'default', { ad_storage: 'denied', ad_user_data: 'denied', ad_personalization: 'denied', analytics_storage: 'granted' });
  gtag('js', new Date());
  gtag('config', ID, { allow_google_signals: false, allow_ad_personalization_signals: false, cookie_expires: 33696000 });
  const s = document.createElement('script'); s.async = true; s.src = 'https://www.googletagmanager.com/gtag/js?id=' + ID; document.head.append(s);
}
function stop() {
  document.cookie.split('; ').map(c => c.split('=')[0]).filter(n => n.startsWith('_ga')).forEach(n =>
    ['', '; domain=.keepmychats.eu', '; domain=' + location.hostname].forEach(d => document.cookie = `${n}=; path=/; max-age=0${d}`));
  if (on) location.reload();
}
document.addEventListener('click', e => { const b = e.target.closest('[data-ok]'); if (!b) return; const yes = b.dataset.ok === '1'; set(yes ? 'yes' : 'no'); box.hidden = true; told(); yes ? start() : stop(); });
const told = () => { const t = document.querySelector('.said'), v = get(); if (t) t.textContent = v === 'yes' ? (it ? 'Scelta attuale: sì.' : 'Current choice: yes.') : (it ? 'Scelta attuale: no, non contiamo nulla.' : 'Current choice: no, we count nothing.'); };
told();
document.querySelectorAll('[data-ask]').forEach(b => b.addEventListener('click', () => { box.hidden = false; box.querySelector('[data-ok="1"]').focus(); }));
// Chi nel browser chiede già di non essere seguito ha già risposto di no.
if (get() === 'yes') start(); else if (own && get() !== 'no' && !navigator.globalPrivacyControl && navigator.doNotTrack !== '1') box.hidden = false;
}
