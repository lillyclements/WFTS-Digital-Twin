"""
Reduce every ACCEPTED raw WFTS test file into one row per flow.

    python scripts/exclusion.py   <raw folder>                         # writes data/exclusion_manifest.csv
    python scripts/process_all.py <raw folder> runs.csv                # only files the manifest accepts

Method matches the team's WFTS_SAv4 MATLAB script:
  - sentinel values are masked as NaN first (same masking as the exclusion step); rows are kept
  - zero PT401 / PT402 with the first second of data
  - a flow starts when the inlet PT passes 25 psi; trim 1.8 s off the start, 0.36 s off the end
  - mdot = slope of LC401+LC402+LC403+LC404 (lbm) vs time
  - Q = mdot / 62.4 * 7.48052 * 60 (gpm),  Cv = Q * sqrt(1 / dP)
PT401 / PT301 are the fuel side, PT402 / PT302 the ox side (WT-202).
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exclusion as X                                                   # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("out")
ap.add_argument("--manifest", default=os.path.join(os.path.dirname(X.DEFAULT_CONFIG), "..", "data", "exclusion_manifest.csv"))
ap.add_argument("--config", default=X.DEFAULT_CONFIG)
a = ap.parse_args()
cfg = X.load_config(a.config)
manifest = pd.read_csv(a.manifest)
files = X.accepted_paths(manifest, a.root)
print(f"{len(files)} accepted files ({(manifest.status == 'reject').sum()} rejected, "
      f"{(manifest.status == 'duplicate').sum()} duplicates skipped)")

rows = []
for f in files:
    d = pd.read_csv(f)
    d.columns = [c.strip() for c in d.columns]
    d = X.mask_sentinels(d, cfg)
    t = (d.TIME - d.TIME.iloc[0]).values
    fs = 1 / np.nanmedian(np.diff(t))
    lc = d[X.LOAD_COLS].sum(axis=1, min_count=len(X.LOAD_COLS)).values
    n0 = int(fs)
    for side, pin_c, ptank_c in [("fuel", "PT401", "PT301"), ("ox", "PT402", "PT302")]:
        p = d[pin_c].values - np.nanmean(d[pin_c].values[1:n0])
        ps = pd.Series(p).rolling(int(fs * 0.05) + 1, center=True, min_periods=1).mean().values
        edges = np.flatnonzero(np.diff(np.r_[0, (np.nan_to_num(ps, nan=-1e9) > 25).astype(int), 0]))
        for i0, i1 in zip(edges[::2], edges[1::2]):                   # each separate valve opening
            if t[i1 - 1] - t[i0] < 2.5:
                continue
            m = (t >= t[i0] + 1.8) & (t <= t[i1 - 1] - 0.36) & np.isfinite(lc)
            if m.sum() < fs * 0.5:
                continue
            tt = t[m] - t[m][0]
            fit, cov = np.polyfit(tt, lc[m], 1, cov=True)
            mdot = fit[0]
            resid = lc[m] - np.polyval(fit, tt)
            dp = np.nanmean(p[m])
            q = mdot / 62.4 * 7.48052 * 60
            # Uncertainty, same method as the team's WFTS_SAv4 script (Kline-McClintock):
            #   mdot_unc = 4*delta/T, delta = 95 % prediction half-width / 2 at the first point (MATLAB polyval delta)
            #   P_unc = 1 % of reading + 2 * std of pressure over the window
            #   Cv_unc = sqrt( Q_unc^2 / P + (P_unc * Q / (2 P^1.5))^2 )
            s_res = resid.std(ddof=2)
            A = np.vstack([tt, np.ones_like(tt)]).T
            x0 = np.array([tt[0], 1.0])
            delta = s_res * np.sqrt(1 + x0 @ np.linalg.inv(A.T @ A) @ x0)
            q_unc = 4 * delta / tt[-1] / 62.4 * 7.48052 * 60
            p_unc = 0.01 * dp + 2 * np.nanstd(p[m])
            cv_unc = np.sqrt(q_unc ** 2 / dp + (p_unc * q / (2 * dp ** 1.5)) ** 2) if dp > 0 else np.nan
            rows.append(dict(
                file=os.path.relpath(f, a.root), name=os.path.basename(f), side=side,
                t_open=t[i0], t_close=t[i1 - 1], dur=t[i1 - 1] - t[i0],
                mdot_lbm_s=mdot, mdot_unc_pct=np.sqrt(cov[0, 0]) / abs(mdot) * 100 if mdot else np.nan,
                r2=1 - resid.var() / lc[m].var() if lc[m].var() > 0 else 0,
                dp_psi=dp, dp_std=np.nanstd(p[m]), q_gpm=q, cv=q / np.sqrt(dp) if dp > 0 and q > 0 else np.nan,
                cv_unc=cv_unc, q_unc_gpm=q_unc, p_unc_psi=p_unc, lc_resid_lbm=s_res,
                lc_tare_lbm=np.nanmean(lc[max(i0 - int(fs), 0):max(i0 - int(fs * 0.2), 1)]),
                p_tank=np.nanmean(d[ptank_c].values[m]),
                water_lbm=lc[min(i1 + int(fs * 1.5), len(lc) - 1)] - lc[max(i0 - int(fs * 0.5), 0)]))
pd.DataFrame(rows).to_csv(a.out, index=False)
print(len(files), "files ->", len(rows), "flows")
