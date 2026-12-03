"""
wfts_missions.py
Missions: short learning games on the full test stand. Each one has
  - a click-through intro that explains what you need, one step at a time
  - the mission panel (goal, feedback after every test, hints) on top of the full stand
  - a SUCCESS screen when you pass, then a "What you learned" page with what you did,
    what the simulator did, and the theory behind it.
No limit on tries, and nothing to calculate by hand. Every test is simulated, built on the real Cv of
each injector (data/injectors.csv).
"""

import random

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from wfts_stand import StandCfg, stand_panel, files_expander, show_html, INJ, LETTERS, INJ_COLOR, MANIFEST, RUNS, HERE
from wfts_hard import hard_html
import os
from wfts_faults import FAULTS, HINTS, EXPLAIN, REAL, scenario

TARGET_Q = 9.8               # gpm, typical test flow in the flowmeter CDR
TARGET_TOL = 0.05            # ±5 %
DRY_GOAL_S = 17.0            # s of steady data, Injector E at 400 psig with a full 7 gal tank
BANDS = [("low", 25, 150), ("medium", 155, 350), ("high", 355, 650)]
BROKE_ROUNDS = 3
FS = 63.4

MISSIONS = [
    dict(id="cv", title="Cv stays the same", pts=100, blurb="Test one injector at low, medium and high pressure. Watch the flow change while Cv doesn't."),
    dict(id="name", title="Name that injector", pts=100, blurb="A mystery injector is on the stand. Run a test and figure out which one it is."),
    dict(id="flow", title="Hit the test flow", pts=150, blurb=f"Find the pressure that gives exactly {TARGET_Q} gpm."),
    dict(id="dry", title="Don't run dry", pts=150, blurb="The tank only holds 7 gal. Get the longest test you can without running out."),
    dict(id="sensor", title="Which sensor wins?", pts=200, blurb="Run any test and call it: were the load cells or the flowmeter more accurate?"),
    dict(id="broke", title="What broke?", pts=300, blurb="Three tests went wrong. Read the stand and find what broke in each.", challenge=True),
    dict(id="hard", title="Hard mode: the full stand", pts=500, hard=True,
         blurb="The whole P&ID, both water lines. Line up every valve, set both regulators, and flow both lines on target. Win the prize."),
]
TOTAL_PTS = sum(m["pts"] for m in MISSIONS)


def points():
    return sum(m["pts"] for m in MISSIONS if st.session_state.get(f"m_{m['id']}", {}).get("done"))


def all_done():
    return all(st.session_state.get(f"m_{m['id']}", {}).get("done") for m in MISSIONS)


def master_button(nav, key):
    """Shown once every challenge is done and the reward hasn't been watched yet."""
    if all_done():
        seen = st.session_state.get("master_shown")
        st.markdown('<div class="master"><span>Every challenge complete</span>You have all '
                    f'{TOTAL_PTS} points. ' + ("You're a WFTS Master." if seen else "Your reward is waiting.") + '</div>',
                    unsafe_allow_html=True)
        st.button("Watch it again" if seen else "Unlock WFTS Master →", key=key, type="primary", on_click=nav, args=("master",))
BY_ID = {m["id"]: m for m in MISSIONS}


# ================================================================ helpers
def _S(mid, factory):
    k = f"m_{mid}"
    if k not in st.session_state:
        st.session_state[k] = factory()
    return st.session_state[k]


def restart(mid):
    st.session_state.pop(f"m_{mid}", None)


def _runs(ns):
    return st.session_state.setdefault("runs", {}).get(ns, [])


def _succeed(S, detail):
    if not S.get("done"):
        S["done"] = detail


def fb(ok, text):
    """Feedback line after a test: green tick or orange 'not yet'."""
    st.markdown(f'<div class="fb {"ok" if ok else "no"}"><span>{"Passed" if ok else "Not yet"}</span>{text}</div>',
                unsafe_allow_html=True)


def checklist(items):
    st.markdown('<div class="check">' + "".join(
        f'<div class="{"on" if done else ""}"><i>{"✓" if done else ""}</i>{text}</div>' for text, done in items)
        + '</div>', unsafe_allow_html=True)


def hints(mid, lines):
    """Hints, one at a time."""
    k = f"hints_{mid}"
    n = st.session_state.get(k, 0)
    with st.expander(f"Hints ({len(lines)})", expanded=n > 0):
        for i, h in enumerate(lines[:n], 1):
            st.markdown(f"**Hint {i}.** {h}")
        if n < len(lines):
            if st.button("Show a hint" if n == 0 else "Show another hint", key=f"{k}_b"):
                st.session_state[k] = n + 1
                st.rerun()


def header(mid, goal):
    n = [x["id"] for x in MISSIONS].index(mid) + 1
    m = BY_ID[mid]
    ch = (' <em class="chal">Challenge</em>' if m.get("challenge") else "") + (' <em class="chal hard">Hard mode</em>' if m.get("hard") else "")
    ch += f' <em class="ptag">{m["pts"]} pts</em>'
    st.markdown(f'<div class="brief"><div class="kick">Mission {n:02d}</div><h2>{BY_ID[mid]["title"]}{ch}</h2>'
                f'<div class="goal"><span>Goal</span>{goal}</div></div>', unsafe_allow_html=True)


def win(mid, S, nav):
    """SUCCESS screen once, then a banner with the way to the learned page."""
    if not S.get("done"):
        return
    if not S.get("shown"):
        S["shown"] = True
        st.markdown(f'<div class="win"><div><span>Mission complete</span><b>Success</b><p>{S["done"]}</p>'
                    f'<p class="wp">+{BY_ID[mid]["pts"]} points</p></div></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="done"><span>Mission complete</span>{S["done"]}</div>', unsafe_allow_html=True)
    c1, c2, _ = st.columns([1.3, 1, 2])
    c1.button("See what you learned →", key=f"learn_{mid}", type="primary", on_click=nav, args=(f"learned:{mid}",),
              width="stretch")
    c2.button("All missions", key=f"all_{mid}", width="stretch", on_click=nav, args=("missions",))


