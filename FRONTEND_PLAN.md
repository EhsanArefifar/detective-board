# Frontend Plan: Case File: The Meridian Affair

**Owner:** Front. **You own:** `frontend/`. **Don't touch:** `backend/`, `case/`, `fixtures/`.
Read `MASTER_PLAN.md` §1 to §2 (story), §5 (event contract: your only input) and §10 (demo script) first.

You can build **everything** against `fixtures/demo.jsonl` (a fake recording of all 3 sessions that follows the contract). You don't need the backend until integration at T+40.

---

## 0. Goal

A full-screen, colourful, animated **detective corkboard** that turns the event stream into a story the room understands in 2 minutes:
notes get pinned → strings get drawn → the agent changes its mind (cross-outs, re-routed strings, stamps) → forged evidence gets caught → the real memory files are revealed.

Target screen: **1920×1080 projector, Chrome**. It must also look right at 1440×900.

## 1. Stack and setup (2 min)

- **No build step.** `index.html` + ES modules (`<script type="module">`) + `styles.css`.
- CDN (allowed and recommended):
  - GSAP 3 for animation: `https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.5/gsap.min.js`
  - Google Fonts: **Special Elite** (typewriter: titles, stamps, ticker), **Caveat** (handwriting: sticky notes, names), **Inter** (small UI)
  - Tabler Icons webfont for evidence-kind icons: `https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@latest/dist/tabler-icons.min.css`
- Dev server from the **repo root** (so absolute paths match the backend):
  ```bash
  python -m http.server 8080
  # open http://localhost:8080/frontend/index.html?source=fixture
  ```
- Always fetch with **absolute paths**: `/case/case.json`, `/fixtures/demo.jsonl`, `/api/...`. They work both under `http.server` and under the backend.

Files:
```
frontend/
├── index.html      shell: HUD, board, svg overlay, ticker, drawer, verdict card
├── styles.css
├── main.js         boot: read URL params, load case.json, pick source, wire keys
├── source.js       FixtureSource + SseSource → onEvent(ev)
├── state.js        reducer: applies contract events to a plain state object
├── board.js        DOM and SVG rendering of polaroids, cards, notes, strings
├── fx.js           GSAP effects: pin, strike, stamp, shake, draw string, shake screen
└── ui.js           HUD, ticker, verdict card, memory drawer, session banner
```

## 2. Input: sources (`source.js`)

Both sources call `onEvent(ev)` with one contract event at a time.

- **URL params:** `source=fixture|replay|live` (default `fixture`), `speed` (default `1.5` for fixture, `3` for replay), `session` (for live).
- **FixtureSource:** `fetch('/fixtures/demo.jsonl')` → split lines → `JSON.parse`. Play in order. Delay between consecutive events = `min(Δt, 2500) / speed` ms (Δt within a session). 1500 ms between sessions. Supports `pause()`, `resume()`, `setSpeed()`, `restartFrom(session)`.
- **SseSource:** `new EventSource('/api/replay?sessions=1,2,3&speed=' + speed)`. `onmessage` → `JSON.parse(e.data)` → `onEvent`. Listen for `done` and close. `restartFrom(n)`: close and reopen with `sessions=n..3`. Pause = buffer incoming events and stop dispatching.
- Ignore unknown `type`s and fields. Wrap the handler in `try/catch` so one bad event never kills the show (log it to the console).

## 3. State (`state.js`)

```js
state = {
  case,                       // case.json
  session: 0, roundLabel: '',
  suspects: { [id]: { suspicion: 0, status: 'active', reason: '' } },
  evidence: { [id]: { shown: false, reliability: null, effect: null, suspect: null, flagged: null } },
  notes: { [path]: { id, entity, text, fields, history: [] } },   // memory.write
  memoryFiles: {},            // path -> content, from memory.snapshot
  memoryDiff: { added: [], updated: [], removed: [] },
  strings: [],                // derived from the latest verdict
  verdicts: {},               // session -> verdict
  prime: null, prevPrime: null,
  contextChars: 0,            // resets at each session.start (see HUD)
}
```

Reducer per type (each returns what changed so `board`/`ui` can animate just that):

| type | state change → visual |
|---|---|
| `session.start` | `session`, `roundLabel`; `contextChars = 0`; clear verdict card → **session banner** (§6) |
| `doc.loaded` | mark `evidence[id].shown = true` for each id → evidence cards **fly in** one by one (80 ms stagger) |
| `memory.read` | none → **detective cursor** glides to the matching object, magnifier pulse |
| `memory.write` | `op=create`: new note. `op=update`: push the old one to history, new text. `op=delete`: remove. Apply `fields` to the suspect or evidence immediately (meters move mid-session) → pin, strike, tear (§5) |
| `agent.tool` | → ticker line (muted) |
| `agent.text` | `contextChars += text.length` → ticker streams text |
| `verdict` | overwrite suspects, evidence and flags from the verdict; recompute `strings`; `prevPrime = prime; prime = verdict.prime_suspect` → meters, rings, stamps, strings, verdict card |
| `memory.snapshot` | `memoryFiles`, `memoryDiff` → drawer badge "N files" |
| `session.end` | → HUD session pill becomes "done" (tick) |
| `error` | → toast |

