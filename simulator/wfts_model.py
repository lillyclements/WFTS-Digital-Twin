"""
wfts_model.py
Physics for the WFTS simulator. No user interface code here.

Flow path (ox side of the USC LPL Water Flow Test Stand P&ID):

    PI-302 (GN2) -> REG-302 -> WT-202 ullage | water -> PBV-402 -> PT402 -> injector -> catch tank on LC401-404

    PI-302 pressurant tank   transient control volume (rigid, adiabatic)
    REG-302 regulator        steady-flow throttle, h_in = h_out
    WT-202 ullage gas        transient control volume, boundary moves as water leaves
    feed line + PBV-402      steady flow, small pressure loss (Cv_feed)
    injector                 steady flow, Q = Cv * sqrt(dP / SG)
    catch tank               transient control volume, weighed by the load cells

Assumptions (flagged so they can go straight into the report):
  - N2 is an ideal gas with constant cp, cv (gamma = 1.4). Fine below ~1000 psi.
  - Water is incompressible, SG = 1, 62.4 lbm/ft^3. Breaks down if the flow cavitates.
  - Pressurant tank and ullage are adiabatic (no heat from the walls). Real tanks fall
    between adiabatic and isothermal, so ullage temperature drop is an upper bound.
  - Regulator is an adiabatic throttle, so gas leaves it at the pressurant tank temperature.
  - Water side is quasi-steady: no line inertia or water hammer. Wrong for the first ~1 s
    after the valve opens, which is why the data reduction skips the start of each run.
  - Injector discharges to atmosphere, so the PT402 gauge reading is the injector dP.
  - Elevation head and kinetic energy in the lines are neglected (1 m of water = 1.4 psi).
  - Cv is a constant of the injector geometry (turbulent, non-cavitating flow).
"""

from dataclasses import dataclass
import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

# constants
R_N2 = 296.8                    # J/kg-K
GAMMA = 1.4
CV_N2 = R_N2 / (GAMMA - 1)
CP_N2 = GAMMA * CV_N2
RHO_W = 998.0                   # kg/m^3
RHO_W_LBFT3 = 62.4              # lbm/ft^3 (same value the team's MATLAB script uses)
P_ATM = 101325.0                # Pa
PSI = 6894.757                  # Pa per psi
GPM = 6.30902e-5                # m^3/s per gpm
GAL = 3.78541                   # L per gal
LBM = 0.453592                  # kg per lbm

MAX_WATER_GAL = 7.0             # WT-202 capacity used by the stand


def q_from_cv(cv, dp_psi):
    """Q [gpm] = Cv * sqrt(dP / SG), SG = 1 for water."""
    return cv * np.sqrt(np.maximum(dp_psi, 0.0))


def cv_from_q(q_gpm, dp_psi):
    """Cv = Q * sqrt(SG / dP)."""
    return q_gpm * np.sqrt(1.0 / dp_psi)


def q_from_mdot(mdot_lbm_s):
    """Q = dm / (rho dt), converted from lbm/s to gpm."""
    return mdot_lbm_s / RHO_W_LBFT3 * 7.48052 * 60.0


def _choked_flux(p_up, t_up, p_dn):
    """Compressible orifice mass flux [kg/s per m^2 of CdA]. Choked below p_dn/p_up = 0.528."""
    if p_up <= p_dn:
        return 0.0
    r = p_dn / p_up
    r_crit = (2 / (GAMMA + 1)) ** (GAMMA / (GAMMA - 1))
    if r <= r_crit:
        return p_up * np.sqrt(GAMMA / (R_N2 * t_up)) * (2 / (GAMMA + 1)) ** ((GAMMA + 1) / (2 * (GAMMA - 1)))
    return p_up * np.sqrt(2 * GAMMA / ((GAMMA - 1) * R_N2 * t_up) * (r ** (2 / GAMMA) - r ** ((GAMMA + 1) / GAMMA)))