def intro(mid, slides, S):
    """Click-through intro. Returns True once the user has started the mission."""
    step = S.setdefault("step", 0)
    if step >= len(slides):
        return True
    n = [x["id"] for x in MISSIONS].index(mid) + 1
    title, body, *fig = slides[step]
    with st.container(key="slide"):
        dots = "".join(f'<i class="{"on" if i <= step else ""}"></i>' for i in range(len(slides)))
        st.markdown(f'<div class="kick">Mission {n:02d} · {BY_ID[mid]["title"]}</div><div class="dots">{dots}</div>'
                    f'<div class="sn">{step + 1} / {len(slides)}</div><h2>{title}</h2>', unsafe_allow_html=True)
        st.markdown(body)
        if fig and isinstance(fig[0], str):
            st.image(fig[0], width="stretch")
        elif fig:
            st.plotly_chart(fig[0](), width="stretch", config={"staticPlot": True})
        c1, c2, _, c4 = st.columns([1, 1.4, 2, 1])
        if step > 0 and c1.button("← Back", key=f"sl_b_{mid}", width="stretch"):
            S["step"] = step - 1
            st.rerun()
        last = step == len(slides) - 1
        if c2.button("Start mission →" if last else "Next →", key=f"sl_n_{mid}", type="primary", width="stretch"):
            S["step"] = step + 1
            st.rerun()
        if not last and c4.button("Skip intro", key=f"sl_s_{mid}", width="stretch"):
            S["step"] = len(slides)
            st.rerun()
    return False


def _fig(height=300):
    fig = go.Figure()
    fig.update_layout(height=height, template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
                      font=dict(family="Barlow, sans-serif", size=13, color="#2A3340"), margin=dict(l=60, r=20, t=40, b=50),
                      legend=dict(orientation="h", x=0.5, xanchor="center", y=1.02, yanchor="bottom"))
    fig.update_xaxes(gridcolor="#DCE4EE", zeroline=False)
    fig.update_yaxes(gridcolor="#DCE4EE", zeroline=False)
    return fig


def lc_unc(letter):
    return float(INJ.loc[letter, "cv_unc_pct"])


def fm_unc(letter, q):
    """Flowmeter Cv uncertainty: SU8621 spec on Q, plus the same PT402 error as the load cells."""
    spec = (0.01 * q + 0.005 * FS) / q * 100
    return float(np.sqrt(spec ** 2 + (0.5 * INJ.loc[letter, "p_unc_pct"]) ** 2))


def _bottom():
    files_expander()


# ================================================================ 1. Cv stays the same
SL_CV = [
    ("What is Cv?",
     "Every injector has a **flow coefficient, Cv**. It's one number that says how easily water gets through it. "
     "Bigger holes mean a bigger Cv and more flow."),
    ("The one formula",
     "Flow and pressure are tied together by\n\n$$Q = C_v\\sqrt{\\Delta P}$$\n\n"
     "**Q** is the flow in gallons per minute and **ΔP** is how hard the water is pushed through the injector, in psi. "
     "The stand measures Q and ΔP and works out Cv for you."),
    ("How to run a test",
     "1. Set the **regulator pressure** slider.\n2. Press **Open PBV-402** and watch the water move.\n"
     "3. When the test ends, **Q** and **Cv** appear in the boxes above the drawing. "
     "Drag the time bar to the end if you don't want to wait."),
    ("Your mission",
     "Test the same injector at a **low** (150 psig or less), **medium** (155 to 350) and **high** (355 or more) pressure. "
     "The flow will change a lot. Watch what Cv does."),
]


def m_cv(nav):
    S = _S("cv", lambda: dict(inj=random.choice(LETTERS), uid=random.randrange(10**6)))
    if not intro("cv", SL_CV, S):
        return
    ns = f"cv_{S['uid']}"
    L = S["inj"]
    header("cv", f"Test Injector {L} at a low, medium and high pressure.")
    tests = [r for r in _runs(ns) if r["cv"]]
    hit = {b: next((t for t in tests if lo <= t["p"] <= hi), None) for b, lo, hi in BANDS}
    checklist([(f"{b.capitalize()} pressure ({lo} to {hi} psig)" + (f": Q = {hit[b]['q']:.2f} gpm, Cv = {hit[b]['cv']:.3f}"
                                                                  if hit[b] else ""), hit[b] is not None)
               for b, lo, hi in BANDS])
    if tests:
        t = tests[-1]
        band = next(b for b, lo, hi in BANDS if lo <= t["p"] <= hi)
        fb(True, f"Test at {t['p']:.0f} psig ({band} pressure): Q = {t['q']:.2f} gpm, Cv = {t['cv']:.3f}.")
    if all(hit.values()):
        qs, cvs = [hit[b]["q"] for b, *_ in BANDS], [hit[b]["cv"] for b, *_ in BANDS]
        S["summary"] = dict(p=[hit[b]["p"] for b, *_ in BANDS], q=qs, cv=cvs)
        _succeed(S, f"Flow went from {min(qs):.1f} to {max(qs):.1f} gpm, but Cv stayed between {min(cvs):.3f} and {max(cvs):.3f}.")
    if tests:
        c1, c2 = st.columns(2)
        dp = np.array([t["dp"] for t in tests]); q = np.array([t["q"] for t in tests]); cv = np.array([t["cv"] for t in tests])
        cv_fit = float(np.mean(cv))
        f1 = _fig()
        xs = np.linspace(0, max(650, dp.max() * 1.1), 200)
        f1.add_trace(go.Scatter(x=xs, y=cv_fit * np.sqrt(xs), mode="lines", line=dict(color="#E8571A", width=2),
                                name=f"Q = {cv_fit:.3f}√ΔP"))
        f1.add_trace(go.Scatter(x=dp, y=q, mode="markers", marker=dict(size=11, color=INJ_COLOR[L]), name="your tests"))
        f1.update_layout(title=dict(text="Flow changes with pressure", font=dict(size=15)))
        f1.update_xaxes(title="ΔP (psi)"); f1.update_yaxes(title="Q (gpm)", rangemode="tozero")
        c1.plotly_chart(f1, width="stretch", config={"staticPlot": True})
        f2 = _fig()
        f2.add_trace(go.Scatter(x=dp, y=cv, mode="markers", marker=dict(size=11, color=INJ_COLOR[L]), name="your tests"))
        f2.add_hline(y=float(INJ.loc[L, "cv"]), line=dict(color="#5B6777", dash="dash"),
                     annotation_text=f"Injector {L}, real average {INJ.loc[L, 'cv']:.3f}")
        f2.update_layout(title=dict(text="Cv doesn't", font=dict(size=15)))
        f2.update_xaxes(title="ΔP (psi)"); f2.update_yaxes(title="Cv", range=[0, 1.2])
        c2.plotly_chart(f2, width="stretch", config={"staticPlot": True})
    hints("cv", ["Move the regulator pressure slider before each test. Each test fills in one line of the checklist.",
                 "Try 100, 250 and 500 psig."])
    win("cv", S, nav)
    stand_panel(StandCfg(ns=ns, inj=L, steps=False))
    _bottom()


