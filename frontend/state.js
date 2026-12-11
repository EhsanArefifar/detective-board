export function createState(cs) {
  const s = { case: cs, session: 0, roundLabel: '', suspects: {}, evidence: {}, notes: {}, memoryFiles: {}, memoryDiff: { added: [], updated: [], removed: [] }, strings: [], verdicts: {}, prime: null, prevPrime: null, contextChars: 0, memCount: 0 };
  cs.suspects.forEach(x => s.suspects[x.id] = { suspicion: 0, status: 'active', reason: '' });
  cs.evidence.forEach(x => s.evidence[x.id] = { shown: false, reliability: null, effect: null, suspect: null, flagged: null });
  return s;
}
const KIND_BY_DIR = { suspects: 'suspect', evidence: 'evidence' };
export function kindOfPath(p) {
  const m = p.match(/\/(suspects|evidence)\/([^/]+)\.md$/);
  if (m) return { kind: KIND_BY_DIR[m[1]], id: m[2] };
  if (/theory/.test(p)) return { kind: 'theory', id: null };
  if (/timeline/.test(p)) return { kind: 'timeline', id: null };
  return { kind: 'other', id: null };
}
export function reduce(s, ev) {
  const d = ev.data || {}, ch = {};
  switch (ev.type) {
    case 'session.start': s.session = ev.session; s.roundLabel = d.round_label || ''; s.contextChars = 0; break;
    case 'doc.loaded': ch.ids = (d.evidence_ids || []).filter(id => s.evidence[id]); ch.ids.forEach(id => s.evidence[id].shown = true); break;
    case 'agent.text': s.contextChars += (d.text || '').length; break;
    case 'memory.write': {
      const ent = d.entity || kindOfPath(d.path || ''), op = d.op;
      const old = s.notes[d.path];
      if (op === 'delete') delete s.notes[d.path];
      else { const n = { id: d.path, entity: ent, text: d.preview || '', fields: d.fields || {}, history: old ? [...old.history, old.text] : [] }; s.notes[d.path] = n; }
      const f = d.fields || {};
      if (ent.kind === 'suspect' && s.suspects[ent.id]) { if (f.suspicion != null) s.suspects[ent.id].suspicion = f.suspicion; if (f.status) s.suspects[ent.id].status = f.status; }
      if (ent.kind === 'evidence' && s.evidence[ent.id] && f.reliability) s.evidence[ent.id].reliability = f.reliability;
      if (op === 'create') s.memCount++; if (op === 'delete') s.memCount = Math.max(0, s.memCount - 1);
      ch.entity = ent; break;
    }
    case 'verdict': {
      ch.newlyCleared = []; ch.newlyFlagged = [];
      (d.suspects || []).forEach(x => { const c = s.suspects[x.id]; if (!c) return; if (x.status === 'cleared' && c.status !== 'cleared') ch.newlyCleared.push(x.id); Object.assign(c, { suspicion: x.suspicion, status: x.status, reason: x.reason || '' }); });
      const flags = {}; (d.flags || []).forEach(f => flags[f.evidence] = f.reason);
      s.strings = [];
      (d.evidence || []).forEach(x => {
        const e = s.evidence[x.id]; if (!e) return;
        const sus = s.suspects[x.suspect] ? x.suspect : null;
        const flagged = x.reliability === 'flagged' || flags[x.id] != null;
        if (flagged && !e.flagged) ch.newlyFlagged.push({ id: x.id, reason: flags[x.id] || 'Flagged as unreliable' });
        Object.assign(e, { reliability: x.reliability, effect: x.effect, suspect: sus, flagged: flagged ? (flags[x.id] || true) : null, shown: true });
        if (!flagged && sus) { const kind = { implicates: 'implicates', clears: 'clears', contradicts: 'contradicts' }[x.effect]; if (kind) s.strings.push({ evidence: x.id, suspect: sus, kind }); }
      });
      s.verdicts[ev.session] = d; s.prevPrime = s.prime; s.prime = d.prime_suspect;
      ch.primeChanged = s.prime !== s.prevPrime; break;
    }
    case 'memory.snapshot': s.memoryFiles = {}; (d.files || []).forEach(f => s.memoryFiles[f.path] = f.content); s.memoryDiff = Object.assign({ added: [], updated: [], removed: [] }, d.diff || {}); s.memCount = (d.files || []).length; break;
  }
  return ch;
}
