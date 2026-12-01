"""
Rebuild data/injector_runs.csv and data/injectors.csv from raw WFTS DAQ exports.

    python scripts/exclusion.py     <folder with raw test_* files>
    python scripts/process_all.py   <folder with raw test_* files>  runs.csv
    python scripts/build_injector_tables.py runs.csv

Runs were not labeled by injector, so good runs are grouped by measured Cv. The number of groups
is chosen by the data: Gaussian mixtures with 1 to 8 groups are fit to log(Cv), and the one with
the lowest BIC (Bayesian information criterion) wins. Injector A has the lowest Cv.
Runs whose folder is labeled as a valve test (needle valves "NV", ball valve "HBV") are not
injectors and are left out of the grouping.
"""
import os, sys
import numpy as np
import pandas as pd
from sklearn.mixture import GaussianMixture

src = sys.argv[1] if len(sys.argv) > 1 else "runs.csv"
out_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
d = pd.read_csv(src)

# every downstream step respects the exclusion manifest: drop anything not accepted
man = pd.read_csv(os.path.join(out_dir, "exclusion_manifest.csv"))
ok = set(man.loc[man.status == "accept", "path"])
before = len(d)
d = d[d.file.isin(ok)]
if len(d) < before:
    print(f"dropped {before - len(d)} flows from files the manifest does not accept")

# keep clean runs: straight load cell ramp, steady pressure, real flow
g = d[(d.r2 > 0.95) & (d.mdot_lbm_s > 0) & (d.dp_std / d.dp_psi < 0.15) & (d.mdot_unc_pct < 2)
      & (d.dp_psi > 20) & (d.cv > 0.15) & (d.cv < 2)].copy()

# valve characterization runs are labeled in their folder names (e.g. "-NV3-4turn", "_HBV_90_trial_1")
# only the file's own folder counts (one Mar-11 copy sits inside an NV folder by mistake)
own_folder = g.file.map(lambda p: os.path.basename(os.path.dirname(p.replace("\\", "/"))))
is_valve = own_folder.str.contains(r"[-_](?:NV\d|HBV)", regex=True)
if is_valve.any():
    print(f"left out {is_valve.sum()} valve-test flows (folder labels):", sorted(set(g.name[is_valve])))
g = g[~is_valve].copy()

x = np.log(g.cv.values).reshape(-1, 1)
fits = []
for k in range(1, 9):
    best = min((GaussianMixture(k, random_state=s).fit(x) for s in range(20)), key=lambda m: m.bic(x))
    fits.append((best.bic(x), k, best))
bic, k_best, model = min(fits, key=lambda f: f[0])
print("BIC by number of groups:", {k: round(b_, 1) for b_, k, _ in fits}, "-> chosen:", k_best)
lab = model.predict(x)
order = np.argsort(model.means_[:, 0])
letter = {k: "ABCDEFGH"[i] for i, k in enumerate(order)}
g["injector"] = [letter[k] for k in lab]
g["date"] = g.name.str.extract(r"test_([A-Za-z]+-\d+-\d+)")[0]

g["cv_unc_pct"] = g.cv_unc / g.cv * 100
g["p_unc_pct"] = g.p_unc_psi / g.dp_psi * 100
g["q_unc_pct"] = g.q_unc_gpm / g.q_gpm * 100
g["p_std_pct"] = g.dp_std / g.dp_psi * 100
runs = g[["injector", "date", "name", "side", "dp_psi", "q_gpm", "mdot_lbm_s", "cv", "cv_unc_pct", "q_unc_pct", "p_unc_pct", "p_std_pct",
          "lc_resid_lbm", "lc_tare_lbm", "dur", "water_lbm"]] \
    .rename(columns={"name": "run", "dur": "flow_time_s"}).sort_values(["injector", "dp_psi"])
runs.round(4).to_csv(os.path.join(out_dir, "injector_runs.csv"), index=False)

s = runs.groupby("injector").agg(runs=("cv", "size"), cv=("cv", "mean"), cv_std=("cv", "std"),
                                  dp_min=("dp_psi", "min"), dp_max=("dp_psi", "max"),
                                  q_min=("q_gpm", "min"), q_max=("q_gpm", "max"), first=("date", "min"),
                                  cv_unc_pct=("cv_unc_pct", "median"),      # team method, median over runs
                                  p_unc_pct=("p_unc_pct", "median"),
                                  q_unc_pct=("q_unc_pct", "median"),
                                  p_std_pct=("p_std_pct", "median"),        # PT402 fluctuation during flow
                                  lc_resid_lbm=("lc_resid_lbm", "median"),  # load-cell scatter around the fit
                                  lc_tare_lbm=("lc_tare_lbm", "median"))
s["scatter_pct"] = s.cv_std / s.cv * 100                                   # run-to-run spread
s["dates"] = runs.groupby("injector").date.agg(
    lambda v: ", ".join(sorted(set(v), key=lambda t: pd.to_datetime(t, format="%b-%d-%Y"))))
s["n_exp"] = [np.polyfit(np.log(r.dp_psi), np.log(r.q_gpm), 1)[0] for _, r in runs.groupby("injector")]
s.round(4).to_csv(os.path.join(out_dir, "injectors.csv"))
print(s[["runs", "cv", "cv_std", "scatter_pct", "cv_unc_pct", "p_unc_pct", "lc_resid_lbm", "n_exp"]].round(3))
