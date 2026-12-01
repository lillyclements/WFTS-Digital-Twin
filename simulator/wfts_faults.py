"""
wfts_faults.py
Faults for the "What broke?" mission: a simulated test with one thing wrong. Four of them copy what
really happened in LPL tests (see REAL); the clog and the dead flowmeter come from the model and the
flowmeter spec sheet.
"""

import random

import numpy as np

from wfts_stand import INJ, LETTERS

FAULTS = {
    "pt_dead": "PT402 is dead or unplugged",
    "daq": "The DAQ recorded garbage values",
    "bump": "Someone bumped the catch tank",
    "missed": "The spray is missing the catch tank",
    "clog": "The injector is partly clogged",
    "fm_dead": "The flowmeter is unplugged",
}

# what to look at, from gentle to almost the answer
HINTS = {
    "pt_dead": ["After the test, Q and Cv stay blank. Why couldn't they be worked out?",
                "Water is flowing (the flowmeter shows it), but what does the pressure sensor say?"],
    "daq": ["Open the Load cells tab and look at the whole graph, not just the start.",
            "Real water can't weigh minus 130,000 lbm."],
    "bump": ["Watch the valve and the flowmeter when you press Open PBV-402.",
             "The load cells jumped for a moment, but did any water actually flow?"],
    "missed": ["Water is flowing: the flowmeter and PT402 look normal.",
               "So why does the catch tank weight barely go up? Watch where the spray lands."],
    "clog": ["Every graph looks smooth. Compare the Cv you got with this injector's usual Cv.",
             "Same pressure, much less flow. Something is blocking part of the injector."],
    "fm_dead": ["Open the Flowmeter tab.", "The load cells say water flowed. Does FS-102 agree?"],
}

EXPLAIN = {
    "pt_dead": "Water was collected and the flowmeter shows flow, but PT402 sits at about 0.4 psi, its zero offset. "
               "The test window starts when PT402 passes 25 psi, so the stand never finds the test and no Cv comes out.",
    "daq": "Partway through, PT402 jumps to about −4000 psi and the load cells to about −130,000 lbm. Those aren't "
           "readings, they're error codes from the data system. They get masked out before any calculation.",
    "bump": "PBV-402 never opened: PT402 and the flowmeter stay at zero. The load cells jump and come back down, "
            "which is someone touching the catch tank, not water.",
    "missed": "Pressure and the flowmeter look normal, so water is flowing, but the load cells barely move. The spray "
              "isn't landing in the catch tank.",
    "clog": "Everything looks smooth, but the Cv is well below this injector's usual value. Less open area means "
            "less flow at the same pressure.",
    "fm_dead": "The load cells and PT402 show a normal run, but FS-102 reads zero the whole time.",
}

REAL = {
    "pt_dead": "Seen in LPL tests on Apr 17, 2025 and Apr 19, 2025: water was collected but the pressure sensors stayed flat.",
    "daq": "Seen in an LPL test on Jan 13, 2026, at the end of the recording.",
    "bump": "Seen in LPL tests on Apr 15, 2025 and Apr 17, 2025: the load cells spiked with no pressure.",
    "missed": "Seen in an LPL test on Feb 20, 2025: 109 psi for 11 s, but flat load cells.",
}


def scenario(rng=None, avoid=None):
    """A random problem: injector, setpoint and fault. Returns the settings for the stand block."""
    rng = rng or random.Random()
    letter = rng.choice(LETTERS)
    pool = [f for f in FAULTS if f != avoid]
    fault = rng.choice(pool)
    p = rng.choice([150, 200, 250, 300, 400])
    return dict(letter=letter, fault=fault, p=p, cv_scale=0.6 if fault == "clog" else 1.0,
                uid=rng.randrange(10**9))


def apply_fault(fault, lv, tare, p, seed):
    """Change the recorded signals the way that fault would. lv: the 100 Hz live traces."""
    lv = lv.copy()
    rng = np.random.default_rng(seed)
    n = len(lv)
    if fault == "pt_dead":
        lv["pt402"] = 0.43 + rng.normal(0, 0.05, n)
    elif fault == "daq":
        k = lv.t > 0.6 * lv.t.max()
        lv.loc[k, "pt402"] = -4000.0
        lv.loc[k, "lc_lbm"] = -130000.0
    elif fault == "bump":
        lv["pt402"] = rng.normal(0, 0.3, n)
        lv["q_fm"] = 0.0
        lv["pt302"] = p
        lv["pi302"] = lv.pi302.iloc[0]
        lv["lc_lbm"] = tare + rng.normal(0, 0.025, n) + np.where((lv.t > 4) & (lv.t < 4.6), 2.5, 0.0) \
            + np.where(lv.t >= 4.6, -0.3, 0.0)
    elif fault == "missed":
        lv["lc_lbm"] = tare + rng.normal(0, 0.03, n) + 0.002 * np.clip(lv.t, 0, None)
    elif fault == "fm_dead":
        lv["q_fm"] = 0.0
    return lv
