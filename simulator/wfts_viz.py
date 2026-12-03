"""
wfts_viz.py
The live test panel: animated stand, readouts, and the load-cell / flowmeter / pressure graphs.

Python solves the run first (wfts_model.py). The browser plays it back on one clock, so the stand,
the numbers and the graphs move together, and pausing freezes all of them at the same instant.
Load-cell Q, Cv and mass flow are worked out once at the end of the run, the same way the team's
WFTS_SAv4 script does it. Flowmeter values update live. Double-click a value to see its calculation.

When playback reaches the end, the panel posts {wfts: {type: "end", ...}} to the parent page, and
the bridge component in app.py hands it to Python (that's how missions know a test finished).

Stand drawing follows the ox side of the WFTS P&ID:
    PI-302 -> REG-302 -> WT-202 -> PBV-402 -> FS-102 -> PT402 -> test article -> catch tank on LC401-404
"""

import json
import numpy as np

PALETTE = ["#0D9488", "#D97706", "#7C3AED", "#E11D48", "#65A30D", "#DB2777", "#0284C7", "#475569"]
EMBER = "#E8571A"


def _r(a, n=4):
    return [None if not np.isfinite(v) else round(float(v), n) for v in a]


def live_panel_html(df, live, md, info, real_runs, user_runs):
    """df: simulate() output. live: 100 Hz t / lc_lbm / pt402 / q_fm / pt302. md: 1 s load-cell slopes (t, y).
    info: labels, real-data numbers and flags. user_runs: finished tests [{inj, q, cv, qf, cvf}]."""
    idx = np.linspace(0, len(df) - 1, min(len(df), 300)).astype(int)
    f = df.iloc[idx]
    payload = dict(
        info=info,
        st=dict(t=_r(f.t, 3), pp=_r(f.p_press, 1), pt=_r(f.p_tank, 1), q=_r(f.q_gpm, 3),
                wg=_r(f.water_gal, 3), mc=_r(f.m_catch_lbm, 3)),
        lv=dict(t=_r(live.t, 3), lc=_r(live.lc_lbm, 3), pt=_r(live.pt402, 2), fm=_r(live.q_fm, 2),
                p3=_r(live.pt302, 1), p1=_r(live.pi302, 1)),
        md=dict(t=_r(md.t, 3), y=_r(md.y, 4)),
        real=dict(q=_r(real_runs.q_gpm, 3), cv=_r(real_runs.cv, 4), inj=list(real_runs.injector)),
        user=user_runs,
    )
    return TEMPLATE.replace("__DATA__", json.dumps(payload))


