"""
wfts_model.py
Physics for the WFTS simulator. No user interface code here.

Flow path (ox side of the USC LPL Water Flow Test Stand P&ID):

    PI-302 (GN2) -> REG-302 -> WT-202 ullage | water -> PBV-402 -> PT402 -> injector -> catch tank on LC401-404

    PI-302 pressurant tank   transient control volume (rigid, heat through the wall: UA)
    REG-302 regulator        steady-flow throttle, h_in = h_out
    WT-202 ullage gas        transient control volume, boundary moves as water leaves, heat through the wall
    feed line + PBV-402      steady flow, small pressure loss (Cv_feed)
    injector                 steady flow, Q = Cv * sqrt(dP / SG)
    catch tank               transient control volume, weighed by the load cells

Assumptions (flagged so they can go straight into the report):
  - N2 is an ideal gas with constant cp, cv (gamma = 1.4). Fine below ~1000 psi.
  - Water is incompressible, SG = 1, 62.4 lbm/ft^3. Breaks down if the flow cavitates.
  - Pressurant tank and ullage exchange heat with the room through their walls,
    Q_dot = UA (T_amb - T_gas), positive into the gas. The UA values are estimates, not
    measurements. UA = 0 gives the adiabatic limit (isentropic blowdown); a very large UA
    approaches isothermal. Real tanks fall between the two.
  - Feed-line water exchanges heat with the room the same way (m_dot cp dT = -Q_dot), which
    only changes the water temperature, not the flow.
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
    t0_K: float = 293.15            # starting gas temperature in both tanks
    # heat transfer. UA values are ESTIMATES, not measurements: natural convection,
    # h ~ 10 W/m^2-K times the wall area. UA = 0 gives the adiabatic case.
    t_amb_K: float = 293.15         # room temperature
    t_water_K: float = 293.15       # water temperature entering the feed line
    ua_press_w_k: float = 6.0       # PI-302 pressurant tank wall conductance (W/K)
    ua_ullage_w_k: float = 3.0      # WT-202 ullage wall conductance (W/K)
    ua_line_w_k: float = 2.0        # feed-line wall conductance (W/K)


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
        q_p = r.ua_press_w_k * (r.t_amb_K - Tp)                         # wall heat into the pressurant gas
        q_u = r.ua_ullage_w_k * (r.t_amb_K - Tu)                        # wall heat into the ullage gas
        dTp = (-mdot_g * R_N2 * Tp + q_p) / (mp * CV_N2)                # tank blowdown energy balance
        dTu = (mdot_g * (CP_N2 * Tp - CV_N2 * Tu) - Pu * Q + q_u) / (mu * CV_N2)  # ullage: gas in, boundary work out, wall heat in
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
                         T_ullage_C=y[3] - 273.15, T_press_C=y[1] - 273.15, water_gal=y[4] * 1000 / GAL,
                         q_wall_ullage_w=r.ua_ullage_w_k * (r.t_amb_K - y[3]),
                         q_wall_press_w=r.ua_press_w_k * (r.t_amb_K - y[1]),
                         m_catch_lbm=y[5] / LBM, mdot_lbm_s=RHO_W * Q / LBM, q_gpm=q_gpm))
    df = pd.DataFrame(rows)
    ran_dry = len(sol.t_events[0]) > 0
    t_dry = float(sol.t_events[0][0]) if ran_dry else None
    return df, ran_dry, t_dry


# ------------------------------------------------------------------ heat transfer summary
CP_WATER = 4182.0               # J/kg-K
_trapz = getattr(np, "trapezoid", None) or np.trapz


def heat_summary(df, run):
    """Heat into each tank over the run (time integral of Q_dot, positive into the gas), the gas
    temperature changes, and the feed-line water outlet temperature from m_dot cp dT = -Q_dot:
        T_out = T_amb + (T_water - T_amb) exp(-UA_line / (m_dot cp))
    with m_dot taken at mid-run. The feed-line heat equals UA times the log-mean temperature difference."""
    t = df.t.values
    e_press = float(_trapz(df.q_wall_press_w.values, t)) if len(t) > 1 else 0.0
    e_ullage = float(_trapz(df.q_wall_ullage_w.values, t)) if len(t) > 1 else 0.0
    mdot = float(np.interp(t[-1] / 2, t, df.mdot_lbm_s.values)) * LBM if len(t) else 0.0   # kg/s
    t_in, t_amb, ua = run.t_water_K, run.t_amb_K, run.ua_line_w_k
    if mdot > 0 and ua > 0:
        t_out = t_amb + (t_in - t_amb) * np.exp(-ua / (mdot * CP_WATER))
    else:
        t_out = t_in
    q_line = mdot * CP_WATER * (t_in - t_out)                    # heat lost by the water (W)
    a, b = t_in - t_amb, t_out - t_amb
    lmtd = (a - b) / np.log(a / b) if a != 0 and b != 0 and a != b and a * b > 0 else a
    return dict(e_press_J=e_press, e_ullage_J=e_ullage,
                dT_press_K=float(df.T_press_C.iloc[-1] - df.T_press_C.iloc[0]),
                dT_ullage_K=float(df.T_ullage_C.iloc[-1] - df.T_ullage_C.iloc[0]),
                mdot_mid_kg_s=mdot, t_water_in_K=t_in, t_water_out_K=float(t_out),
                dT_water_K=float(t_out - t_in), q_line_w=float(q_line), lmtd_K=float(lmtd))


# ------------------------------------------------------------------ steady state vs isentropic
def _cv_total(run):
    return 1 / np.sqrt(1 / run.cv_feed ** 2 + 1 / run.cv_inj ** 2)


def reference_cases(run, n_out=600):
    """Three reference predictions over the run time, same injector + feed line (Cv in series) and
    same water load, no regulator:
      steady state  tank pressure held at the setpoint, Q = Cv_tot sqrt(P), mass grows linearly
      isentropic    closed adiabatic reversible ullage, P V^gamma = const
      isothermal    closed ullage at constant temperature, P V = const
    Water stops when the tank is empty. Pressures in psig, masses in lbm."""
    Vt = run.v_tank_L / 1000
    Vw0 = min(run.water_gal, MAX_WATER_GAL) * GAL / 1000
    Vu0 = Vt - Vw0
    P0 = run.p_set_psig * PSI + P_ATM
    cvt = _cv_total(run)
    t = np.linspace(0, run.flow_time_s, n_out)

    # steady state: constant Q until the water runs out
    q_ss = q_from_cv(cvt, run.p_set_psig) * GPM                  # m^3/s
    vout_ss = np.minimum(q_ss * t, Vw0)
    out = dict(t=t, p_steady=np.full_like(t, run.p_set_psig), m_steady=RHO_W * vout_ss / LBM,
               q_steady=np.where(q_ss * t < Vw0, q_ss / GPM, 0.0))

    for name, k in (("isen", GAMMA), ("isoth", 1.0)):
        def pres(vw):
            return P0 * (Vu0 / (Vt - vw)) ** k

        def rhs(_, y):
            vw = y[0]
            if vw <= 0:
                return [0.0]
            return [-q_from_cv(cvt, max(pres(vw) - P_ATM, 0.0) / PSI) * GPM]

        def empty(_, y):
            return y[0]
        empty.terminal = True
        sol = solve_ivp(rhs, (0, run.flow_time_s), [Vw0], method="LSODA", t_eval=t, events=empty,
                        rtol=1e-10, atol=1e-12, max_step=0.05)
        vw = np.zeros_like(t)                                  # after the tank empties, it stays empty
        vw[:len(sol.t)] = np.clip(sol.y[0], 0, None)
        p = pres(vw)
        out[f"p_{name}"] = (p - P_ATM) / PSI
        out[f"m_{name}"] = RHO_W * (Vw0 - vw) / LBM
        out[f"vw_{name}_m3"] = vw
        out[f"q_{name}"] = np.where(vw > 0, q_from_cv(cvt, np.clip(p - P_ATM, 0, None) / PSI), 0.0)
    p_isen_abs = P0 * (Vu0 / (Vt - out["vw_isen_m3"])) ** GAMMA
    out["T_ratio_isen"] = (p_isen_abs / P0) ** ((GAMMA - 1) / GAMMA)
    out["T_ratio_isoth"] = np.ones_like(t)
    return pd.DataFrame(out)


def pressurant_isentropic_check(df, run):
    """Pressurant tank: simulated temperature vs the isentropic prediction at the same pressure,
    T_isen = T0 (P/P0)^((gamma-1)/gamma). With UA = 0 they match; heat from the wall pulls the
    simulated gas above the isentropic line."""
    P0 = run.p_press_psig * PSI + P_ATM
    P = df.p_press.values * PSI + P_ATM
    t_model = df.T_press_C.values + 273.15
    t_isen = run.t0_K * (P / P0) ** ((GAMMA - 1) / GAMMA)
    return pd.DataFrame(dict(t=df.t.values, p_press_psig=df.p_press.values, T_model_K=t_model,
                             T_isen_K=t_isen, gap_K=t_model - t_isen))


def comparison_table(df, ref, run):
    """One row per case: final tank pressure, mean Q over the flow time, mass collected, and the
    % mass difference vs steady state."""
    dur = run.flow_time_s
    rows = [("Steady state", ref.p_steady.iloc[-1], ref.m_steady.iloc[-1]),
            ("Isentropic", ref.p_isen.iloc[-1], ref.m_isen.iloc[-1]),
            ("Isothermal", ref.p_isoth.iloc[-1], ref.m_isoth.iloc[-1]),
            ("Full model", df.p_tank.iloc[-1], df.m_catch_lbm.iloc[-1])]
    m_ss = ref.m_steady.iloc[-1]
    out = []
    for name, p, m in rows:
        q_mean = m * LBM / RHO_W / dur / GPM if dur > 0 else 0.0
        out.append({"Case": name, "Final tank pressure (psig)": float(p), "Mean Q (gpm)": float(q_mean),
                    "Mass collected (lbm)": float(m),
                    "Mass vs steady state (%)": float((m / m_ss - 1) * 100) if m_ss > 0 else 0.0})
    return pd.DataFrame(out)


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
