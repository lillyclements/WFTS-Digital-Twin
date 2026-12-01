"""
Heat transfer and steady-state vs isentropic checks for wfts_model.py.
No raw data needed.
"""

import os
import sys

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wfts_model as M  # noqa: E402


def run(**kw):
    base = dict(cv_inj=0.415, p_set_psig=200, flow_time_s=10.0, water_gal=7.0)
    base.update(kw)
    return M.Run(**base)


def test_adiabatic_pressurant_matches_isentropic():
    r = run(ua_press_w_k=0.0, ua_ullage_w_k=0.0, ua_line_w_k=0.0)
    df, *_ = M.simulate(r)
    chk = M.pressurant_isentropic_check(df, r)
    assert np.max(np.abs(chk.gap_K)) < 1e-6


def test_large_ua_keeps_pressurant_warmer_than_isentropic():
    r = run(ua_press_w_k=500.0)
    df, *_ = M.simulate(r)
    chk = M.pressurant_isentropic_check(df, r)
    assert chk.gap_K.iloc[-1] > 0.1


def test_heat_flows_into_cold_gas():
    r = run()
    df, *_ = M.simulate(r)
    h = M.heat_summary(df, r)
    assert h["dT_press_K"] < 0 and h["e_press_J"] > 0
    assert h["dT_ullage_K"] < 0 and h["e_ullage_J"] > 0


def test_feed_line_water_cools_toward_room():
    r = run(t_water_K=313.15, t_amb_K=293.15, ua_line_w_k=2.0)
    df, *_ = M.simulate(r)
    h = M.heat_summary(df, r)
    assert h["dT_water_K"] < 0
    # Q_dot = UA * (log-mean dT), and about UA * (T_water - T_amb) since the change is small
    assert h["q_line_w"] == pytest.approx(r.ua_line_w_k * h["lmtd_K"], rel=1e-9)
    assert h["q_line_w"] == pytest.approx(r.ua_line_w_k * (r.t_water_K - r.t_amb_K), rel=1e-3)


def test_feed_line_no_change_when_water_at_room_temperature():
    r = run(t_water_K=293.15, t_amb_K=293.15)
    df, *_ = M.simulate(r)
    h = M.heat_summary(df, r)
    assert h["dT_water_K"] == 0.0 and h["q_line_w"] == 0.0


def test_reference_ordering():
    r = run()
    ref = M.reference_cases(r)
    end = ref.iloc[-1]
    assert end.p_isen < end.p_isoth < end.p_steady
    assert end.m_isen < end.m_isoth < end.m_steady


def test_isentropic_matches_closed_form():
    r = run()
    ref = M.reference_cases(r)
    Vt = r.v_tank_L / 1000
    Vw0 = r.water_gal * M.GAL / 1000
    Vu0 = Vt - Vw0
    P0 = r.p_set_psig * M.PSI + M.P_ATM
    vw = Vw0 - ref.m_isen.values * M.LBM / M.RHO_W              # from the collected water
    p_closed = (P0 * (Vu0 / (Vt - vw)) ** M.GAMMA - M.P_ATM) / M.PSI
    assert np.allclose(ref.p_isen.values, p_closed, rtol=1e-9, atol=1e-6)


def test_full_model_close_to_steady_when_regulator_keeps_up():
    r = run()
    df, ran_dry, _ = M.simulate(r)
    assert not ran_dry
    tab = M.comparison_table(df, M.reference_cases(r), r)
    full = tab[tab.Case == "Full model"].iloc[0]
    assert abs(full["Mass vs steady state (%)"]) < 2.0


def test_reference_cases_survive_running_dry():
    r = run(cv_inj=0.98, water_gal=0.5, flow_time_s=30.0)
    ref = M.reference_cases(r)
    assert len(ref) > 0 and np.all(np.isfinite(ref.select_dtypes("number").values))
    m_max = 0.5 * M.GAL / 1000 * M.RHO_W / M.LBM
    assert ref.m_steady.iloc[-1] == pytest.approx(m_max, rel=1e-9)
    assert ref.m_isen.iloc[-1] <= m_max + 1e-9
