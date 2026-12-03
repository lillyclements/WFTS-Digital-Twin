"""
wfts_master.py
Full-screen reward after every challenge is done: the stand runs faster and faster, shakes,
and zooms away, then "WFTS Master status unlocked". Posts {wfts: {type: "master_done"}} on exit.
"""

from wfts_tutorial import STAND_SVG


def master_html(points, total):
    return MASTER.replace("__SVG__", STAND_SVG).replace("__PTS__", str(points)).replace("__TOT__", str(total))


MASTER = r"""
<style>
  @font-face {font-family:'Barlow'; font-weight:400; src:url('/app/static/fonts/barlow-latin-400-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:600; src:url('/app/static/fonts/barlow-condensed-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:700; src:url('/app/static/fonts/barlow-condensed-latin-700-normal.woff2') format('woff2');}
  html, body {margin:0; height:100%; overflow:hidden; background:#E9F0F7; font-family:'Barlow',sans-serif;}
  #st {position:absolute; left:50%; top:50%; width:min(1100px, 90vw); transform:translate(-50%, -50%); transition:none;}
  #st svg {display:block; width:100%; background:#F7FAFD; border:1px solid #C9D5E2;}
  svg text {font-family:'Barlow',sans-serif;}
  .tag {font-family:'Barlow Condensed',sans-serif; font-weight:600; font-size:12px; fill:#5B6777; letter-spacing:0.1em;}
  .sv {font-size:15px; fill:#0F1720; font-weight:500;}
  .gas {stroke:#8C97A5; stroke-width:3; fill:none;} .liq {stroke:#7CCFC4; stroke-width:4; fill:none;} .dash {stroke-dasharray:7 9;}
  .part {fill:rgba(0,0,0,0);}
  #flash {position:absolute; inset:0; background:#fff; opacity:0; pointer-events:none;}
  #end {position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center;
        background:#0B0D10; color:#fff; opacity:0; pointer-events:none; transition:opacity 1.2s;}
  #end.in {opacity:1; pointer-events:auto;}
  .k {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.4em; color:#FF7A45; font-size:16px;}
  h1 {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; font-size:clamp(48px, 7vw, 110px); line-height:0.95;
      margin:16px 0; letter-spacing:0.02em;}
  h1 span {display:inline-block; opacity:0; transform:translateY(30px); transition:all 0.5s;}
  h1 span.in {opacity:1; transform:none;}
  .pts {font-size:22px; color:#D5D7DA;} .pts b {color:#FFB020; font-size:30px;}
  .btn {margin-top:34px; font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.16em; text-transform:uppercase; font-size:18px;
        padding:14px 34px; background:#E8571A; border:none; color:#fff; cursor:pointer;}
  canvas {position:absolute; inset:0; width:100%; height:100%; pointer-events:none;}
</style>
<div id="st">__SVG__</div>
<div id="flash"></div>
<div id="end"><canvas id="cf"></canvas>
  <div class="k">ALL CHALLENGES COMPLETE</div>
  <h1 id="h"></h1>
  <div class="pts"><b>__PTS__</b> / __TOT__ points</div>
  <button class="btn" id="back">Back to the stand →</button>
</div>
<script>
const $ = id => document.getElementById(id);
const set = (id, v) => { const e = $(id); if (e) e.textContent = v; };
set('vpp', '850 psig'); set('vpt', '200.0 psig'); set('vwg', '7.00 gal'); set('vpi', '195.9 psig'); set('vfm', '9.80');
set('vinj', 'Injector C'); set('tset', 'SET 200 PSIG');
const ib = $('injbody'); if (ib) ib.setAttribute('fill', '#7C3AED');
const cam = $('cam'); if (cam) cam.style.display = 'none';
['v1', 'v2'].forEach(id => { const e = $(id); if (e) e.setAttribute('fill', '#7CCFC4'); });
const words = 'WFTS Master status unlocked'.split(' ');
$('h').innerHTML = words.map(w => `<span>${w}&nbsp;</span>`).join('');
$('back').onclick = () => { try { window.parent.postMessage({wfts: {type: 'master_done'}}, '*'); } catch (e) {} };

let t = 0, off = 0;
const st = $('st'), lines = ['g1', 'g2', 'w1', 'w2'].map(id => $(id)).filter(Boolean);
lines.forEach(l => l.style.opacity = 1);
function frame() {
  t += 1 / 60;
  const speed = 2 + Math.pow(t, 3) * 6;                    // flow speeds up
  off -= speed; lines.forEach(l => l.style.strokeDashoffset = off);
  const lvl = 1 - Math.min(1, t / 4.5); const wl = $('wl'); if (wl) { wl.setAttribute('y', 352 - 224 * lvl); wl.setAttribute('height', 224 * lvl); }
  const shake = Math.min(14, Math.pow(Math.max(0, t - 1.5), 2) * 4);
  let sc = 1, ty = 0, blur = 0, op = 1;
  if (t > 4.2) { const k = t - 4.2; sc = 1 + k * k * 3; blur = k * 12; op = Math.max(0, 1 - k * 1.2); }
  st.style.transform = `translate(calc(-50% + ${(Math.random() - 0.5) * shake}px), calc(-50% + ${(Math.random() - 0.5) * shake + ty}px)) scale(${sc})`;
  st.style.filter = `blur(${blur}px)`; st.style.opacity = op;
  if (t > 4.6 && t < 5.4) $('flash').style.opacity = Math.max(0, 1 - Math.abs(t - 5.0) * 2.5);
  if (t > 5.2 && !$('end').classList.contains('in')) { $('end').classList.add('in'); words.forEach((_, i) => setTimeout(() =>
    $('h').querySelectorAll('span')[i].classList.add('in'), 300 + i * 220)); confetti(); }
  if (t < 7) requestAnimationFrame(frame);
}
function confetti() {
  const cv = $('cf'), cx = cv.getContext('2d'); cv.width = innerWidth; cv.height = innerHeight;
  const cols = ['#E8571A', '#FFB020', '#0E9F8E', '#FFFFFF'];
  const ps = Array.from({length: 220}, () => ({x: Math.random() * cv.width, y: -Math.random() * cv.height, vy: 2 + Math.random() * 4,
    vx: Math.random() * 2 - 1, r: Math.random() * 6.28, s: 4 + Math.random() * 7, c: cols[Math.floor(Math.random() * 4)]}));
  (function f() { cx.clearRect(0, 0, cv.width, cv.height);
    ps.forEach(p => { p.y += p.vy; p.x += p.vx; p.r += 0.1; if (p.y > cv.height) p.y = -10;
      cx.save(); cx.translate(p.x, p.y); cx.rotate(p.r); cx.fillStyle = p.c; cx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); cx.restore(); });
    requestAnimationFrame(f); })();
}
setTimeout(() => requestAnimationFrame(frame), 400);
</script>
"""
