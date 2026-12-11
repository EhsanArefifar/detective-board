import * as fx from './fx.js';
import { kindOfPath } from './state.js';
const NS = 'http://www.w3.org/2000/svg';
const ICON = { cctv: 'ti-video', forensic: 'ti-flask', witness: 'ti-user-question', document: 'ti-file-text', physical: 'ti-fingerprint' };
const NOTE_COL = { suspect: '#FFE66D', evidence: '#9BF6FF', theory: '#FFADAD', timeline: '#CAFFBF', other: '#BDB2FF' };
const lerp = (a, b, t) => a + (b - a) * t;
function heat(v) {
  const c = [[42, 157, 143], [244, 162, 97], [230, 57, 70]], t = Math.max(0, Math.min(1, v / 100)) * 2, i = Math.min(1, Math.floor(t)), f = t - i;
  return `rgb(${[0, 1, 2].map(k => Math.round(lerp(c[i][k], c[i + 1][k], f))).join(',')})`;
}
const rnd = (a, b) => a + Math.random() * (b - a);
export class Board {
  constructor(el, svg, cs) { this.el = el; this.svg = svg; this.case = cs; this.sus = {}; cs.suspects.forEach(s => this.sus[s.id] = s); this.evDef = {}; cs.evidence.forEach(e => this.evDef[e.id] = e); this.build(); addEventListener('resize', () => this.layout()); }
  build() {
    this.pol = {}; this.cards = {}; this.slots = {}; this.stacks = {}; this.strings = []; this.ring = null; this.ringId = null; this.z = 10; this.cluster = {}; this.ringSeed = Array.from({ length: 12 }, () => [rnd(-.07, .07), rnd(-.09, .09)]);
    this.el.querySelectorAll('.polaroid,.evcard,.note,#cursor').forEach(n => n.remove()); this.svg.innerHTML = '';
    this.case.suspects.forEach(s => {
      const p = document.createElement('div'); p.className = 'polaroid'; const ini = s.name.replace(/Dr\. /, '').split(' ').map(w => w[0]).join('');
      p.innerHTML = `<div class="tape" style="background:${s.color}"></div><div class="pin"></div><div class="portrait" style="background:${s.color}33"><svg viewBox="0 0 100 100"><circle cx="50" cy="38" r="20" fill="${s.color}"/><path d="M12 100c0-26 16-38 38-38s38 12 38 38z" fill="${s.color}"/></svg><span>${ini}</span></div><div class="pname">${s.name}</div><div class="prole">${s.role}</div><div class="smeter"><div class="bar"><i></i></div><b>0</b></div>`;
      p.style.transform = `rotate(${rnd(-3, 3)}deg)`; gsap.set(p, { rotation: rnd(-3, 3) }); this.el.appendChild(p); this.pol[s.id] = { el: p, v: { v: 0 }, shown: 0 };
    });
    const c = document.createElementNS(NS, 'svg'); c.id = 'cursor'; c.setAttribute('viewBox', '0 0 56 56'); c.innerHTML = '<g class="lens"><circle cx="22" cy="22" r="14" fill="rgba(255,255,255,.25)" stroke="#222" stroke-width="4"/><line x1="32" y1="32" x2="50" y2="50" stroke="#5a3a1c" stroke-width="7" stroke-linecap="round"/></g>';
    this.el.appendChild(c); this.cursor = c; gsap.set(c, { x: 200, y: 200, opacity: 0 });
    this.drift = gsap.to(c.querySelector('.lens'), { x: 12, y: 8, duration: 2.2, yoyo: true, repeat: -1, ease: 'sine.inOut' });
    this.layout();
  }
  reset() { this.build(); }
  size() { return { W: this.el.clientWidth, H: this.el.clientHeight }; }
  polC(id) { const { W, H } = this.size(), s = this.sus[id]; return { x: s.pos.x / 100 * W, y: s.pos.y / 100 * H }; }
  cardC(id) {
    const c = this.cards[id]; if (!c) return null; const { W, H } = this.size(); let x, y;
    if (c.anchor) { const p = this.polC(c.anchor), a = (-90 + c.sign * Math.ceil(c.idx / 2) * 55 + (c.idx === 0 ? 0 : 0)) * Math.PI / 180, r = c.idx > 5 ? 270 : 215; x = p.x + Math.cos(a) * r * 1.05; y = p.y + Math.sin(a) * r * .85 + (c.idx === 0 ? 0 : 0); }
    else { x = W / 2 + (c.idx % 3 - 1) * 185; y = H * .45 + Math.floor(c.idx / 3) * 95; }
    return { x: Math.max(95, Math.min(W - 95, x)), y: Math.max(60, Math.min(H - 60, y)) };
  }
  anchorPt(key) {
    const { W, H } = this.size(), [k, id] = key.split(':');
    if (k === 'suspect') { const p = this.polC(id); return { x: p.x + 95, y: p.y - 105 }; }
    if (k === 'evidence') { const p = this.cardC(id) || { x: W / 2, y: H / 2 }; return { x: p.x + 20, y: p.y + 20 }; }
    if (k === 'theory') return { x: 14, y: 14 };
    if (k === 'timeline') return { x: 14, y: H - 140 };
    return { x: W / 2 - 75, y: H - 140 };
  }
  layout() {
    const { W, H } = this.size();
    for (const id in this.pol) { const p = this.polC(id); Object.assign(this.pol[id].el.style, { left: p.x - 90 + 'px', top: p.y - 110 + 'px' }); }
    for (const id in this.cards) { const p = this.cardC(id); Object.assign(this.cards[id].el.style, { left: p.x - 85 + 'px', top: p.y - 50 + 'px' }); }
    for (const key in this.stacks) this.stacks[key].forEach((n, i) => { const b = this.anchorPt(key); Object.assign(n.el.style, { left: Math.max(4, Math.min(W - 160, b.x + i * 18)) + 'px', top: Math.max(4, Math.min(H - 130, b.y + i * 14)) + 'px' }); });
    this.strings.forEach(s => s.el.setAttribute('d', this.sagPath(s.evidence, s.suspect)));
    if (this.ring) this.ring.setAttribute('d', this.ringPath(this.ringId));
  }
  sagPath(e, s) { const a = this.cardC(e), b = this.polC(s); if (!a) return ''; const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2 + 40; return `M${a.x},${a.y} Q${mx},${my} ${b.x},${b.y - 70}`; }
  ringPath(id) {
    const c = this.polC(id), rx = 120, ry = 145, pts = this.ringSeed.map((j, i) => { const t = i / 12 * Math.PI * 2 - 1.2; return [c.x + Math.cos(t) * rx * (1 + j[0]), c.y + Math.sin(t) * ry * (1 + j[1])]; });
    pts.push([pts[0][0] + 10, pts[0][1] + 14], [pts[1][0] + 4, pts[1][1] + 2]);
    let d = `M${pts[0][0]},${pts[0][1]}`; for (let i = 1; i < pts.length - 1; i++) d += ` Q${pts[i][0]},${pts[i][1]} ${(pts[i][0] + pts[i + 1][0]) / 2},${(pts[i][1] + pts[i + 1][1]) / 2}`; return d;
  }
  showEvidence(ids, stagger = true) {
    ids.forEach((id, i) => {
      if (this.cards[id] || !this.evDef[id]) return; const def = this.evDef[id], anchor = (def.about || []).find(a => this.sus[a]);
      const key = anchor || '_c', idx = this.cluster[key] = (this.cluster[key] ?? -1) + 1;
      const el = document.createElement('div'); el.className = 'evcard'; el.style.zIndex = ++this.z;
      el.innerHTML = `<i class="ti ${ICON[def.kind] || 'ti-file-text'} k"></i><div class="lb">${def.label}</div><span class="id">ev:${id}</span>`;
      this.el.appendChild(el); gsap.set(el, { rotation: rnd(-6, 6) });
      this.cards[id] = { el, anchor, idx, sign: idx % 2 ? 1 : -1 };
      this.layout(); fx.fly(el, stagger ? i * .08 : 0);
    });
  }
  setReliability(id, r) { const c = this.cards[id]; if (!c || !r) return; c.el.classList.remove('trusted', 'disputed', 'flagged'); c.el.classList.add(r); }
  setSuspect(id, val, status) {
    const p = this.pol[id]; if (!p) return; const bar = p.el.querySelector('.bar i'), num = p.el.querySelector('b');
    if (val != null) fx.tween(p.v, val, 800, v => { bar.style.width = v + '%'; bar.style.background = heat(v); num.textContent = Math.round(v); });
    if (status) p.el.classList.toggle('cleared', status === 'cleared');
  }
  stampSuspect(id, text, color) { const p = this.pol[id]; if (p) { p.el.querySelectorAll('.stamp').forEach(s => s.remove()); fx.stamp(p.el, text, color); } }
  setRing(id) {
    if (this.ringId === id) return;
    if (this.ring) { const old = this.ring; gsap.to(old, { opacity: 0, duration: fx.d(300), onComplete: () => old.remove() }); this.ring = null; }
    this.ringId = id; if (!id || !this.sus[id]) return;
    const p = document.createElementNS(NS, 'path'); p.setAttribute('class', 'ring'); this.svg.appendChild(p); this.ring = p; p.setAttribute('d', this.ringPath(id)); fx.draw(p, true);
    this.pol[id].el.querySelectorAll('.stamp').forEach(s => s.remove()); fx.stamp(this.pol[id].el, 'PRIME SUSPECT');
  }
  setStrings(defs) {
    const key = s => `${s.evidence}|${s.suspect}|${s.kind}`, want = new Set(defs.map(key));
    this.strings = this.strings.filter(s => { if (want.has(key(s))) return true; fx.snap(s.el); return false; });
    const have = new Set(this.strings.map(key)); let n = 0;
    defs.forEach(def => {
      if (have.has(key(def))) return; this.showEvidence([def.evidence], false); if (!this.cards[def.evidence]) return;
      const el = document.createElementNS(NS, 'path'); el.setAttribute('class', 'str-' + def.kind); el.setAttribute('d', this.sagPath(def.evidence, def.suspect)); this.svg.appendChild(el);
      this.strings.push({ ...def, el }); setTimeout(() => fx.draw(el, def.kind === 'implicates'), n++ * (fx.isInstant() ? 0 : 120 / 1.5));
    });
  }
  flag(id, reason) {
    const c = this.cards[id]; if (!c || c.flagged) return; c.flagged = true; this.setReliability(id, 'flagged'); fx.shake(c.el);
    setTimeout(() => { fx.stamp(c.el, 'FORGERY?'); this.addNote({ key: 'evidence:' + id, kind: 'theory', text: reason, path: 'flag:' + id, session: '!' }); }, fx.isInstant() ? 0 : 450);
  }
  addNote({ key, kind, text, path, session }) {
    const stack = this.stacks[key] ||= [], prev = stack.find(n => n.path === path && !n.old);
    if (prev) { prev.old = true; fx.strike(prev.el); }
    const el = document.createElement('div'); el.className = 'note'; el.style.background = NOTE_COL[kind] || '#BDB2FF'; el.style.zIndex = ++this.z;
    el.innerHTML = `${(text || '').slice(0, 90)}<span class="tag">${session === '!' ? '' : 'S' + session}</span>`; this.el.appendChild(el); gsap.set(el, { rotation: rnd(-5, 5) });
    stack.push({ path, el, old: false }); while (stack.length > 3) { const o = stack.shift(); gsap.to(o.el, { opacity: 0, duration: fx.d(300), onComplete: () => o.el.remove() }); }
    this.layout(); fx.pin(el); this.glide(el);
  }
  write(d, session) {
    const ent = d.entity || kindOfPath(d.path), key = ent.kind + ':' + (ent.id || '');
    if (ent.kind === 'evidence') this.showEvidence([ent.id], false);
    if (ent.kind === 'suspect' && !this.pol[ent.id]) return; if (ent.kind === 'evidence' && !this.cards[ent.id]) return;
    if (d.op === 'delete') { for (const k in this.stacks) this.stacks[k] = this.stacks[k].filter(n => { if (n.path === d.path) { fx.tear(n.el); return false; } return true; }); return; }
    this.addNote({ key, kind: ent.kind, text: d.preview, path: d.path, session });
    const f = d.fields || {}; if (ent.kind === 'suspect') this.setSuspect(ent.id, f.suspicion, f.status); if (ent.kind === 'evidence') this.setReliability(ent.id, f.reliability);
  }
  elForPath(path) { const k = kindOfPath(path); if (k.kind === 'suspect') return this.pol[k.id]?.el; if (k.kind === 'evidence') return this.cards[k.id]?.el; const st = this.stacks[k.kind + ':']; return st && st.length ? st[st.length - 1].el : null; }
  glide(el) {
    if (!el || fx.isInstant()) return; const b = this.el.getBoundingClientRect(), r = el.getBoundingClientRect();
    gsap.to(this.cursor, { x: r.left - b.left + r.width / 2 - 10, y: r.top - b.top + r.height / 2 - 10, opacity: 1, duration: fx.d(400), ease: 'power2.inOut' });
    gsap.fromTo(this.cursor.querySelector('circle'), { attr: { r: 14 } }, { attr: { r: 20 }, yoyo: true, repeat: 1, duration: .2 });
  }
}
