export class FixtureSource {
  constructor(onEvent, speed = 1.5) { this.onEvent = onEvent; this.speed = speed; this.ev = []; this.i = 0; this.paused = false; this.timer = null; }
  async load() { const t = await (await fetch('/fixtures/demo.jsonl')).text(); this.ev = t.split('\n').filter(l => l.trim()).map(l => JSON.parse(l)); }
  prefill(n) { return this.ev.filter(e => e.session < n); }
  async start(n = 1) { if (!this.ev.length) await this.load(); this.restartFrom(n); }
  restartFrom(n) { clearTimeout(this.timer); this.i = this.ev.findIndex(e => e.session >= n); if (this.i < 0) this.i = this.ev.length; this.paused = false; this.step(); }
  step() {
    clearTimeout(this.timer);
    if (this.paused || this.i >= this.ev.length) return;
    const e = this.ev[this.i++];
    try { this.onEvent(e); } catch (err) { console.error('event failed', e, err); }
    const nx = this.ev[this.i]; if (!nx) return;
    const dt = nx.session !== e.session ? 1500 : Math.min(Math.max(nx.t - e.t, 0), 2500) / this.speed;
    this.timer = setTimeout(() => this.step(), dt);
  }
  pause() { this.paused = true; clearTimeout(this.timer); }
  resume() { if (this.paused) { this.paused = false; this.step(); } }
  setSpeed(s) { this.speed = s; }
}
export class SseSource {
  constructor(onEvent, speed = 3, url = null) { this.onEvent = onEvent; this.speed = speed; this.paused = false; this.buf = []; this.es = null; this.url = url; }
  open(n) {
    this.close();
    const sess = [1, 2, 3].filter(x => x >= n).join(',');
    this.es = new EventSource(this.url ? this.url : `/api/replay?sessions=${sess}&speed=${this.speed}`);
    this.es.onmessage = m => { let e; try { e = JSON.parse(m.data); } catch (x) { return console.error(x); } this.paused ? this.buf.push(e) : this.dispatch(e); };
    this.es.addEventListener('done', () => this.close());
    this.es.onerror = () => { if (this.es && this.es.readyState === 2) this.close(); };
  }
  dispatch(e) { try { this.onEvent(e); } catch (err) { console.error('event failed', e, err); } }
  start(n = 1) { this.open(n); }
  restartFrom(n) { this.buf = []; this.paused = false; this.open(n); }
  prefill() { return []; }
  close() { if (this.es) this.es.close(); this.es = null; }
  pause() { this.paused = true; }
  resume() { this.paused = false; const b = this.buf; this.buf = []; b.forEach(e => this.dispatch(e)); }
  setSpeed(s) { this.speed = s; }
}
