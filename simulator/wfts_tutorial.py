"""
wfts_tutorial.py
Optional guided tour of the stand. Full screen: everything goes dark except the part being explained,
and a card explains it. Ends by posting {wfts: {type: "tutorial_done"}} to the page.
"""

import json
import re

from wfts_viz import TEMPLATE
from wfts_stand import INJ, LETTERS, INJ_COLOR, injector_icon

STAND_SVG = re.search(r'<svg viewBox="0 0 1000 430".*?</svg>', TEMPLATE, re.S).group(0)


def tutorial_html():
    inj = "".join(f'<div class="ij">{injector_icon(INJ_COLOR[L], 54)}<b>{L}</b><span>Cv {INJ.loc[L, "cv"]:.3f}</span></div>'
                  for L in LETTERS)
    steps = [
        dict(t=["#stand"], k="The test stand",
             h="This is the Water Flow Test Stand (WFTS). It pushes water through a rocket engine injector and measures "
               "how much gets through. We use water because it's safe, and the result carries over to the real propellants."),
        dict(t=["[data-p=inj]"], k="The injectors",
             h="These are the injectors from the intro. They look alike, but their holes differ in size, number and shape, "
               "so each one lets a different amount of liquid through. That's why each one gets its own number, <b>Cv</b>."
               f'<div class="ijrow">{inj}</div>'),
        dict(t=["[data-p=inj]"], k="What is Cv?",
             h="Cv (flow coefficient) says how easily liquid gets through the injector. It ties the flow to the push:"
               "<div class='eq' data-tex='Q = C_v\\sqrt{\\frac{\\Delta P}{SG}}'></div>"
               "<b>Q</b> is the flow in gallons per minute. <b>ΔP</b> is the pressure drop across the injector in psi. "
               "<b>SG</b> is the specific gravity, 1 for water. Flip it around and you get the injector's Cv:"
               "<div class='eq' data-tex='C_v = \\frac{Q}{\\sqrt{\\Delta P}}'></div>"
               "<span class='fine'>Assumes steady flow of a liquid that doesn't boil in the holes. That holds for "
               "room-temperature water here.</span>"),
        dict(t=["[data-p=pi302]", "[data-p=reg]", "[data-p=wt202]"], k="Pushing the water",
             h="<b>PI-302</b> holds high-pressure nitrogen. <b>REG-302</b> drops it to the pressure you pick, and that gas "
               "pushes on the water in the run tank, <b>WT-202</b> (7 gal max). PT302 reads the tank pressure."),
        dict(t=["[data-p=pbv]"], k="PBV-402 · the main valve",
             h="Opening this valve starts the test. Closing it ends the test. The time it stays open is the <b>flow time</b>."),
        dict(t=["[data-p=pt402]"], k="PT402 · gives us ΔP",
             h="This pressure sensor sits right before the injector. The injector sprays into open air, so this reading "
               "<i>is</i> the pressure drop across the injector. That's the <b>ΔP</b> in the Cv formula."),
        dict(t=["[data-p=lc]"], k="Load cells · one way to get Q",
             h="The spray lands in a catch tank sitting on four load cells (LC401 to LC404). They weigh the water. A straight "
               "line through weight vs time gives the mass flow, and dividing by the density gives Q:"
               "<div class='eq' data-tex='\\dot m = \\frac{\\Delta m}{\\Delta t}, \\qquad Q = \\frac{\\dot m}{\\rho}'></div>"
               "<span class='fine'>ρ = 62.4 lbm/ft³, water at constant density.</span>"),
        dict(t=["[data-p=fs102]"], k="FS-102 · the flowmeter",
             h="The flowmeter sits in the pipe and reads Q directly, live, in under a quarter of a second. No catch tank, "
               "no weighing, no line fit."),
        dict(t=["[data-p=fs102]", "[data-p=lc]"], k="Load cells vs flowmeter",
             h="<b>Load cells:</b> only give one answer at the end of the test, the water sloshing makes the weight noisy, "
               "and the catch tank limits how long a test can be.<br><br>"
               "<b>Flowmeter:</b> live, no tank limit, no density needed for Q. Its error is 1% of the reading plus a "
               "fixed 0.32 gpm, so it's best at medium and high flow.<br><br>"
               "That's why the flowmeter was added. The stand keeps both so they can check each other."),
        dict(t=["#readout"], k="Putting it together",
             h="When a test ends, the stand takes Q (from the load cells or the flowmeter) and ΔP (from PT402) over the "
               "steady middle of the test and does the math for you:"
               "<div class='eq' data-tex='C_v = \\frac{Q}{\\sqrt{\\Delta P}}'></div>"
               "Double-click any underlined number in the simulator to see every step. You never have to calculate it yourself."),
    ]
    return TUT.replace("__SVG__", STAND_SVG).replace("__STEPS__", json.dumps(steps))


