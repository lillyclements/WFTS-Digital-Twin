"""
Save one real load-cell residual signal per injector, used by the simulator as its load-cell noise.

    python scripts/extract_lc_noise.py <raw folder> runs.csv

For each injector, take the real run whose residual scatter is the median for that injector,
subtract the straight-line fit from its summed load cells over the steady window, and save that
residual at 50 Hz to data/lc_noise.csv. The simulator adds it to the simulated catch-tank mass,
so the wiggle on the simulated load-cell plot is a real measured wiggle.
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exclusion as X                                                   # noqa: E402

root, runs_csv = sys.argv[1], sys.argv[2]
data = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
cfg = X.load_config()
runs = pd.read_csv(os.path.join(data, "injector_runs.csv"))
full = pd.read_csv(runs_csv)
out = []
for L, g in runs.groupby("injector"):
    g = g.assign(gap=(g.lc_resid_lbm - g.lc_resid_lbm.median()).abs()).sort_values(["gap", "flow_time_s"],
                                                                                   ascending=[True, False])
    r = g.iloc[0]
    f = full[(full.name == r.run) & (full.side == r.side) & np.isclose(full.cv, r.cv, atol=1e-3)].iloc[0]
    d = X.mask_sentinels(pd.read_csv(os.path.join(root, f.file)), cfg)
    t = (d.TIME - d.TIME.iloc[0]).values
    lc = d[X.LOAD_COLS].sum(axis=1, min_count=len(X.LOAD_COLS)).values
    m = (t >= f.t_open + 1.8) & (t <= f.t_close - 0.36) & np.isfinite(lc)
    tt = t[m] - t[m][0]
    resid = lc[m] - np.polyval(np.polyfit(tt, lc[m], 1), tt)
    t50 = np.arange(0, tt[-1], 0.02)
    out.append(pd.DataFrame(dict(injector=L, t=t50.round(3), resid_lbm=np.interp(t50, tt, resid).round(4),
                                 source_run=r.run)))
    print(L, r.run, f"{tt[-1]:.1f} s, residual std {resid.std():.3f} lbm")
pd.concat(out).to_csv(os.path.join(data, "lc_noise.csv"), index=False)