# ================================================================ 2. hit the test flow
SL_FLOW = [
    ("Why a target flow?",
     f"When the team checks the flowmeter, they run water at a set flow, like **{TARGET_Q} gpm**. "
     "So you need to know which pressure gives you that flow."),
    ("Pressure is the throttle",
     "More pressure pushes more water through the injector. Less pressure, less water."),
    ("But it's not one to one",
     "Flow grows with the **square root** of pressure:\n\n$$Q = C_v\\sqrt{\\Delta P}$$\n\n"
     "Twice the pressure only gives about 1.4 times the flow. To double the flow, you need four times the pressure."),
    ("Your mission",
     f"Find the regulator pressure that gives **{TARGET_Q} gpm** (within ±5%). Take as many tries as you want. "
     "After each test you'll see if you were too high or too low."),
]


def m_flow(nav):
    fast = [L for L in LETTERS if INJ.loc[L, "cv"] * np.sqrt(600) > TARGET_Q * 1.1]
    S = _S("flow", lambda: dict(inj=random.choice(fast), uid=random.randrange(10**6)))
    if not intro("flow", SL_FLOW, S):
        return
    ns = f"flow_{S['uid']}"
    header("flow", f"Get {TARGET_Q} gpm (±5%) out of Injector {S['inj']}.")
    tests = [r for r in _runs(ns) if r["q"]]
    S["log"] = [(t["p"], t["q"]) for t in tests]
    if tests:
        t = tests[-1]
        err = t["q"] / TARGET_Q - 1
        if abs(err) <= TARGET_TOL:
            fb(True, f"{t['q']:.2f} gpm at {t['p']:.0f} psig. That's within 5% of {TARGET_Q} gpm.")
            _succeed(S, f"{t['q']:.2f} gpm at {t['p']:.0f} psig, in {len(tests)} {'test' if len(tests) == 1 else 'tests'}.")
        else:
            fb(False, f"{t['q']:.2f} gpm at {t['p']:.0f} psig is {abs(err) * 100:.0f}% too {'low' if err < 0 else 'high'}. "
                      f"{'Raise' if err < 0 else 'Lower'} the pressure and try again.")
    if len(tests) > 1:
        st.caption("Your tests: " + " · ".join(f"{p:.0f} psig → {q:.2f} gpm" for p, q in S["log"]))
    last = tests[-1] if tests else None
    sug = None
    if last and last["q"] > 0.1:
        sug = int(round(min(650, max(25, last["p"] * (TARGET_Q / last["q"]) ** 2)) / 5) * 5)
    hints("flow", [
        "If the flow is too low, raise the pressure. If it's too high, lower it.",
        "Flow goes with the square root of pressure. If you need 10% more flow, you need about 21% more pressure.",
        (f"From your last test, try about **{sug} psig**." if sug else "Run one test first, then this hint will suggest a pressure."),
    ])
    win("flow", S, nav)
    stand_panel(StandCfg(ns=ns, inj=S["inj"], steps=False))
    _bottom()


# ================================================================ 3. don't run dry
SL_DRY = [
    ("Three different times",
     "**Flow time**: how long PBV-402 stays open. You set this.\n\n"
     "**Water**: how much you load into the run tank before the test, up to 7 gallons. It's a volume, not a time.\n\n"
     "**Steady data**: the part of the test that's actually used to work out Q and Cv."),
    ("Only the middle counts",
     "The start and end of a test are messy: the flow is speeding up or stopping. So the stand throws out the first "
     "**1.8 s** and the last **0.36 s**:\n\n$$t_{steady} = t_{flow} - 1.8 - 0.36$$\n\n"
     "A 10 s flow time gives 10 − 1.8 − 0.36 = **7.84 s** of steady data."),
    ("The tank is small",
     "Injector E is the biggest one. At 400 psig it moves about **19 gallons per minute**, so a full 7 gal tank only lasts "
     "about 22 s. If the valve is still open when the tank is empty, the test is ruined."),
    ("Your mission",
     f"The tank is full and the pressure is set to 400 psig. You pick the **flow time**. "
     f"Get at least **{DRY_GOAL_S:.0f} s of steady data** without running the tank dry."),
]


def m_dry(nav):
    letter = LETTERS[-1]
    S = _S("dry", lambda: dict(uid=random.randrange(10**6)))
    if not intro("dry", SL_DRY, S):
        return
    ns = f"dry_{S['uid']}"
    header("dry", f"Injector {letter}, 400 psig, full 7 gal tank: get at least {DRY_GOAL_S:.0f} s of steady data without running dry.")
    runs = _runs(ns)
    S["log"] = [(r["t_flow"], r["steady"], r["ran_dry"], r["left"]) for r in runs]
    if runs:
        r = runs[-1]
        if r["ran_dry"]:
            fb(False, f"A {r['t_flow']:g} s flow time was too long: the 7 gal ran out before the valve closed. Use a shorter flow time.")
        elif r["steady"] < DRY_GOAL_S:
            fb(False, f"The valve was open for {r['t_flow']:g} s. After cutting 1.8 s off the start and 0.36 s off the end, "
                      f"that's {r['steady']:.1f} s of steady data, short of {DRY_GOAL_S:.0f} s. {r['left']:.2f} gal was still "
                      "in the tank, so you can go longer.")
        else:
            fb(True, f"The valve was open {r['t_flow']:g} s, giving {r['steady']:.1f} s of steady data with {r['left']:.2f} gal to spare.")
            _succeed(S, f"{r['t_flow']:g} s of flow, {r['steady']:.1f} s of steady data, and the tank didn't run dry.")
    hints("dry", [
        "Slide the flow time up until the test almost empties the tank.",
        "7 gallons at 19 gallons per minute lasts 7 ÷ 19 = 0.37 min, about 22 s.",
        "Take off 1.8 s and 0.36 s for the start and end. A flow time around 20 to 21.5 s works.",
    ])
    win("dry", S, nav)
    stand_panel(StandCfg(ns=ns, inj=letter, lock=dict(p_set=400, water=7.0), steps=False))
    _bottom()


