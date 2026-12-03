"""
app.py
WFTS Injector Flow Simulator (AME 310 project, Part F: steady-flow devices + transient tanks)

Run:  streamlit run app.py

Views (st.session_state.view):
    intro          full-screen engine intro; the rocket lifts off and reveals the way in
    stand          the test stand (home page), with a TRY MISSIONS button at the bottom
    missions       mission cards
    mission:<id>   the full stand plus that mission
    learned:<id>   what you learned after a mission

The intro and the live panel run in iframes. They talk to Python by posting messages to this page;
the small "bridge" component below listens for them and hands them over as trigger values.
"""

import json
import os

import streamlit as st

from wfts_intro import intro_html
from wfts_tutorial import tutorial_html
from wfts_stand import StandCfg, stand_panel, reset_ns, record_end, show_html, files_expander
from wfts_missions import PAGES as MISSION_PAGES, missions_grid, learned_page, BY_ID, points, TOTAL_PTS
from wfts_master import master_html

st.set_page_config(page_title="WFTS Injector Flow Simulator", layout="wide", initial_sidebar_state="collapsed")
HERE = os.path.dirname(os.path.abspath(__file__))

st.session_state.setdefault("view", "intro")


def nav(view):
    st.session_state.view = view


# ------------------------------------------------------------------ bridge: iframe messages -> Python
BRIDGE_JS = """
export default function (component) {
  window.__wftsSet = component.setTriggerValue;
  if (window.__wftsBridge) return;
  window.__wftsBridge = true;
  window.addEventListener('message', (e) => {
    const m = e.data && e.data.wfts;
    if (m && window.__wftsSet) window.__wftsSet('event', JSON.stringify(m));
  });
}
"""
_bridge = st.components.v2.component("wfts_bridge", html="<span></span>", js=BRIDGE_JS)
ev = _bridge(key="bridge", on_event_change=lambda: None, height=0)
if ev is not None and getattr(ev, "event", None):
    msg = json.loads(ev.event)
    if msg.get("type") == "enter":
        st.session_state.view = "ask" if not st.session_state.get("asked") else "stand"
    elif msg.get("type") == "hard_done":
        S = st.session_state.setdefault("m_hard", {"step": 99})
        if not S.get("done"):
            S["res"] = {k: v for k, v in msg.items() if k != "type"}
            S["done"] = f"Full stand lined up and both lines on target. Prize won: Lead Test Conductor."
            S["shown"] = True                      # the prize animation already played in the game
        st.session_state.view = "learned:hard"
    elif msg.get("type") == "master_done":
        st.session_state.master_shown = True
        st.session_state.view = "stand"
    elif msg.get("type") == "tutorial_done":
        st.session_state.view = "stand"
    elif msg.get("type") == "end" and msg.get("key"):
        record_end(msg["key"])