@dataclass
class Run:
    cv_inj: float                   # injector Cv (from the data)
    p_set_psig: float               # regulator setpoint = tank pressure at valve open
    flow_time_s: float              # how long PBV-402 stays open
    water_gal: float                # water loaded in WT-202 (max 7 gal)
    cv_feed: float = 4.0            # feed line + PBV-402 (estimated from PT302 vs PT402 in the data)
    v_tank_L: float = 30.3          # WT-202 total volume: 7 gal of water + ~1 gal ullage
    v_press_L: float = 50.0         # PI-302 pressurant tank volume (estimate)
    p_press_psig: float = 850.0     # PI-302 starting pressure (rated 900 psig)
    cda_reg_mm2: float = 12.0       # REG-302 effective flow area (estimate)
    reg_band_psi: float = 15.0      # regulator droop band
    t0_K: float = 293.15


def simulate(r: Run, n_out=600):
    """Integrate one valve-open period. Returns a DataFrame with time histories."""
    Vp = r.v_press_L / 1000
    Vt = r.v_tank_L / 1000
    Vw0 = min(r.water_gal, MAX_WATER_GAL) * GAL / 1000
    Pp0 = r.p_press_psig * PSI + P_ATM
    Pu0 = r.p_set_psig * PSI + P_ATM
    mp0 = Pp0 * Vp / (R_N2 * r.t0_K)
    mu0 = Pu0 * (Vt - Vw0) / (R_N2 * r.t0_K)
    cv_tot = 1 / np.sqrt(1 / r.cv_feed ** 2 + 1 / r.cv_inj ** 2)       # series resistances
    p_set = r.p_set_psig * PSI + P_ATM

    def state(y):
        mp, Tp, mu, Tu, Vw, mc = y
        Pp = mp * R_N2 * Tp / Vp
        Vu = Vt - Vw
        Pu = mu * R_N2 * Tu / Vu
        frac = np.clip((p_set - Pu) / (r.reg_band_psi * PSI), 0, 1)
        mdot_g = r.cda_reg_mm2 * 1e-6 * frac * _choked_flux(Pp, Tp, Pu)
        q_gpm = q_from_cv(cv_tot, (Pu - P_ATM) / PSI) if Vw > 1e-7 else 0.0
        p_inj = (q_gpm / r.cv_inj) ** 2                                 # what PT402 reads
        return Pp, Pu, Vu, mdot_g, q_gpm * GPM, q_gpm, p_inj

    def rhs(t, y):
        mp, Tp, mu, Tu, Vw, mc = y
        Pp, Pu, Vu, mdot_g, Q, _, _ = state(y)
        dTp = -mdot_g * R_N2 * Tp / (mp * CV_N2)                        # tank blowdown energy balance
        dTu = (mdot_g * (CP_N2 * Tp - CV_N2 * Tu) - Pu * Q) / (mu * CV_N2)  # ullage: gas in, boundary work out
        return [-mdot_g, dTp, mdot_g, dTu, -Q, RHO_W * Q]

    def empty(t, y):
        return y[4] - 1e-7
    empty.terminal = True

    sol = solve_ivp(rhs, (0, r.flow_time_s), [mp0, r.t0_K, mu0, r.t0_K, Vw0, 0.0], method="LSODA",
                    t_eval=np.linspace(0, r.flow_time_s, n_out), events=empty, rtol=1e-8, max_step=0.05)
    rows = []
    for i, t in enumerate(sol.t):
        y = sol.y[:, i]
        Pp, Pu, Vu, mdot_g, Q, q_gpm, p_inj = state(y)
        rows.append(dict(t=t, p_press=(Pp - P_ATM) / PSI, p_tank=(Pu - P_ATM) / PSI, p_inj=p_inj,
                         T_ullage_C=y[3] - 273.15, water_gal=y[4] * 1000 / GAL,
                         m_catch_lbm=y[5] / LBM, mdot_lbm_s=RHO_W * Q / LBM, q_gpm=q_gpm))
    df = pd.DataFrame(rows)
    ran_dry = len(sol.t_events[0]) > 0
    t_dry = float(sol.t_events[0][0]) if ran_dry else None
    return df, ran_dry, t_dry


