"""
Data-exclusion step for raw WFTS test files.

Builds a manifest with one row per raw file:
    status   accept | reject | duplicate
    reason   no_flow_event | nonpositive_dp | no_load_increase | duplicate_of:<path>  (blank if accepted)
Raw files are never deleted or modified. Every downstream step reads the manifest and only
uses files with status == "accept".

    python scripts/exclusion.py <raw data folder> [--config config/exclusion.toml] [--out data/exclusion_manifest.csv]

Rules (thresholds come from config/exclusion.toml):
  0. Duplicates: byte-identical copies of a file (same SHA-256) are dropped from the analysis.
     The copy in its own dated run folder is kept; copies in other folders (e.g. *_aggregate)
     are marked "duplicate".
  1. no_flow_event: after masking sentinels, no test pressure channel stays more than
     pressure_rise_psi above its pre-flow baseline for min_event_duration_s, AND the total load
     never rises faster than load_rate_lbm_s.
  2. nonpositive_dp: for the detected event, mean test pressure over the steady window minus
     downstream pressure (0 psig) is <= min_pressure_drop_psi.
  3. no_load_increase: fitted slope of total load vs time over the steady window is <= min_load_slope_lbm_s.
Steady window: [event start + start_offset_s, event end - end_offset_s], then the central
plateau_lo_frac to plateau_hi_frac of that span.

Event choice: the longest pressure event across the test channels. If there is no pressure event
but the load rises (rule 1 not triggered), the event is the longest stretch where the load rate
stays above load_rate_lbm_s, and the test channel is whichever has the higher mean pressure there.
"""
import argparse
import glob
import hashlib
import os
import re
import sys

import numpy as np
import pandas as pd

try:
    import tomllib
except ModuleNotFoundError:                     # Python < 3.11
    import tomli as tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG = os.path.join(HERE, "..", "config", "exclusion.toml")
NAME_RE = re.compile(r"test_[A-Z][a-z]{2}-\d{2}-\d{4}_\[\d{2}_\d{2}_\d{2}\]$")
LOAD_COLS = ["LC401", "LC402", "LC403", "LC404"]


def load_config(path=DEFAULT_CONFIG):
    with open(path, "rb") as f:
        return tomllib.load(f)


def find_raw_files(root):
    return sorted(f for f in glob.glob(os.path.join(root, "**", "test_*"), recursive=True)
                  if os.path.isfile(f) and NAME_RE.match(os.path.basename(f)))


def mask_sentinels(d, cfg):
    """Return a copy with sentinel values set to NaN. Same number of rows as the input."""
    s = cfg["sentinels"]
    d = d.copy()
    pcols = [c for c in d.columns if c.startswith("PT")]
    d[pcols] = d[pcols].mask(d[pcols] <= s["pressure_at_or_below_psi"])
    unit, tol = s["load_cell_unit_lbm"], s["load_cell_tolerance_lbm"]
    lc = d[LOAD_COLS]
    k = np.round(lc / unit)
    d[LOAD_COLS] = lc.mask((k >= 1) & ((lc - k * unit).abs() <= tol))
    return d


def _runs(mask, t, min_dur):
    """Contiguous True stretches lasting at least min_dur seconds -> list of (i_start, i_end)."""
    edges = np.flatnonzero(np.diff(np.r_[0, mask.astype(int), 0]))
    return [(a, b - 1) for a, b in zip(edges[::2], edges[1::2]) if t[b - 1] - t[a] >= min_dur]


