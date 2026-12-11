import * as fx from './fx.js';
const $ = s => document.querySelector(s);
let topZ = 10; const front = el => { if (typeof el === 'string') el = $(el); el.style.zIndex = ++topZ; };
let tickEl, textNode, cs;
export function initUI(c) {
  cs = c; tickEl = $('#tickline'); newText();
  const full = `CASE ${c.id}`, t = ' · ' + c.title.toUpperCase(); let i = 0;
  const iv = setInterval(() => { i++; $('#caseid').textContent = full.slice(0, i); if (i >= full.length) { clearInterval(iv); let j = 0; const iv2 = setInterval(() => { j++; $('#casetitle').textContent = t.slice(0, j); if (j >= t.length) clearInterval(iv2); }, 40); } }, 40);
  $('#pills').innerHTML = [1, 2, 3].map(n => `<div class="pill" data-s="${n}">S${n} · ${c.rounds[n].label}</div>`).join('');
  $('#drawerhead').textContent = '/mnt/memory · 0 files · this is the agent\'s real memory store';
}
export function resetUI() { $('#ctxfill').style.width = 0; $('#memcount').textContent = 0; document.querySelectorAll('.pill').forEach(p => p.className = 'pill'); tickEl.innerHTML = ''; newText(); hideVerdict(true); $('#banner').style.display = 'none'; }
function newText() { textNode = document.createElement('span'); tickEl.appendChild(textNode); while (tickEl.children.length > 30) tickEl.firstChild.remove(); }
export function tickText(t) { if (fx.isInstant()) return; textNode.textContent = (textNode.textContent + t).slice(-400); }
export function tickLine(cls, html) { if (fx.isInstant()) return; const s = document.createElement('span'); s.className = cls; s.innerHTML = html; tickEl.appendChild(s); newText(); }
export function ctx(chars) { $('#ctxfill').style.width = Math.min(100, chars / 25) + '%'; }
export function mem(n) { const el = $('#memcount'); if (+el.textContent !== n) { el.textContent = n; if (!fx.isInstant()) gsap.fromTo('#memwrap', { scale: 1.4 }, { scale: 1, duration: .4 }); } }
export function pills(session, ended) { document.querySelectorAll('.pill').forEach(p => { const n = +p.dataset.s; p.className = 'pill' + (n === session && !ended[n] ? ' active' : '') + (ended[n] ? ' done' : ''); }); }
export function speedTag(s) { const e = $('#speedtag'); e.textContent = s.toFixed(2).replace(/\.?0+$/, '') + '×'; gsap.fromTo(e, { opacity: 1 }, { opacity: 0, delay: 1.2, duration: .5 }); }
let bannerTL;
export function banner(n) {
  if (fx.isInstant()) return; const el = $('#banner'), txt = n === 1 ? 'SESSION 1 — empty memory' : `SESSION ${n} — new context window · same memory`;
  bannerTL && bannerTL.kill(); front(el); el.style.display = 'flex'; el.textContent = ''; gsap.set(el, { clipPath: 'inset(0 0 0 0)' }); let i = 0;
  const o = { v: 0 }; bannerTL = gsap.timeline().to(o, { v: txt.length, duration: Math.max(txt.length * .03 / 1, .3) / Math.max(1, 1), ease: 'none', onUpdate: () => el.textContent = txt.slice(0, Math.round(o.v)) })
    .to({}, { duration: Math.max(1600 / fxSpeed, 700) / 1000 }).to(el, { clipPath: 'inset(0 0 0 100%)', duration: .4, onComplete: () => el.style.display = 'none' });
}
let fxSpeed = 1; export const setSpeedUI = s => fxSpeed = s;
export function hideVerdict(now) { const v = $('#verdict'); gsap.to(v, { x: '130%', duration: now ? 0.001 : .5 }); }
export function showVerdict(v, session, sus, changedMind) {
  const el = $('#verdict'), s = sus[v.prime_suspect] || { name: v.prime_suspect, color: '#888' }, ini = (s.name || '?').replace(/Dr\. /, '').split(' ').map(w => w[0]).join('');
  el.querySelectorAll('.stamp').forEach(x => x.remove());
  el.innerHTML = `<h2>VERDICT · SESSION ${session}</h2><div class="vtop"><div class="vface"><div style="background:${s.color}">${ini}</div><small>${s.name}</small></div><div class="vconf">0</div></div><div class="vsum">${v.summary || ''}</div><ul>${(v.changed || []).map(c => `<li>→ ${c}</li>`).join('')}${(v.flags || []).map(f => `<li class="f">⚑ ${f.evidence}: ${f.reason}</li>`).join('')}</ul>`;
  front(el); gsap.to(el, { x: 0, duration: fx.d(500), ease: 'power3.out' });
  const o = { v: 0 }, n = el.querySelector('.vconf'); gsap.to(o, { v: v.confidence || 0, duration: fx.d(1000), onUpdate: () => n.textContent = Math.round(o.v) + '%' });
  if (changedMind) setTimeout(() => fx.stamp(el, 'CHANGED MY MIND', 'red', true), fx.isInstant() ? 0 : 700 / fxSpeed);
}
export function toast(msg) { const t = $('#toast'); t.textContent = msg; front(t); t.style.display = 'block'; setTimeout(() => t.style.display = 'none', 4000); }
let open = false, files = {}, diff = {};
const norm = p => p.replace(/^\/mnt\/memory/, '');
export function setDrawer(f, d) { files = f; diff = d; $('#drawerhead').textContent = `/mnt/memory · ${Object.keys(f).length} files · this is the agent's real memory store`; render(); }
export function toggleDrawer() { open = !open; if (open) front('#drawer'); gsap.to('#drawer', { x: open ? 0 : '105%', duration: .4, ease: 'power2.out' }); }
function render() {
  const tree = $('#tree'), has = (arr, p) => (arr || []).some(x => norm(x) === norm(p)), groups = {};
  Object.keys(files).sort().forEach(p => { const dir = norm(p).split('/').slice(0, -1).join('/') || '/'; (groups[dir] ||= []).push(p); });
  (diff.removed || []).forEach(p => { const dir = norm(p).split('/').slice(0, -1).join('/') || '/'; (groups[dir] ||= []).push('\0' + p); });
  tree.innerHTML = '';
  Object.keys(groups).sort().forEach(dir => {
    const h = document.createElement('div'); h.className = 'dir'; h.textContent = dir; tree.appendChild(h);
    groups[dir].forEach(p => { const rem = p[0] === '\0', path = rem ? p.slice(1) : p, f = document.createElement('div'); f.className = 'file ' + (rem ? 'removed' : has(diff.added, path) ? 'added' : has(diff.updated, path) ? 'updated' : ''); f.textContent = norm(path).split('/').pop();
      if (!rem) f.onclick = () => { tree.querySelectorAll('.sel').forEach(x => x.classList.remove('sel')); f.classList.add('sel'); $('#filebody').textContent = files[path]; }; tree.appendChild(f); });
  });
}