def load_cell_trace(df, noise_resid_lbm, tare_lbm, p_std_frac=0.0, noise_fs=50.0, fs=500.0, pre_s=2.0, post_s=2.0, seed=0):
    """SIMULATED load cell signal for a simulated run, 500 Hz like the stand DAQ.
    tare_lbm: median pre-run load of this injector's real runs.
    noise_resid_lbm: a REAL residual signal (load cells minus their straight-line fit) from one of this
    injector's real runs, sampled at noise_fs (data/lc_noise.csv). It's added while water is flowing,
    repeated back-and-forth if the simulated run is longer than the real one.
    Plus 0.025 lbm sensor noise, measured from the first second of the real files.
    PT402 fluctuates during flow by p_std_frac (standard deviation as a fraction of reading, the median
    of this injector's real runs), smoothed over 0.1 s, plus 0.4 psi sensor noise."""
    rng = np.random.default_rng(seed)
    t_end = df.t.iloc[-1]
    t = np.arange(-pre_s, t_end + post_s, 1 / fs)
    m = np.interp(t, df.t, df.m_catch_lbm, left=0.0, right=df.m_catch_lbm.iloc[-1])
    flowing = (t >= 0) & (t <= t_end) & (np.interp(t, df.t, df.q_gpm, left=0, right=0) > 0)
    clip = np.asarray(noise_resid_lbm, dtype=float)
    n_needed = int(np.ceil((t_end + 1) * noise_fs)) + 1
    tiled = clip.copy()
    while len(tiled) < n_needed:                      # mirror so the joins are continuous
        tiled = np.concatenate([tiled, tiled[::-1]])
    tn = np.arange(len(tiled)) / noise_fs
    slosh = np.interp(np.clip(t, 0, None), tn, tiled)
    lc = tare_lbm + m + rng.normal(0, 0.025, len(t)) + flowing * slosh
    p_inj = np.interp(t, df.t, df.p_inj, left=0.0, right=0.0)
    k = int(0.1 * fs)
    pn = np.convolve(rng.normal(0, 1, len(t)), np.ones(k) / k, mode="same")
    pn /= pn.std()
    pt = p_inj * (1 + p_std_frac * pn) + rng.normal(0, 0.4, len(t))
    return pd.DataFrame(dict(t=t, lc_lbm=lc, pt402=pt))


def reduce_trace(tr, detect_psi=25.0, start_trim_s=1.8, stop_trim_s=0.36):
    """Same reduction as the team's WFTS_SAv4 MATLAB script:
    find the run from PT402 > 25 psi, trim the ends, fit a line to load-cell mass vs time.
    Slope = mdot.  Q = dm / (rho dt).  Cv = Q sqrt(SG / dP)."""
    on = tr.pt402.values > detect_psi
    if on.sum() < 10:
        return None
    t = tr.t.values
    ta = t[np.argmax(on)] + start_trim_s
    tb = t[len(on) - 1 - np.argmax(on[::-1])] - stop_trim_s
    if tb - ta < 0.5:
        ta, tb = t[np.argmax(on)] + 0.3, t[len(on) - 1 - np.argmax(on[::-1])] - 0.1
    m = (t >= ta) & (t <= tb)
    fit = np.polyfit(t[m], tr.lc_lbm.values[m], 1)
    mdot = fit[0]
    dp = tr.pt402.values[m].mean()
    dm = np.polyval(fit, tb) - np.polyval(fit, ta)
    q = q_from_mdot(mdot)
    out = dict(t_start=ta, t_stop=tb, fit=fit, mdot=mdot, dm=dm, dt=tb - ta, dp=dp, q=q, cv=cv_from_q(q, dp))
    out.update(lc_uncertainty(t[m], tr.lc_lbm.values[m], tr.pt402.values[m], fit, q, dp))
    return out


