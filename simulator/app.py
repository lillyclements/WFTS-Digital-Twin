"""
app.py
WFTS Injector Flow Simulator (AME 310 project, Part F: steady-flow devices + transient tanks)

Run:  streamlit run app.py

The user picks an injector and sets regulator pressure, flow time and water load, then runs the
stand. The live panel (wfts_viz.py) fills in Q, Cv and mass flow as the test plays, with the
load-cell and flowmeter graphs building in real time. Below it, Cv vs Q for the real runs and the
user's runs shows that Cv stays constant.
"""

import os
import uuid

import numpy as np
import pandas as pd
import streamlit as st

import wfts_model as M
from wfts_viz import live_panel_html

st.set_page_config(page_title="WFTS Injector Flow Simulator", layout="wide")

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = pd.read_csv(os.path.join(HERE, "data", "injector_runs.csv"))
INJ = pd.read_csv(os.path.join(HERE, "data", "injectors.csv"), index_col="injector")
NOISE = pd.read_csv(os.path.join(HERE, "data", "lc_noise.csv"))           # real load-cell residuals
MANIFEST = pd.read_csv(os.path.join(HERE, "data", "exclusion_manifest.csv"))   # from scripts/exclusion.py
LETTERS = list(INJ.index)

PALETTE = ["#3b6fb6", "#2e8b6e", "#c68a1d", "#7b5aa6", "#c0504d", "#4a9bb5", "#8c6d46", "#5f6b7a"]
INJ_COLOR = {L: PALETTE[i % len(PALETTE)] for i, L in enumerate(LETTERS)}

st.markdown("""
<style>
  .block-container {padding-top: 2.2rem; max-width: 1250px;}
  h1 {font-weight: 600; letter-spacing: -0.01em; font-size: 2rem !important;}
  h3 {font-weight: 600; font-size: 1.15rem !important; margin-top: 1.6rem;}
  .sub {color: #6b6a66; margin-top: -0.6rem; margin-bottom: 1.2rem;}
  .card {border: 1px solid #e3e2de; border-radius: 6px; padding: 14px 8px 10px 8px; text-align: center; background: #fff;}
  .card.sel {border: 2px solid #990000;}
  .card .name {font-weight: 600; margin-top: 4px;}
  .tag-sim {display: inline-block; font-size: 0.72rem; letter-spacing: 0.05em; color: #990000; border: 1px solid #990000;
            border-radius: 3px; padding: 0 5px; margin-left: 6px; vertical-align: middle;}
</style>
""", unsafe_allow_html=True)


def injector_icon(color, size=74):
    """Generic injector drawing (manifold, face plate, spray cone), one colour per injector."""
    return (f'<svg viewBox="0 0 80 80" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="34" y="4" width="12" height="14" rx="2" fill="{color}" opacity="0.55"/>'
            f'<rect x="16" y="16" width="48" height="22" rx="4" fill="{color}"/>'
            f'<rect x="12" y="36" width="56" height="7" rx="2" fill="{color}" opacity="0.8"/>'
            f'<path d="M22 46 L10 76 M32 46 L27 76 M40 46 L40 76 M48 46 L53 76 M58 46 L70 76" '
            f'stroke="{color}" stroke-width="2" stroke-linecap="round" opacity="0.45"/></svg>')


