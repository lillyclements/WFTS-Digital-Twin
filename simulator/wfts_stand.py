"""
wfts_stand.py
The test stand, as one reusable block. The home page uses it with everything unlocked; each mission
uses the same block with some inputs locked, the injector hidden, or a fault switched on.

Every finished test (the browser tells Python through the bridge in app.py) is stored in
st.session_state.runs[ns], so missions can score it and the Cv plot can show it.
"""

import os
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
import streamlit as st

import wfts_model as M
from wfts_viz import live_panel_html, PALETTE

HERE = os.path.dirname(os.path.abspath(__file__))
RUNS = pd.read_csv(os.path.join(HERE, "data", "injector_runs.csv"))
INJ = pd.read_csv(os.path.join(HERE, "data", "injectors.csv"), index_col="injector")
NOISE = pd.read_csv(os.path.join(HERE, "data", "lc_noise.csv"))                 # real load-cell residuals
MANIFEST = pd.read_csv(os.path.join(HERE, "data", "exclusion_manifest.csv"))    # from scripts/exclusion.py
LETTERS = list(INJ.index)
INJ_COLOR = {L: PALETTE[i % len(PALETTE)] for i, L in enumerate(LETTERS)}
PANEL_H = 1830


def injector_icon(color, size=70):
    """Generic injector drawing (manifold, face plate, spray cone), one colour per injector."""
    return (f'<svg viewBox="0 0 80 80" width="{size}" height="{size}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="34" y="4" width="12" height="14" rx="1" fill="{color}" opacity="0.55"/>'
            f'<rect x="16" y="16" width="48" height="22" rx="2" fill="{color}"/>'
            f'<rect x="12" y="36" width="56" height="7" rx="1" fill="{color}" opacity="0.8"/>'
            f'<path d="M22 46 L10 76 M32 46 L27 76 M40 46 L40 76 M48 46 L53 76 M58 46 L70 76" '
            f'stroke="{color}" stroke-width="2" stroke-linecap="round" opacity="0.45"/></svg>')


def show_html(html, height):
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:                                                   # older Streamlit
        import streamlit.components.v1 as components
        components.html(html, height=height)


@dataclass
class StandCfg:
    ns: str = "stand"                    # namespace for widget keys and stored runs
    inj: str | None = None               # fixed injector; None shows the picker
    mystery: bool = False                # hide which injector it is
    hide_cv: bool = False                # hide Cv readouts (missions where you work it out)
    hide_cv_plot: bool = False
    blind: bool = False                  # no water animation, sensor data only
    lock: dict = field(default_factory=dict)     # fixed inputs: p_set / t_flow / water
    p_range: tuple = (25, 650)
    cv_scale: float = 1.0                # e.g. partly clogged injector
    run_kwargs: dict = field(default_factory=dict)
    fault: str | None = None             # sensor fault applied to the traces (wfts_faults.apply_fault)
    tag: str = ""                        # extra key part, e.g. scenario id
    steps: bool = True                   # numbered headings
    thermo: bool = False                 # heat-transfer inputs + the heat loss and isentropic sections
    show_files: bool = True


DEFAULTS = dict(p_set=200, t_flow=10.0, water=7.0,
                t_amb_C=20.0, t_water_C=20.0, ua_line=2.0, ua_press=6.0, ua_ullage=3.0)   # heat transfer (estimates)