def lc_uncertainty(t, lc, p, fit, q, dp):
    """Load-cell Cv uncertainty for one test, same method as the team's WFTS_SAv4 script (Kline-McClintock):
        delta   = prediction error of the line fit at the start of the window (MATLAB polyval delta)
        dmdot   = 4 delta / T                     (T = length of the steady window)
        dP      = 1 % of reading + 2 sigma of PT402 over the window
        dCv     = sqrt( dQ^2 / P + (dP Q / (2 P^1.5))^2 )"""
    tt = t - t[0]
    resid = lc - np.polyval(fit, t)
    s_res = resid.std(ddof=2)
    A = np.vstack([tt, np.ones_like(tt)]).T
    x0 = np.array([tt[0], 1.0])
    delta = s_res * np.sqrt(1 + x0 @ np.linalg.inv(A.T @ A) @ x0)
    T = tt[-1]
    mdot_unc = 4 * delta / T
    q_unc = q_from_mdot(mdot_unc)
    p_std = float(np.std(p))
    p_unc = 0.01 * dp + 2 * p_std
    cv_unc = np.sqrt(q_unc ** 2 / dp + (p_unc * q / (2 * dp ** 1.5)) ** 2) if dp > 0 else np.nan
    cv = cv_from_q(q, dp)
    return dict(s_res=float(s_res), delta=float(delta), T=float(T), mdot_unc=float(mdot_unc), q_unc=float(q_unc),
                q_unc_pct=float(q_unc / q * 100) if q > 0 else np.nan, p_std=p_std, p_unc=float(p_unc),
                p_unc_pct=float(p_unc / dp * 100) if dp > 0 else np.nan, cv_unc=float(cv_unc),
                cv_unc_pct=float(cv_unc / cv * 100) if cv and np.isfinite(cv) and cv > 0 else np.nan)


# ------------------------------------------------------------------ FS-102 flowmeter (ifm SU8621)
FM_RANGE_GPM = (0.26, 63.4)     # measuring range
FM_FULL_SCALE = 63.4            # gpm
FM_ACC_READ = 0.01              # +-1.0 % of measured value
FM_ACC_FS = 0.005               # +-0.5 % of full scale (= 0.317 gpm)
FM_REPEAT_FS = 0.002            # +-0.2 % of full scale repeatability
FM_RESOLUTION = 0.02            # gpm
FM_RESPONSE_S = 0.25            # response time


def fm_accuracy_gpm(q_gpm):
    """Spec accuracy of the SU8621 at a given flow: 1 % of reading + 0.5 % of full scale."""
    return FM_ACC_READ * np.abs(q_gpm) + FM_ACC_FS * FM_FULL_SCALE


def flowmeter_trace(df, fs=50.0, pre_s=2.0, post_s=2.0, seed=0):
    """SIMULATED FS-102 reading (no real flowmeter data exists yet). Built only from the SU8621
    spec sheet: the true model Q passed through a first-order lag (response < 0.25 s, so time
    constant 0.25/3), scatter at the repeatability spec (+-0.2 % FS), rounded to the 0.02 gpm
    resolution, zero below the 0.26 gpm cutoff. No calibration offset is added, because the real
    meter's offset is unknown until it's calibrated; the accuracy spec is shown as a band instead."""
    rng = np.random.default_rng(seed)
    t_end = df.t.iloc[-1]
    t = np.arange(-pre_s, t_end + post_s, 1 / fs)
    q_true = np.interp(t, df.t, df.q_gpm, left=0.0, right=0.0)
    tau = FM_RESPONSE_S / 3
    q = np.zeros_like(q_true)
    for i in range(1, len(t)):
        q[i] = q[i - 1] + (q_true[i] - q[i - 1]) * (1 / fs) / tau
    q = q + rng.normal(0, FM_REPEAT_FS * FM_FULL_SCALE / 2, len(t))
    q = np.round(q / FM_RESOLUTION) * FM_RESOLUTION
    q[q < FM_RANGE_GPM[0]] = 0.0
    p_inj = np.interp(t, df.t, df.p_inj, left=0.0, right=0.0)
    return pd.DataFrame(dict(t=t, q_fm=q, q_true=q_true, pt402=p_inj + rng.normal(0, 0.4, len(t))))


