"""
wfts_hard.py
Hard mode: the full WFTS P&ID, both water lines.
  Line 1 = fuel side: PI-301 -> WT-201 -> PBV-401 -> PT401 -> test article
  Line 2 = ox side:   PI-302 -> WT-202 -> PBV-402 -> FS-102 -> PT402 -> test article

Three steps: line up the valves, set REG-301 and REG-302 so line 2 flows a target amount more than
line 1, then fire each line. Each line is steady flow through its feed line and its side of the test article:
    Q = Cv_tot sqrt(P),   1/Cv_tot^2 = 1/Cv_feed^2 + 1/Cv_side^2
Measured like the real stand: each line is fired on its own. Flow comes from FS-102 whenever it's in range
(line 2 only); otherwise from the load cells. Line 1 has no flowmeter, so it always uses the load cells.
Win -> prize animation, then {wfts: {type: "hard_done"}} is posted to the page.

The valve line-up is our reading of the P&ID (which valves vent, fill, drain or cross the lines over),
not the lab's written procedure.
"""

import json

VALVES = [
    # id, x, y, starts, should be, what it is, open means, closed means
    ("PBV-301", 249, 160, "open", "closed", "Vent valve on gas tank PI-301 (line 1). Marked NO: it sits open whenever it has no air.",
     "Line 1 nitrogen escapes to the room, so the tank can't hold pressure.", "Line 1 gas stays in the tank."),
    ("PBV-302", 424, 160, "open", "closed", "Vent valve on gas tank PI-302 (line 2). Marked NO: it sits open whenever it has no air.",
     "Line 2 nitrogen escapes to the room, so the tank can't hold pressure.", "Line 2 gas stays in the tank."),
    ("NV-301", 503, 82, "closed", "open", "Needle valve on the nitrogen supply to line 1, just before REG-301.",
     "Nitrogen flows through REG-301 into PI-301 and pressurizes line 1.", "No nitrogen reaches line 1, so nothing pushes its water."),
    ("NV-302", 503, 158, "closed", "open", "Needle valve on the nitrogen supply to line 2, just before REG-302.",
     "Nitrogen flows through REG-302 into PI-302 and pressurizes line 2.", "No nitrogen reaches line 2, so nothing pushes its water."),
    ("HBV-301", 330, 190, "open", "closed", "Hand ball valve on a gas vent line between the two tanks.",
     "Gas bleeds off to the room.", "The gas side is sealed."),
    ("NV-303", 325, 285, "open", "closed", "Needle valve (bleed) on the gas line between the two tanks.",
     "Pressure slowly bleeds off.", "The gas side is sealed."),
    ("PBV-202", 343, 490, "open", "closed", "Crossover valve between the line 1 and line 2 water pipes.",
     "Line 1 and line 2 water mix, so you can't control or measure them separately.", "The two lines stay separate."),
    ("PBV-201", 343, 540, "open", "closed", "Fill valve, used to refill the run tanks from the pump.",
     "The fill line is connected to the run lines, so water can go the wrong way.", "The fill line is shut off for the test."),
    ("HBV-201", 402, 690, "open", "closed", "Hand ball valve that drains the catch tank to the refill pump.",
     "Water drains out of the catch tank, so the load cells can't weigh it.", "The catch tank holds its water so the load cells can weigh it."),
    ("PBV-401", 212, 522, "closed", "fire", "Main valve for line 1. Marked NC: closed whenever it has no air.",
     "Line 1 water flows to the test article.", "Line 1 water stays in WT-201."),
    ("PBV-402", 455, 522, "closed", "fire", "Main valve for line 2. Marked NC: closed whenever it has no air.",
     "Line 2 water flows through FS-102 to the test article.", "Line 2 water stays in WT-202."),
]


def hard_html(cv1, cv2, target, tol, cv_feed=4.0):
    return HARD.replace("__CFG__", json.dumps(dict(
        valves=[dict(id=v[0], x=v[1], y=v[2], start=v[3], goal=v[4], desc=v[5], open=v[6], shut=v[7]) for v in VALVES],
        cv1=cv1, cv2=cv2, target=target, tol=tol, cv_feed=cv_feed)))


