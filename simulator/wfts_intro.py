"""
wfts_intro.py
Full-screen intro: a methane engine firing, the mixture question, the user sets the two injector
Cv values, and on the right mix the rocket lifts off and reveals the way into the simulator.

Numbers used:
  - Mixture ratio 3.6 kg LOX per kg methane: a typical methane/oxygen operating point
    (stoichiometric is 4.0; engines run a little fuel-rich).
  - Specific gravities: LOX 1.14, liquid methane 0.42.
  - mdot ~ Cv * sqrt(SG * dP), so with the same dP on both sides:
        O/F = (Cv_ox / Cv_fuel) * sqrt(SG_ox / SG_fuel)
    Assumes single-phase liquid, no cavitation, same dP across both injector sides.
The engine and rocket are drawn here; no outside footage is used. If static/intro.mp4 exists, it
plays muted behind the scene.
"""

def intro_html(has_video=False):
    return INTRO.replace("__VIDEO__", "true" if has_video else "false")


INTRO = r"""
<style>
  @font-face {font-family:'Barlow'; font-weight:400; src:url('/app/static/fonts/barlow-latin-400-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow'; font-weight:500; src:url('/app/static/fonts/barlow-latin-500-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:600; src:url('/app/static/fonts/barlow-condensed-latin-600-normal.woff2') format('woff2');}
  @font-face {font-family:'Barlow Condensed'; font-weight:700; src:url('/app/static/fonts/barlow-condensed-latin-700-normal.woff2') format('woff2');}
  html, body {margin:0; height:100%; background:#000; overflow:hidden; font-family:'Barlow',sans-serif; color:#EDEDEB;}
  #stage {position:relative; width:100%; height:100vh; overflow:hidden; background:radial-gradient(ellipse at 70% 110%, #1a0c05 0%, #050505 55%, #000 100%);}
  #bgv {position:absolute; inset:0; width:100%; height:100%; object-fit:cover; opacity:0.45; display:none;}
  canvas#stars {position:absolute; inset:0; width:100%; height:100%;}
  svg#scene {position:absolute; inset:0; width:100%; height:100%;}
  .kicker {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.28em; font-size:13px; color:#FF5F1F; text-transform:uppercase;}
  #copy {position:absolute; left:7vw; top:15vh; width:min(560px, 46vw); z-index:3;}
  h1 {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; letter-spacing:0.01em;
      font-size:clamp(40px, 5.2vw, 76px); line-height:0.95; margin:16px 0 22px 0;}
  h1 span {opacity:0; display:inline-block; transform:translateY(14px); transition:all 0.6s ease;}
  h1 span.in {opacity:1; transform:none;}
  .sub {font-size:18px; line-height:1.5; color:#C9CBCF; opacity:0; transition:opacity 0.8s ease; max-width:520px;}
  .sub.in {opacity:1;}
  #panel {margin-top:28px; opacity:0; transition:opacity 0.8s ease; pointer-events:none;}
  #panel.in {opacity:1; pointer-events:auto;}
  .row {display:grid; grid-template-columns:120px 1fr 56px; gap:14px; align-items:center; margin:12px 0;}
  .lab {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.14em; font-size:13px; text-transform:uppercase; color:#8B8F98;}
  .num {font-variant-numeric:tabular-nums; font-size:16px; text-align:right;}
  input[type=range] {width:100%; accent-color:#FF5F1F;}
  #of {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:64px; line-height:1; font-variant-numeric:tabular-nums;}
  #status {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.16em; text-transform:uppercase; font-size:15px; margin-top:6px; min-height:20px;}
  .btn {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.16em; text-transform:uppercase; font-size:16px;
        padding:14px 30px; border:1px solid #EDEDEB; background:transparent; color:#EDEDEB; cursor:pointer; border-radius:2px;}
  .btn:hover {border-color:#FF5F1F; color:#FF5F1F;}
  .btn.hot {background:#FF5F1F; border-color:#FF5F1F; color:#0a0a0a;} .btn.hot:hover {background:#ff7a45; color:#0a0a0a;}
  #launch {margin-top:22px; display:none;}
  #skip {position:absolute; top:22px; right:28px; z-index:5; font-size:13px; padding:9px 18px;}
  #final {position:absolute; inset:0; display:flex; flex-direction:column; align-items:center; justify-content:center; text-align:center;
          opacity:0; pointer-events:none; transition:opacity 1.2s ease; z-index:4;}
  #final.in {opacity:1; pointer-events:auto;}
  #final h2 {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; font-size:clamp(34px, 4.4vw, 64px);
             line-height:1; margin:14px 0 18px 0; max-width:900px;}
  #final p {font-size:19px; color:#C9CBCF; max-width:620px; line-height:1.5; margin:0 0 34px 0;}
  #final .btn {font-size:20px; padding:18px 40px;}
  .shake {animation:shake 0.12s infinite;}
  @keyframes shake {0%{transform:translate(1px,1px)} 50%{transform:translate(-1px,-2px)} 100%{transform:translate(-2px,1px)}}
</style>
<div id="stage">
  <video id="bgv" autoplay muted loop playsinline></video>
  <canvas id="stars"></canvas>
  <svg id="scene" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice"></svg>
  <button class="btn" id="skip">Skip intro →</button>
  <div id="copy">
    <div class="kicker">USC Liquid Propulsion Lab · Water Flow Test Stand</div>
    <h1 id="h1"></h1>
    <p class="sub" id="sub1">A methane engine burns about <b>3.6 kg of liquid oxygen for every 1 kg of methane</b>.
       The injector sets that mix: its flow coefficient, <b>Cv</b>, decides how much of each gets through.</p>
    <div id="panel">
      <div class="row"><span class="lab">LOX Cv</span><input type="range" id="sOx" min="0.30" max="2.00" step="0.01" value="0.60"><span class="num" id="vOx"></span></div>
      <div class="row"><span class="lab">Methane Cv</span><input type="range" id="sF" min="0.30" max="1.20" step="0.01" value="0.55"><span class="num" id="vF"></span></div>
      <div class="lab" style="margin-top:18px;">Oxygen : methane, target 3.6</div>
      <div id="of"></div>
      <div id="status"></div>
      <button class="btn hot" id="launch">Launch →</button>
    </div>
  </div>
  <div id="final">
    <div class="kicker">The Water Flow Test Stand</div>
    <h2>Every injector is a little different</h2>
    <p>So before it ever flies, we push water through it and measure its Cv. Your turn.</p>
    <button class="btn hot" id="enter">Enter the simulator →</button>
  </div>
</div>
<script>
const $ = id => document.getElementById(id);
const SG_OX = 1.14, SG_F = 0.42, TARGET = 3.6, BAND = 0.12;
const HAS_VIDEO = __VIDEO__;
let cvOx = 0.60, cvF = 0.55, tick = 0, phase = 'idle', liftT = 0, lifted = false;
const send = type => { try { window.parent.postMessage({wfts: {type}}, '*'); } catch (e) {} };
$('skip').onclick = () => send('enter'); $('enter').onclick = () => send('enter');
if (HAS_VIDEO) { const v = $('bgv'); v.src = '/app/static/intro.mp4'; v.style.display = 'block'; }

// headline, word by word
const words = 'How do you control what goes into a rocket engine?'.split(' ');
$('h1').innerHTML = words.map(w => `<span>${w}&nbsp;</span>`).join('');
const spans = [...$('h1').querySelectorAll('span')];
spans.forEach((s, i) => setTimeout(() => s.classList.add('in'), 400 + i * 140));
setTimeout(() => $('sub1').classList.add('in'), 400 + words.length * 140 + 300);
setTimeout(() => $('panel').classList.add('in'), 400 + words.length * 140 + 1100);

// stars
const cv = $('stars'), cx = cv.getContext('2d');
let stars = [];
function sizeStars() { cv.width = cv.clientWidth; cv.height = cv.clientHeight;
  stars = Array.from({length: 220}, () => ({x: Math.random() * cv.width, y: Math.random() * cv.height, r: Math.random() * 1.2 + 0.2, p: Math.random() * 6})); }
sizeStars(); window.addEventListener('resize', sizeStars);

const of = () => (cvOx / cvF) * Math.sqrt(SG_OX / SG_F);
function ui() {
  const r = of(), ok = Math.abs(r - TARGET) <= BAND;
  $('vOx').textContent = cvOx.toFixed(2); $('vF').textContent = cvF.toFixed(2);
  $('of').textContent = r.toFixed(2) + ' : 1';
  $('of').style.color = ok ? '#FF5F1F' : '#EDEDEB';
  $('status').innerHTML = ok ? '<span style="color:#FF5F1F">Mix locked. Clean burn.</span>'
    : r < TARGET ? '<span style="color:#FBBF24">Fuel-rich · sooty, wasted methane</span>'
                 : '<span style="color:#FB7185">Oxygen-rich · running hot, eating the engine</span>';
  $('launch').style.display = ok && !lifted ? 'inline-block' : 'none';
}
$('sOx').oninput = e => { cvOx = +e.target.value; ui(); };
$('sF').oninput = e => { cvF = +e.target.value; ui(); };
$('launch').onclick = () => { lifted = true; phase = 'lift'; liftT = 0; ui(); $('copy').style.transition = 'opacity 0.8s'; $('copy').style.opacity = 0;
  $('skip').style.display = 'none'; $('stage').classList.add('shake'); };
ui();

// ---------------------------------------------------------------- scene
const X = 1130;                                  // rocket centre line
function plume(r, len, k) {
  const ok = Math.abs(r - TARGET) <= BAND;
  let core = '#FFF4E0', mid = '#FFB020', edge = '#FF5F1F', soot = 0, glow = 0;
  if (!ok && r < TARGET) { core = '#FFD08A'; mid = '#FF7A1A'; edge = '#B33A0A'; soot = Math.min(1, (TARGET - r) / 1.5); }
  if (!ok && r > TARGET) { core = '#FFFFFF'; mid = '#E9D5FF'; edge = '#C084FC'; glow = Math.min(1, (r - TARGET) / 1.5); }
  const L = len * (ok ? 1 : r < TARGET ? 0.8 : 1.1), f = 10 * Math.sin(tick / 2.3) + 6 * Math.sin(tick / 1.3);
  let s = `<g style="mix-blend-mode:screen">
    <path d="M${X - 64} 700 Q${X - 120} ${700 + L * 0.5} ${X} ${700 + L + f} Q${X + 120} ${700 + L * 0.5} ${X + 64} 700 Z" fill="${edge}" opacity="0.55"/>
    <path d="M${X - 52} 700 Q${X - 80} ${700 + L * 0.45} ${X} ${700 + L * 0.85 + f} Q${X + 80} ${700 + L * 0.45} ${X + 52} 700 Z" fill="${mid}" opacity="0.75"/>
    <path d="M${X - 36} 700 Q${X - 40} ${700 + L * 0.35} ${X} ${700 + L * 0.6 + f / 2} Q${X + 40} ${700 + L * 0.35} ${X + 36} 700 Z" fill="${core}" opacity="0.95"/>`;
  if (ok) for (let i = 1; i <= 4; i++) s += `<ellipse cx="${X}" cy="${700 + i * L * 0.15}" rx="${16 - i * 2}" ry="${8 - i}" fill="#FFFFFF" opacity="${0.85 - i * 0.15}"/>`;
  s += '</g>';
  if (soot > 0) for (let i = 0; i < 6; i++) { const p = ((tick * 0.6 + i * 37) % 160) / 160;
    s += `<circle cx="${X + Math.sin(i * 7 + tick / 20) * 40 * p}" cy="${700 + L * 0.5 + p * 220}" r="${20 + p * 60}" fill="#2a2420" opacity="${soot * 0.5 * (1 - p)}"/>`; }
  return {svg: s, glow};
}
function rocket(dy, r) {
  const g = plume(r, phase === 'lift' ? 360 + liftT * 4 : 260, 1);
  const hot = g.glow;
  return `<g transform="translate(0 ${dy})">
    ${g.svg}
    <!-- body -->
    <rect x="${X - 90}" y="-900" width="180" height="1360" fill="#E8E8E6"/>
    <rect x="${X - 90}" y="-900" width="18" height="1360" fill="#C9C9C6"/>
    <rect x="${X - 90}" y="250" width="180" height="22" fill="#1b1d21"/>
    <text x="${X}" y="120" text-anchor="middle" font-family="Barlow Condensed" font-weight="700" font-size="40" fill="#1b1d21" letter-spacing="10" transform="rotate(-90 ${X} 120)">LPL</text>
    <!-- engine bay cutaway -->
    <rect x="${X - 90}" y="272" width="180" height="250" fill="#0d0f12" stroke="#3a3f47"/>
    <path d="M${X - 90} 272 Q${X - 45} 320 ${X - 8} 272 Z" fill="#12353a" stroke="#2DD4BF" stroke-width="1.5"/>
    <path d="M${X + 8} 272 Q${X + 45} 320 ${X + 90} 272 Z" fill="#3a2a10" stroke="#FBBF24" stroke-width="1.5"/>
    <text x="${X - 48}" y="292" text-anchor="middle" font-family="Barlow Condensed" font-weight="600" font-size="13" fill="#2DD4BF" letter-spacing="2">LOX</text>
    <text x="${X + 48}" y="292" text-anchor="middle" font-family="Barlow Condensed" font-weight="600" font-size="13" fill="#FBBF24" letter-spacing="2">CH4</text>
    <path d="M${X - 48} 300 V430 H${X - 22} V500" stroke="#164e4a" stroke-width="9" fill="none"/>
    <path d="M${X + 48} 300 V430 H${X + 22} V500" stroke="#4a3510" stroke-width="9" fill="none"/>
    <path d="M${X - 48} 300 V430 H${X - 22} V500" stroke="#2DD4BF" stroke-width="3" fill="none" stroke-dasharray="8 10" stroke-dashoffset="${-tick * 3}"/>
    <path d="M${X + 48} 300 V430 H${X + 22} V500" stroke="#FBBF24" stroke-width="3" fill="none" stroke-dasharray="8 10" stroke-dashoffset="${-tick * 3}"/>
    <text x="${X - 76}" y="420" font-family="Barlow" font-size="12" fill="#2DD4BF">Cv ${cvOx.toFixed(2)}</text>
    <text x="${X + 30}" y="420" font-family="Barlow" font-size="12" fill="#FBBF24">Cv ${cvF.toFixed(2)}</text>
    <!-- injector plate -->
    <rect x="${X - 56}" y="500" width="112" height="16" fill="#FF5F1F"/>
    ${[0,1,2,3,4,5].map(i => `<circle cx="${X - 45 + i * 18}" cy="508" r="3" fill="#0a0a0a"/>`).join('')}
    <text x="${X + 104}" y="513" font-family="Barlow Condensed" font-weight="600" font-size="14" letter-spacing="3" fill="#FF5F1F">INJECTOR</text>
    <line x1="${X + 60}" y1="508" x2="${X + 98}" y2="508" stroke="#FF5F1F" stroke-width="1"/>
    <!-- chamber + nozzle -->
    <path d="M${X - 56} 516 H${X + 56} V585 Q${X + 56} 600 ${X + 30} 610 L${X + 24} 614 H${X - 24} L${X - 30} 610 Q${X - 56} 600 ${X - 56} 585 Z"
          fill="${hot > 0 ? `rgb(${60 + hot * 160},${40 + hot * 20},${40})` : '#2a2d33'}" stroke="#6E737C"/>
    ${[0,1,2,3,4,5].map(i => `<line x1="${X - 45 + i * 18}" y1="520" x2="${X - 45 + i * 18 + (i - 2.5) * 3}" y2="${560 + 6 * Math.sin(tick / 2 + i)}" stroke="#E5E7EB" stroke-width="1.5" opacity="0.6"/>`).join('')}
    <path d="M${X - 24} 614 L${X - 66} 700 H${X + 66} L${X + 24} 614 Z" fill="#3a3d44" stroke="#6E737C"/>
    <path d="M${X - 24} 614 L${X - 66} 700 H${X - 50} L${X - 16} 614 Z" fill="#4a4e57"/>
  </g>`;
}
function smoke(t) {
  let s = '';
  for (let i = 0; i < 14; i++) { const a = (i / 14) * Math.PI, sp = Math.min(1, t / 90);
    s += `<circle cx="${X + Math.cos(a) * (60 + sp * 520) * (i % 2 ? 1 : -1)}" cy="${860 - Math.sin(a) * 30 * sp}" r="${50 + sp * 120 + (i % 3) * 20}"
          fill="#3b3733" opacity="${0.55 * sp * (1 - Math.min(1, Math.max(0, t - 160) / 120))}"/>`; }
  return s;
}
function frame() {
  tick++;
  cx.clearRect(0, 0, cv.width, cv.height);
  for (const s of stars) { cx.globalAlpha = 0.35 + 0.35 * Math.sin(tick / 30 + s.p); cx.fillStyle = '#fff'; cx.beginPath(); cx.arc(s.x, s.y, s.r, 0, 7); cx.fill(); }
  let dy = 0;
  if (phase === 'lift') {
    liftT++;
    dy = -Math.pow(Math.max(0, liftT - 25), 2) * 0.12;
    if (liftT > 70) $('stage').classList.remove('shake');
    if (dy < -1800 && !$('final').classList.contains('in')) $('final').classList.add('in');
  }
  const glowR = of() > TARGET + BAND ? 0.25 : 0.12;
  $('scene').innerHTML = `
    <defs><radialGradient id="gl" cx="0.5" cy="0.5" r="0.5"><stop offset="0" stop-color="#FF5F1F" stop-opacity="${glowR}"/><stop offset="1" stop-color="#FF5F1F" stop-opacity="0"/></radialGradient></defs>
    <ellipse cx="${X}" cy="${820 + dy * 0.2}" rx="520" ry="260" fill="url(#gl)"/>
    ${dy > -2600 ? rocket(dy, of()) : ''}
    ${phase === 'lift' ? smoke(liftT) : ''}
    <rect x="0" y="870" width="1600" height="30" fill="#050505"/>`;
  requestAnimationFrame(frame);
}
frame();
</script>
"""