def cv_uncertainty_pct(q_unc_pct, p_unc_pct):
    """Same propagation as the team's script (Kline-McClintock): Cv = Q / sqrt(P), so
    (dCv/Cv)^2 = (dQ/Q)^2 + (dP / 2P)^2."""
    return np.sqrt(q_unc_pct ** 2 + (0.5 * p_unc_pct) ** 2)


def reduce_flowmeter(tr, p_unc_pct, detect_psi=25.0, start_trim_s=1.8, stop_trim_s=0.36):
    """Flowmeter version: Q is read directly, so no slope fit. Average Q and PT402 over the same
    steady window as the load-cell method, then Cv = Q sqrt(SG / dP)."""
    on = tr.pt402.values > detect_psi
    if on.sum() < 5:
        return None
    t = tr.t.values
    ta = t[np.argmax(on)] + start_trim_s
    tb = t[len(on) - 1 - np.argmax(on[::-1])] - stop_trim_s
    if tb - ta < 0.5:
        ta, tb = t[np.argmax(on)] + 0.3, t[len(on) - 1 - np.argmax(on[::-1])] - 0.1
    m = (t >= ta) & (t <= tb)
    q = tr.q_fm.values[m].mean()
    dp = tr.pt402.values[m].mean()
    acc = fm_accuracy_gpm(q)
    q_unc_pct = acc / q * 100 if q > 0 else np.nan
    return dict(t_start=ta, t_stop=tb, q=q, dp=dp, cv=cv_from_q(q, dp), q_acc=acc, q_unc_pct=q_unc_pct,
                cv_unc_pct=cv_uncertainty_pct(q_unc_pct, p_unc_pct), mdot=q / 7.48052 / 60 * RHO_W_LBFT3)


def live_traces(df, noise_resid_lbm, tare_lbm, p_std_frac, seed=0, fs_out=100.0):
    """Everything the live panel plays back, on one 100 Hz time grid:
    load cells, PT402 and the FS-102 reading."""
    lc = load_cell_trace(df, noise_resid_lbm, tare_lbm, p_std_frac, seed=seed)
    fm = flowmeter_trace(df, seed=seed + 1)
    step = int(round(500 / fs_out))
    out = lc.iloc[::step].reset_index(drop=True)
    out["q_fm"] = np.interp(out.t, fm.t, fm.q_fm)
    out["pt302"] = np.interp(out.t, df.t, df.p_tank)          # held at the start value before the valve opens
    out["pi302"] = np.interp(out.t, df.t, df.p_press)
    return lc, out


def quick_test(cv_inj, p_set_psig, flow_time_s, water_gal, noise_resid_lbm, tare_lbm, p_std_frac, seed=0,
               p_unc_pct=5.0, **run_kwargs):
    """One complete simulated test, reduced the same way as the stand page.
    Returns a dict with the model output, the traces and both measurement results."""
    r = Run(cv_inj=float(cv_inj), p_set_psig=float(p_set_psig), flow_time_s=float(flow_time_s),
            water_gal=float(water_gal), **run_kwargs)
    df, ran_dry, t_dry = simulate(r)
    full, live = live_traces(df, noise_resid_lbm, tare_lbm, p_std_frac, seed=seed)
    red = reduce_trace(full)
    fm = reduce_flowmeter(live, p_unc_pct=p_unc_pct)
    return dict(run=r, df=df, live=live, full=full, lc=red, fm=fm, ran_dry=ran_dry, t_dry=t_dry,
                steady_s=(red["t_stop"] - red["t_start"]) if red else 0.0)