def _load_rate(t, load, window_s):
    """Slope of total load over a sliding window centred on each sample (NaN where not enough data)."""
    fs = 1 / np.nanmedian(np.diff(t))
    n = max(int(round(window_s * fs)), 3)
    s = pd.Series(load)
    ts = pd.Series(t)
    # rolling least-squares slope = cov(t, y) / var(t)
    mt = ts.rolling(n, center=True, min_periods=n // 2).mean()
    my = s.rolling(n, center=True, min_periods=n // 2).mean()
    mty = (ts * s).rolling(n, center=True, min_periods=n // 2).mean()
    mtt = (ts * ts).rolling(n, center=True, min_periods=n // 2).mean()
    return ((mty - mt * my) / (mtt - mt * mt)).values


def evaluate_file(path, cfg):
    """Apply the three rejection rules to one raw file. Returns a dict for the manifest."""
    fe, sw, rj = cfg["flow_event"], cfg["steady_window"], cfg["rejection"]
    raw = pd.read_csv(path)
    raw.columns = [c.strip() for c in raw.columns]
    d = mask_sentinels(raw, cfg)
    t = (d.TIME - d.TIME.iloc[0]).values
    load = d[LOAD_COLS].sum(axis=1, min_count=len(LOAD_COLS)).values   # NaN if any cell is masked
    out = dict(file=os.path.basename(path), path=path, n_rows=len(d),
               n_sentinel_values=int(d.isna().sum().sum() - raw.isna().sum().sum()))

    # --- pressure events on each test channel
    events = []
    for ch in fe["test_pressure_channels"]:
        if ch not in d:
            continue
        p = d[ch].values
        base = np.nanmedian(p[t <= fe["baseline_window_s"]])
        above = np.nan_to_num(p - base, nan=-np.inf) > fe["pressure_rise_psi"]
        for a, b in _runs(above, t, fe["min_event_duration_s"]):
            events.append(dict(channel=ch, a=a, b=b, dur=t[b] - t[a], baseline=base, kind="pressure"))

    # --- load rise
    rate = _load_rate(t, load, fe["load_rate_window_s"])
    rising = np.nan_to_num(rate, nan=-np.inf) > fe["load_rate_lbm_s"]
    out["max_load_rate_lbm_s"] = float(np.nanmax(rate)) if np.isfinite(rate).any() else np.nan

    if not events and not rising.any():
        return dict(out, status="reject", reason="no_flow_event")

    if events:
        ev = max(events, key=lambda e: e["dur"])
    else:                                               # load rose but no pressure event
        stretches = _runs(rising, t, 0.0)
        a, b = max(stretches, key=lambda ab: t[ab[1]] - t[ab[0]])
        chans = [c for c in fe["test_pressure_channels"] if c in d]
        ch = max(chans, key=lambda c: np.nanmean(d[c].values[a:b + 1]))
        ev = dict(channel=ch, a=a, b=b, dur=t[b] - t[a], baseline=np.nan, kind="load_only")

    # --- steady window
    t0, t1 = t[ev["a"]] + sw["start_offset_s"], t[ev["b"]] - sw["end_offset_s"]
    w0, w1 = t0 + sw["plateau_lo_frac"] * (t1 - t0), t0 + sw["plateau_hi_frac"] * (t1 - t0)
    m = (t >= w0) & (t <= w1)
    p_win = d[ev["channel"]].values[m]
    dp = float(np.nanmean(p_win) - rj["downstream_pressure_psig"]) if np.isfinite(p_win).any() else np.nan
    ok = m & np.isfinite(load)
    slope = float(np.polyfit(t[ok], load[ok], 1)[0]) if ok.sum() >= 3 else np.nan
    out.update(event_kind=ev["kind"], test_channel=ev["channel"], event_start_s=t[ev["a"]],
               event_end_s=t[ev["b"]], steady_start_s=w0, steady_end_s=w1, mean_dp_psi=dp, load_slope_lbm_s=slope)

    # An event too short to leave any steady window has no measurable dP; the rules don't name a
    # separate reason for this, so it falls under nonpositive_dp and is flagged in the note column.
    if not np.isfinite(dp):
        return dict(out, status="reject", reason="nonpositive_dp", note="steady window empty (event too short)")
    if not (dp > rj["min_pressure_drop_psi"]):
        return dict(out, status="reject", reason="nonpositive_dp")
    if not (slope > rj["min_load_slope_lbm_s"]):
        return dict(out, status="reject", reason="no_load_increase")
    return dict(out, status="accept", reason="")


def dedupe(paths):
    """Group byte-identical files. Keep the copy that lives in its own dated run folder."""
    groups = {}
    for p in paths:
        with open(p, "rb") as f:
            groups.setdefault(hashlib.sha256(f.read()).hexdigest(), []).append(p)
    keep, dups = [], []
    for g in groups.values():
        g = sorted(g, key=lambda p: ("aggregate" in p.lower(), len(p), p))
        keep.append(g[0])
        dups += [(p, g[0]) for p in g[1:]]
    return sorted(keep), dups


def build_manifest(root, cfg):
    keep, dups = dedupe(find_raw_files(root))
    rows = [evaluate_file(p, cfg) for p in keep]
    rows += [dict(file=os.path.basename(p), path=p, status="duplicate",
                  reason=f"duplicate_of:{os.path.relpath(orig, root)}") for p, orig in dups]
    man = pd.DataFrame(rows)
    man["path"] = [os.path.relpath(p, root) for p in man.path]
    cols = ["file", "status", "reason", "path"] + [c for c in man.columns if c not in ("file", "status", "reason", "path")]
    return man[cols].sort_values(["status", "file"]).reset_index(drop=True)


def accepted_paths(manifest, root):
    """What every downstream step should iterate over."""
    return [os.path.join(root, p) for p in manifest.loc[manifest.status == "accept", "path"]]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--out", default=os.path.join(HERE, "..", "data", "exclusion_manifest.csv"))
    a = ap.parse_args(argv)
    man = build_manifest(a.root, load_config(a.config))
    man.round(4).to_csv(a.out, index=False)
    print(man.status.value_counts().to_string())
    print("\nExcluded files:")
    print(man[man.status != "accept"][["file", "status", "reason"]].to_string(index=False))


if __name__ == "__main__":
    sys.exit(main())
