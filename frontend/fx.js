let speed = 1, instant = false;
export const setSpeed = s => speed = s;
export const setInstant = b => instant = b;
export const isInstant = () => instant;
export const d = ms => instant ? 0.001 : Math.max(ms / speed, 120) / 1000;
export function shakeScreen(px = 6) { if (instant) return; gsap.fromTo('#board', { x: 0 }, { keyframes: { x: [-px, px, -px / 2, px / 2, 0] }, duration: d(150), ease: 'none' }); }
export function pin(el) { gsap.from(el, { scale: 1.6, y: -40, opacity: 0, duration: d(350), ease: 'back.out(2)', onComplete: () => shakeScreen(2) }); }
export function fly(el, delay) { gsap.from(el, { y: -120, scale: 1.4, opacity: 0, rotation: '+=14', duration: d(450), delay, ease: 'back.out(1.5)' }); }
export function strike(el) {
  const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg'); svg.setAttribute('class', 'x'); svg.setAttribute('viewBox', '0 0 100 100'); svg.setAttribute('preserveAspectRatio', 'none');
  const mk = (a, b, c, e) => { const l = document.createElementNS(ns, 'line'); l.setAttribute('x1', a); l.setAttribute('y1', b); l.setAttribute('x2', c); l.setAttribute('y2', e); l.setAttribute('pathLength', 1); l.style.strokeDasharray = 1; l.style.strokeDashoffset = 1; svg.appendChild(l); return l; };
  const l1 = mk(5, 10, 95, 90), l2 = mk(95, 12, 8, 88); el.appendChild(svg);
  gsap.to(l1, { strokeDashoffset: 0, duration: d(250) }); gsap.to(l2, { strokeDashoffset: 0, duration: d(250), delay: d(250) });
  gsap.to(el, { opacity: .35, filter: 'grayscale(1)', duration: d(300), delay: d(520) });
}
export function tear(el, done) { gsap.to(el, { rotation: 25, y: 120, opacity: 0, duration: d(500), ease: 'power1.in', onComplete: () => { el.remove(); done && done(); } }); }
export function stamp(parent, text, color = 'red', big = false) {
  const s = document.createElement('div'); s.className = 'stamp ' + (color === 'green' ? 'green ' : '') + (big ? 'big' : ''); s.textContent = text; parent.appendChild(s);
  gsap.fromTo(s, { scale: 3, opacity: 0, rotation: -25 }, { scale: 1, opacity: .9, rotation: -12, duration: d(220), ease: 'power4.in', onComplete: () => shakeScreen(5) }); return s;
}
export function shake(el) {
  gsap.to(el, { keyframes: { x: [-8, 8, -8, 8, -8, 8, 0] }, duration: d(400), ease: 'none' });
  gsap.fromTo(el, { boxShadow: '0 0 0 3px #E63946,0 0 4px #E63946' }, { boxShadow: '0 0 0 3px #E63946,0 0 24px #E63946', duration: d(130), repeat: 5, yoyo: true });
}
export function draw(path, solid) {
  if (solid) { const L = path.getTotalLength(); path.style.strokeDasharray = L; path.style.strokeDashoffset = L; gsap.to(path, { strokeDashoffset: 0, duration: d(600), ease: 'power1.inOut', onComplete: () => { path.style.strokeDasharray = ''; path.style.strokeDashoffset = ''; } }); }
  else gsap.from(path, { opacity: 0, duration: d(600) });
}
export function snap(path) { gsap.to(path, { keyframes: { y: [-5, 5, -3, 0] }, duration: d(150), ease: 'none' }); gsap.to(path, { opacity: 0, duration: d(150), delay: d(150), onComplete: () => path.remove() }); }
export function tween(obj, to, ms, onUpdate) { gsap.to(obj, { v: to, duration: d(ms), onUpdate: () => onUpdate(obj.v), ease: 'power1.out' }); }