# ================================================================ 4. name that injector
SL_NAME = [
    ("Every injector is different",
     "Even injectors that look the same come out of the shop a little different. That's why each one gets tested."),
    ("Cv is the fingerprint",
     "Cv doesn't change with pressure, so it's like a fingerprint: one test is enough to tell injectors apart. "
     "Here are the five injectors from our real data:\n\n"
     + "\n".join(f"- **Injector {L}**: Cv = {INJ.loc[L, 'cv']:.3f}" for L in LETTERS)),
    ("Your mission",
     "A mystery injector is on the stand. Run a test, read its **Cv** in the results, and pick the injector it matches."),
]


def m_name(nav):
    S = _S("name", lambda: dict(inj=random.choice(LETTERS), uid=random.randrange(10**6), wrong=[]))
    if not intro("name", SL_NAME, S):
        return
    ns = f"name_{S['uid']}"
    header("name", "Run a test and find which injector is on the stand.")
    st.markdown('<div class="refrow">' + "".join(
        f'<div style="border-top:3px solid {INJ_COLOR[L]}"><span>Injector {L}</span>{INJ.loc[L, "cv"]:.3f}</div>'
        for L in LETTERS) + '</div>', unsafe_allow_html=True)
    tests = [r for r in _runs(ns) if r["cv"]]
    if tests:
        st.markdown(f'<div class="hint">Your test: Cv = <b>{tests[-1]["cv"]:.3f}</b>. Which injector above is closest?</div>',
                    unsafe_allow_html=True)
        cols = st.columns(len(LETTERS))
        for c, L in zip(cols, LETTERS):
            if c.button(f"Injector {L}", key=f"name_{L}_{S['uid']}", width="stretch", disabled=bool(S.get("done"))):
                if L == S["inj"]:
                    S["guess"], S["cv"] = L, tests[-1]["cv"]
                    _succeed(S, f"It's Injector {L}. Your test gave Cv = {tests[-1]['cv']:.3f}, and its real average is "
                                f"{INJ.loc[L, 'cv']:.3f}.")
                else:
                    S["wrong"].append(L)
                st.rerun()
        if S["wrong"] and not S.get("done"):
            L = S["wrong"][-1]
            fb(False, f"Not Injector {L}: its Cv is {INJ.loc[L, 'cv']:.3f}, and yours is {tests[-1]['cv']:.3f}. Try another one.")
    else:
        st.caption("Run a test first. The answer buttons show up after it ends.")
    hints("name", ["Look at the Cv box after the test ends.",
                   "Find the injector in the row above whose Cv is closest to yours."])
    win("name", S, nav)
    stand_panel(StandCfg(ns=ns, inj=S["inj"], mystery=True, steps=False))
    _bottom()


# ================================================================ 5. which sensor wins?
SL_SENSOR = [
    ("Two ways to measure flow",
     "**Load cells** weigh the water landing in the catch tank. How fast the weight goes up gives the flow.\n\n"
     "The **flowmeter** (FS-102) sits in the pipe and reads the flow directly."),
    ("Every result has a ±",
     "No sensor is perfect, so each Cv comes with an error. **Cv = 0.40 ± 10%** means the real value is somewhere "
     "between 0.36 and 0.44. The smaller the ±, the more accurate. After every test, both Cv boxes show their ±."),
    ("Where the load-cell ± comes from",
     "The water sloshes, so the weight points scatter around the fit line. The more they scatter, and the shorter the "
     "test, the bigger the error. The pressure sensor's error gets added in too. The simulator works it out for every "
     "test the same way the team's script does. **Double-click the load-cell Cv** to see each step."),
    ("Where the flowmeter ± comes from",
     "From its spec sheet: **1% of the reading plus a fixed 0.32 gpm**, plus the same pressure error. That fixed part is "
     "tiny at high flow and big at low flow. **Double-click the flowmeter Cv** (Flowmeter tab) to see the math."),
    ("Your mission",
     "Run any test you want: any injector, any pressure. When it ends, call it: which sensor was more accurate? "
     "Get **3 calls right** to finish."),
]
SENSOR_GOAL = 3


def m_sensor(nav):
    S = _S("sensor", lambda: dict(uid=random.randrange(10**6), calls={}))
    if not intro("sensor", SL_SENSOR, S):
        return
    ns = f"sensor_{S['uid']}"
    right = sum(c["right"] for c in S["calls"].values())
    header("sensor", f"Run a test, then pick which sensor was more accurate. {right} of {SENSOR_GOAL} right so far.")
    tests = [r for r in _runs(ns) if r["lc_u"] and r["fm_u"]]
    if not tests:
        st.caption("Run a test to the end. Then you'll pick which sensor was more accurate.")
    else:
        t = tests[-1]
        win_ = "lc" if t["lc_u"] < t["fm_u"] else "fm"
        call = S["calls"].get(t["key"])
        st.markdown(f'<div class="hint">Last test: Injector {t["inj"]} at {t["p"]:.0f} psig, {t["t_flow"]:g} s, about '
                    f'{t["qf"]:.1f} gpm. Look at the ± next to each Cv in the results.</div>', unsafe_allow_html=True)
        if call is None:
            st.markdown("**Which sensor was more accurate in this test?**")
            c1, c2, _ = st.columns([1, 1, 2])
            pick = None
            if c1.button("Load cells", key=f"s_lc_{t['key']}", width="stretch"):
                pick = "lc"
            if c2.button("Flowmeter", key=f"s_fm_{t['key']}", width="stretch"):
                pick = "fm"
            if pick:
                S["calls"][t["key"]] = dict(pick=pick, right=pick == win_, t=t)
                st.rerun()
        else:
            st.markdown(f'<div class="vs"><div class="{"w" if win_ == "lc" else ""}"><span>Load cells</span>'
                        f'Cv = {t["cv"]:.3f} <b>± {t["lc_u"]:.1f}%</b></div>'
                        f'<div class="{"w" if win_ == "fm" else ""}"><span>Flowmeter</span>'
                        f'Cv = {t["cvf"]:.3f} <b>± {t["fm_u"]:.1f}%</b></div></div>', unsafe_allow_html=True)
            why = ("the flow was low, so the flowmeter's fixed 0.32 gpm error was a big share of it"
                   if win_ == "lc" else "the flow was high enough that the flowmeter's fixed 0.32 gpm error stayed small")
            fb(call["right"], f"The "
                              f"{'load cells' if win_ == 'lc' else 'flowmeter'} had the smaller ± here. At {t['qf']:.1f} gpm, {why}."
                              + ("" if right >= SENSOR_GOAL else " Change the injector or pressure and run another test."))
    if right >= SENSOR_GOAL:
        _succeed(S, f"{right} correct calls on which sensor was more accurate.")
    hints("sensor", [
        "Compare the two ± numbers after the test: the smaller one wins.",
        "The flowmeter's fixed 0.32 gpm error matters most when the flow is small. Small injector + low pressure = small flow.",
        "Try Injector A at 50 psig, then Injector E at 400 psig.",
    ])
    win("sensor", S, nav)
    stand_panel(StandCfg(ns=ns, steps=False))
    _bottom()