# ------------------------------------------------------------------ style
st.markdown("""
<style>
  .block-container {padding-top: 1.4rem; max-width: 1280px;}
  header[data-testid="stHeader"] {background: transparent;}
  div[class*="st-key-bridge"] {display:none;}
  h1, h2, h3 {font-family: 'Barlow Condensed', sans-serif !important; text-transform: uppercase; letter-spacing: 0.02em;}
  .topbar {border-bottom:1px solid #C9D5E2; padding: 4px 0 6px 0; margin-bottom: 8px;}
  .brand {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:22px; letter-spacing:0.18em; text-transform:uppercase; padding-top:6px;}
  .brand i {font-style:normal; color:#E8571A;}
  .brand span {color:#5B6777; font-weight:600; font-size:14px; letter-spacing:0.22em; margin-left:14px;}
  .hero {padding: 26px 0 6px 0;}
  .kick {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.28em; font-size:13px; color:#E8571A; text-transform:uppercase;}
  .hero h1 {font-size: clamp(44px, 5vw, 74px) !important; line-height: 0.95; margin: 10px 0 12px 0; font-weight:700;}
  .hero p {font-size: 18px; color:#3B4654; max-width: 720px;}
  .scrollhint {position: fixed; right: 28px; bottom: 24px; z-index: 50; background:#0F1720; color:#FFFFFF; padding: 10px 16px;
        font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.14em; text-transform:uppercase; font-size:13px;
        box-shadow: 0 6px 18px rgba(15,23,32,0.2); animation: bob 1.8s ease-in-out infinite;}
  .scrollhint b {color:#FF7A45;}
  @keyframes bob {0%,100% {transform: translateY(0)} 50% {transform: translateY(-5px)}}
  .step {font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; letter-spacing:0.06em;
         font-size: 24px; margin: 30px 0 10px 0; display:flex; align-items:center; gap:14px;}
  .step span {color:#E8571A; font-size:15px; letter-spacing:0.14em; border:1px solid #E8571A; padding:2px 8px;}
  .tag-sim {display:inline-block; font-size:11px; letter-spacing:0.16em; color:#E8571A; border:1px solid #F2B79C;
            padding:1px 7px; margin-left:4px; vertical-align:middle; font-weight:600;}
  .card {border:1px solid #C9D5E2; padding:16px 8px 10px 8px; text-align:center; background:#FFFFFF;}
  .card.sel {border:2px solid #E8571A; background:#FFF6F1;}
  .card .name {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.12em; text-transform:uppercase; margin-top:6px;}
  .howto {display:grid; grid-template-columns: repeat(5, 1fr); border:1px solid #C9D5E2; background:#FFFFFF; margin: 10px 0 4px 0;}
  .howto div {padding: 14px 16px; border-right:1px solid #C9D5E2; font-size: 14px; color:#2A3340;}
  .howto div:last-child {border-right:none;}
  .howto b {display:block; font-family:'Barlow Condensed',sans-serif; color:#E8571A; letter-spacing:0.14em; font-size:13px; margin-bottom:4px;}
  .locked {border:1px solid #C9D5E2; background:#FFFFFF; padding:10px 14px;}
  .locked .lab {font-size:14px; color:#3B4654;} .locked .v {font-size:26px; font-weight:600;}
  .locked .lk {font-family:'Barlow Condensed',sans-serif; letter-spacing:0.14em; text-transform:uppercase; font-size:12px; color:#E8571A;}
  .brief {border:1px solid #C9D5E2; border-left:4px solid #E8571A; background:#FFFFFF; padding: 20px 26px; margin: 8px 0 14px 0;}
  .brief h2 {font-size: 38px !important; margin: 4px 0 8px 0; font-weight:700;}
  .brief .goal {font-size: 19px;} .brief .goal span {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.16em;
         text-transform:uppercase; font-size:13px; color:#5B6777; margin-right:12px;}
  .hint {border:1px solid #C9D5E2; background:#FFFFFF; padding:12px 16px; margin:8px 0; font-size:16px;}
  .hint.real {border-color:#F2B79C; background:#FFF6F1;}
  .fb {padding:12px 16px; margin:10px 0; font-size:16px; border:1px solid; background:#FFFFFF;}
  .fb span {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.14em; text-transform:uppercase; margin-right:12px;}
  .fb.ok {border-color:#16A34A;} .fb.ok span {color:#16A34A;}
  .fb.no {border-color:#E8571A;} .fb.no span {color:#E8571A;}
  .check {display:flex; gap:10px; flex-wrap:wrap; margin: 6px 0 4px 0;}
  .check div {flex:1; min-width:240px; border:1px solid #C9D5E2; background:#FFFFFF; padding:10px 14px; font-size:15px; display:flex; gap:10px; align-items:center;}
  .check i {font-style:normal; width:22px; height:22px; border:2px solid #9AA7B6; display:inline-flex; align-items:center; justify-content:center;
            color:#FFFFFF; font-weight:700; flex-shrink:0;}
  .check div.on {border-color:#16A34A;} .check div.on i {background:#16A34A; border-color:#16A34A;}
  .vs {display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:10px 0 2px 0;}
  .vs div {border:1px solid #C9D5E2; background:#FFFFFF; padding:14px 18px; font-size:22px; font-weight:600;}
  .vs div.w {border:2px solid #16A34A;}
  .vs span {display:block; font-family:'Barlow Condensed',sans-serif; letter-spacing:0.14em; text-transform:uppercase; font-size:13px; color:#5B6777;}
  .vs div.w span::after {content:"  ·  more accurate"; color:#16A34A;}
  .refrow {display:grid; grid-template-columns:repeat(5,1fr); gap:8px; margin: 4px 0 8px 0;}
  .refrow div {background:#FFFFFF; border:1px solid #C9D5E2; padding:10px 14px; font-size:24px; font-weight:600;}
  .refrow span {display:block; font-family:'Barlow Condensed',sans-serif; letter-spacing:0.14em; text-transform:uppercase; font-size:13px; color:#5B6777;}
  .done {padding:16px 20px; margin: 14px 0 8px 0; font-size:17px; border:2px solid #16A34A; background:#F0FBF4;}
  .done span {display:block; font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.16em; text-transform:uppercase;
              font-size:15px; margin-bottom:2px; color:#16A34A;}
  .win {position:fixed; inset:0; z-index:99999; display:flex; align-items:center; justify-content:center; text-align:center;
        background:rgba(233,240,247,0.94); animation: winfade 3.4s ease forwards; pointer-events:none;}
  .win span {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.3em; text-transform:uppercase; color:#16A34A; font-size:18px;}
  .win b {display:block; font-family:'Barlow Condensed',sans-serif; font-weight:700; text-transform:uppercase; font-size:150px; line-height:1;
          color:#E8571A; animation: pop 0.6s cubic-bezier(.2,1.6,.4,1);}
  .win p {font-size:20px; color:#2A3340; max-width:700px;}
  @keyframes winfade {0% {opacity:0} 8% {opacity:1} 78% {opacity:1} 100% {opacity:0; visibility:hidden}}
  @keyframes pop {0% {transform:scale(0.6)} 100% {transform:scale(1)}}
  div[class*="st-key-slide"] {background:#FFFFFF; border:1px solid #C9D5E2; border-top:4px solid #E8571A; padding: 30px 40px 26px 40px;
        max-width: 820px; margin: 30px auto; min-height: 360px;}
  div[class*="st-key-slide"] h2 {font-size: 46px !important; font-weight:700; margin: 6px 0 4px 0;}
  div[class*="st-key-slide"] p, div[class*="st-key-slide"] li {font-size: 19px; line-height:1.55;}
  .dots {display:flex; gap:6px; margin-top:14px;} .dots i {width:34px; height:4px; background:#DCE4EE;} .dots i.on {background:#E8571A;}
  .sn {font-family:'Barlow Condensed',sans-serif; color:#5B6777; letter-spacing:0.14em; font-size:13px; margin-top:6px;}
  div[class*="st-key-try_missions"] button {height: 150px; border:1px solid #E8571A !important; background:#E8571A !important; border-radius:2px;}
  div[class*="st-key-try_missions"] button p {font-family:'Barlow Condensed',sans-serif !important; font-size: 52px !important;
        font-weight:700; letter-spacing:0.12em; color:#FFFFFF !important;}
  div[class*="st-key-try_missions"] button:hover {background:#ff6a2f !important;}
  div[class*="st-key-mcard_"] {border:1px solid #C9D5E2; background:#FFFFFF; padding: 22px 22px 18px 22px; min-height: 250px; transition: all 0.2s;}
  div[class*="st-key-mcard_"]:hover {border-color:#E8571A; box-shadow: 0 8px 22px rgba(15,23,32,0.08);}
  .mnum {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:44px; color:#E8571A; line-height:1;
         display:flex; justify-content:space-between; align-items:baseline;}
  .mnum span {font-size:12px; letter-spacing:0.18em; text-transform:uppercase; color:#5B6777;} .mnum span.c {color:#16A34A;}
  .mt {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:28px; text-transform:uppercase; margin: 14px 0 6px 0;}
  .md {color:#3B4654; font-size:15px; min-height: 66px;}
  .learn-head {padding: 18px 0 8px 0;}
  .learn-head h1 {font-size: clamp(44px, 5vw, 70px) !important; margin: 8px 0 4px 0; font-weight:700;}
  .sub2 {color:#3B4654; font-size:18px;}
  div[class*="st-key-lcol_"] {border-top:3px solid #E8571A; background:#FFFFFF; padding: 18px 22px; min-height: 420px;}
  div[class*="st-key-lcol_"] p {font-size:16px; line-height:1.55;}
  .lh {font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.12em; text-transform:uppercase; font-size:20px;}
  .stButton button p {font-family:'Barlow Condensed',sans-serif; font-weight:600; letter-spacing:0.1em; text-transform:uppercase;}
  .chal {font-style:normal; font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:13px; letter-spacing:0.16em;
         text-transform:uppercase; background:#0F1720; color:#FFFFFF; padding:3px 9px; vertical-align:middle; margin-left:10px;}
  .mnum + .chal {display:inline-block; margin:10px 0 0 0;}
  .ptag {font-style:normal; font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:13px; letter-spacing:0.14em;
         border:1px solid #E8571A; color:#E8571A; padding:2px 8px; vertical-align:middle; margin-left:8px;}
  .mnum ~ .ptag, .chal + .ptag {display:inline-block; margin-top:10px;}
  .ptag.gold {border-color:#B7791F; color:#B7791F; background:#FFF7E0;}
  .chal.hard {background:#E8571A;}
  .wp {font-family:'Barlow Condensed',sans-serif; font-weight:700; font-size:34px !important; color:#B7791F !important; letter-spacing:0.08em;}
  .score {display:flex; align-items:center; gap:18px; background:#FFFFFF; border:1px solid #C9D5E2; padding:14px 20px; margin:6px 0 16px 0;}
  .score span {display:block; font-family:'Barlow Condensed',sans-serif; letter-spacing:0.16em; text-transform:uppercase; font-size:12px; color:#5B6777;}
  .score b {font-family:'Barlow Condensed',sans-serif; font-size:34px; color:#E8571A;}
  .score .bar {flex:1; height:10px; background:#E6EDF4;} .score .bar i {display:block; height:100%; background:#E8571A;}
  .master {padding:18px 22px; margin:10px 0; border:2px solid #B7791F; background:#FFF7E0; font-size:17px;}
  .master span {display:block; font-family:'Barlow Condensed',sans-serif; font-weight:700; letter-spacing:0.18em; text-transform:uppercase;
                color:#B7791F; font-size:15px;}
  div[class*="st-key-mcard_hard"] {border:2px solid #0F1720 !important; background:#0F1720 !important; min-height:0 !important; margin-top:8px;}
  div[class*="st-key-mcard_hard"] .mt, div[class*="st-key-mcard_hard"] .md {color:#FFFFFF;}
  div[class*="st-key-mcard_hard"] .mnum span {color:#9AA7B6;}
  div[class*="st-key-mcard_hard"] button {background:#E8571A !important; border-color:#E8571A !important; max-width:320px;}
  div[class*="st-key-mcard_hard"] button p {color:#FFFFFF !important;}
  .pidcap {display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:8px 0 4px 0;}
  .pidcap div {background:#FFFFFF; border:1px solid #C9D5E2; padding:10px 14px; font-size:14px;}
  .pidcap b {font-family:'Barlow Condensed',sans-serif; letter-spacing:0.12em; text-transform:uppercase;}
  .foot {color:#5B6777; font-size:13px; border-top:1px solid #C9D5E2; margin-top:30px; padding-top:14px;}
</style>
""", unsafe_allow_html=True)


