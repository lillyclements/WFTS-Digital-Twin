"""
wfts_viz.py
The live test panel: animated stand, readouts, and the load-cell / flowmeter graphs.

Python solves the run first (wfts_model.py). The browser plays it back on one clock, so the stand,
the numbers and the graphs move together, and pausing freezes all of them at the same instant.
Q, Cv and mass flow are worked out live from the data recorded so far, the same way the team's
WFTS_SAv4 script does it at the end of a run. Double-click a value to see its calculation.

Stand drawing follows the ox side of the WFTS P&ID:
    PI-302 -> REG-302 -> WT-202 -> PBV-402 -> FS-102 -> PT402 -> test article -> catch tank on LC401-404
"""

import json
import numpy as np


def _r(a, n=4):
    return [None if not np.isfinite(v) else round(float(v), n) for v in a]


def live_panel_html(df, live, md, info, real_runs):
    """df: simulate() output. live: 100 Hz t / lc_lbm / pt402 / q_fm. md: 1 s load-cell slopes (t, y).
    info: dict of labels and real-data numbers for the calculation panels."""
    idx = np.linspace(0, len(df) - 1, min(len(df), 300)).astype(int)
    f = df.iloc[idx]
    payload = dict(
        info=info,
        st=dict(t=_r(f.t, 3), pp=_r(f.p_press, 1), pt=_r(f.p_tank, 1), q=_r(f.q_gpm, 3),
                wg=_r(f.water_gal, 3), mc=_r(f.m_catch_lbm, 3)),
        lv=dict(t=_r(live.t, 3), lc=_r(live.lc_lbm, 3), pt=_r(live.pt402, 2), fm=_r(live.q_fm, 2)),
        md=dict(t=_r(md.t, 3), y=_r(md.y, 4)),
        real=dict(q=_r(real_runs.q_gpm, 3), cv=_r(real_runs.cv, 4), inj=list(real_runs.injector)),
    )
    return TEMPLATE.replace("__DATA__", json.dumps(payload))