def _defaults(ns):
    st.session_state.setdefault(f"{ns}_inj", LETTERS[len(LETTERS) // 2])
    for k, v in DEFAULTS.items():
        st.session_state.setdefault(f"{ns}_{k}", v)


def reset_ns(ns):
    """Inputs back to defaults and forget this page's finished tests."""
    for k, v in DEFAULTS.items():
        st.session_state[f"{ns}_{k}"] = v
    st.session_state.setdefault("runs", {})[ns] = []


def _pick(ns, letter):
    st.session_state[f"{ns}_inj"] = letter


def files_expander():
    n_total = len(MANIFEST)
    n_dup = int((MANIFEST.status == "duplicate").sum())
    n_rej = int((MANIFEST.status == "reject").sum())
    n_acc = int((MANIFEST.status == "accept").sum())
    n_used = RUNS.run.nunique()
    st.markdown('<div style="height:28px"></div>', unsafe_allow_html=True)
    with st.expander(f"Test files: {n_total} total · {n_dup} duplicates · {n_rej} rejected · {n_acc} accepted · "
                     f"{n_used} used for Cv"):
        st.caption(f"{n_used} accepted files had a clean, steady flow and are used for the injector Cv values. "
                   "The excluded files below are left out of every calculation and plot; the raw files stay on disk unchanged.")
        excl = MANIFEST[MANIFEST.status != "accept"].copy()
        excl["order"] = excl.status.map({"reject": 0, "duplicate": 1})
        excl = excl.sort_values(["order", "reason", "file"])
        cols_show = [c for c in ["file", "status", "reason", "note"] if c in excl]
        st.dataframe(excl[cols_show].fillna(""), hide_index=True, width="stretch")


def _head(cfg, n, text):
    st.markdown(f'<div class="step"><span>{n:02d}</span>{text}</div>' if cfg.steps else f'<div class="step">{text}</div>',
                unsafe_allow_html=True)


def stand_panel(cfg: StandCfg):
    """Draw the stand block. Returns the result of the test as currently set up (dict)."""
    ns = cfg.ns
    _defaults(ns)
    n = 1

    # ------------------------------------------------------------------ injector
    if cfg.inj is None:
        _head(cfg, n, "Pick an injector"); n += 1
        cols = st.columns(len(LETTERS))
        for col, L in zip(cols, LETTERS):
            sel = L == st.session_state[f"{ns}_inj"]
            with col:
                st.markdown(f'<div class="card {"sel" if sel else ""}">{injector_icon(INJ_COLOR[L])}'
                            f'<div class="name">Injector {L}</div></div>', unsafe_allow_html=True)
                st.button("Selected" if sel else "Select", key=f"{ns}_b{L}", width="stretch",
                          type="primary" if sel else "secondary", on_click=_pick, args=(ns, L))
        L = st.session_state[f"{ns}_inj"]
    else:
        L = cfg.inj
    inj = INJ.loc[L]

    # ------------------------------------------------------------------ inputs
    _head(cfg, n, "Set up the run"); n += 1
    c1, c2, c3 = st.columns(3)

    def slider(col, k, label, lo, hi, step, help=None):
        if k in cfg.lock:
            col.markdown(f'<div class="locked"><div class="lab">{label}</div><div class="v">{cfg.lock[k]:g}</div>'
                         f'<div class="lk">set by the mission</div></div>', unsafe_allow_html=True)
            return cfg.lock[k]
        key = f"{ns}_{k}"
        st.session_state[key] = min(max(st.session_state[key], lo), hi)
        return col.slider(label, lo, hi, step=step, key=key, help=help)

    p_set = slider(c1, "p_set", "Regulator pressure, REG-302 (psig)", cfg.p_range[0], cfg.p_range[1], 5,
                   "Pressure WT-202 is held at. MEOP is 675 psig.")
    t_flow = slider(c2, "t_flow", "Flow time (s)", 2.0, 60.0, 0.5, "How long PBV-402 stays open.")
    water = slider(c3, "water", "Water loaded in WT-202 (gal)", 0.5, M.MAX_WATER_GAL, 0.25)
    if cfg.thermo:
        with st.expander("Heat transfer"):
            h1, h2, h3, h4, h5 = st.columns(5)
            slider(h1, "t_amb_C", "Room temperature (°C)", 0.0, 40.0, 0.5)
            slider(h2, "t_water_C", "Water temperature (°C)", 0.0, 40.0, 0.5)
            slider(h3, "ua_line", "Feed-line UA (W/K)", 0.0, 20.0, 0.5, "Estimate, not measured.")
            slider(h4, "ua_press", "Pressurant tank UA (W/K)", 0.0, 50.0, 0.5,
                   "Estimate, not measured: h ≈ 10 W/m²·K times the wall area. 0 = adiabatic.")
            slider(h5, "ua_ullage", "Ullage UA (W/K)", 0.0, 30.0, 0.5, "Estimate, not measured. 0 = adiabatic.")
    ss = st.session_state
    heat = dict(t_amb_K=ss[f"{ns}_t_amb_C"] + 273.15, t_water_K=ss[f"{ns}_t_water_C"] + 273.15,
                ua_line_w_k=float(ss[f"{ns}_ua_line"]), ua_press_w_k=float(ss[f"{ns}_ua_press"]),
                ua_ullage_w_k=float(ss[f"{ns}_ua_ullage"]))
    heat["t0_K"] = heat["t_amb_K"]                       # gas starts at room temperature

    # ------------------------------------------------------------------ solve
    run = M.Run(cv_inj=float(inj.cv) * cfg.cv_scale, p_set_psig=float(p_set), flow_time_s=float(t_flow),
                water_gal=float(water), **{**heat, **cfg.run_kwargs})
    df, ran_dry, t_dry = M.simulate(run)
    hk = "|".join(f"{v:g}" for v in heat.values()) if cfg.thermo else ""
    key = f"{ns}|{L}|{p_set}|{t_flow}|{water}|{cfg.tag}|{hk}"
    seed = abs(hash(key)) % 2**32
    noise = NOISE[NOISE.injector == L]
    full, live = M.live_traces(df, noise.resid_lbm.values, float(inj.lc_tare_lbm), float(inj.p_std_pct) / 100, seed=seed)
    if cfg.fault:
        from wfts_faults import apply_fault
        live = apply_fault(cfg.fault, live, float(inj.lc_tare_lbm), float(p_set), seed)
        red = M.reduce_trace(live) if cfg.fault not in ("bump", "daq") else None
    else:
        red = M.reduce_trace(full)                       # end-of-run result, same rules as the live panel
    fm = M.reduce_flowmeter(live, p_unc_pct=float(inj.p_unc_pct))

    # 1 s sliding slope of the load-cell signal, for the live mass-flow graph (DAQ garbage skipped)
    tl, yl = live.t.values, live.lc_lbm.values
    md_t, md_y = [], []
    for i in range(0, len(tl) - 100, 10):
        w = yl[i:i + 100]
        if np.all(w > -1000):
            md_t.append(tl[i + 50])
            md_y.append(np.polyfit(tl[i:i + 100], w, 1)[0])
    md = pd.DataFrame(dict(t=md_t, y=md_y))

    warn = ""
    if ran_dry:
        warn = f"WT-202 ran dry at {t_dry:.1f} s"
    elif df.p_tank.iloc[-1] < 0.95 * p_set and not cfg.blind:
        warn = "Regulator can't keep up"

    ok = lambda v: v is not None and np.isfinite(v)
    result = dict(key=key, inj=L, p=float(p_set), t_flow=float(t_flow), water=float(water),
                  q=float(red["q"]) if red else None, cv=float(red["cv"]) if red and ok(red["cv"]) else None,
                  dp=float(red["dp"]) if red else None, qf=float(fm["q"]) if fm else None,
                  cvf=float(fm["cv"]) if fm and ok(fm["cv"]) else None,
                  steady=float(red["t_stop"] - red["t_start"]) if red else 0.0,
                  lc_u=float(red["cv_unc_pct"]) if red and ok(red.get("cv_unc_pct")) else None,
                  fm_u=fm_cv_unc(fm, red),
                  ran_dry=bool(ran_dry), left=float(df.water_gal.iloc[-1]))
    st.session_state.setdefault("pending", {})[key] = (ns, result)

    # ------------------------------------------------------------------ live panel
    _head(cfg, n, 'Run the stand <span class="tag-sim">SIMULATED</span>')
    done = st.session_state.setdefault("runs", {}).setdefault(ns, [])
    user = [dict(key=r["key"], inj=r["inj"], q=r["q"], cv=r["cv"], qf=r["qf"], cvf=r["cvf"])
            for r in done if r["q"] and r["cv"] and r["cvf"]]
    info = dict(letter=L, color=INJ_COLOR[L], p_set=float(p_set), tank_gal=run.v_tank_L / M.GAL,
                catch_full=max(30.0, df.m_catch_lbm.iloc[-1] * 1.15), warn=warn,
                t_start=float(red["t_start"]) if red else None, t_stop=float(red["t_stop"]) if red else None,
                colors=INJ_COLOR, run_key=key, view=ns, mystery=cfg.mystery, hide_cv=cfg.hide_cv,
                hide_cv_plot=cfg.hide_cv_plot or cfg.mystery, blind=cfg.blind,
                spray_off=60 if cfg.fault == "missed" else 0, no_flow=cfg.fault == "bump",
                start_done=any(r["key"] == key for r in done),
                unc=dict({k: float(red[k]) for k in ("s_res", "delta", "T", "mdot_unc", "q_unc", "q_unc_pct", "p_std",
                                                     "p_unc", "p_unc_pct", "cv_unc", "cv_unc_pct")}, fm_u=result["fm_u"])
                if red and ok(red.get("cv_unc_pct")) else None,
                final=dict(q=result["q"], cv=result["cv"], q_fm=result["qf"], cv_fm=result["cvf"])
                if result["q"] and result["cv"] and result["cvf"] else None)
    show_html(live_panel_html(df, live, md, info, RUNS, user), PANEL_H - (505 if info["hide_cv_plot"] else 0))
    if ran_dry and not cfg.blind:
        st.warning(f"WT-202 ran dry at {t_dry:.1f} s. Load more water or shorten the run.")
    if red is None and not cfg.fault:
        st.warning("PT402 never reached 25 psi, so there's no steady flow to measure. Raise the regulator pressure.")
    if cfg.thermo:
        thermo_sections(cfg, n + 1, df, run)
    return result


# ------------------------------------------------------------------ heat loss + steady state vs isentropic
def _pfig(height=360, ytitle=""):
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.update_layout(height=height, template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="#FFFFFF",
                      font=dict(family="Barlow, sans-serif", size=13, color="#2A3340"), margin=dict(l=60, r=20, t=30, b=50),
                      legend=dict(orientation="h", x=0.5, xanchor="center", y=1.02, yanchor="bottom"))
    fig.update_xaxes(title="time since PBV-402 opened (s)", gridcolor="#DCE4EE", zeroline=False)
    fig.update_yaxes(title=ytitle, gridcolor="#DCE4EE", zeroline=False)
    return fig


def thermo_sections(cfg, n, df, run):
    import plotly.graph_objects as go
    t_room = run.t_amb_K - 273.15
    h = M.heat_summary(df, run)

    _head(cfg, n, 'Heat loss <span class="tag-sim">SIMULATED</span>')
    c = st.columns(4)
    c[0].metric("Ullage temperature change", f"{h['dT_ullage_K']:+.2f} K")
    c[1].metric("Pressurant tank temperature change", f"{h['dT_press_K']:+.2f} K")
    c[2].metric("Heat into pressurant tank", f"{h['e_press_J']:,.0f} J")
    c[3].metric("Water temperature change, feed line", f"{h['dT_water_K']:+.4f} K")
    fig = _pfig(ytitle="gas temperature (°C)")
    fig.add_trace(go.Scatter(x=df.t, y=df.T_press_C, mode="lines", name="PI-302 pressurant gas", line=dict(color="#7C3AED", width=2)))
    fig.add_trace(go.Scatter(x=df.t, y=df.T_ullage_C, mode="lines", name="WT-202 ullage gas", line=dict(color="#0E9F8E", width=2)))
    fig.add_hline(y=t_room, line=dict(color="#5B6777", dash="dot"), annotation_text=f"room {t_room:.1f} °C")
    st.plotly_chart(fig, width="stretch", config={"staticPlot": True})
    st.caption("Wall heat into each gas: Q̇ = UA(T_amb − T_gas). Positive means heat flows into the gas. "
               "The UA values are estimates; UA = 0 is the adiabatic case.")

    _head(cfg, n + 1, 'Steady state vs isentropic <span class="tag-sim">SIMULATED</span>')
    ref = M.reference_cases(run)
    chk = M.pressurant_isentropic_check(df, run)
    styles = [("Steady state", "steady", dict(color="#5B6777", dash="dash", width=2)),
              ("Isentropic", "isen", dict(color="#E8571A", width=2)),
              ("Isothermal", "isoth", dict(color="#0284C7", width=2))]
    t1, t2, t3 = st.tabs(["Tank pressure", "Mass collected", "Pressurant tank temperature"])
    with t1:
        fig = _pfig(ytitle="WT-202 pressure (psig)")
        for name, k, line in styles:
            fig.add_trace(go.Scatter(x=ref.t, y=ref[f"p_{k}"], mode="lines", name=name, line=line))
        fig.add_trace(go.Scatter(x=df.t, y=df.p_tank, mode="lines", name="Full model", line=dict(color="#0F1720", width=2.5)))
        fig.update_yaxes(rangemode="tozero")
        st.plotly_chart(fig, width="stretch", config={"staticPlot": True})
    with t2:
        fig = _pfig(ytitle="water collected (lbm)")
        for name, k, line in styles:
            fig.add_trace(go.Scatter(x=ref.t, y=ref[f"m_{k}"], mode="lines", name=name, line=line))
        fig.add_trace(go.Scatter(x=df.t, y=df.m_catch_lbm, mode="lines", name="Full model", line=dict(color="#0F1720", width=2.5)))
        st.plotly_chart(fig, width="stretch", config={"staticPlot": True})
    with t3:
        fig = _pfig(ytitle="PI-302 gas temperature (K)")
        fig.add_trace(go.Scatter(x=chk.t, y=chk.T_isen_K, mode="lines", name="Isentropic, T0(P/P0)^((γ−1)/γ)",
                                 line=dict(color="#E8571A", width=2)))
        fig.add_trace(go.Scatter(x=chk.t, y=chk.T_model_K, mode="lines", name="Full model", line=dict(color="#0F1720", width=2.5)))
        st.plotly_chart(fig, width="stretch", config={"staticPlot": True})
        i = int(np.argmax(np.abs(chk.gap_K.values)))
        st.caption(f"Largest gap between the model and the isentropic prediction: {chk.gap_K.iloc[i]:+.3f} K "
                   f"at {chk.t.iloc[i]:.1f} s. Wall heat keeps the gas warmer than isentropic.")
    tab = M.comparison_table(df, ref, run)
    st.dataframe(tab.round(2), hide_index=True, width="stretch")
    st.caption("With no pressure control, the isentropic (no heat) and isothermal (lots of heat) cases bracket what the "
               "ullage gas actually does as the water leaves. The full model sits near steady state when the regulator "
               "keeps up, because REG-302 keeps refilling the ullage from PI-302.")


def fm_cv_unc(fm, red):
    """Flowmeter Cv uncertainty: SU8621 spec on Q, plus this test's PT402 error (same as the load cells)."""
    if not fm or not red or not (fm["q"] > 0) or not np.isfinite(red.get("p_unc_pct", np.nan)):
        return None
    spec = M.fm_accuracy_gpm(fm["q"]) / fm["q"] * 100
    return float(np.sqrt(spec ** 2 + (0.5 * red["p_unc_pct"]) ** 2))


def record_end(key):
    """Called when the browser says a test finished. Stores it once under its page."""
    pend = st.session_state.get("pending", {}).get(key)
    if not pend:
        return None
    ns, res = pend
    done = st.session_state.setdefault("runs", {}).setdefault(ns, [])
    if not any(r["key"] == key for r in done):
        done.append(res)
        return ns, res
    return None