# ------------------------------------------------------------------ state
DEFAULTS = dict(inj=LETTERS[len(LETTERS) // 2], p_set=200, t_flow=10.0, water=7.0)
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)
st.session_state.setdefault("clear_token", uuid.uuid4().hex)   # your runs are kept in the browser under this token


def pick(letter):
    st.session_state.inj = letter


def clear_all():
    """Reset every input to its default and forget your runs."""
    for k, v in DEFAULTS.items():
        st.session_state[k] = v
    st.session_state.clear_token = uuid.uuid4().hex        # new token = empty list of your runs


st.title("WFTS Injector Flow Simulator")
st.markdown('<div class="sub">USC Liquid Propulsion Laboratory · Water Flow Test Stand</div>', unsafe_allow_html=True)

# ------------------------------------------------------------------ 1. injector picker
st.markdown("### 1. Pick an injector")
cols = st.columns(len(LETTERS))
for col, L in zip(cols, LETTERS):
    sel = L == st.session_state.inj
    with col:
        st.markdown(f'<div class="card {"sel" if sel else ""}">{injector_icon(INJ_COLOR[L])}'
                    f'<div class="name">Injector {L}</div></div>', unsafe_allow_html=True)
        st.button("Selected" if sel else "Select", key=f"b{L}", width="stretch",
                  type="primary" if sel else "secondary", on_click=pick, args=(L,))

n_total = len(MANIFEST)
n_dup = int((MANIFEST.status == "duplicate").sum())
n_rej = int((MANIFEST.status == "reject").sum())
n_acc = int((MANIFEST.status == "accept").sum())
n_used = RUNS.run.nunique()
with st.expander(f"Test files: {n_total} total · {n_dup} duplicates · {n_rej} rejected · {n_acc} accepted · "
                 f"{n_used} used for Cv"):
    st.caption(f"{n_used} accepted files had a clean, steady flow and are used for the injector Cv values. "
               "The excluded files below are left out of every calculation and plot; the raw files stay on disk unchanged.")
    excl = MANIFEST[MANIFEST.status != "accept"].copy()
    excl["order"] = excl.status.map({"reject": 0, "duplicate": 1})
    excl = excl.sort_values(["order", "reason", "file"])
    cols_show = [c for c in ["file", "status", "reason", "note"] if c in excl]
    st.dataframe(excl[cols_show].fillna(""), hide_index=True, width="stretch")

L = st.session_state.inj
inj = INJ.loc[L]

# ------------------------------------------------------------------ 2. test setup
st.markdown("### 2. Set up the run")
c1, c2, c3 = st.columns(3)
p_set = c1.slider("Regulator pressure, REG-302 (psig)", 25, 650, step=5, key="p_set",
                  help="Tank pressure WT-202 is held at. MEOP is 675 psig.")
t_flow = c2.slider("Flow time (s)", 2.0, 60.0, step=0.5, key="t_flow", help="How long PBV-402 stays open.")
water = c3.slider("Water loaded in WT-202 (gal)", 0.5, M.MAX_WATER_GAL, step=0.25, key="water")
st.button("Clear runs and reset", on_click=clear_all)

run = M.Run(cv_inj=float(inj.cv), p_set_psig=float(p_set), flow_time_s=float(t_flow), water_gal=float(water))
df, ran_dry, t_dry = M.simulate(run)
seed = abs(hash((L, p_set, t_flow, water))) % 2**32
noise = NOISE[NOISE.injector == L]
full, live = M.live_traces(df, noise.resid_lbm.values, float(inj.lc_tare_lbm), float(inj.p_std_pct) / 100, seed=seed)
red = M.reduce_trace(full)                                    # end-of-run result, same rules as the live panel
fm = M.reduce_flowmeter(live, p_unc_pct=float(inj.p_unc_pct))

# 1 s sliding slope of the load-cell signal, for the live mass-flow graph
tl, yl = live.t.values, live.lc_lbm.values
md_t, md_y = [], []
for i in range(0, len(tl) - 100, 10):
    md_t.append(tl[i + 50])
    md_y.append(np.polyfit(tl[i:i + 100], yl[i:i + 100], 1)[0])
md = pd.DataFrame(dict(t=md_t, y=md_y))

warn = ""
if ran_dry:
    warn = f"WT-202 ran dry at {t_dry:.1f} s"
elif df.p_tank.iloc[-1] < 0.95 * p_set:
    warn = "Regulator can't keep up"

# ------------------------------------------------------------------ 3. run the stand
st.markdown('### 3. Run the stand <span class="tag-sim">SIMULATED</span>', unsafe_allow_html=True)
info = dict(letter=L, color=INJ_COLOR[L], p_set=float(p_set), tank_gal=run.v_tank_L / M.GAL,
            catch_full=max(30.0, df.m_catch_lbm.iloc[-1] * 1.15), warn=warn,
            t_start=float(red["t_start"]) if red else None, t_stop=float(red["t_stop"]) if red else None,
            lc_unc=float(inj.cv_unc_pct), lc_q_unc=float(inj.q_unc_pct), p_unc=float(inj.p_unc_pct), runs=int(inj.runs),
            colors=INJ_COLOR, clear_token=st.session_state.clear_token, run_key=f"{L}|{p_set}|{t_flow}|{water}",
            final=dict(q=float(red["q"]), cv=float(red["cv"]), q_fm=float(fm["q"]), cv_fm=float(fm["cv"])) if red else None)
html = live_panel_html(df, live, md, info, RUNS)
if hasattr(st, "iframe"):
    st.iframe(html, height=1830)
else:                                   # older Streamlit
    import streamlit.components.v1 as components
    components.html(html, height=1830)
if ran_dry:
    st.warning(f"WT-202 ran dry at {t_dry:.1f} s. Load more water or shorten the run.")
if red is None:
    st.warning("PT402 never reached 25 psi, so there's no steady flow to measure. Raise the regulator pressure.")

st.markdown("The load cells aren't very accurate, which is why the FS-102 flowmeter was needed.")