TEMPLATE = r"""
<link rel="stylesheet" href="/app/static/katex/katex.min.css">
<script src="/app/static/katex/katex.min.js"></script>
<script src="/app/static/plotly.min.js"></script>
<script>if (typeof Plotly === "undefined") document.write('<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"><\/script>');</script>
<style>
  @font-face {font-family:'Barlow'; font-weight:400; src:url('/app/static/fonts/barlow-latin-400-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow'; font-weight:500; src:url('/app/static/fonts/barlow-latin-500-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow'; font-weight:600; src:url('/app/static/fonts/barlow-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:600; src:url('/app/static/fonts/barlow-condensed-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:700; src:url('/app/static/fonts/barlow-condensed-latin-700-normal.woff2') format('woff2');}
  :root {--bg:#E9F0F7; --panel:#FFFFFF; --line:#C9D5E2; --text:#0F1720; --mute:#5B6777; --ember:#E8571A; --water:#0E9F8E; --gas:#3B4654;}
  body {margin:0; font-family:'Barlow',sans-serif; color:var(--text); background:transparent;}
  .ctrl {display:flex; gap:10px; align-items:center; margin:0 0 12px 0; font-size:14px;}
  .btn {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.08em; text-transform:uppercase; font-size:15px;
        padding:9px 20px; border-radius:2px; cursor:pointer; border:1px solid var(--text); background:transparent; color:var(--text);}
  .btn:hover {border-color:var(--ember); color:var(--ember);}
  .go {background:var(--ember); border-color:var(--ember); color:#FFFFFF;} .go:hover {background:#ff6a2f; color:#FFFFFF;}
  select {font-family:inherit; font-size:13px; padding:7px; border:1px solid var(--line); border-radius:2px; background:var(--panel); color:var(--text);}
  .bar {display:grid; grid-template-columns:repeat(5,1fr); gap:8px; margin:0 0 10px 0;}
  .cell {border:1px solid var(--line); border-radius:3px; padding:10px 14px; background:var(--panel);}
  .lab {font-family:'Barlow Condensed',sans-serif; font-weight:600; font-size:12px; letter-spacing:0.1em; text-transform:uppercase; color:var(--mute);}
  .val {font-size:26px; font-weight:600; margin-top:2px; user-select:none; font-variant-numeric:tabular-nums;}
  .dbl {user-select:none; cursor:pointer; text-decoration:underline dotted #9AA7B6; text-underline-offset:6px;}
  .pm {font-size:16px; font-weight:500; color:var(--mute);}
  .hint {font-size:13px; color:var(--mute); margin:-2px 0 12px 0;}
  #calc {display:none; position:absolute; z-index:10; max-width:540px; background:#FFFFFF; border:1px solid #C9D5E2; color:var(--text);
         border-radius:3px; padding:16px 18px; box-shadow:0 12px 32px rgba(15,23,32,0.18); font-size:14px; line-height:1.5;}
  #calc b {font-family:'Barlow Condensed',sans-serif; font-size:16px; letter-spacing:0.04em;}
  #calc .x {float:right; cursor:pointer; color:var(--mute);}
  .tabs {display:grid; grid-template-columns:1fr 1fr; gap:12px; margin:26px 0 10px 0;}
  .tab {cursor:pointer; border:2px solid var(--line); background:var(--panel); padding:16px 20px; border-radius:4px; transition:all 0.15s;}
  .tab:hover {border-color:#F2B79C;}
  .tab .tt {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.08em; text-transform:uppercase; font-size:22px; color:var(--mute);}
  .tab .td {font-size:14px; color:var(--mute); margin-top:4px; line-height:1.4;}
  .tab .tk {display:inline-block; font-family:'Barlow Condensed',sans-serif; font-size:12px; letter-spacing:0.14em; text-transform:uppercase;
            padding:2px 8px; margin-top:8px; border:1px solid var(--line); color:var(--mute);}
  .tab.on {border-color:var(--ember); background:#FFF6F1; box-shadow:0 4px 14px rgba(232,87,26,0.15);}
  .tab.on .tt {color:var(--text);} .tab.on .td {color:#2A3340;} .tab.on .tk {border-color:var(--ember); color:var(--ember);}
  .tabhint {font-size:13px; color:var(--mute); margin:0 0 6px 2px;}
  table.cmp {border-collapse:collapse; width:100%; font-size:14px; margin-top:8px;}
  table.cmp td, table.cmp th {border-bottom:1px solid var(--line); padding:9px 10px; text-align:left; vertical-align:top;}
  table.cmp th {font-family:'Barlow Condensed',sans-serif; letter-spacing:0.08em; text-transform:uppercase; font-weight:600; color:var(--mute);}
  h3 {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; font-size:22px; margin:34px 0 4px 0;}
  h4 {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.06em; text-transform:uppercase; font-size:16px; margin:22px 0 4px 0;}
  svg text {font-family:'Barlow',sans-serif;}
  .tag {font-family:'Barlow Condensed',sans-serif; font-weight:600; font-size:12px; fill:var(--mute); letter-spacing:0.1em;}
  .sv {font-size:15px; fill:var(--text); font-weight:500; font-variant-numeric:tabular-nums;}
  .gas {stroke:#8C97A5; stroke-width:3; fill:none;} .liq {stroke:#7CCFC4; stroke-width:4; fill:none;} .dash {stroke-dasharray:7 9;}
  .part {fill:rgba(0,0,0,0); cursor:pointer;}
  .part:hover {fill:rgba(232,87,26,0.06); stroke:var(--ember); stroke-dasharray:4 3; stroke-width:1.2;}
  p {line-height:1.5;}
</style>

<div class="ctrl">
  <button id="go" class="btn go">Open PBV-402</button>
  <button id="rs" class="btn">Reset</button>
  <select id="sp"><option value="1">1x</option><option value="2" selected>2x</option><option value="4">4x</option></select>
  <input id="sc" type="range" min="0" max="1000" value="0" style="flex:1; accent-color:#E8571A;">
  <span id="tl" style="font-variant-numeric:tabular-nums; font-size:14px; width:80px; text-align:right; color:#5B6777;"></span>
</div>

<div class="bar">
  <div class="cell"><div class="lab">Q · load cells</div><div class="val dbl" id="bQ" data-c="q">—</div></div>
  <div class="cell"><div class="lab">Cv · load cells</div><div class="val dbl" id="bCv" data-c="cv">—</div></div>
  <div class="cell"><div class="lab">Mass flow</div><div class="val dbl" id="bMd" data-c="md">—</div></div>
  <div class="cell"><div class="lab">Injector ΔP · PT402</div><div class="val" id="bDp">—</div></div>
  <div class="cell"><div class="lab">Time</div><div class="val" id="bT">—</div></div>
</div>
<div class="hint">Load-cell values are calculated once, when the test ends. Double-click an underlined value to see the math. Click any part of the stand to see what it is.</div>
<div id="calc"></div>

<svg viewBox="0 0 1000 430" width="100%" style="max-height:450px; display:block; background:#F7FAFD; border:1px solid #C9D5E2; border-radius:3px;">
  <defs><pattern id="grid" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0 H0 V20" fill="none" stroke="#E6EDF4" stroke-width="1"/></pattern></defs>
  <rect width="1000" height="430" fill="url(#grid)"/>
  <path class="gas" d="M150 110 H222"/><path class="gas" d="M258 110 H330 V128"/>
  <path id="g1" class="gas dash" d="M150 110 H222" style="stroke:#5B6777"/><path id="g2" class="gas dash" d="M258 110 H330 V128" style="stroke:#5B6777"/>
  <path class="liq" d="M330 352 V385 H470"/><path class="liq" d="M510 385 H612 V262 H700 V290"/>
  <path id="w1" class="liq dash" d="M330 352 V385 H470" style="stroke:#0E9F8E"/><path id="w2" class="liq dash" d="M510 385 H612 V262 H700 V290" style="stroke:#0E9F8E"/>
  <circle cx="90" cy="110" r="60" fill="#FFFFFF" stroke="#3B4654" stroke-width="1.5"/>
  <line x1="30" y1="110" x2="150" y2="110" stroke="#C9D5E2" stroke-width="1"/>
  <text x="90" y="98" text-anchor="middle" class="tag">PI-302</text><text x="90" y="130" text-anchor="middle" class="tag">GN2</text>
  <text x="90" y="195" text-anchor="middle" class="sv" id="vpp"></text>
  <polygon points="222,95 258,125 258,95 222,125" fill="#FFFFFF" stroke="#3B4654" stroke-width="1.5"/>
  <line x1="240" y1="110" x2="240" y2="84" stroke="#3B4654" stroke-width="1.5"/><rect x="230" y="76" width="20" height="8" fill="#FFFFFF" stroke="#3B4654"/>
  <text x="240" y="146" text-anchor="middle" class="tag">REG-302</text><text x="240" y="162" text-anchor="middle" class="tag" id="tset"></text>
  <rect x="290" y="128" width="80" height="224" rx="28" fill="#EEF6F6" stroke="#3B4654" stroke-width="1.5"/>
  <clipPath id="ck"><rect x="290" y="128" width="80" height="224" rx="28"/></clipPath>
  <rect id="wl" x="290" y="128" width="80" height="224" fill="#5CC8BA" clip-path="url(#ck)"/>
  <text x="385" y="160" class="tag">PT302</text><text x="385" y="178" class="sv" id="vpt"></text>
  <text x="385" y="215" class="tag">WATER LEFT</text><text x="385" y="233" class="sv" id="vwg"></text>
  <text x="385" y="345" class="tag">WT-202</text>
  <polygon id="v1" points="470,372 490,385 470,398" fill="#F3D9CF" stroke="#3B4654" stroke-width="1.5"/>
  <polygon id="v2" points="510,372 490,385 510,398" fill="#F3D9CF" stroke="#3B4654" stroke-width="1.5"/>
  <text x="490" y="418" text-anchor="middle" class="tag">PBV-402</text>
  <rect x="524" y="371" width="56" height="28" rx="2" fill="#FFFFFF" stroke="#3B4654" stroke-width="1.5"/>
  <text x="552" y="390" text-anchor="middle" style="font-size:13px; fill:#0F1720; font-variant-numeric:tabular-nums" id="vfm"></text>
  <text x="552" y="418" text-anchor="middle" class="tag">FS-102</text>
  <line x1="612" y1="300" x2="601" y2="300" stroke="#3B4654" stroke-width="1.5"/>
  <circle cx="585" cy="300" r="16" fill="#FFFFFF" stroke="#3B4654" stroke-width="1.5"/>
  <text x="585" y="304" text-anchor="middle" style="font-size:9px; fill:#5B6777">PT</text>
  <text x="562" y="292" text-anchor="end" class="tag">PT402</text><text x="562" y="311" text-anchor="end" class="sv" id="vpi"></text>
  <rect x="672" y="290" width="56" height="28" rx="2" id="injbody"/>
  <text x="742" y="300" class="tag">TEST ARTICLE</text><text x="742" y="316" class="sv" id="vinj"></text>
  <g id="spray"></g>
  <path d="M630 340 V400 H770 V340" fill="none" stroke="#3B4654" stroke-width="1.5"/>
  <clipPath id="cc"><rect x="631" y="340" width="138" height="59"/></clipPath>
  <rect id="cl" x="631" y="399" width="138" height="0" fill="#5CC8BA" clip-path="url(#cc)"/>
  <circle cx="650" cy="410" r="8" fill="#FFFFFF" stroke="#3B4654"/><circle cx="683" cy="410" r="8" fill="#FFFFFF" stroke="#3B4654"/>
  <circle cx="717" cy="410" r="8" fill="#FFFFFF" stroke="#3B4654"/><circle cx="750" cy="410" r="8" fill="#FFFFFF" stroke="#3B4654"/>
  <text x="785" y="395" class="tag">LOAD CELLS</text><text x="785" y="413" class="sv" id="vmc"></text>
  <text x="980" y="30" text-anchor="end" class="tag" id="warn" style="fill:#E8571A"></text>
  <g id="cam" style="display:none"><rect x="20" y="16" width="250" height="26" fill="#FFF1EA" stroke="#E8571A"/>
    <text x="32" y="34" class="tag" style="fill:#E8571A">CAMERA OFF · SENSOR DATA ONLY</text></g>
  <rect class="part" data-p="pi302" x="26" y="46" width="128" height="160" rx="6"/>
  <rect class="part" data-p="reg" x="214" y="70" width="52" height="100" rx="4"/>
  <rect class="part" data-p="wt202" x="286" y="124" width="88" height="232" rx="6"/>
  <rect class="part" data-p="pbv" x="462" y="364" width="56" height="60" rx="4"/>
  <rect class="part" data-p="fs102" x="520" y="366" width="66" height="58" rx="4"/>
  <rect class="part" data-p="pt402" x="560" y="278" width="50" height="44" rx="4"/>
  <rect class="part" data-p="inj" x="666" y="284" width="68" height="40" rx="4"/>
  <rect class="part" data-p="lc" x="626" y="334" width="150" height="90" rx="4"/>
</svg>

<div class="tabs">
  <div class="tab on" data-t="Lc"><div class="tt">Load cells · LC401–404</div>
    <div class="td">Weigh the water landing in the catch tank. The slope of weight vs time gives the flow, so you get <b>one answer at the end of the test</b>.</div>
    <span class="tk">Measures mass · result at the end</span></div>
  <div class="tab" data-t="Fm"><div class="tt">Flowmeter · FS-102</div>
    <div class="td">Sits in the pipe and reads the flow directly, <b>live, every 0.25 s</b>. No catch tank and no weighing needed.</div>
    <span class="tk">Measures flow · live</span></div>
</div>
<div class="tabhint">Click a box to switch sensors. Both measure the same flow two different ways.</div>

<div id="paneLc">
  <div id="chLc" style="height:320px;"></div>
  <div id="chMd" style="height:300px;"></div>
</div>

<div id="paneFm" style="display:none;">
  <p style="font-size:14px; margin:8px 0; color:#3B4654;">FS-102 sits in the feed line ahead of PT402 and reads volumetric flow directly through a 4–20 mA signal.
  <i>There's no real flowmeter data yet, so this tab is simulated from the SU8621 spec sheet only.</i></p>
  <div id="chFm" style="height:300px;"></div>
  <div class="bar" style="grid-template-columns:repeat(4,1fr); margin-top:8px;">
    <div class="cell"><div class="lab">Q · flowmeter (now)</div><div class="val" id="fQ">—</div></div>
    <div class="cell"><div class="lab">Cv · flowmeter (now)</div><div class="val dbl" id="fCvNow" data-c="fcvnow">—</div></div>
    <div class="cell"><div class="lab">Cv · flowmeter (run average)</div><div class="val dbl" id="fCvAvg" data-c="fcvavg">—</div></div>
    <div class="cell"><div class="lab">Flowmeter spec at this flow</div><div class="val dbl" id="fSpec" data-c="fspec">—</div></div>
  </div>
  <h4>Load cells vs flowmeter</h4>
  <table class="cmp">
    <tr><th></th><th>Load cells</th><th>Flowmeter (SU8621)</th></tr>
    <tr><td>What it measures</td><td>mass of water caught</td><td>volume flow, live</td></tr>
    <tr><td>How you get Q</td><td>slope of mass vs time, then ÷ ρ</td><td>read directly</td></tr>
    <tr><td>Response time</td><td>several seconds of data for the fit</td><td>under 0.25 s</td></tr>
    <tr><td>Needs water density?</td><td>yes, to turn mass into volume</td><td>no for Q, yes for mass flow</td></tr>
    <tr><td>Run length limit</td><td>catch tank size</td><td>none</td></tr>
  </table>
</div>



<h3 id="cvHead">Cv stays constant</h3>
<div id="chCv" style="height:440px;"></div>

<script>
const D = __DATA__, I = D.info, S = D.st, L = D.lv, MD = D.md;
const $ = id => document.getElementById(id);
const U = I.unc;
const RHO = 62.4, GAL_FT3 = 7.48052, FS = 63.4;
const T0 = -0.5, TEND = L.t[L.t.length - 1], LT0 = L.t[0], LDT = L.t[1] - L.t[0];
const SN = S.t.length, ST = S.t[SN - 1];
let t = I.start_done ? TEND : T0, play = false, last = null, lastPlot = 0, calcKey = null, sent = false;

$('tset').textContent = 'SET ' + I.p_set.toFixed(0) + ' PSIG';
$('vinj').textContent = I.mystery ? 'Injector ?' : 'Injector ' + I.letter;
$('injbody').setAttribute('fill', I.mystery ? '#8C97A5' : I.color);
if (I.hide_cv_plot) { $('cvHead').style.display = 'none'; $('chCv').style.display = 'none'; }
if (I.blind) { ['wl', 'cl'].forEach(id => $(id).style.display = 'none'); $('cam').style.display = ''; }
const HID = '<span style="color:#8C97A5">hidden</span>';

function li(x) { return Math.max(0, Math.min(L.t.length - 1, Math.floor((x - LT0) / LDT))); }
function at(a, x) {
  if (x <= S.t[0]) return a[0]; if (x >= ST) return a[SN - 1];
  let i = Math.min(SN - 2, Math.floor(x / ST * (SN - 1))); while (i < SN - 2 && S.t[i + 1] < x) i++; while (i > 0 && S.t[i] > x) i--;
  const w = (x - S.t[i]) / (S.t[i + 1] - S.t[i]); return a[i] * (1 - w) + a[i + 1] * w;
}
function mean(a, i0, i1) { let s = 0, n = 0; for (let i = i0; i <= i1; i++) if (a[i] !== null && a[i] > -1000) { s += a[i]; n++; } return n ? s / n : NaN; }

// ---------- reduction, same rules as WFTS_SAv4 (window: PT402 > 25 psi, +1.8 s, -0.36 s)
function lcNow() {
  if (I.t_start === null || t < I.t_stop) return null;
  const t1 = I.t_stop, i0 = li(I.t_start), i1 = li(t1);
  let n = 0, sx = 0, sy = 0, sxx = 0, sxy = 0;
  for (let i = i0; i <= i1; i++) { const x = L.t[i], y = L.lc[i]; if (y === null || y < -1000) continue; n++; sx += x; sy += y; sxx += x * x; sxy += x * y; }
  const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx), icpt = (sy - slope * sx) / n;
  const dp = mean(L.pt, i0, i1), q = slope / RHO * GAL_FT3 * 60;
  return {t0: I.t_start, t1, slope, icpt, dm: slope * (t1 - I.t_start), dt: t1 - I.t_start, dp, q, cv: q / Math.sqrt(dp)};
}
function fmNow() {
  const i = li(t), i0 = Math.max(0, i - 20);
  const q = L.fm[i], p = mean(L.pt, i0, i);
  const r = {q, p, cvNow: (q > 0 && p > 0) ? q / Math.sqrt(p) : NaN};
  if (I.t_start !== null && t >= I.t_start + 0.5) {
    const a = li(I.t_start), b = li(Math.min(t, I.t_stop));
    r.qAvg = mean(L.fm, a, b); r.pAvg = mean(L.pt, a, b); r.cvAvg = r.qAvg / Math.sqrt(r.pAvg);
    r.acc = 0.01 * r.qAvg + 0.005 * FS; r.qu = r.acc / r.qAvg * 100;
  }
  return r;
}

// ---------- calculation panels (double-click)
function f(x, n) { return Number.isFinite(x) ? x.toFixed(n) : '—'; }
function K(tex) {
  if (typeof katex === 'undefined') return '<div>' + tex + '</div>';
  return '<div style="margin:8px 0; overflow-x:auto;">' + katex.renderToString(tex, {displayMode: true, throwOnError: false}) + '</div>';
}
function calcHtml(k) {
  const r = lcNow(), m = fmNow();
  if (I.hide_cv && ['cv', 'fcvnow', 'fcvavg'].includes(k)) return '<b>HIDDEN</b><p>Cv is hidden for this mission. Work it out from Q and ΔP.</p>';
  const wait = '<p>Not calculated yet. Load-cell values are worked out once, when the test ends.</p>';
  const waitFm = '<p>Not enough steady flow yet. Values appear once PT402 has been above 25 psi for 1.8 s.</p>';
  switch (k) {
    case 'md': return '<b>MASS FLOW = SLOPE OF LOAD-CELL MASS VS TIME</b>' + (r ?
      K(`\\dot m = \\frac{\\Delta m}{\\Delta t} = \\frac{${f(r.dm,2)}\\ \\text{lbm}}{${f(r.dt,2)}\\ \\text{s}} = ${f(r.slope,3)}\\ \\text{lbm/s}`) +
      `<p>Δt runs from ${f(r.t0,2)} s (PT402 above 25 psi, plus 1.8 s) to ${f(r.t1,2)} s (0.36 s before the valve closes).
       Δm comes from a straight-line fit to the total load (LC401 to LC404) over that window.</p>` : wait);
    case 'q': return '<b>VOLUMETRIC FLOW</b>' + (r ?
      K(`Q = \\frac{\\Delta m}{\\rho\\,\\Delta t} = \\frac{${f(r.slope,3)}\\ \\text{lbm/s}}{62.4\\ \\text{lbm/ft}^3} \\times 7.48\\ \\tfrac{\\text{gal}}{\\text{ft}^3} \\times 60\\ \\tfrac{\\text{s}}{\\text{min}} = ${f(r.q,2)}\\ \\text{gpm}`) +
      `<p>ρ = 62.4 lbm/ft³, constant density.</p>` : wait);
    case 'cv': return '<b>FLOW COEFFICIENT</b>' + (r ?
      K(`C_v = Q\\sqrt{\\frac{SG}{\\Delta P}} = ${f(r.q,2)}\\sqrt{\\frac{1}{${f(r.dp,1)}}} = ${f(r.cv,3)}`) +
      `<p>ΔP = average PT402 reading over the same window. SG = 1 for water.</p>` + uncHtml() : wait);
    case 'fcvnow': return '<b>FLOWMETER CV AT THIS INSTANT</b>' + (Number.isFinite(m.cvNow) ?
      K(`C_v = \\frac{Q}{\\sqrt{\\Delta P}} = \\frac{${f(m.q,2)}}{\\sqrt{${f(m.p,1)}}} = ${f(m.cvNow,3)}`) +
      `<p>Q is the FS-102 reading right now and ΔP is PT402 over the last 0.2 s, so this moves around with the flow and pressure.</p>`
      : '<p>No flow right now.</p>');
    case 'fcvavg': return '<b>FLOWMETER CV OVER THE RUN SO FAR</b>' + (m.qAvg ?
      K(`C_v = \\frac{\\bar Q}{\\sqrt{\\overline{\\Delta P}}} = \\frac{${f(m.qAvg,2)}}{\\sqrt{${f(m.pAvg,1)}}} = ${f(m.cvAvg,3)}`) +
      `<p>Q̄ and ΔP̄ are averages over the steady window so far (PT402 above 25 psi, plus 1.8 s).</p>` +
      (U && U.fm_u && t >= I.t_stop ? fmUncHtml(m) : '') : waitFm);
    case 'fspec': return '<b>SU8621 ACCURACY AT THIS FLOW</b>' + (m.qAvg ?
      K(`\\delta Q = 0.01\\,Q + 0.005 \\times 63.4 = 0.01 \\times ${f(m.qAvg,2)} + 0.317 = \\pm ${f(m.acc,2)}\\ \\text{gpm} = \\pm ${f(m.qu,1)}\\%`) +
      `<p>Spec: 1% of reading + 0.5% of full scale (ifm SU8621, full scale 63.4 gpm).</p>` : waitFm);
  }
  return '';
}
function uncHtml() {
  if (!U) return '';
  return `<b>HOW SURE ARE WE? ± ${f(U.cv_unc_pct,1)}%</b><p style="margin:6px 0 0 0">Same method as the team's script, worked out for this test:</p>
    <p style="margin:6px 0 0 0">1. The load-cell points scatter around the fit line (water sloshing). The fit's prediction error is δ = ${f(U.delta,3)} lbm.</p>` +
    K(`\\delta\\dot m = \\frac{4\\delta}{T} = \\frac{4 \\times ${f(U.delta,3)}}{${f(U.T,2)}\\ \\text{s}} = ${f(U.mdot_unc,4)}\\ \\text{lbm/s} \\;\\Rightarrow\\; \\delta Q = ${f(U.q_unc,3)}\\ \\text{gpm}\\ (${f(U.q_unc_pct,1)}\\%)`) +
    `<p style="margin:0">2. PT402 error: 1% of the reading plus twice its wobble (σ = ${f(U.p_std,2)} psi).</p>` +
    K(`\\delta P = 0.01 \\times ${f(r0().dp,1)} + 2 \\times ${f(U.p_std,2)} = ${f(U.p_unc,2)}\\ \\text{psi}\\ (${f(U.p_unc_pct,1)}\\%)`) +
    `<p style="margin:0">3. Combine them. ΔP is under a square root, so its error counts half:</p>` +
    K(`\\frac{\\delta C_v}{C_v} = \\sqrt{\\left(\\frac{\\delta Q}{Q}\\right)^2 + \\left(\\frac{1}{2}\\frac{\\delta P}{\\Delta P}\\right)^2} = \\sqrt{${f(U.q_unc_pct,1)}^2 + ${f(U.p_unc_pct / 2,1)}^2} = ${f(U.cv_unc_pct,1)}\\%`) +
    `<p style="margin:0; color:#5B6777; font-size:13px">A longer test (bigger T) or less sloshing makes this smaller.</p>`;
}
function fmUncHtml(m) {
  const spec = (0.01 * m.qAvg + 0.317) / m.qAvg * 100;
  return `<b>HOW SURE ARE WE? ± ${f(U.fm_u,1)}%</b><p style="margin:6px 0 0 0">1. Flowmeter error from its spec sheet:</p>` +
    K(`\\delta Q = 0.01 \\times ${f(m.qAvg,2)} + 0.317 = ${f(0.01 * m.qAvg + 0.317,3)}\\ \\text{gpm}\\ (${f(spec,1)}\\%)`) +
    `<p style="margin:0">2. Same PT402 error as the load cells: ${f(U.p_unc_pct,1)}%. 3. Combine:</p>` +
    K(`\\frac{\\delta C_v}{C_v} = \\sqrt{${f(spec,1)}^2 + ${f(U.p_unc_pct / 2,1)}^2} = ${f(U.fm_u,1)}\\%`) +
    `<p style="margin:0; color:#5B6777; font-size:13px">The fixed 0.317 gpm part is why the flowmeter gets worse at low flow.</p>`;
}
function r0() { return lcNow() || {dp: NaN}; }
function place(el) {
  const box = $('calc'), r = el.getBoundingClientRect(); box.style.display = 'block';
  box.style.left = Math.min(r.left + window.scrollX, document.body.clientWidth - 560) + 'px';
  const below = r.bottom + window.scrollY + 6, h = box.offsetHeight;
  box.style.top = (below + h > document.body.scrollHeight ? r.top + window.scrollY - h - 6 : below) + 'px';
}
function closeBtn() { const x = $('cx'); if (x) x.onclick = () => { calcKey = null; $('calc').style.display = 'none'; }; }
function fillCalc() { if (calcKey) { $('calc').innerHTML = '<span class="x" id="cx">✕</span>' + calcHtml(calcKey); closeBtn(); } }
document.querySelectorAll('.dbl').forEach(el => el.addEventListener('dblclick', () => {
  calcKey = el.dataset.c; fillCalc(); place(el); if (window.getSelection) window.getSelection().removeAllRanges(); }));

const PARTS = {
  pi302: ['PI-302 · NITROGEN TANK', 'High-pressure nitrogen gas that pushes on the water in WT-202.',
          'Transient tank: as gas leaves, its mass, temperature and pressure drop (ideal gas, no heat from the walls).'],
  reg: ['REG-302 · REGULATOR', 'Drops the nitrogen pressure down to the pressure you set and tries to hold it there.',
        'Steady-flow throttle: h<sub>in</sub> = h<sub>out</sub>, so the gas temperature doesn\'t change through it.'],
  wt202: ['WT-202 · RUN TANK', 'Holds up to 7 gal of water with nitrogen on top. PT302 reads its pressure.',
          'Transient tank: gas comes in while water leaves, so the gas does boundary work P dV on the water.'],
  pbv: ['PBV-402 · MAIN VALVE', 'Opening it starts the test; closing it ends the test.', 'On/off. Its pressure loss is included in the feed line.'],
  fs102: ['FS-102 · FLOWMETER', 'Ultrasonic flowmeter (ifm SU8621) that reads volume flow directly, in under 0.25 s.',
          'Steady-flow device. Its reading is simulated from the spec sheet.'],
  pt402: ['PT402 · PRESSURE TRANSDUCER', 'Reads the pressure right before the injector. The injector sprays into air, so this reading is the pressure drop ΔP.',
          'Measured directly; no calculation needed.'],
  inj: ['TEST ARTICLE · THE INJECTOR', 'The injector being tested. Water is pushed through its holes.', 'Steady-flow device: Q = C<sub>v</sub>√ΔP.'],
  lc: ['CATCH TANK AND LOAD CELLS', 'Four load cells (LC401 to LC404) weigh the water as it lands. The slope of weight vs time is the mass flow.',
       'Transient: the catch tank fills up over the test.'],
};
document.querySelectorAll('.part').forEach(el => el.addEventListener('click', () => {
  const p = PARTS[el.dataset.p]; calcKey = null;
  $('calc').innerHTML = `<span class="x" id="cx">✕</span><b>${p[0]}</b><p style="margin:8px 0 6px 0;">${p[1]}</p>
                         <p style="margin:0; color:#5B6777; font-size:13px;"><i>In the model:</i> ${p[2]}</p>`;
  closeBtn(); place(el);
}));

// ---------- charts
const FONT = {family: 'Barlow, sans-serif', size: 13, color: '#2A3340'};
const XR = [L.t[0], TEND];
function lay(ytitle, yr, title) {
  return {font: FONT, margin: {l: 64, r: 20, t: 64, b: 50}, paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    title: title ? {text: title.toUpperCase(), font: {family: 'Barlow Condensed, sans-serif', size: 15, color: '#0F1720'}, x: 0, xanchor: 'left'} : undefined,
    xaxis: {title: {text: 'time since PBV-402 opened (s)'}, range: XR, gridcolor: '#DCE4EE', zeroline: false, linecolor: '#B8C4D2'},
    yaxis: {title: {text: ytitle}, range: yr, gridcolor: '#DCE4EE', zeroline: false, linecolor: '#B8C4D2'},
    legend: {orientation: 'h', x: 0.5, xanchor: 'center', y: 1.03, yanchor: 'bottom', bgcolor: 'rgba(0,0,0,0)'}, showlegend: true};
}
const good = a => a.filter(v => v !== null);          // DAQ garbage stays in, so it shows up on the graphs
const lcVals = good(L.lc), lcMin = Math.min(...lcVals), lcMax = Math.max(...lcVals);
const mdMax = Math.max(0.1, ...good(MD.y)), fmMax = Math.max(1, ...good(L.fm));
const pMax = Math.max(50, ...good(L.p1), ...good(L.p3), ...good(L.pt));
const CFG = {staticPlot: true, responsive: true};
const HAS_PLOTLY = typeof Plotly !== 'undefined';
if (HAS_PLOTLY) {
  Plotly.newPlot('chLc', [], lay('catch tank weight (lbm)', [lcMin - 0.5, Math.max(lcMax + 0.5, lcMin + 5)], 'Load cell mass vs time · simulated'), CFG);
  Plotly.newPlot('chMd', [], lay('mass flow (lbm/s)', [0, mdMax * 1.3], 'Mass flow vs time · simulated'), CFG);
  Plotly.newPlot('chFm', [], lay('Q (gpm)', [0, fmMax * 1.3], 'Flowmeter reading vs time · simulated'), CFG);
  const cvLay = lay('Cv', [0, 1.25]);
  cvLay.xaxis = {title: {text: 'Q (gpm)'}, range: [0, Math.max(...D.real.q) * 1.12], gridcolor: '#DCE4EE', zeroline: false, linecolor: '#B8C4D2'};
  Plotly.newPlot('chCv', [], cvLay, CFG);
} else { ['chLc', 'chMd', 'chFm', 'chCv'].forEach(id => $(id).innerHTML = '<p style="color:#5B6777">Graphs could not load (plotly.js not found).</p>'); }

function plots() {
  if (!HAS_PLOTLY) return;
  const i = li(t), r = lcNow(), m = fmNow(), tt = L.t.slice(0, i + 1);
  const lcT = [{x: tt, y: L.lc.slice(0, i + 1), mode: 'lines', line: {color: '#0E9F8E', width: 1.2}, name: 'total load'}];
  if (r) lcT.push({x: [r.t0, r.t1], y: [r.icpt + r.slope * r.t0, r.icpt + r.slope * r.t1], mode: 'lines',
                   line: {color: '#E8571A', width: 3}, name: `linear fit, slope ${r.slope.toFixed(3)} lbm/s`});
  Plotly.react('chLc', lcT, $('chLc').layout, CFG);

  let k = 0; while (k < MD.t.length && MD.t[k] <= t - 0.5) k++;
  const mdT = [{x: MD.t.slice(0, k), y: MD.y.slice(0, k), mode: 'lines', line: {color: '#0E9F8E', width: 1.5}, name: 'mass flow, 1 s window'}];
  const mdL = $('chMd').layout; mdL.annotations = [];
  if (r) { mdT.push({x: [r.t0, r.t1], y: [r.slope, r.slope], mode: 'lines', line: {color: '#E8571A', width: 2}, name: 'mean'});
           mdL.annotations = [{x: 1, xref: 'paper', xanchor: 'right', y: r.slope, yanchor: 'top', yshift: -6, showarrow: false,
                               text: `mean ${r.slope.toFixed(3)} lbm/s`, font: {color: '#E8571A', size: 13}, bgcolor: 'rgba(255,255,255,0.92)'}]; }
  Plotly.react('chMd', mdT, mdL, CFG);

  const fmT = [];
  if (m.qAvg) fmT.push({x: [I.t_start, Math.min(t, I.t_stop), Math.min(t, I.t_stop), I.t_start],
                        y: [m.qAvg + m.acc, m.qAvg + m.acc, m.qAvg - m.acc, m.qAvg - m.acc], fill: 'toself', mode: 'lines',
                        fillcolor: 'rgba(232,87,26,0.12)', line: {width: 0}, name: 'spec ±(1% reading + 0.5% FS)', hoverinfo: 'skip'});
  fmT.push({x: tt, y: L.fm.slice(0, i + 1), mode: 'lines', line: {color: '#0E9F8E', width: 1.5}, name: 'FS-102 reading'});
  if (m.qAvg) fmT.push({x: [I.t_start, Math.min(t, I.t_stop)], y: [m.qAvg, m.qAvg], mode: 'lines', line: {color: '#E8571A', width: 2}, name: 'run average'});
  Plotly.react('chFm', fmT, $('chFm').layout, CFG);


}

// ---------- your finished tests on the Cv plot
let userRuns = (D.user || []).slice();
function cvPlot() {
  if (!HAS_PLOTLY || I.hide_cv_plot) return;
  const R = D.real, tr = [];
  if (I.mystery) {
    tr.push({x: R.q, y: R.cv, mode: 'markers', name: 'real runs (all injectors)', marker: {color: '#8C97A5', size: 6, opacity: 0.6}});
  } else {
    const oth = R.inj.map((x, i) => x !== I.letter ? i : -1).filter(i => i >= 0), mine = R.inj.map((x, i) => x === I.letter ? i : -1).filter(i => i >= 0);
    tr.push({x: oth.map(i => R.q[i]), y: oth.map(i => R.cv[i]), mode: 'markers', name: 'other injectors (real runs)',
             marker: {color: oth.map(i => I.colors[R.inj[i]]), size: 6, opacity: 0.3}});
    tr.push({x: mine.map(i => R.q[i]), y: mine.map(i => R.cv[i]), mode: 'markers', name: 'Injector ' + I.letter + ' (real runs)',
             marker: {color: I.color, size: 9}});
  }
  const u = userRuns.filter(r => I.mystery || r.inj === I.letter);
  if (u.length) {
    tr.push({x: u.map(r => r.q), y: u.map(r => r.cv), mode: 'markers', name: 'your tests, load cells', marker: {color: '#E8571A', size: 12, symbol: 'diamond'}});
    tr.push({x: u.map(r => r.qf), y: u.map(r => r.cvf), mode: 'markers', name: 'your tests, flowmeter', marker: {color: '#E8571A', size: 11, symbol: 'diamond-open', line: {width: 2}}});
  }
  Plotly.react('chCv', tr, $('chCv').layout, CFG);
}
cvPlot();

function finished() {
  if (sent) return; sent = true;
  if (I.final && !userRuns.some(u => u.key === I.run_key)) {
    userRuns.push({key: I.run_key, inj: I.letter, q: I.final.q, cv: I.final.cv, qf: I.final.q_fm, cvf: I.final.cv_fm}); cvPlot();
  }
  try { window.parent.postMessage({wfts: {type: 'end', key: I.run_key, view: I.view}}, '*'); } catch (e) {}
}

// ---------- stand + readouts
const sg = $('spray'), drops = [];
for (let j = 0; j < 22; j++) { const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); c.setAttribute('r', 2);
  c.setAttribute('fill', '#0E9F8E'); sg.appendChild(c); drops.push({c, ph: Math.random(), dx: Math.random() - 0.5}); }

function fmt(v, n, u) { return (v === null || v < -1000) ? (v === null ? '—' : v.toFixed(0) + u) : v.toFixed(n) + u; }
function draw(force) {
  const open = t >= 0 && t <= ST && !I.no_flow, q = open ? at(S.q, t) : 0, i = li(t), tw = I.no_flow ? 0 : Math.max(t, 0), wg = at(S.wg, tw), mc = at(S.mc, tw);
  const pNow = L.pt[i] < -1000 ? L.pt[i] : mean(L.pt, Math.max(0, i - 20), i);
  $('vpp').textContent = fmt(L.p1[i], 0, ' psig'); $('vpt').textContent = fmt(L.p3[i], 1, ' psig');
  $('vwg').textContent = wg.toFixed(2) + ' gal'; $('vpi').textContent = fmt(pNow, 1, ' psig');
  $('vfm').textContent = L.fm[i].toFixed(2); $('vmc').textContent = fmt(L.lc[i], 2, ' lbm');
  if (I.blind) $('vwg').textContent = '—';
  const h = 224 * wg / I.tank_gal; $('wl').setAttribute('y', 352 - h); $('wl').setAttribute('height', h);
  const hc = Math.min(59, 59 * mc / I.catch_full); $('cl').setAttribute('y', 399 - hc); $('cl').setAttribute('height', hc);
  const col = open ? '#7CCFC4' : '#F3D9CF'; $('v1').setAttribute('fill', col); $('v2').setAttribute('fill', col);
  const o = -(t * 50) % 1000;
  const show = open && q > 0 && !I.blind;
  ['g1', 'g2'].forEach(id => { $(id).style.strokeDashoffset = o * 0.3; $(id).style.opacity = open && !I.blind ? 0.9 : 0; });
  ['w1', 'w2'].forEach(id => { $(id).style.strokeDashoffset = o * Math.max(q, 0.5) / 8; $(id).style.opacity = show ? 1 : 0; });
  drops.forEach(d => { const p = (t * 2 + d.ph) % 1; d.c.style.opacity = show ? 0.85 : 0;
    d.c.setAttribute('cx', 700 + d.dx * p * 40 * (0.5 + q / 15) + (I.spray_off || 0) * p); d.c.setAttribute('cy', 318 + p * (399 - hc - 318)); });
  $('warn').textContent = I.warn ? I.warn.toUpperCase() : '';

  const r = lcNow(), m = fmNow(), started = t > T0;
  $('bQ').textContent = r ? r.q.toFixed(2) + ' gpm' : '—';
  if (I.hide_cv) $('bCv').innerHTML = r ? HID : '—';
  else $('bCv').innerHTML = r ? r.cv.toFixed(3) + (U ? ` <span class="pm">± ${U.cv_unc_pct.toFixed(1)}%</span>` : '') : '—';
  $('bMd').textContent = r ? r.slope.toFixed(3) + ' lbm/s' : '—';
  $('bDp').textContent = r ? r.dp.toFixed(1) + ' psi' : '—';
  $('bT').textContent = started ? t.toFixed(1) + ' s' : '—';
  $('fQ').textContent = started ? L.fm[i].toFixed(2) + ' gpm' : '—';
  $('fCvNow').textContent = started && Number.isFinite(m.cvNow) ? m.cvNow.toFixed(3) : '—';
  $('fCvAvg').innerHTML = m.cvAvg ? m.cvAvg.toFixed(3) + (U && U.fm_u && t >= I.t_stop ? ` <span class="pm">± ${U.fm_u.toFixed(1)}%</span>` : '') : '—';
  if (I.hide_cv) { if (started) $('fCvNow').innerHTML = HID; if (m.cvAvg) $('fCvAvg').innerHTML = HID; }
  $('fSpec').textContent = m.qAvg ? '±' + m.acc.toFixed(2) + ' gpm' : '—';
  $('tl').textContent = t.toFixed(2) + ' s'; $('sc').value = Math.round((t - T0) / (TEND - T0) * 1000);
  fillCalc();
  const now = performance.now();
  if (force || now - lastPlot > 120) { plots(); lastPlot = now; }
}
function step(ts) {
  if (!play) { last = null; return; }
  if (last !== null) t += (ts - last) / 1000 * parseFloat($('sp').value); last = ts;
  if (t >= TEND) { t = TEND; play = false; $('go').textContent = 'Run again'; draw(true); finished(); return; }
  draw(false); requestAnimationFrame(step);
}
$('go').onclick = () => { if (play) { play = false; $('go').textContent = 'Resume'; draw(true); return; }
  if (t >= TEND) { t = T0; sent = false; } play = true; $('go').textContent = 'Pause'; requestAnimationFrame(step); };
$('rs').onclick = () => { play = false; t = T0; sent = false; $('go').textContent = 'Open PBV-402'; draw(true); };
$('sc').oninput = e => { t = T0 + e.target.value / 1000 * (TEND - T0); draw(true); if (t >= TEND - 1e-6) finished(); };
document.querySelectorAll('.tab').forEach(el => el.onclick = () => {
  document.querySelectorAll('.tab').forEach(x => x.classList.toggle('on', x === el));
  ['Lc', 'Fm'].forEach(k => $('pane' + k).style.display = k === el.dataset.t ? '' : 'none');
  window.dispatchEvent(new Event('resize')); plots();
});
if (I.start_done) $('go').textContent = 'Run again';
try { const v = localStorage.getItem('wfts_speed'); if (v) $('sp').value = v; } catch (e) {}
$('sp').onchange = () => { try { localStorage.setItem('wfts_speed', $('sp').value); } catch (e) {} };
draw(true);
</script>
"""
