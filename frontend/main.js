import { FixtureSource, SseSource } from './source.js';
import { createState, reduce } from './state.js';
import { Board } from './board.js';
import * as fx from './fx.js';
import * as ui from './ui.js';

const q = new URLSearchParams(location.search), mode = q.get('source') || 'fixture';
let speed = parseFloat(q.get('speed')) || (mode === 'fixture' ? 1.5 : 3);
let cs, state, board, source, ended = {}, paused = false;

function apply(ev) {
  const ch = reduce(state, ev), d = ev.data || {};
  switch (ev.type) {
    case 'session.start': ui.hideVerdict(); ui.banner(ev.session); ui.ctx(0); ui.pills(ev.session, ended); break;
    case 'doc.loaded': board.showEvidence(ch.ids || []); break;
    case 'memory.read': board.glide(board.elForPath(d.path || '')); ui.tickLine('mem', `👁 ${d.path} (read)`); break;
    case 'memory.write': board.write(d, ev.session); ui.mem(state.memCount); ui.tickLine('mem', `✎ ${d.path} (${d.op})`); break;
    case 'agent.tool': ui.tickLine('tool', `<i class="ti ti-tool"></i> ${d.tool}: ${d.summary || ''}`); break;
    case 'agent.text': ui.tickText(d.text || ''); ui.ctx(state.contextChars); break;
    case 'verdict': {
      state.case.suspects.forEach(s => board.setSuspect(s.id, state.suspects[s.id].suspicion, state.suspects[s.id].status));
      for (const id in state.evidence) { const e = state.evidence[id]; if (e.shown && e.reliability && board.cards[id]) board.setReliability(id, e.flagged ? 'flagged' : e.reliability); }
      board.setStrings(state.strings);
      (ch.newlyCleared || []).forEach(id => board.stampSuspect(id, 'CLEARED', 'green'));
      (ch.newlyFlagged || []).forEach(f => board.flag(f.id, f.reason));
      board.setRing(state.prime);
      const sus = {}; cs.suspects.forEach(s => sus[s.id] = s);
      ui.showVerdict(d, ev.session, sus, !!(ch.primeChanged && state.prevPrime)); break;
    }
    case 'memory.snapshot': ui.setDrawer(state.memoryFiles, state.memoryDiff); ui.mem(state.memCount); break;
    case 'session.end': ended[ev.session] = true; ui.pills(ev.session, ended); break;
    case 'error': ui.toast(d.message || 'error'); break;
  }
}
function onEvent(ev) { try { apply(ev); } catch (e) { console.error('apply failed', ev, e); } }

function restart(n = 1) {
  fx.setInstant(false); gsap.globalTimeline.clear(); gsap.set('#board', { x: 0 });
  state = createState(cs); board.reset(); ui.resetUI(); ended = {}; ui.setSpeedUI(speed); fx.setSpeed(speed);
  const pre = source.prefill(n); if (pre.length) { fx.setInstant(true); pre.forEach(e => { onEvent(e); }); fx.setInstant(false); }
  ui.pills(n, ended); source.restartFrom(n);
}
function setSpeed(s) { speed = Math.max(.25, Math.min(8, s)); fx.setSpeed(speed); ui.setSpeedUI(speed); source.setSpeed(speed); ui.speedTag(speed); }

(async () => {
  cs = await (await fetch('/case/case.json')).json(); state = createState(cs);
  board = new Board(document.getElementById('layer'), document.getElementById('overlay'), cs); ui.initUI(cs); fx.setSpeed(speed); ui.setSpeedUI(speed);
  source = mode === 'fixture' ? new FixtureSource(onEvent, speed) : new SseSource(onEvent, speed, mode === 'live' ? `/api/live?session=${q.get('session') || 1}` : null);
  await source.start(1);
})().catch(e => console.error(e));

addEventListener('keydown', e => {
  if (!source) return; const k = e.key;
  if (k === ' ') { e.preventDefault(); paused = !paused; paused ? source.pause() : source.resume(); }
  else if ('123'.includes(k) && k) restart(+k);
  else if (k === '+' || k === '=') setSpeed(speed * 1.25);
  else if (k === '-') setSpeed(speed / 1.25);
  else if (k === 'm' || k === 'M') ui.toggleDrawer();
  else if (k === 'r' || k === 'R') restart(1);
  else if (k === 'f' || k === 'F') document.documentElement.requestFullscreen?.();
});