# ================================================================ 6. what broke?
@st.cache_data(show_spinner=False)
def _fault_traces():
    """One example test (Injector C, 200 psig, 10 s), clean and with each fault, for the explainer slides."""
    import wfts_model as M
    from wfts_stand import NOISE
    from wfts_faults import apply_fault
    L, p = "C", 200
    inj = INJ.loc[L]
    noise = NOISE[NOISE.injector == L].resid_lbm.values
    out = {}
    for f in ["normal"] + list(FAULTS):
        cv = float(inj.cv) * (0.6 if f == "clog" else 1.0)
        r = M.quick_test(cv, p, 10.0, 7.0, noise, float(inj.lc_tare_lbm), float(inj.p_std_pct) / 100, seed=3)
        lv = r["live"] if f in ("normal", "clog") else apply_fault(f, r["live"], float(inj.lc_tare_lbm), p, 3)
        out[f] = lv[["t", "pt402", "q_fm", "lc_lbm"]].iloc[::4].to_dict("list")
    return out


def _fault_fig(f):
    """Three small graphs: PT402, flowmeter, load cells. Grey = normal test, orange = this fault."""
    from plotly.subplots import make_subplots
    T = _fault_traces()

    def mk():
        fig = make_subplots(rows=1, cols=3, subplot_titles=("PT402 · ΔP (psi)", "Flowmeter · Q (gpm)", "Load cells (lbm)"),
                            horizontal_spacing=0.08)
        for k, col in enumerate(["pt402", "q_fm", "lc_lbm"], 1):
            n = T["normal"]
            fig.add_trace(go.Scatter(x=n["t"], y=n[col], mode="lines", line=dict(color="#9AA7B6", width=2, dash="dot" if f != "normal" else "solid"),
                                     name="normal test", showlegend=k == 1), row=1, col=k)
            if f != "normal":
                d = T[f]
                y = [v if v > -1000 else None for v in d[col]]
                fig.add_trace(go.Scatter(x=d["t"], y=y, mode="lines", line=dict(color="#E8571A", width=2),
                                         name="this problem", showlegend=k == 1), row=1, col=k)
                if any(v < -1000 for v in d[col]):
                    fig.add_annotation(x=8.5, y=max(n[col]) * 0.5, text="drops to<br>garbage", showarrow=False,
                                       font=dict(color="#E8571A", size=12), row=1, col=k)
        fig.update_layout(height=250, template="plotly_white", margin=dict(l=30, r=10, t=40, b=30),
                          font=dict(family="Barlow, sans-serif", size=12), paper_bgcolor="rgba(0,0,0,0)",
                          legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.18))
        fig.update_annotations(font_size=13)
        fig.update_xaxes(gridcolor="#E6EDF4"); fig.update_yaxes(gridcolor="#E6EDF4", rangemode="tozero")
        return fig
    return mk


SL_BROKE = [
    ("What a normal test looks like",
     "When PBV-402 opens: **PT402** jumps up to about your pressure and stays flat, the **flowmeter** jumps up and stays "
     "flat, and the **load cells** climb in a straight line. When the valve closes, everything goes flat again. "
     "On the drawing, water flows and sprays into the catch tank.", _fault_fig("normal")),
    ("PT402 dead or unplugged",
     "The flowmeter and load cells look normal, but **PT402 stays at zero**. The stand can't tell when the test started, "
     "so **Q and Cv stay blank**. Grey is a normal test, orange is this problem.", _fault_fig("pt_dead")),
    ("DAQ garbage",
     "Partway through, the readings **drop to crazy values** (minus 4000 psi, minus 130,000 lbm). Those are error codes "
     "from the data system, not real numbers.", _fault_fig("daq")),
    ("Someone bumped the catch tank",
     "**No pressure and no flow**: the valve never opened, and on the drawing no water moves. The load cells **jump for a "
     "moment and come back down**. That's a hand on the tank, not water.", _fault_fig("bump")),
    ("The spray misses the catch tank",
     "Pressure and the flowmeter look normal, so water is flowing. But the **load cells barely go up**. On the drawing, "
     "the spray lands **next to** the tank.", _fault_fig("missed")),
    ("The injector is partly clogged",
     "Every graph is smooth, but **the flow is lower than normal** at the same pressure, so the **Cv comes out well below** "
     "this injector's usual value. Compare the Cv box with the usual Cv in the goal.", _fault_fig("clog")),
    ("The flowmeter is unplugged",
     "PT402 and the load cells look normal, but the **flowmeter reads zero** the whole time.", _fault_fig("fm_dead")),
    ("Your mission",
     f"This is the hardest mission. There are **{BROKE_ROUNDS} broken tests**. Run each one, check the drawing, the result "
     "boxes and both graph tabs, then pick what broke. Wrong guesses are fine: you'll get a hint and can try again. "
     "You can always open the **Hints** for this cheat sheet."),
]