HARD = r"""
<link rel="stylesheet" href="/app/static/katex/katex.min.css">
<script src="/app/static/katex/katex.min.js"></script>
<style>
  @font-face {font-family:'Barlow'; font-weight:400; src:url('/app/static/fonts/barlow-latin-400-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow'; font-weight:600; src:url('/app/static/fonts/barlow-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:600; src:url('/app/static/fonts/barlow-condensed-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:700; src:url('/app/static/fonts/barlow-condensed-latin-700-normal.woff2') format('woff2');}
  :root {--line:#C9D5E2; --text:#0F1720; --mute:#5B6777; --ember:#E8571A; --water:#0E9F8E; --good:#16A34A;}
  body {margin:0; font-family:'Barlow',sans-serif; color:var(--text); background:transparent;}
  .wrap {display:grid; grid-template-columns: 1fr 380px; gap:16px; align-items:start;}
  .pid {background:#fff; border:1px solid var(--line); position:relative;}
  .pid svg {display:block; width:100%;}
  .side {display:flex; flex-direction:column; gap:12px;}
  .card {background:#fff; border:1px solid var(--line); padding:16px 18px;}
  .card.on {border:2px solid var(--ember);}
  .card.done {border-color:var(--good);}
  .k {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.16em; font-size:13px; text-transform:uppercase; color:var(--mute);}
  .card.on .k {color:var(--ember);} .card.done .k {color:var(--good);}
  h3 {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; font-size:22px; margin:4px 0 6px 0;}
  p {margin:6px 0; font-size:14.5px; line-height:1.45;}
  .btn {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.1em; text-transform:uppercase; font-size:15px;
        padding:10px 18px; border:1px solid var(--text); background:#fff; color:var(--text); cursor:pointer; margin-top:8px;}
  .btn.go {background:var(--ember); border-color:var(--ember); color:#fff;}
  .btn:disabled {opacity:0.4; cursor:default;}
  .fb {font-size:14.5px; margin-top:8px; padding:8px 10px; border-left:3px solid var(--ember); background:#FFF6F1;}
  .fb.ok {border-color:var(--good); background:#F0FBF4;}
  .row {display:grid; grid-template-columns: 90px 1fr 70px; gap:10px; align-items:center; margin:8px 0; font-size:14px;}
  input[type=range] {width:100%; accent-color:#E8571A;}
  .num {text-align:right; font-variant-numeric:tabular-nums; font-weight:600;}
  .valve {cursor:pointer;}
  .valve .halo {animation: pulse 1.6s ease-in-out infinite; transform-box: fill-box; transform-origin: center;}
  @keyframes pulse {0%,100% {opacity:0.15; transform:scale(0.9)} 50% {opacity:0.6; transform:scale(1.15)}}
  .read {display:grid; grid-template-columns:1fr 1fr; gap:6px; margin-top:8px;}
  .read div {border:1px solid var(--line); padding:6px 8px; font-size:13px; color:var(--mute);}
  .read b {display:block; font-size:19px; color:var(--text); font-variant-numeric:tabular-nums;}
  #tip {min-height:62px;}
  #prize {position:fixed; inset:0; display:none; align-items:center; justify-content:center; flex-direction:column; text-align:center;
          background:rgba(10,14,20,0.88); z-index:20; color:#fff;}
  #prize canvas {position:absolute; inset:0; width:100%; height:100%;}
  #medal {width:240px; height:240px; animation: spin 1.6s cubic-bezier(.2,1.4,.4,1) both;}
  @keyframes spin {0% {transform: scale(0) rotateY(0)} 100% {transform: scale(1) rotateY(720deg)}}
  #prize .t1 {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.3em; color:#FFB020; margin-top:18px; z-index:2;}
  #prize .t2 {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:54px; text-transform:uppercase; z-index:2; line-height:1;}
  #prize .t3 {font-size:18px; color:#D5D7DA; margin:10px 0 18px 0; z-index:2;}
  #prize .btn {z-index:2;}
</style>
<div class="wrap">
  <div class="pid"><svg id="svg" viewBox="95 35 600 690"></svg></div>
  <div class="side">
    <div class="card on" id="c1"><div class="k">Step 1 of 3</div><h3>Line up the valves</h3>
      <p><b>Click</b> a valve to open or close it. <b>Double-click</b> to read what it does.
      <span style="color:var(--water); font-weight:700">Teal = OPEN</span>, <span style="color:#5B6777; font-weight:700">grey = CLOSED</span>.
      The two main valves (PBV-401, PBV-402) stay closed until you fire.</p>
      <div id="tip" class="fb" style="border-color:var(--line); background:#F7FAFD">Double-click any circled valve to see what it does.</div>
      <button class="btn go" id="chk">Check line-up</button><div id="f1"></div></div>
    <div class="card" id="c2"><div class="k">Step 2 of 3</div><h3>Set the regulators</h3>
      <p>Line 2 has to flow <b id="tg"></b>× as much water as line 1 (within ±<span id="tt"></span>%). Each line follows Q = Cv√ΔP, and the two sides of the test article have different Cv.</p>
      <div class="row"><span>REG-301<br><small>line 1</small></span><input type="range" id="p1" min="50" max="650" step="5" value="200" disabled><span class="num" id="v1"></span></div>
      <div class="row"><span>REG-302<br><small>line 2</small></span><input type="range" id="p2" min="50" max="650" step="5" value="200" disabled><span class="num" id="v2"></span></div>
      <p style="font-size:13px; color:var(--mute)">Side Cv: line 1 = <span id="cva"></span>, line 2 = <span id="cvb"></span>.</p></div>
    <div class="card" id="c3"><div class="k">Step 3 of 3</div><h3>Fire each line</h3>
      <p>Fire one line at a time. The stand uses <b>FS-102</b> for flow whenever it's in range (0.26 to 63.4 gpm) and only
      falls back on the <b>load cells</b> when it isn't. Line 1 has no flowmeter, so its flow always comes from the load cells.</p>
      <button class="btn go" id="fire1" disabled>Fire line 1</button> <button class="btn go" id="fire2" disabled>Fire line 2</button>
      <div class="read"><div>PT401 · ΔP line 1<b id="r1">—</b></div><div>PT402 · ΔP line 2<b id="r2">—</b></div>
        <div>Q line 1<b id="q1">—</b><small id="s1"></small></div><div>Q line 2<b id="q2">—</b><small id="s2"></small></div></div>
      <div id="f3"></div></div>
  </div>
</div>
<div id="prize"><canvas id="conf"></canvas>
  <svg id="medal" viewBox="0 0 200 200">
    <defs><radialGradient id="gold" cx="0.35" cy="0.3" r="0.8"><stop offset="0" stop-color="#FFF1B8"/><stop offset="0.5" stop-color="#F5B82E"/><stop offset="1" stop-color="#B7791F"/></radialGradient></defs>
    <path d="M70 0 L100 60 L130 0 L150 0 L115 75 L85 75 L50 0 Z" fill="#E8571A"/>
    <circle cx="100" cy="125" r="70" fill="url(#gold)" stroke="#8A5A12" stroke-width="4"/>
    <circle cx="100" cy="125" r="54" fill="none" stroke="#8A5A12" stroke-width="2" stroke-dasharray="4 4"/>
    <path d="M78 102 H122 V112 H112 V124 L126 150 H74 L88 124 V112 H78 Z" fill="#8A5A12"/>
    <path d="M90 150 L84 170 M100 150 V172 M110 150 L116 170" stroke="#8A5A12" stroke-width="3" stroke-linecap="round"/>
  </svg>
  <div class="t1">PRIZE UNLOCKED</div>
  <div class="t2">Lead Test Conductor</div>
  <div class="t3">You lined up the full stand and hit the target on both lines. <b style="color:#FFB020">+500 points</b></div>
  <button class="btn go" id="claim">Claim prize →</button>
</div>
<script>
const C = __CFG__, $ = id => document.getElementById(id), NS = 'http://www.w3.org/2000/svg';
const state = {}; C.valves.forEach(v => state[v.id] = v.start);
let step = 1, tries = 0, fired = false;
const cvt = cv => 1 / Math.sqrt(1 / (C.cv_feed * C.cv_feed) + 1 / (cv * cv));
$('tg').textContent = C.target.toFixed(2); $('tt').textContent = (C.tol * 100).toFixed(0);
$('cva').textContent = C.cv1.toFixed(3); $('cvb').textContent = C.cv2.toFixed(3);

const svg = $('svg');
svg.innerHTML = `<image href="/app/static/pid_full.png" x="0" y="0" width="1041" height="852"/>
  <g id="flow" style="display:none">
    <path d="M215 398 V607 H318" fill="none" stroke="#0E9F8E" stroke-width="5" stroke-dasharray="10 10" id="fl1"/>
    <path d="M455 398 V607 H363" fill="none" stroke="#0E9F8E" stroke-width="5" stroke-dasharray="10 10" id="fl2"/>
    <path d="M341 630 V690" fill="none" stroke="#0E9F8E" stroke-width="4" stroke-dasharray="6 8" id="fl3"/>
  </g>
  <g id="lbl"><rect x="150" y="408" width="54" height="18" rx="3" fill="#0F1720"/><text x="177" y="421" text-anchor="middle" font-size="11" fill="#fff" font-family="Barlow Condensed" letter-spacing="1">LINE 1</text>
  <rect x="466" y="408" width="54" height="18" rx="3" fill="#0F1720"/><text x="493" y="421" text-anchor="middle" font-size="11" fill="#fff" font-family="Barlow Condensed" letter-spacing="1">LINE 2</text></g>`;
C.valves.forEach(v => {
  const g = document.createElementNS(NS, 'g'); g.setAttribute('class', 'valve'); g.dataset.id = v.id;
  g.innerHTML = `<circle class="halo" cx="${v.x}" cy="${v.y}" r="25" fill="none" stroke-width="3" opacity="0.5"/>
    <circle class="ring" cx="${v.x}" cy="${v.y}" r="19" fill="none" stroke-width="5"/>
    <rect class="pill" x="${v.x - 24}" y="${v.y + (v.id === 'PBV-202' ? -38 : 22)}" width="48" height="15" rx="3"/>
    <text class="pt" x="${v.x}" y="${v.y + (v.id === 'PBV-202' ? -27 : 33)}" text-anchor="middle" font-size="10" font-weight="700" fill="#fff" font-family="Barlow Condensed" letter-spacing="1"></text>
    <circle cx="${v.x}" cy="${v.y}" r="27" fill="rgba(0,0,0,0)"/>`;
  let timer = null;
  g.onclick = () => { clearTimeout(timer); timer = setTimeout(() => click(v), 230); };
  g.ondblclick = () => { clearTimeout(timer); explain(v); };
  svg.appendChild(g); v.g = g;
});
function paint() {
  C.valves.forEach(v => {
    const open = state[v.id] === 'open', col = v.bad ? '#E11D48' : open ? '#0E9F8E' : '#5B6777';
    const r = v.g.querySelector('.ring'), h = v.g.querySelector('.halo');
    r.setAttribute('stroke', col); r.setAttribute('fill', open ? 'rgba(14,159,142,0.22)' : 'rgba(91,103,119,0.15)');
    h.setAttribute('stroke', col);
    v.g.querySelector('.pill').setAttribute('fill', col);
    v.g.querySelector('.pt').textContent = v.bad ? 'WRONG' : open ? 'OPEN' : 'CLOSED';
  });
}
function explain(v) {
  const now = state[v.id] === 'open' ? 'open' : 'closed';
  $('tip').innerHTML = `<b>${v.id}</b> · now ${now}<br>${v.desc}<br><b>Open:</b> ${v.open}<br><b>Closed:</b> ${v.shut}`;
}
function click(v) {
  if (step !== 1) { explain(v); return; }
  if (v.goal === 'fire') { $('tip').innerHTML = `<b>${v.id}</b> · closed<br>Main valves open when you fire, in step 3.`; return; }
  state[v.id] = state[v.id] === 'open' ? 'closed' : 'open'; v.bad = false; paint();
  $('tip').innerHTML = `<b>${v.id}</b> is now <b>${state[v.id].toUpperCase()}</b>. Double-click it to read what that means.`;
}
$('chk').onclick = () => {
  tries++;
  const wrong = C.valves.filter(v => v.goal !== 'fire' && state[v.id] !== v.goal);
  if (!wrong.length) {
    step = 2; $('f1').innerHTML = '<div class="fb ok"><b>Line-up correct.</b> Vents closed, gas supply open, crossover, fill and drain closed.</div>';
    $('chk').disabled = true; $('c1').className = 'card done'; $('c2').className = 'card on'; $('c3').className = 'card on';
    $('p1').disabled = false; $('p2').disabled = false; $('fire1').disabled = false; $('fire2').disabled = false; return;
  }
  if (tries >= 2) wrong.forEach(v => v.bad = true);
  paint();
  $('f1').innerHTML = `<div class="fb"><b>${wrong.length} valve${wrong.length > 1 ? 's are' : ' is'} wrong.</b> ` +
    (tries >= 2 ? 'They are circled in red. Click each one and read what it does.' :
     'Think about it: gas should only go into the tanks, water should only go to the test article, and the catch tank has to hold its water.') + '</div>';
};
function sl() { $('v1').textContent = $('p1').value + ' psig'; $('v2').textContent = $('p2').value + ' psig'; }
$('p1').oninput = sl; $('p2').oninput = sl; sl();

const FM_LO = 0.26, FM_HI = 63.4;                     // SU8621 measuring range (gpm)
let t = 0, res = {1: null, 2: null}, fires = 0;
function anim() { t++; ['fl1', 'fl2'].forEach(id => $(id).style.strokeDashoffset = -t * 2); $('fl3').style.strokeDashoffset = -t * 1.5; requestAnimationFrame(anim); }
function clearRes() {
  res = {1: null, 2: null}; ['r1', 'r2', 'q1', 'q2'].forEach(id => $(id).textContent = '—'); $('s1').textContent = ''; $('s2').textContent = '';
  $('f3').innerHTML = '';
}
$('p1').oninput = () => { sl(); if (res[1]) clearRes(); };
$('p2').oninput = () => { sl(); if (res[2]) clearRes(); };
function fire(n) {
  fires++;
  const P = +$('p' + n).value, cv = n === 1 ? C.cv1 : C.cv2, Q = cvt(cv) * Math.sqrt(P), dp = (Q / cv) ** 2;
  const inRange = n === 2 && Q >= FM_LO && Q <= FM_HI;
  const src = n === 1 ? 'load cells (no flowmeter on line 1)' : inRange ? 'FS-102 (in range)' : 'load cells (FS-102 out of range)';
  res[n] = {P, Q, src};
  const v = n === 1 ? 'PBV-401' : 'PBV-402';
  state['PBV-401'] = state['PBV-402'] = 'closed'; state[v] = 'open'; paint();
  $('flow').style.display = ''; $('fl1').style.display = n === 1 ? '' : 'none'; $('fl2').style.display = n === 2 ? '' : 'none';
  if (!t) anim();
  $('r' + n).textContent = dp.toFixed(1) + ' psi'; $('q' + n).textContent = Q.toFixed(2) + ' gpm'; $('s' + n).textContent = 'from ' + src;
  setTimeout(() => { state[v] = 'closed'; paint(); $('flow').style.display = 'none'; }, 2200);
  if (!res[1] || !res[2]) {
    $('f3').innerHTML = `<div class="fb">Line ${n} done. Now fire line ${n === 1 ? 2 : 1}.</div>`; return;
  }
  const r = res[2].Q / res[1].Q, ok = Math.abs(r / C.target - 1) <= C.tol;
  if (ok) {
    $('f3').innerHTML = `<div class="fb ok"><b>On target.</b> Line 2 ÷ line 1 = ${res[2].Q.toFixed(2)} ÷ ${res[1].Q.toFixed(2)} = ${r.toFixed(3)}.</div>`;
    $('fire1').disabled = $('fire2').disabled = true; $('c3').className = 'card done'; $('c2').className = 'card done';
    window.__res = {p1: res[1].P, p2: res[2].P, ratio: r, q1: res[1].Q, q2: res[2].Q, src1: res[1].src, src2: res[2].src,
                    tries: tries, fires: fires};
    setTimeout(prize, 1400);
  } else {
    const need = (C.target * cvt(C.cv1) / cvt(C.cv2)) ** 2;
    $('f3').innerHTML = `<div class="fb"><b>Line 2 ÷ line 1 = ${r.toFixed(3)}</b>, need ${C.target.toFixed(2)}. ` +
      (r < C.target ? 'Line 2 needs more push: raise REG-302 or lower REG-301.' : 'Line 2 is too strong: lower REG-302 or raise REG-301.') +
      ` Then fire the line you changed again.<br><small>Hint: flow goes with √P, so the ratio depends on REG-302 ÷ REG-301. You need about ${need.toFixed(2)}×.</small></div>`;
  }
}
$('fire1').onclick = () => fire(1); $('fire2').onclick = () => fire(2);
function prize() {
  $('prize').style.display = 'flex';
  const cv = $('conf'), cx = cv.getContext('2d'); cv.width = innerWidth; cv.height = innerHeight;
  const cols = ['#E8571A', '#FFB020', '#0E9F8E', '#FFFFFF', '#7C3AED'];
  const ps = Array.from({length: 180}, () => ({x: Math.random() * cv.width, y: -Math.random() * cv.height, vy: 2 + Math.random() * 4,
    vx: Math.random() * 2 - 1, r: Math.random() * 6.28, s: 4 + Math.random() * 6, c: cols[Math.floor(Math.random() * 5)]}));
  (function f() { cx.clearRect(0, 0, cv.width, cv.height);
    ps.forEach(p => { p.y += p.vy; p.x += p.vx; p.r += 0.1; if (p.y > cv.height) p.y = -10;
      cx.save(); cx.translate(p.x, p.y); cx.rotate(p.r); cx.fillStyle = p.c; cx.fillRect(-p.s / 2, -p.s / 4, p.s, p.s / 2); cx.restore(); });
    requestAnimationFrame(f); })();
}
$('claim').onclick = () => { try { window.parent.postMessage({wfts: Object.assign({type: 'hard_done'}, window.__res || {})}, '*'); } catch (e) {} };
paint();
</script>
"""