TEMPLATE = r"""
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/app/static/katex/katex.min.css">
<script src="/app/static/katex/katex.min.js"></script>
<script src="/app/static/plotly.min.js"></script>
<script>if (typeof Plotly === "undefined") document.write('<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"><\/script>');</script>
<style>
  body {margin:0; font-family:'IBM Plex Sans',sans-serif; color:#1f1f1f;}
  .ctrl {display:flex; gap:10px; align-items:center; margin:0 0 10px 0; font-size:14px;}
  .btn {font-family:inherit; font-size:14px; padding:7px 16px; border-radius:4px; cursor:pointer;}
  .go {border:1px solid #990000; background:#990000; color:#fff;}
  .plain {border:1px solid #c8c7c2; background:#fff;}
  .bar {display:grid; grid-template-columns:repeat(5,1fr); gap:6px; margin:0 0 10px 0;}
  .cell {border:1px solid #e3e2de; border-radius:6px; padding:8px 12px; background:#fff;}
  .lab {font-size:12px; color:#6b6a66;}
  .val {font-family:'IBM Plex Mono',monospace; font-size:24px; margin-top:2px; user-select:none;}
  .dbl {user-select:none; cursor:pointer; text-decoration:underline dotted #b9b8b3; text-underline-offset:6px;}
  .hint {font-size:12px; color:#8b8a85; margin:-4px 0 10px 0;}
  #calc {display:none; position:absolute; z-index:10; max-width:520px; background:#fff; border:1px solid #d6d5d0;
         border-radius:6px; padding:14px 16px; box-shadow:0 6px 20px rgba(0,0,0,0.12); font-size:14px; line-height:1.5;}
  #calc .f {font-family:'IBM Plex Mono',monospace; background:#f7f6f3; padding:6px 8px; border-radius:4px; margin:6px 0;}
  #calc .x {float:right; cursor:pointer; color:#8b8a85;}
  .tabs {display:flex; gap:22px; border-bottom:1px solid #e3e2de; margin:18px 0 6px 0;}
  .tab {padding:8px 0; cursor:pointer; font-size:14px; color:#4a4945;}
  .tab.on {color:#990000; border-bottom:2px solid #990000;}
  .sim {font-size:11px; letter-spacing:0.05em; color:#990000; border:1px solid #990000; border-radius:3px; padding:0 5px; margin-left:6px;}
  table.cmp {border-collapse:collapse; width:100%; font-size:14px; margin-top:6px;}
  table.cmp td, table.cmp th {border-bottom:1px solid #eeede9; padding:8px 10px; text-align:left; vertical-align:top;}
  table.cmp th {font-weight:500; color:#6b6a66; background:#fafaf8;}
  svg text {font-family:'IBM Plex Sans',sans-serif;}
  .tag {font-size:11px; fill:#6b6a66; letter-spacing:0.04em;}
  .sv {font-size:14px; fill:#1f1f1f; font-family:'IBM Plex Mono',monospace;}
  .gas {stroke:#7b5aa6; stroke-width:3; fill:none;} .liq {stroke:#3b6fb6; stroke-width:4; fill:none;} .dash {stroke-dasharray:7 9;}
</style>

<div class="ctrl">
  <button id="go" class="btn go">Open PBV-402</button>
  <button id="rs" class="btn plain">Reset</button>
  <select id="sp" style="font-family:inherit; font-size:13px; padding:5px; border:1px solid #c8c7c2; border-radius:4px;">
    <option value="1">1x</option><option value="2" selected>2x</option><option value="4">4x</option></select>
  <input id="sc" type="range" min="0" max="1000" value="0" style="flex:1; accent-color:#990000;">
  <span id="tl" style="font-family:'IBM Plex Mono',monospace; font-size:13px; width:80px; text-align:right;"></span>
</div>

<div class="bar">
  <div class="cell"><div class="lab">Q, load cells</div><div class="val dbl" id="bQ" data-c="q">—</div></div>
  <div class="cell"><div class="lab">Cv, load cells</div><div class="val dbl" id="bCv" data-c="cv">—</div></div>
  <div class="cell"><div class="lab">Mass flow</div><div class="val dbl" id="bMd" data-c="md">—</div></div>
  <div class="cell"><div class="lab">Injector ΔP (PT402)</div><div class="val" id="bDp">—</div></div>
  <div class="cell"><div class="lab">Time</div><div class="val" id="bT">—</div></div>
</div>
<div class="hint">Load-cell values are calculated once, when the test ends. Double-click an underlined value to see how it's calculated.</div>
<div id="calc"></div>

<svg viewBox="0 0 1000 430" width="100%" style="max-height:440px; display:block; background:#fafaf8; border:1px solid #e3e2de; border-radius:6px;">
  <path class="gas" d="M150 110 H222"/><path class="gas" d="M258 110 H330 V128"/>
  <path id="g1" class="gas dash" d="M150 110 H222" style="stroke:#c9b6e3"/><path id="g2" class="gas dash" d="M258 110 H330 V128" style="stroke:#c9b6e3"/>
  <path class="liq" d="M330 352 V385 H470"/><path class="liq" d="M510 385 H612 V262 H700 V290"/>
  <path id="w1" class="liq dash" d="M330 352 V385 H470" style="stroke:#a9c4ea"/><path id="w2" class="liq dash" d="M510 385 H612 V262 H700 V290" style="stroke:#a9c4ea"/>
  <circle cx="90" cy="110" r="60" fill="#efeaf6" stroke="#7b5aa6" stroke-width="2"/>
  <line x1="30" y1="110" x2="150" y2="110" stroke="#7b5aa6" stroke-width="1"/>
  <text x="90" y="98" text-anchor="middle" class="tag">PI-302</text><text x="90" y="130" text-anchor="middle" class="tag">GN2</text>
  <text x="90" y="195" text-anchor="middle" class="sv" id="vpp"></text>
  <polygon points="222,95 258,125 258,95 222,125" fill="#fff" stroke="#4a4945" stroke-width="1.5"/>
  <line x1="240" y1="110" x2="240" y2="84" stroke="#4a4945" stroke-width="1.5"/><rect x="230" y="76" width="20" height="8" fill="#fff" stroke="#4a4945"/>
  <text x="240" y="146" text-anchor="middle" class="tag">REG-302</text><text x="240" y="162" text-anchor="middle" class="tag" id="tset"></text>
  <rect x="290" y="128" width="80" height="224" rx="28" fill="#eef3fa" stroke="#3b6fb6" stroke-width="2"/>
  <clipPath id="ck"><rect x="290" y="128" width="80" height="224" rx="28"/></clipPath>
  <rect id="wl" x="290" y="128" width="80" height="224" fill="#3b6fb6" clip-path="url(#ck)"/>
  <text x="385" y="160" class="tag">PT302</text><text x="385" y="178" class="sv" id="vpt"></text>
  <text x="385" y="215" class="tag">WATER LEFT</text><text x="385" y="233" class="sv" id="vwg"></text>
  <text x="385" y="345" class="tag">WT-202</text>
  <polygon id="v1" points="470,372 490,385 470,398" fill="#e8b4b4" stroke="#4a4945" stroke-width="1.5"/>
  <polygon id="v2" points="510,372 490,385 510,398" fill="#e8b4b4" stroke="#4a4945" stroke-width="1.5"/>
  <text x="490" y="418" text-anchor="middle" class="tag">PBV-402</text>
  <rect x="524" y="371" width="56" height="28" rx="3" fill="#fff" stroke="#4a4945" stroke-width="1.5"/>
  <text x="552" y="390" text-anchor="middle" style="font-size:12px; font-family:'IBM Plex Mono',monospace" id="vfm"></text>
  <text x="552" y="418" text-anchor="middle" class="tag">FS-102</text>
  <line x1="612" y1="300" x2="601" y2="300" stroke="#4a4945" stroke-width="1.5"/>
  <circle cx="585" cy="300" r="16" fill="#fff" stroke="#4a4945" stroke-width="1.5"/>
  <text x="585" y="304" text-anchor="middle" style="font-size:9px; fill:#4a4945">PT</text>
  <text x="562" y="292" text-anchor="end" class="tag">PT402</text><text x="562" y="311" text-anchor="end" class="sv" id="vpi"></text>
  <rect x="672" y="290" width="56" height="28" rx="3" id="injbody"/>
  <text x="742" y="300" class="tag">TEST ARTICLE</text><text x="742" y="316" class="sv" id="vinj"></text>
  <g id="spray"></g>
  <path d="M630 340 V400 H770 V340" fill="none" stroke="#4a4945" stroke-width="1.5"/>
  <clipPath id="cc"><rect x="631" y="340" width="138" height="59"/></clipPath>
  <rect id="cl" x="631" y="399" width="138" height="0" fill="#3b6fb6" clip-path="url(#cc)"/>
  <circle cx="650" cy="410" r="8" fill="#fff" stroke="#3b6fb6"/><circle cx="683" cy="410" r="8" fill="#fff" stroke="#3b6fb6"/>
  <circle cx="717" cy="410" r="8" fill="#fff" stroke="#3b6fb6"/><circle cx="750" cy="410" r="8" fill="#fff" stroke="#3b6fb6"/>
  <text x="785" y="395" class="tag">LOAD CELLS</text><text x="785" y="413" class="sv" id="vmc"></text>
  <text x="820" y="40" class="tag" id="warn" style="fill:#990000"></text>
</svg>

<div class="tabs"><div class="tab on" id="tabLc">Load cells (catch and weigh)</div><div class="tab" id="tabFm">Flowmeter (FS-102, ifm SU8621)</div></div>

<div id="paneLc">
  <div id="chLc" style="height:320px;"></div>
  <div id="chMd" style="height:300px;"></div>
</div>

<div id="paneFm" style="display:none;">
  <p style="font-size:14px; margin:8px 0;">FS-102 sits in the feed line ahead of PT402 and reads volumetric flow directly through a 4–20 mA signal.
  <i>There's no real flowmeter data yet, so this tab is simulated from the SU8621 spec sheet only.</i></p>
  <div id="chFm" style="height:300px;"></div>
  <div class="bar" style="grid-template-columns:repeat(4,1fr); margin-top:8px;">
    <div class="cell"><div class="lab">Q, flowmeter (now)</div><div class="val" id="fQ">—</div></div>
    <div class="cell"><div class="lab">Cv, flowmeter (now)</div><div class="val dbl" id="fCvNow" data-c="fcvnow">—</div></div>
    <div class="cell"><div class="lab">Cv, flowmeter (run average)</div><div class="val dbl" id="fCvAvg" data-c="fcvavg">—</div></div>
    <div class="cell"><div class="lab">Flowmeter spec at this flow</div><div class="val dbl" id="fSpec" data-c="fspec">—</div></div>
  </div>
  <h4 style="font-weight:600; margin:18px 0 4px 0;">Load cells vs flowmeter</h4>
  <table class="cmp">
    <tr><th></th><th>Load cells</th><th>Flowmeter (SU8621)</th></tr>
    <tr><td>What it measures</td><td>mass of water caught</td><td>volume flow, live</td></tr>
    <tr><td>How you get Q</td><td>slope of mass vs time, then ÷ ρ</td><td>read directly</td></tr>
    <tr><td>Response time</td><td>several seconds of data for the fit</td><td>under 0.25 s</td></tr>
    <tr><td>Needs water density?</td><td>yes, to turn mass into volume</td><td>no for Q, yes for mass flow</td></tr>
    <tr><td>Run length limit</td><td>catch tank size</td><td>none</td></tr>
  </table>
</div>

<h3 style="font-weight:600; font-size:18px; margin:30px 0 4px 0;">4. Cv stays constant</h3>
<div id="chCv" style="height:440px;"></div>

<script>
const D = __DATA__, I = D.info, S = D.st, L = D.lv, MD = D.md;
const $ = id => document.getElementById(id);
const RHO = 62.4, GAL_FT3 = 7.48052, FS = 63.4;
const T0 = -0.5, TEND = L.t[L.t.length - 1], LT0 = L.t[0], LDT = L.t[1] - L.t[0];
const SN = S.t.length, ST = S.t[SN - 1];
let t = T0, play = false, last = null, lastPlot = 0, calcKey = null;

$('tset').textContent = 'set ' + I.p_set.toFixed(0) + ' psig';
$('vinj').textContent = 'Injector ' + I.letter; $('injbody').setAttribute('fill', I.color);


function li(x) { return Math.max(0, Math.min(L.t.length - 1, Math.floor((x - LT0) / LDT))); }
function at(a, x) {           // stand frames, linear interpolation
  if (x <= S.t[0]) return a[0]; if (x >= ST) return a[SN - 1];
  let i = Math.min(SN - 2, Math.floor(x / ST * (SN - 1))); while (i < SN - 2 && S.t[i + 1] < x) i++; while (i > 0 && S.t[i] > x) i--;
  const w = (x - S.t[i]) / (S.t[i + 1] - S.t[i]); return a[i] * (1 - w) + a[i + 1] * w;
}
function mean(a, i0, i1) { let s = 0, n = 0; for (let i = i0; i <= i1; i++) if (a[i] !== null) { s += a[i]; n++; } return n ? s / n : NaN; }

// ---------- live reduction, same rules as WFTS_SAv4 (window: PT402 > 25 psi, +1.8 s, -0.36 s)
function lcNow() {
  if (I.t_start === null || t < I.t_stop) return null;      // one result, at the end of the test
  const t1 = I.t_stop, i0 = li(I.t_start), i1 = li(t1);
  let n = 0, sx = 0, sy = 0, sxx = 0, sxy = 0;
  for (let i = i0; i <= i1; i++) { const x = L.t[i], y = L.lc[i]; if (y === null) continue; n++; sx += x; sy += y; sxx += x * x; sxy += x * y; }
  const slope = (n * sxy - sx * sy) / (n * sxx - sx * sx), icpt = (sy - slope * sx) / n;
  const dp = mean(L.pt, i0, i1), q = slope / RHO * GAL_FT3 * 60;
  return {t0: I.t_start, t1, slope, icpt, dm: slope * (t1 - I.t_start), dt: t1 - I.t_start, dp, q, cv: q / Math.sqrt(dp)};
}
function fmNow() {
  const i = li(t), i0 = Math.max(0, i - 20);
  const q = L.fm[i], p = mean(L.pt, i0, i);                    // PT402 averaged over 0.2 s
  const r = {q, p, cvNow: (q > 0 && p > 0) ? q / Math.sqrt(p) : NaN};
  if (I.t_start !== null && t >= I.t_start + 0.5) {
    const a = li(I.t_start), b = li(Math.min(t, I.t_stop));
    r.qAvg = mean(L.fm, a, b); r.pAvg = mean(L.pt, a, b); r.cvAvg = r.qAvg / Math.sqrt(r.pAvg);
    r.acc = 0.01 * r.qAvg + 0.005 * FS; r.qu = r.acc / r.qAvg * 100;
    r.cvu = Math.sqrt(r.qu * r.qu + Math.pow(0.5 * I.p_unc, 2));
  }
  return r;
}

// ---------- calculation panels (double-click)
function f(x, n) { return Number.isFinite(x) ? x.toFixed(n) : '—'; }
function K(tex) {
  if (typeof katex === 'undefined') return '<div class="f">' + tex + '</div>';
  return '<div style="margin:8px 0; overflow-x:auto;">' + katex.renderToString(tex, {displayMode: true, throwOnError: false}) + '</div>';
}
function calcHtml(k) {
  const r = lcNow(), m = fmNow();
  const wait = '<p>Not calculated yet. Load-cell values are worked out once, when the test ends.</p>';
  const waitFm = '<p>Not enough steady flow yet. Values appear once PT402 has been above 25 psi for 1.8 s.</p>';
  switch (k) {
    case 'md': return '<b>Mass flow = slope of load-cell mass vs time</b>' + (r ?
      K(`\\dot m = \\frac{\\Delta m}{\\Delta t} = \\frac{${f(r.dm,2)}\\ \\text{lbm}}{${f(r.dt,2)}\\ \\text{s}} = ${f(r.slope,3)}\\ \\text{lbm/s}`) +
      `<p>Δt runs from ${f(r.t0,2)} s (PT402 above 25 psi, plus 1.8 s) to ${f(r.t1,2)} s (0.36 s before the valve closes).
       Δm comes from a straight-line fit to the total load (LC401 to LC404) over that window.</p>` : wait);
    case 'q': return '<b>Volumetric flow</b>' + (r ?
      K(`Q = \\frac{\\Delta m}{\\rho\\,\\Delta t} = \\frac{${f(r.slope,3)}\\ \\text{lbm/s}}{62.4\\ \\text{lbm/ft}^3} \\times 7.48\\ \\tfrac{\\text{gal}}{\\text{ft}^3} \\times 60\\ \\tfrac{\\text{s}}{\\text{min}} = ${f(r.q,2)}\\ \\text{gpm}`) +
      `<p>ρ = 62.4 lbm/ft³, constant density.</p>` : wait);
    case 'cv': return '<b>Flow coefficient</b>' + (r ?
      K(`C_v = Q\\sqrt{\\frac{SG}{\\Delta P}} = ${f(r.q,2)}\\sqrt{\\frac{1}{${f(r.dp,1)}}} = ${f(r.cv,3)}`) +
      `<p>ΔP = average PT402 reading over the same window. SG = 1 for water.</p>` : wait);
    case 'fcvnow': return '<b>Flowmeter Cv at this instant</b>' + (Number.isFinite(m.cvNow) ?
      K(`C_v = \\frac{Q}{\\sqrt{\\Delta P}} = \\frac{${f(m.q,2)}}{\\sqrt{${f(m.p,1)}}} = ${f(m.cvNow,3)}`) + `
       <p>Q is the FS-102 reading right now and ΔP is PT402 over the last 0.2 s, so this moves around with the flow and pressure.</p>`
       : '<p>No flow right now.</p>');
    case 'fcvavg': return '<b>Flowmeter Cv over the run so far</b>' + (m.qAvg ?
      K(`C_v = \\frac{\\bar Q}{\\sqrt{\\overline{\\Delta P}}} = \\frac{${f(m.qAvg,2)}}{\\sqrt{${f(m.pAvg,1)}}} = ${f(m.cvAvg,3)}`) +
      `<p>Q̄ and ΔP̄ are averages over the steady window so far (PT402 above 25 psi, plus 1.8 s).</p>` : waitFm);
    case 'fspec': return '<b>SU8621 accuracy at this flow</b>' + (m.qAvg ?
      K(`\\delta Q = 0.01\\,Q + 0.005 \\times 63.4 = 0.01 \\times ${f(m.qAvg,2)} + 0.317 = \\pm ${f(m.acc,2)}\\ \\text{gpm} = \\pm ${f(m.qu,1)}\\%`) +
      `<p>Spec: 1% of reading + 0.5% of full scale (ifm SU8621, full scale 63.4 gpm).</p>` : waitFm);
  }
  return '';
}
function showCalc(el) {
  calcKey = el.dataset.c; const box = $('calc');
  const r = el.getBoundingClientRect();
  box.style.left = Math.min(r.left + window.scrollX, document.body.clientWidth - 540) + 'px';
  box.style.display = 'block'; fillCalc();
  const below = r.bottom + window.scrollY + 6, h = box.offsetHeight;
  box.style.top = (below + h > document.body.scrollHeight ? r.top + window.scrollY - h - 6 : below) + 'px';
  if (window.getSelection) window.getSelection().removeAllRanges();
}
function fillCalc() { if (calcKey) $('calc').innerHTML = '<span class="x" id="cx">✕</span>' + calcHtml(calcKey); const x = $('cx'); if (x) x.onclick = () => { calcKey = null; $('calc').style.display = 'none'; }; }
document.querySelectorAll('.dbl').forEach(el => el.addEventListener('dblclick', () => showCalc(el)));

// ---------- charts
const FONT = {family: 'IBM Plex Sans, sans-serif', size: 12, color: '#1f1f1f'};
const XR = [L.t[0], TEND];
function lay(ytitle, yr) {
  return {font: FONT, margin: {l: 64, r: 20, t: 64, b: 50}, paper_bgcolor: '#fff', plot_bgcolor: '#fff',
    xaxis: {title: {text: 'time since PBV-402 opened (s)'}, range: XR, gridcolor: '#eeede9', zeroline: false},
    yaxis: {title: {text: ytitle}, range: yr, gridcolor: '#eeede9', zeroline: false},
    legend: {orientation: 'h', x: 0.5, xanchor: 'center', y: 1.03, yanchor: 'bottom'}, showlegend: true};
}
const lcVals = L.lc.filter(v => v !== null), lcMin = Math.min(...lcVals), lcMax = Math.max(...lcVals);
const mdMax = Math.max(0.1, ...MD.y.filter(v => v !== null)), fmMax = Math.max(1, ...L.fm);
const CFG = {staticPlot: true, responsive: true};       // graphs can't be clicked, so nothing can be hidden
const HAS_PLOTLY = typeof Plotly !== 'undefined';
if (HAS_PLOTLY) {
Plotly.newPlot('chLc', [], Object.assign(lay('catch tank weight (lbm)', [lcMin - 0.5, lcMax + 0.5]), {title: {text: 'Load cell mass vs time (simulated)', font: {size: 13}, x: 0, xanchor: 'left'}}), CFG);
Plotly.newPlot('chMd', [], Object.assign(lay('mass flow (lbm/s)', [0, mdMax * 1.3]), {title: {text: 'Mass flow vs time (simulated)', font: {size: 13}, x: 0, xanchor: 'left'}}), CFG);
Plotly.newPlot('chFm', [], Object.assign(lay('Q (gpm)', [0, fmMax * 1.3]), {title: {text: 'Flowmeter reading vs time (simulated)', font: {size: 13}, x: 0, xanchor: 'left'}}), CFG);
const cvLay = lay('Cv', [0, 1.25]);
cvLay.xaxis = {title: {text: 'Q (gpm)'}, range: [0, Math.max(...D.real.q) * 1.12], gridcolor: '#eeede9', zeroline: false};
Plotly.newPlot('chCv', [], cvLay, CFG);
} else { ['chLc', 'chMd', 'chFm', 'chCv'].forEach(id => $(id).innerHTML = '<p style="color:#8b8a85">Graphs could not load (plotly.js not found).</p>'); }

function plots() {
  if (!HAS_PLOTLY) return;
  const i = li(t), r = lcNow(), m = fmNow();
  const tt = L.t.slice(0, i + 1);
  const lcT = [{x: tt, y: L.lc.slice(0, i + 1), mode: 'lines', line: {color: '#3b6fb6', width: 1}, name: 'total load'}];
  if (r) lcT.push({x: [r.t0, r.t1], y: [r.icpt + r.slope * r.t0, r.icpt + r.slope * r.t1], mode: 'lines',
                   line: {color: '#990000', width: 3}, name: `linear fit, slope ${r.slope.toFixed(3)} lbm/s`});
  Plotly.react('chLc', lcT, $('chLc').layout, CFG);

  let k = 0; while (k < MD.t.length && MD.t[k] <= t - 0.5) k++;
  const mdT = [{x: MD.t.slice(0, k), y: MD.y.slice(0, k), mode: 'lines', line: {color: '#3b6fb6', width: 1.5}, name: 'mass flow, 1 s window'}];
  const mdL = $('chMd').layout; mdL.annotations = [];
  if (r) { mdT.push({x: [r.t0, r.t1], y: [r.slope, r.slope], mode: 'lines', line: {color: '#990000', width: 2}, name: 'mean'});
           mdL.annotations = [{x: 1, xref: 'paper', xanchor: 'right', y: r.slope, yanchor: 'top', yshift: -6, showarrow: false,
                               text: `mean ${r.slope.toFixed(3)} lbm/s`, font: {color: '#990000', size: 12}, bgcolor: 'rgba(255,255,255,0.85)'}]; }
  Plotly.react('chMd', mdT, mdL, CFG);

  const fmT = [];
  if (m.qAvg) fmT.push({x: [I.t_start, Math.min(t, I.t_stop), Math.min(t, I.t_stop), I.t_start],
                        y: [m.qAvg + m.acc, m.qAvg + m.acc, m.qAvg - m.acc, m.qAvg - m.acc], fill: 'toself', mode: 'lines',
                        fillcolor: 'rgba(153,0,0,0.08)', line: {width: 0}, name: 'spec ±(1% reading + 0.5% FS)', hoverinfo: 'skip'});
  fmT.push({x: tt, y: L.fm.slice(0, i + 1), mode: 'lines', line: {color: '#3b6fb6', width: 1.5}, name: 'FS-102 reading'});
  if (m.qAvg) fmT.push({x: [I.t_start, Math.min(t, I.t_stop)], y: [m.qAvg, m.qAvg], mode: 'lines', line: {color: '#990000', width: 2}, name: 'run average'});
  Plotly.react('chFm', fmT, $('chFm').layout, CFG);
}

// ---------- your runs: added automatically when a test finishes, kept in the browser until "Clear runs and reset"
const STORE = 'wfts_runs_v1';
function loadRuns() { try { const s = JSON.parse(localStorage.getItem(STORE) || '{}'); return s.token === I.clear_token ? (s.runs || []) : []; } catch (e) { return []; } }
function saveRuns() { try { localStorage.setItem(STORE, JSON.stringify({token: I.clear_token, runs: userRuns})); } catch (e) {} }
let userRuns = loadRuns(); saveRuns();
function addRun() {
  if (!I.final || userRuns.some(u => u.key === I.run_key)) return;
  userRuns.push({key: I.run_key, inj: I.letter, q: I.final.q, cv: I.final.cv, qf: I.final.q_fm, cvf: I.final.cv_fm});
  saveRuns(); cvPlot();
}
function cvPlot() {
  if (!HAS_PLOTLY) return;
  const R = D.real, oth = R.inj.map((x, i) => x !== I.letter ? i : -1).filter(i => i >= 0), mine = R.inj.map((x, i) => x === I.letter ? i : -1).filter(i => i >= 0);
  const tr = [
    {x: oth.map(i => R.q[i]), y: oth.map(i => R.cv[i]), mode: 'markers', name: 'other injectors (real runs)',
     marker: {color: oth.map(i => I.colors[R.inj[i]]), size: 6, opacity: 0.35}},
    {x: mine.map(i => R.q[i]), y: mine.map(i => R.cv[i]), mode: 'markers', name: 'Injector ' + I.letter + ' (real runs)',
     marker: {color: I.color, size: 9}}];
  const u = userRuns.filter(r => r.inj === I.letter);
  if (u.length) {
    tr.push({x: u.map(r => r.q), y: u.map(r => r.cv), mode: 'markers', name: 'your runs, load cells', marker: {color: '#990000', size: 12, symbol: 'diamond'}});
    tr.push({x: u.map(r => r.qf), y: u.map(r => r.cvf), mode: 'markers', name: 'your runs, flowmeter', marker: {color: '#990000', size: 11, symbol: 'diamond-open', line: {width: 2, color: '#990000'}}});
  }
  Plotly.react('chCv', tr, $('chCv').layout, CFG);
}
cvPlot();

// ---------- stand + readouts
const sg = $('spray'), drops = [];
for (let j = 0; j < 22; j++) { const c = document.createElementNS('http://www.w3.org/2000/svg', 'circle'); c.setAttribute('r', 2);
  c.setAttribute('fill', '#3b6fb6'); sg.appendChild(c); drops.push({c, ph: Math.random(), dx: Math.random() - 0.5}); }

function draw(force) {
  const open = t >= 0 && t <= ST, q = open ? at(S.q, t) : 0, i = li(t), wg = at(S.wg, Math.max(t, 0)), mc = at(S.mc, Math.max(t, 0));
  const pNow = mean(L.pt, Math.max(0, i - 20), i);
  $('vpp').textContent = at(S.pp, Math.max(t, 0)).toFixed(0) + ' psig'; $('vpt').textContent = at(S.pt, Math.max(t, 0)).toFixed(1) + ' psig';
  $('vwg').textContent = wg.toFixed(2) + ' gal'; $('vpi').textContent = Math.max(pNow, 0).toFixed(1) + ' psig';
  $('vfm').textContent = L.fm[i].toFixed(2); $('vmc').textContent = L.lc[i] === null ? '—' : L.lc[i].toFixed(2) + ' lbm';
  const h = 224 * wg / I.tank_gal; $('wl').setAttribute('y', 352 - h); $('wl').setAttribute('height', h);
  const hc = Math.min(59, 59 * mc / I.catch_full); $('cl').setAttribute('y', 399 - hc); $('cl').setAttribute('height', hc);
  const col = open ? '#9fd3a8' : '#e8b4b4'; $('v1').setAttribute('fill', col); $('v2').setAttribute('fill', col);
  const o = -(t * 50) % 1000;
  ['g1', 'g2'].forEach(id => { $(id).style.strokeDashoffset = o * 0.3; $(id).style.opacity = open ? 1 : 0; });
  ['w1', 'w2'].forEach(id => { $(id).style.strokeDashoffset = o * Math.max(q, 0.5) / 8; $(id).style.opacity = open && q > 0 ? 1 : 0; });
  drops.forEach(d => { const p = (t * 2 + d.ph) % 1; d.c.style.opacity = open && q > 0 ? 0.8 : 0;
    d.c.setAttribute('cx', 700 + d.dx * p * 40 * (0.5 + q / 15)); d.c.setAttribute('cy', 318 + p * (399 - hc - 318)); });
  $('warn').textContent = I.warn;

  const r = lcNow(), m = fmNow(), started = t > T0;
  if (r) addRun();
  $('bQ').textContent = r ? r.q.toFixed(2) + ' gpm' : '—';
  $('bCv').textContent = r ? r.cv.toFixed(3) : '—';
  $('bMd').textContent = r ? r.slope.toFixed(3) + ' lbm/s' : '—';
  $('bDp').textContent = r ? r.dp.toFixed(1) + ' psi' : '—';
  $('bT').textContent = started ? t.toFixed(1) + ' s' : '—';
  $('fQ').textContent = started ? m.q.toFixed(2) + ' gpm' : '—';
  $('fCvNow').textContent = started && Number.isFinite(m.cvNow) ? m.cvNow.toFixed(3) : '—';
  $('fCvAvg').textContent = m.cvAvg ? m.cvAvg.toFixed(3) : '—';
  $('fSpec').textContent = m.qAvg ? '±' + m.acc.toFixed(2) + ' gpm' : '—';
  $('tl').textContent = t.toFixed(2) + ' s'; $('sc').value = Math.round((t - T0) / (TEND - T0) * 1000);
  fillCalc();
  const now = performance.now();
  if (force || now - lastPlot > 120) { plots(); lastPlot = now; }
}
function step(ts) {
  if (!play) { last = null; return; }
  if (last !== null) t += (ts - last) / 1000 * parseFloat($('sp').value); last = ts;
  if (t >= TEND) { t = TEND; play = false; $('go').textContent = 'Run again'; draw(true); return; }
  draw(false); requestAnimationFrame(step);
}
$('go').onclick = () => { if (play) { play = false; $('go').textContent = 'Resume'; draw(true); return; }
  if (t >= TEND) t = T0; play = true; $('go').textContent = 'Pause'; requestAnimationFrame(step); };
$('rs').onclick = () => { play = false; t = T0; $('go').textContent = 'Open PBV-402'; draw(true); };
$('sc').oninput = e => { t = T0 + e.target.value / 1000 * (TEND - T0); draw(true); };
$('tabLc').onclick = () => { $('tabLc').classList.add('on'); $('tabFm').classList.remove('on'); $('paneLc').style.display = ''; $('paneFm').style.display = 'none'; window.dispatchEvent(new Event('resize')); };
$('tabFm').onclick = () => { $('tabFm').classList.add('on'); $('tabLc').classList.remove('on'); $('paneFm').style.display = ''; $('paneLc').style.display = 'none'; window.dispatchEvent(new Event('resize')); };
draw(true);
</script>
"""