TUT = r"""
<link rel="stylesheet" href="/app/static/katex/katex.min.css">
<script src="/app/static/katex/katex.min.js"></script>
<style>
  @font-face {font-family:'Barlow'; font-weight:400; src:url('/app/static/fonts/barlow-latin-400-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow'; font-weight:600; src:url('/app/static/fonts/barlow-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:600; src:url('/app/static/fonts/barlow-condensed-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:700; src:url('/app/static/fonts/barlow-condensed-latin-700-normal.woff2') format('woff2');}
  :root {--bg:#E9F0F7; --panel:#FFFFFF; --line:#C9D5E2; --text:#0F1720; --mute:#5B6777; --ember:#E8571A; --water:#0E9F8E; --gas:#3B4654;}
  html, body {margin:0; height:100%; overflow:hidden; background:var(--bg); font-family:'Barlow',sans-serif; color:var(--text);}
  #wrap {position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; gap:16px; padding:20px;}
  .top {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:22px; letter-spacing:0.18em; text-transform:uppercase;}
  .top i {font-style:normal; color:var(--ember);}
  #stand {width:min(1100px, 92vw); background:#F7FAFD; border:1px solid var(--line);}
  #stand svg {display:block; width:100%;}
  #readout {display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; width:min(1100px, 92vw);}
  #readout div {background:#fff; border:1px solid var(--line); padding:10px 14px; font-size:24px; font-weight:600;}
  #readout span {display:block; font-family:'Barlow Condensed',sans-serif; font-size:12px; letter-spacing:0.12em; color:var(--mute); text-transform:uppercase;}
  svg text {font-family:'Barlow',sans-serif;}
  .tag {font-family:'Barlow Condensed',sans-serif; font-weight:600; font-size:12px; fill:var(--mute); letter-spacing:0.1em;}
  .sv {font-size:15px; fill:var(--text); font-weight:500;}
  .gas {stroke:#8C97A5; stroke-width:3; fill:none;} .liq {stroke:#7CCFC4; stroke-width:4; fill:none;} .dash {display:none;}
  .part {fill:rgba(0,0,0,0);}
  #hole {position:fixed; border:2px solid var(--ember); box-shadow:0 0 0 300vmax rgba(10,14,20,0.74); transition:all 0.45s ease; pointer-events:none; z-index:5;}
  #card {position:fixed; z-index:6; width:420px; box-sizing:border-box; background:#fff; border-top:4px solid var(--ember); padding:20px 24px 18px 24px;
         box-shadow:0 14px 40px rgba(0,0,0,0.35); transition:top 0.45s ease, left 0.45s ease;}
  #card .k {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.22em; font-size:12px; color:var(--ember); text-transform:uppercase;}
  #card h2 {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; font-size:30px; margin:4px 0 8px 0;}
  #card .b {font-size:15.5px; line-height:1.5;}
  .fine {font-size:13px; color:var(--mute);}
  .eq {margin:8px 0; font-size:17px;}
  .ijrow {display:flex; gap:6px; margin-top:12px;} .ij {flex:1; text-align:center; font-size:12px;}
  .ij b {display:block; font-family:'Barlow Condensed',sans-serif; font-size:15px;} .ij span {color:var(--mute);}
  .nav {display:flex; gap:8px; margin-top:16px; align-items:center;}
  .btn {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.1em; text-transform:uppercase; font-size:14px;
        padding:9px 18px; border:1px solid var(--line); background:#fff; color:var(--text); cursor:pointer;}
  .btn.go {background:var(--ember); border-color:var(--ember); color:#fff;}
  .cnt {margin-left:auto; font-family:'Barlow Condensed',sans-serif; color:var(--mute); letter-spacing:0.1em;}
  #skip {position:fixed; top:18px; right:22px; z-index:7; background:rgba(255,255,255,0.92);}
</style>
<div id="wrap">
  <div class="top"><i>/</i> WFTS · Tour of the stand</div>
  <div id="stand">__SVG__</div>
  <div id="readout"><div><span>Q · load cells</span>5.83 gpm</div><div><span>Injector ΔP · PT402</span>195.9 psi</div>
    <div><span>Cv · load cells</span>0.417</div></div>
</div>
<div id="hole"></div>
<div id="card"><div class="k" id="k"></div><h2 id="h"></h2><div class="b" id="b"></div>
  <div class="nav"><button class="btn" id="back">← Back</button><button class="btn go" id="next">Next →</button><span class="cnt" id="cnt"></span></div></div>
<button class="btn" id="skip">Skip tour</button>
<script>
const STEPS = __STEPS__, $ = id => document.getElementById(id);
let i = 0;
// example readings on the drawing (from one simulated test)
const set = (id, v) => { const e = $(id); if (e) e.textContent = v; };
set('vpp', '850 psig'); set('vpt', '200.0 psig'); set('vwg', '7.00 gal'); set('vpi', '195.9 psig'); set('vfm', '5.83');
set('vmc', '18.2 lbm'); set('vinj', 'Injector C'); set('tset', 'SET 200 PSIG');
const ib = document.getElementById('injbody'); if (ib) ib.setAttribute('fill', '#7C3AED');
const cam = document.getElementById('cam'); if (cam) cam.style.display = 'none';
const send = type => { try { window.parent.postMessage({wfts: {type}}, '*'); } catch (e) {} };
$('skip').onclick = () => send('tutorial_done');

function box(sels) {
  let l = 1e9, t = 1e9, r = -1e9, b = -1e9;
  sels.forEach(s => document.querySelectorAll(s).forEach(e => { const q = e.getBoundingClientRect();
    l = Math.min(l, q.left); t = Math.min(t, q.top); r = Math.max(r, q.right); b = Math.max(b, q.bottom); }));
  return {l: l - 10, t: t - 10, r: r + 10, b: b + 10};
}
function show() {
  const s = STEPS[i], q = box(s.t), H = $('hole'), C = $('card');
  Object.assign(H.style, {left: q.l + 'px', top: q.t + 'px', width: (q.r - q.l) + 'px', height: (q.b - q.t) + 'px'});
  $('k').textContent = 'Step ' + (i + 1) + ' of ' + STEPS.length; $('h').textContent = s.k; $('b').innerHTML = s.h;
  document.querySelectorAll('.eq').forEach(e => { if (typeof katex !== 'undefined') katex.render(e.dataset.tex, e, {displayMode: true, throwOnError: false}); });
  $('back').style.visibility = i ? 'visible' : 'hidden';
  $('next').textContent = i === STEPS.length - 1 ? 'Start the simulator →' : 'Next →';
  $('cnt').textContent = (i + 1) + ' / ' + STEPS.length;
  // put the card next to the highlighted part, wherever there's room
  const W = innerWidth, Hh = innerHeight, cw = 420, ch = C.offsetHeight;
  let x, y;
  if (q.r + 20 + cw < W) { x = q.r + 20; y = q.t; }
  else if (q.l - 20 - cw > 0) { x = q.l - 20 - cw; y = q.t; }
  else if (q.b + 20 + ch < Hh) { x = (q.l + q.r) / 2 - cw / 2; y = q.b + 20; }
  else { x = (q.l + q.r) / 2 - cw / 2; y = q.t - 20 - ch; }
  x = Math.max(12, Math.min(W - cw - 12, x)); y = Math.max(12, Math.min(Hh - ch - 12, y));
  C.style.left = x + 'px'; C.style.top = y + 'px';
}
$('next').onclick = () => { if (i === STEPS.length - 1) { send('tutorial_done'); return; } i++; show(); };
$('back').onclick = () => { if (i) { i--; show(); } };
addEventListener('resize', show);
setTimeout(show, 150);
</script>
"""