**Strings from verdict:** for each `verdict.evidence` item: `effect=implicates` and not flagged → red string evidence→suspect; `effect=clears` → green dashed string; `contradicts` → amber dotted; flagged → no string. Skip items whose `suspect` is `none`/unknown.

**Mapping a `memory.write` to a board anchor:** `entity.kind=suspect` → that polaroid; `evidence` → that evidence card (if the card isn't shown yet, show it); `theory` → the "Theory" slot (top-left, a pink note); `timeline` → the "Timeline" slot (bottom-left, a green note); `other` → a scatter zone (bottom centre).

## 4. Layout (`index.html` + `styles.css`)

```
┌──────────────────────────── HUD (72px) ────────────────────────────────┐
│ CASE MER-2026-001 · THE MERIDIAN AFFAIR   [S1 ●][S2 ○][S3 ○]  ctx▮▮▯ mem 12 │
├────────────────────────────────────────────────────────┬───────────────┤
│ Theory note                                            │ Memory drawer │
│        [Hale]          [Vance]          [Marchetti]    │ (toggle M,    │
│                                                        │  slides in    │
│   evidence cards cluster round their suspect           │  from right,  │
│                                                        │  420px)       │
│ Timeline     [Reyes]               [Okafor]            │               │
├────────────────────────────────────────────────────────┴───────────────┤
│ ▸ teleprinter ticker (64px): agent text streams here, typewriter caret     │
└─────────────────────────────────────────────────────────────────────────┘
```

- **Board:** `position: relative`, fills the space between HUD and ticker. Suspect polaroids are positioned by `case.json` `pos` (% of board). An **SVG overlay** (`position:absolute; inset:0; pointer-events:none`) holds the strings and circles.
- **Evidence card placement:** around its first `about` suspect on a ring of radius ~150px, angle = `-90° + index*55°` (alternating sides), slight random rotation ±6°. No `about` → centre cluster at (50%, 45%). Recompute on window resize.
- **Sticky notes:** stack next to their anchor with an offset (+18px, +14px per stacked note), rotation ±5°, max 3 visible per anchor (older ones shrink behind).

## 5. Visual design

**Palette (vivid, not muddy):**
- Cork board: base `#C08A55`, plus a cork texture via layered `radial-gradient` speckles (2 to 3 layers of tiny dots in `#A97445` / `#D9A671`), with a thick dark-wood frame (`#3B2416`, 14px, inner shadow)
- Sticky notes by kind: suspect `#FFE66D` (yellow), evidence `#9BF6FF` (cyan), theory `#FFADAD` (pink), timeline `#CAFFBF` (green), other `#BDB2FF` (lavender)
- Suspect accent colours from `case.json` (`#E8A33D`, `#9B5DE5`, `#00BBF9`, `#00F5D4`, `#F15BB5`): polaroid tape, meter fill, ring
- String red `#E63946` with a 1px darker edge; clears string `#2A9D8F` dashed; contradicts `#F4A261` dotted
- Stamps: red `#D62828`, green `#2A9D8F`, ink texture via `mix-blend-mode: multiply` and slight transparency
- HUD and ticker: near-black `#14110F` with cream text `#F4EBDC`; active accent `#FFD166`

**Objects:**
- **Polaroid** (180×220): white card, coloured washi-tape strip on top (suspect colour at 70% opacity, slight rotation), portrait area = an SVG silhouette (head + shoulders) filled with the suspect colour plus large initials in Special Elite. Name in Caveat 26px, role in Inter 12px. Below: **suspicion meter** (a thermometer bar 0 to 100, fill colour interpolated green `#2A9D8F` → amber `#F4A261` → red `#E63946`, number counts up or down). A pushpin (red radial-gradient circle) on top.
- **Evidence card** (170×100): index card, cream `#FFF8E7` with faint blue ruled lines and a red margin line, kind icon (Tabler: `ti-video` cctv, `ti-flask` forensic, `ti-user-question` witness, `ti-file-text` document, `ti-fingerprint` physical), label in Special Elite 13px, small `ev:id` in the corner.
- **Sticky note** (150×120): kind colour, soft drop shadow, slight curl (`border-bottom-right-radius: 40px 8px`), text in Caveat 20px, first ~90 chars of `preview`. Tiny `S1/S2/S3` tag.

**Animations (`fx.js`, GSAP).** Durations are at 1× speed; divide by `speed` for replay and keep a minimum of 120 ms:
- **pin(note):** drops from `scale 1.6, y -40, opacity 0` → place, `ease: back.out(2)`, 350 ms; tiny board-wide 2px shake; pin appears last
- **strike(note):** an SVG red marker line draws diagonally across (`stroke-dashoffset`, 250 ms), a second line crosses it, then the note fades to 35% and desaturates, and slides behind the new note
- **tear(note):** rotate 25°, fall 120px, fade out, 500 ms
- **drawString(a,b,kind):** quadratic path with a sag (control point = midpoint + 40px down), animate `stroke-dashoffset` from length to 0, 600 ms. **Re-route:** old strings "snap": quick wobble then fade, 300 ms, then new strings draw in, staggered 120 ms
- **ring(suspect):** a hand-drawn red circle around the prime polaroid (an SVG ellipse with a slightly irregular path), drawn in 700 ms. Removed with a fade when prime changes
- **stamp(el, text, color):** big text in Special Elite inside a double border, starts at `scale 3, opacity 0, rotate -25°` → `scale 1, rotate -12°`, 220 ms, `ease: power4.in`, plus a 150 ms **screen shake**. Texts: `PRIME SUSPECT`, `CLEARED`, `FORGERY?`, `CHANGED MY MIND`
- **shake(card)** for flagged evidence: `x: ±8` × 6, 400 ms, red border glow pulse ×3, then `FORGERY?` stamp on the card, and a small pink note with the flag `reason`
- **meter(value):** tween the width and the number over 800 ms
- **Detective cursor:** an absolutely positioned magnifying-glass sprite (SVG lens with a handle) that glides (`power2.inOut`, 400 ms) to whichever object the latest `memory.read`/`memory.write` touches, with a lens pulse. Idle → drifts slowly. This is what makes the board feel alive between big moments.

## 6. UI pieces (`ui.js`)

- **HUD:** left: case id + title typed in at boot (typewriter, 40 ms per char). Centre: session pills `S1 · The night of the gala`, `S2 · Cameras and forensics`, `S3 · Someone is lying` (active = glowing `#FFD166`, done = tick). Right: two meters that **teach the concept**:
  - **Context** bar: fills as `agent.text` arrives, **empties to zero at each `session.start`** (label "fresh context")
  - **Memory** counter: number of memory files (+1 on create, −1 on delete, from the snapshot at session end). It **does not reset**. Pulse it on change.
- **Session banner** (on `session.start`): full-width black band across the board centre, typewriter text: `SESSION 2 — new context window · same memory`, holds 1.6 s (÷ speed, min 700 ms), wipes out. For session 1: `SESSION 1 — empty memory`.
- **Ticker:** one line, scrolls left as text arrives; `agent.tool` lines in muted grey with a `ti-tool` icon; memory events as amber `✎ /case/suspects/hale.md (update)`. Typewriter caret blinks.
- **Verdict card:** a manila folder (`#E9C46A`, tab on top) slides in from the right over the board edge on `verdict`. Content: "VERDICT · SESSION N", mini polaroid of the prime suspect, confidence number counting up (Special Elite 64px), `summary`, the `changed[]` lines with `→` bullets, `flags[]` lines in red. If `prime !== prevPrime && prevPrime` → `CHANGED MY MIND` stamp across the folder plus a screen shake. It stays until the next `session.start` (then slides out).
- **Memory drawer (key M):** 420px panel sliding in from the right, dark `#1E1A17`, monospace. A file tree of `memoryFiles` grouped by folder; added = green dot, updated = amber dot, removed = struck-through red. Click a file → its content below. Header: `/mnt/memory · N files · this is the agent's real memory store`. This is the final demo reveal (§10 of the master plan).
- **Toast:** bottom-right, for `error`.

## 7. Keyboard (presenter controls)

`Space` pause/resume · `1` `2` `3` restart from that session · `+`/`-` speed (show the speed in the HUD briefly) · `M` memory drawer · `R` restart everything · `F` fullscreen (`document.documentElement.requestFullscreen()`).

## 8. Milestones

| T | Milestone | Done when |
|---|---|---|
| 5–15 | **M1 static board** | Cork plus frame, HUD, ticker, 5 polaroids placed from `case.json`, a test evidence card and note look good |
| 15–25 | **M2 events flowing** | FixtureSource plays; `doc.loaded` cards fly in; `memory.write` pins notes; ticker streams |
| 25–35 | **M3 the big moments** | Verdict → meters, ring, strings, stamps; session 2 re-routes strings + CHANGED MY MIND; session 3 FORGERY? shakes |
| 35–40 | **M4 teaching layer** | Session banner, context vs memory meters, detective cursor, memory drawer |
| 40–45 | **Integration** | `http://localhost:8000/?source=replay&speed=3` plays Back's real recordings |
| 45–55 | Polish | Timing feels right at speed 3; nothing overlaps at 1920×1080 and 1440×900 |

If you fall behind, cut in this order: detective cursor → tear animation → drawer file content view (keep the list) → context meter.

## 9. Acceptance checklist

- [ ] `?source=fixture` plays all 3 sessions without console errors
- [ ] Session 1 ends with a red ring and PRIME SUSPECT on **Hale**
- [ ] Session 2: Hale's notes struck, CLEARED stamp, strings re-routed to **Vance**, CHANGED MY MIND
- [ ] Session 3: `anon-tip` and `kessler-report` cards shake with FORGERY?; no strings from them; verdict still Vance
- [ ] Context bar resets each session; memory counter only grows
- [ ] M opens the drawer with files and diff colours
- [ ] Unknown event types and ids don't break anything
- [ ] Works with `?source=replay` against the backend