def m_broke(nav):
    S = _S("broke", lambda: dict(sc=scenario(), solved=[], tries=0, picked=[], answered=False))
    if not intro("broke", SL_BROKE, S):
        return
    sc = S["sc"]
    ns = f"broke_{sc['uid']}"
    k = len(S["solved"]) + (0 if S["answered"] else 1)
    header("broke", f"Problem {min(k, BROKE_ROUNDS)} of {BROKE_ROUNDS}: run the test and find what broke. "
                    f"Injector {sc['letter']} normally has Cv = {INJ.loc[sc['letter'], 'cv']:.3f}.")
    checklist([(f"Problem {i + 1}" + (f": {FAULTS[S['solved'][i]['fault']]}" if i < len(S["solved"]) else ""),
                i < len(S["solved"])) for i in range(BROKE_ROUNDS)])
    ran = bool(_runs(ns))
    if not S["answered"]:
        if not ran:
            st.caption("Run the test to the end first. Then pick what broke.")
        cols = st.columns(3)
        for i, (f, label) in enumerate(FAULTS.items()):
            if cols[i % 3].button(label, key=f"bf_{f}_{sc['uid']}", width="stretch", disabled=not ran or f in S["picked"]):
                S["tries"] += 1
                S["picked"].append(f)
                if f == sc["fault"]:
                    S["answered"] = True
                    S["solved"].append(dict(fault=f, tries=len(S["picked"]), letter=sc["letter"]))
                    if len(S["solved"]) >= BROKE_ROUNDS:
                        _succeed(S, f"You found all {BROKE_ROUNDS} problems.")
                st.rerun()
        wrong = [f for f in S["picked"] if f != sc["fault"]]
        if wrong:
            h = HINTS[sc["fault"]][min(len(wrong), len(HINTS[sc["fault"]])) - 1]
            fb(False, f"It's not \"{FAULTS[wrong[-1]].lower()}\". Hint: {h}")
    else:
        fb(True, f"<b>{FAULTS[sc['fault']]}.</b> {EXPLAIN[sc['fault']]}")
        if sc["fault"] in REAL:
            st.markdown(f'<div class="hint real"><b>This really happened.</b> {REAL[sc["fault"]]}</div>', unsafe_allow_html=True)
        if len(S["solved"]) < BROKE_ROUNDS and st.button("Next problem →", type="primary", key=f"b_next_{sc['uid']}"):
            S["sc"], S["answered"], S["picked"] = scenario(avoid=sc["fault"]), False, []
            st.rerun()
    hints("broke", ["Compare what you see with a normal test: PT402 flat at your pressure, flowmeter flat, load cells "
                    "climbing in a straight line.", "Check both graph tabs, Load cells and Flowmeter.",
                    "Cheat sheet:\n\n- PT402 zero, Q and Cv blank → PT402 dead\n- readings drop to huge negative numbers → DAQ "
                    "garbage\n- no pressure, no flow, load cells blip → bumped tank\n- pressure and flowmeter normal, load cells "
                    "flat → spray missing the tank\n- everything smooth but Cv way below usual → clogged\n- flowmeter zero, "
                    "everything else normal → flowmeter unplugged"])
    win("broke", S, nav)
    stand_panel(StandCfg(ns=ns, inj=sc["letter"], fault=sc["fault"], lock=dict(p_set=sc["p"], t_flow=10.0, water=7.0),
                         cv_scale=sc["cv_scale"], tag=str(sc["uid"]), steps=False))
    _bottom()


# ================================================================ 7. hard mode: the full stand
PID_IMG = os.path.join(HERE, "static", "pid_full.png")
HARD_TARGET, HARD_TOL = 1.25, 0.03
_side = RUNS[RUNS.injector == "D"].groupby("side").cv.mean()
HARD_CV1, HARD_CV2 = round(float(_side["fuel"]), 3), round(float(_side["ox"]), 3)   # real means, Injector D group

SL_HARD = [
    ("Let's see what you learned",
     "Every mission so far used half the stand. Now you run a **full test, the way it's done in real life**: the whole "
     "system, both water lines, every valve. This is the real WFTS P&ID.", PID_IMG),
    ("Two lines, one test article",
     "The stand has **two water lines**. They feed the two sides of the test article, like the fuel and oxidizer sides of "
     "an engine.\n\n"
     "| | Line 1 (fuel side) | Line 2 (ox side) |\n| --- | --- | --- |\n"
     "| Gas tank → regulator | PI-301 → REG-301 | PI-302 → REG-302 |\n| Run tank | WT-201 | WT-202 |\n"
     "| Main valve | PBV-401 | PBV-402 |\n| Pressure sensor | PT401 | PT402 |\n| Flowmeter | none | FS-102 |"),
    ("What opening a valve does",
     "**Open** lets fluid through. **Closed** blocks it. What that means depends on the valve's job:\n\n"
     "- **Vent**: open dumps gas to the room. Close it or the tank can't hold pressure.\n"
     "- **Gas supply**: open lets nitrogen into the tank. Open it so something pushes the water.\n"
     "- **Crossover**: open mixes line 1 and line 2. Close it to keep them separate.\n"
     "- **Fill / drain**: open refills tanks or empties the catch tank. Close both for a test.\n"
     "- **Main valve**: open starts the test. It stays closed until you fire.\n\n"
     "**NO** means normally open (open with no air), **NC** means normally closed."),
    ("How the stand measures it",
     "- **PT401 and PT402** read the push on each line (ΔP).\n"
     "- **Flow comes from FS-102 whenever it's in range** (0.26 to 63.4 gpm). It's live and it's the main sensor.\n"
     "- The **load cells are the backup**: the stand only uses them when the flowmeter is out of range, like a very low or very "
     "high pressure flow.\n"
     "- **FS-102 is only on line 2.** Line 1 has no flowmeter, so line 1's flow comes from the load cells.\n\n"
     "Both lines spray into the same catch tank, so you **fire one line at a time**."),
    ("Your mission",
     "1. **Line up the valves.** Click a valve to open or close it. **Double-click** to read what it does.\n"
     f"2. **Set REG-301 and REG-302** so line 2 flows **{HARD_TARGET}×** as much as line 1. The two sides have different Cv, "
     "so equal pressures won't do it.\n3. **Fire each line**, one at a time.\n\n"
     f"Worth **{BY_ID['hard']['pts']} points**, and there's a prize at the end."),
]


def m_hard(nav):
    S = _S("hard", lambda: dict(uid=random.randrange(10**6)))
    if not intro("hard", SL_HARD, S):
        return
    header("hard", f"Line up the full stand, then flow line 2 at {HARD_TARGET}× line 1 (±{HARD_TOL * 100:.0f}%).")
    hints("hard", [
        "Valves marked NO are open with no air. On a gas tank that means venting, so they have to close.",
        "Gas only goes into the tanks, water only goes to the test article. Anything that crosses line 1 and line 2 over, "
        "fills a tank or drains the catch tank stays closed.",
        "Flow goes with √P, so the flow ratio depends on the ratio of the two pressures. After a miss, the game tells you "
        "the pressure ratio you need.",
    ])
    if S.get("done"):
        win("hard", S, nav)
    show_html(hard_html(HARD_CV1, HARD_CV2, HARD_TARGET, HARD_TOL), 920)
    st.caption("Simulated. The two sides of the test article use the real average Cv of the fuel-side and ox-side runs in the "
               "Injector D group.")


PAGES = dict(cv=m_cv, flow=m_flow, dry=m_dry, name=m_name, sensor=m_sensor, broke=m_broke, hard=m_hard)