def topbar(back=None):
    """Brand on the left; back arrow and nav on the right."""
    c1, c2, c3, c4, c5 = st.columns([4.4, 1.2, 1.1, 1.1, 1.2], vertical_alignment="center")
    c1.markdown(f'<div class="brand"><i>/</i> WFTS <span>Injector flow simulator</span>'
                f'<em class="ptag">{points()} / {TOTAL_PTS} pts</em></div>', unsafe_allow_html=True)
    if back:
        c2.button(back[0], key="nav_back", on_click=nav, args=(back[1],), width="stretch")
    c3.button("Missions", key="nav_m", on_click=nav, args=("missions",), width="stretch")
    c4.button("Tutorial", key="nav_t", on_click=nav, args=("tutorial",), width="stretch")
    c5.button("Replay intro", key="nav_i", on_click=nav, args=("intro",), width="stretch")
    st.markdown('<div class="topbar"></div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ views
view = st.session_state.view

if view == "intro":
    st.markdown("""<style>
      header[data-testid="stHeader"], [data-testid="stToolbar"] {display:none !important;}
      .block-container {padding:0 !important; max-width:100% !important;}
      iframe {position:fixed !important; inset:0 !important; width:100vw !important; height:100vh !important;
              z-index:999990; border:none;}
    </style>""", unsafe_allow_html=True)
    show_html(intro_html(os.path.exists(os.path.join(HERE, "static", "intro.mp4"))), 900)
    st.button("Skip intro", key="skip_fallback", on_click=nav, args=("stand",))   # under the iframe; fallback only

elif view == "ask":
    st.session_state.asked = True
    st.markdown("<div style='height:12vh'></div>", unsafe_allow_html=True)
    with st.container(key="slide"):
        st.markdown('<div class="kick">Before you start</div><h2>Want a quick tour of the stand?</h2>', unsafe_allow_html=True)
        st.markdown("Two minutes. We'll go part by part through the test stand: the injectors, what Cv is, and how the "
                    "stand measures it with the load cells and the flowmeter.")
        c1, c2, _ = st.columns([1.3, 1.3, 1])
        c1.button("Show me around →", key="ask_yes", type="primary", on_click=nav, args=("tutorial",), width="stretch")
        c2.button("Skip, go to the stand", key="ask_no", on_click=nav, args=("stand",), width="stretch")

elif view == "master":
    st.markdown("""<style>
      header[data-testid="stHeader"], [data-testid="stToolbar"] {display:none !important;}
      .block-container {padding:0 !important; max-width:100% !important;}
      iframe {position:fixed !important; inset:0 !important; width:100vw !important; height:100vh !important;
              z-index:999990; border:none;}
    </style>""", unsafe_allow_html=True)
    show_html(master_html(points(), TOTAL_PTS), 900)

elif view == "tutorial":
    st.markdown("""<style>
      header[data-testid="stHeader"], [data-testid="stToolbar"] {display:none !important;}
      .block-container {padding:0 !important; max-width:100% !important;}
      iframe {position:fixed !important; inset:0 !important; width:100vw !important; height:100vh !important;
              z-index:999990; border:none;}
    </style>""", unsafe_allow_html=True)
    show_html(tutorial_html(), 900)

elif view == "stand":
    topbar()
    st.markdown('<div class="hero"><div class="kick">USC Liquid Propulsion Lab · Water Flow Test Stand</div>'
                '<h1>Measure an injector</h1>'
                '<p>Pick an injector, set the stand, and open the valve. Water goes through the injector, the load cells '
                'and the flowmeter measure it, and you get its Cv.</p></div>', unsafe_allow_html=True)
    st.markdown('<div class="howto">'
                '<div><b>01</b>Pick an injector.</div>'
                '<div><b>02</b>Set pressure, flow time and water.</div>'
                '<div><b>03</b>Open PBV-402 and watch. Pause any time.</div>'
                '<div><b>04</b>Load-cell Q and Cv show up when the test ends.</div>'
                '<div><b>05</b>Click a part to see what it is. Double-click a value for the math.</div>'
                '</div>', unsafe_allow_html=True)
    st.markdown('<div class="scrollhint">Scroll down for <b>missions</b> ↓</div>', unsafe_allow_html=True)
    if st.toggle("Show the full P&ID (lines 1 and 2)", key="show_pid"):
        st.image(os.path.join(HERE, "static", "pid_full.png"), width="stretch")
        st.markdown('<div class="pidcap"><div><b>Line 1 · fuel side</b><br>PI-301 → REG-301 → WT-201 → PBV-401 → PT401 → test article</div>'
                    '<div><b>Line 2 · ox side</b><br>PI-302 → REG-302 → WT-202 → PBV-402 → FS-102 → PT402 → test article</div></div>',
                    unsafe_allow_html=True)
        st.caption("The simulator below runs line 2. Hard mode (mission 07) uses both lines.")
    stand_panel(StandCfg(ns="stand", thermo=True))
    st.button("Clear my tests and reset", key="clear", on_click=reset_ns, args=("stand",))
    st.markdown("The load cells aren't very accurate, which is why the FS-102 flowmeter was needed.")
    st.markdown("<div style='height:30px'></div>", unsafe_allow_html=True)
    st.button("TRY MISSIONS →", key="try_missions", on_click=nav, args=("missions",), width="stretch")
    files_expander()
    st.markdown('<div class="foot">AME 310 · Part F · Steady-flow devices and transient tanks. '
                'Injector Cv values come from real LPL test files.</div>', unsafe_allow_html=True)

elif view == "missions":
    topbar(back=("← Test stand", "stand"))
    missions_grid(nav)

elif view.startswith("mission:"):
    mid = view.split(":", 1)[1]
    if mid not in MISSION_PAGES:
        nav("missions")
        st.rerun()
    topbar(back=("← Test stand", "stand"))
    st.button("← All missions", key="nav_all", on_click=nav, args=("missions",))
    MISSION_PAGES[mid](nav)

elif view.startswith("learned:"):
    mid = view.split(":", 1)[1]
    topbar(back=("← Test stand", "stand"))
    learned_page(mid if mid in BY_ID else "cv", nav)