# ================================================================ what you learned
def _did(mid, S):
    if mid == "cv" and S.get("summary"):
        s = S["summary"]
        return (f"You tested Injector {S['inj']} at {s['p'][0]:.0f}, {s['p'][1]:.0f} and {s['p'][2]:.0f} psig. "
                f"The flow went from {min(s['q']):.2f} to {max(s['q']):.2f} gpm, about {max(s['q']) / min(s['q']):.1f} times "
                f"more, but Cv only moved between {min(s['cv']):.3f} and {max(s['cv']):.3f}. The small wiggle is load-cell "
                "noise, not the injector changing.")
    if mid == "flow" and S.get("log"):
        p, q = S["log"][-1]
        steps = " → ".join(f"{p_:.0f} psig ({q_:.1f} gpm)" for p_, q_ in S["log"])
        return (f"You steered Injector {S['inj']} to {TARGET_Q} gpm by changing only the regulator pressure: {steps}. "
                f"You landed at {q:.2f} gpm with {p:.0f} psig.")
    if mid == "dry" and S.get("log"):
        t, sd, dry, left = S["log"][-1]
        tried = ", ".join(f"{a:g} s" for a, *_ in S["log"])
        return (f"You tried flow times of {tried}. With {t:g} s, Injector E at 400 psig gave {sd:.1f} s of steady data and "
                f"left {left:.2f} gal in the tank, so you used almost the whole 7 gallons without running dry.")
    if mid == "name" and S.get("guess"):
        L = S["guess"]
        return (f"Your test on the mystery injector gave Cv = {S['cv']:.3f}. The closest match was Injector {L} "
                f"({INJ.loc[L, 'cv']:.3f}), and that was right. " +
                (f"Before that you tried {', '.join(S['wrong'])}." if S["wrong"] else "You got it on the first pick."))
    if mid == "sensor" and S.get("calls"):
        lines = []
        for c in S["calls"].values():
            t = c["t"]
            lines.append(f"Injector {t['inj']} at {t['p']:.0f} psig ({t['qf']:.1f} gpm): load cells ±{t['lc_u']:.1f}%, "
                         f"flowmeter ±{t['fm_u']:.1f}%, you said {'load cells' if c['pick'] == 'lc' else 'flowmeter'} "
                         f"({'right' if c['right'] else 'wrong'})")
        return "You ran tests and called which sensor was more accurate:\n\n" + "\n".join(f"- {x}" for x in lines)
    if mid == "broke" and S.get("solved"):
        parts = [f"{FAULTS[s['fault']].lower()} (Injector {s['letter']}, "
                 f"{'first try' if s['tries'] == 1 else str(s['tries']) + ' tries'})" for s in S["solved"]]
        return "You diagnosed three broken tests from the sensor data alone: " + "; ".join(parts) + "."
    if mid == "hard" and S.get("res"):
        r = S["res"]
        n = int(r.get("fires", 2))
        return (f"You ran a full test on both lines. You closed the vents, crossover, fill and drain, and opened both gas supplies. "
                f"Then you set REG-301 to {r.get('p1', 0):.0f} psig and REG-302 to {r.get('p2', 0):.0f} psig and fired each line.\n\n"
                f"Line 1 flowed **{r.get('q1', 0):.2f} gpm** (from the load cells, since line 1 has no flowmeter). "
                f"Line 2 flowed **{r.get('q2', 0):.2f} gpm** (from FS-102, which was in range). "
                f"Ratio: {r.get('ratio', 0):.3f}, after {n} firings.")
    return "You haven't finished this mission yet."


MACHINE = {
    "hard": "It measured each line the way the real stand does:\n\n"
            "- **Line 2:** FS-102, because it was in range. The load cells would only be used if it weren't.\n"
            "- **Line 1:** the load cells, because there's no flowmeter on that line.\n"
            "- **ΔP:** PT401 and PT402.\n\n"
            "Each line follows Q = Cv√ΔP. The water itself was simulated from each side's Cv and your two pressures.",
    "cv": "For every test, the simulator ran the tank model (nitrogen pushing water out of WT-202 while REG-302 holds "
          "the pressure), built the load-cell signal with real noise from our tests, then did what the team's MATLAB "
          "script does: found the steady window, fit a straight line to the weight to get the mass flow ṁ, and turned "
          "it into Q and Cv.\n\n$$Q = \\frac{\\dot m}{\\rho}, \\qquad C_v = \\frac{Q}{\\sqrt{\\Delta P}}$$",
    "flow": "For every test the simulator recorded the pressure readings the whole time (PI-302, PT302 and PT402) and "
            "the load-cell weight. Then it took the steady middle of the test: ΔP is the average PT402 reading, and Q "
            "comes from the slope of the load-cell weight.\n\n$$Q = \\frac{\\dot m}{\\rho}, \\qquad "
            "\\Delta P = \\overline{PT402}$$",
    "dry": "At every time step the simulator took the water leaving the tank out of WT-202, while the nitrogen above it "
           "expanded and did work on the water:\n\n$$\\frac{dV_{water}}{dt} = -Q$$\n\n"
           "Then it cut the steady window like the team script: 1.8 s off the start, 0.36 s off the end.",
    "name": "The simulator ran your test with the mystery injector's real average Cv from our data, added real "
            "load-cell noise, and worked out Cv from Q and ΔP the same way as every other test.",
    "sensor": "For every test the simulator worked out both errors. Load cells, the team's method: the scatter of the "
              "weight around the fit line gives δ, the mass-flow error is 4δ/T, and the PT402 error is 1% of the reading "
              "plus twice its wobble. Flowmeter: 1% of the reading plus 0.317 gpm from the SU8621 spec sheet, with the "
              "same PT402 error.\n\n$$\\delta \\dot m = \\frac{4\\delta}{T}, \\qquad \\delta P = 0.01P + 2\\sigma_P$$",
    "broke": "The simulator ran a normal test, then changed the sensor signals the way each fault would. Four of the "
             "faults copy what happened in real LPL tests that had to be thrown out.",
}

THEORY = {
    "hard": "Each line follows Q = Cv√ΔP. Line 2 needs more flow but its side has a smaller Cv, so it needs more pressure. "
            "Flow only grows with the square root of pressure:\n\n"
            "$$\\frac{Q_2}{Q_1} = \\frac{C_{v2}}{C_{v1}}\\sqrt{\\frac{P_2}{P_1}}$$\n\n"
            "That's the mixture ratio from the intro: an engine sets its fuel-to-oxidizer split with the Cv of each injector "
            "side and the pressure on each line. It only works if the lines stay separate, which is why the crossover has to be closed.",
    "cv": "Water speeds up through the injector holes. From Bernoulli, the speed goes with the square root of the "
          "pressure drop, so\n\n$$Q = C_v\\sqrt{\\frac{\\Delta P}{SG}}$$\n\n"
          "Cv depends only on the injector's shape: hole size, number of holes, edges. Pressure doesn't change the "
          "shape, so Cv stays the same. This holds for steady, single-phase water (SG = 1). It breaks down if the "
          "liquid starts to boil in the holes (cavitation), which is a real issue with cryogenic propellants.",
    "flow": "Because Q goes with √ΔP, the pressure you need for a new flow is\n\n"
            "$$\\Delta P_{new} = \\Delta P_{old}\\left(\\frac{Q_{target}}{Q_{old}}\\right)^2$$\n\n"
            "10% more flow takes about 21% more pressure, and double the flow takes four times the pressure. "
            "This assumes Cv stays constant, which you saw in Mission 01.",
    "dry": "The longest possible test is just the tank volume over the flow:\n\n$$t_{max} = \\frac{V}{Q} = "
           "\\frac{7\\ \\text{gal}}{19\\ \\text{gal/min}} \\approx 22\\ \\text{s}$$\n\n"
           "The run tank is a transient control volume: its mass changes during the test, while the injector is a "
           "steady-flow device. A bigger injector or higher pressure means a shorter test from the same tank.",
    "name": "Since Cv doesn't depend on pressure, one clean test gives\n\n$$C_v = \\frac{Q}{\\sqrt{\\Delta P}}$$\n\n"
            "and that's enough to identify an injector. The hard cases are injectors with close Cv values, like A "
            f"({INJ.loc['A', 'cv']:.3f}) and B ({INJ.loc['B', 'cv']:.3f}): with about ±10% error on a single test, "
            "their ranges overlap, so you'd need a few tests to be sure.",
    "sensor": "The flowmeter error is\n\n$$\\delta Q = 0.01\\,Q + 0.317\\ \\text{gpm}$$\n\n"
              "As a percent that's 1% + 0.317/Q, which blows up when Q is small. The Cv error then adds the pressure "
              "error:\n\n$$\\left(\\frac{\\delta C_v}{C_v}\\right)^2 = \\left(\\frac{\\delta Q}{Q}\\right)^2 + "
              "\\left(\\frac{1}{2}\\frac{\\delta P}{P}\\right)^2$$\n\n"
              "The load-cell error depends on how much the water sloshes and how long the test is, not on the size of the "
              "flow, so the load cells tend to win at low flow and the flowmeter at high flow. That's why the stand has both.",
    "broke": "In a clean test every sensor tells the same story: pressure, flowmeter and load cells all start and stop "
             "together. A fault shows up as one sensor disagreeing with the rest, so you check them against each other. "
             f"The same idea is used on the real data: out of {len(MANIFEST)} test files, "
             f"{int((MANIFEST.status == 'duplicate').sum())} duplicates and {int((MANIFEST.status == 'reject').sum())} "
             "broken tests were removed before any Cv was calculated.",
}


def learned_page(mid, nav):
    m = BY_ID[mid]
    S = st.session_state.get(f"m_{mid}", {})
    st.markdown(f'<div class="learn-head"><div class="kick">{"Mission complete" if S.get("done") else "Mission debrief"}</div>'
                f'<h1>What you learned</h1><div class="sub2">{m["title"]}</div></div>', unsafe_allow_html=True)
    cols = st.columns(3)
    for i, (col, (h, body)) in enumerate(zip(cols, [("What you did", _did(mid, S)), ("What the simulator did", MACHINE[mid]),
                                                    ("The theory", THEORY[mid])])):
        with col.container(key=f"lcol_{i}"):
            st.markdown(f'<div class="lh">{h}</div>', unsafe_allow_html=True)
            st.markdown(body)
    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)
    master_button(nav, "l_master")
    c1, c2, c3, _ = st.columns([1, 1, 1, 2])

    def again():
        restart(mid)
        st.session_state.pop(f"hints_{mid}", None)
        nav(f"mission:{mid}")
    c1.button("← Test stand", key="l_home", on_click=nav, args=("stand",), width="stretch")
    c2.button("More missions", key="l_more", on_click=nav, args=("missions",), width="stretch", type="primary")
    c3.button("Play it again", key="l_again", on_click=again, width="stretch")


def missions_grid(nav):
    pts = points()
    st.markdown('<div class="learn-head"><div class="kick">Missions</div><h1>Pick a mission</h1>'
                '<div class="sub2">Short games on the full test stand. Each one starts with a quick explainer, and each one '
                'is worth points. The harder it is, the more it\'s worth.</div></div>'
                f'<div class="score"><div><span>Your points</span><b>{pts}</b> / {TOTAL_PTS}</div>'
                f'<div class="bar"><i style="width:{pts / TOTAL_PTS * 100:.0f}%"></i></div></div>', unsafe_allow_html=True)
    master_button(nav, "g_master")
    normal = [m for m in MISSIONS if not m.get("hard")]
    for row in range(0, len(normal), 3):
        cols = st.columns(3)
        for col, m in zip(cols, normal[row:row + 3]):
            i = MISSIONS.index(m) + 1
            S = st.session_state.get(f"m_{m['id']}", {})
            status = "complete" if S.get("done") else ("started" if S else "")
            with col.container(key=f"mcard_{m['id']}"):
                ch = '<em class="chal">Challenge</em>' if m.get("challenge") else ""
                st.markdown(f'<div class="mnum">{i:02d}<span class="{"c" if S.get("done") else ""}">{status}</span></div>{ch}'
                            f'<em class="ptag">{m["pts"]} pts</em>'
                            f'<div class="mt">{m["title"]}</div><div class="md">{m["blurb"]}</div>', unsafe_allow_html=True)
                st.button("Start →" if not S else "Continue →", key=f"go_{m['id']}", width="stretch",
                          on_click=nav, args=(f"mission:{m['id']}",))
    h = BY_ID["hard"]
    S = st.session_state.get("m_hard", {})
    with st.container(key="mcard_hard"):
        st.markdown(f'<div class="mnum">07<span class="{"c" if S.get("done") else ""}">{"complete" if S.get("done") else ""}</span></div>'
                    f'<em class="chal hard">Hard mode · hardest</em><em class="ptag gold">{h["pts"]} pts + prize</em>'
                    f'<div class="mt">{h["title"]}</div><div class="md">{h["blurb"]}</div>', unsafe_allow_html=True)
        st.button("Start hard mode →" if not S else "Continue →", key="go_hard", on_click=nav, args=("mission:hard",))
