"""
Tests for the data-exclusion step.

    set WFTS_RAW_DIR=C:\\path\\to\\raw\\data        (PowerShell: $env:WFTS_RAW_DIR = "C:\\path\\to\\raw\\data")
    py -m pytest tests -v

test_regression_known_rejects runs the rules on the real data and checks that exactly the 17
known files are rejected, with the expected reasons. If the rules produce a different list the
test FAILS and prints every file that differs with the numbers behind the decision. Thresholds
are never adjusted to make it pass.
"""
import hashlib
import os
import shutil
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import exclusion as X                                                   # noqa: E402

RAW = os.environ.get("WFTS_RAW_DIR", "")
needs_raw = pytest.mark.skipif(not os.path.isdir(RAW), reason="set WFTS_RAW_DIR to the raw data folder")

EXPECTED = {
    "no_flow_event": [
        "test_Feb-20-2025_[23_05_22]", "test_Feb-20-2025_[23_17_29]", "test_Apr-14-2025_[17_50_48]",
        "test_Apr-14-2025_[18_14_09]", "test_Apr-15-2025_[16_42_45]", "test_Apr-17-2025_[05_13_04]",
        "test_Apr-17-2025_[13_18_03]", "test_Apr-22-2025_[20_36_16]", "test_Apr-22-2025_[20_36_28]",
        "test_Apr-22-2025_[20_59_54]", "test_Apr-22-2025_[22_11_26]", "test_Apr-30-2025_[19_24_19]",
        "test_Jul-15-2025_[18_06_36]", "test_Jan-13-2026_[11_49_24]"],
    "nonpositive_dp": ["test_Apr-17-2025_[13_37_40]", "test_Apr-19-2025_[23_46_45]"],
    "no_load_increase": ["test_Apr-21-2025_[13_15_03]"],
}
EXPECTED_REASON = {f: r for r, fs in EXPECTED.items() for f in fs}


@pytest.fixture(scope="module")
def manifest():
    return X.build_manifest(RAW, X.load_config())


def _describe(row):
    keys = ["event_kind", "test_channel", "mean_dp_psi", "load_slope_lbm_s", "max_load_rate_lbm_s", "note"]
    parts = [f"{k}={row[k]:.3f}" if isinstance(row.get(k), float) else f"{k}={row.get(k)}"
             for k in keys if k in row and pd.notna(row.get(k))]
    return ", ".join(parts)


@needs_raw
def test_regression_known_rejects(manifest):
    m = manifest[manifest.status != "duplicate"].set_index("file")
    got = {f: r for f, r in m.loc[m.status == "reject", "reason"].items()}
    lines = []
    for f in sorted(set(EXPECTED_REASON) | set(got)):
        exp, have = EXPECTED_REASON.get(f, "accept"), got.get(f, "accept")
        if exp != have:
            row = m.loc[f].to_dict() if f in m.index else {}
            lines.append(f"  {f}: expected {exp}, got {have}   [{_describe(row)}]")
    assert not lines, (f"{len(lines)} file(s) differ from the known reject list "
                       f"(rules rejected {len(got)}, expected {len(EXPECTED_REASON)}):\n" + "\n".join(lines))


@needs_raw
def test_duplicates_are_not_rejects(manifest):
    dup = manifest[manifest.status == "duplicate"]
    assert (dup.reason.str.startswith("duplicate_of:")).all()
    kept = set(manifest.loc[manifest.status != "duplicate", "file"])
    assert set(dup.file) <= kept, "every duplicate must have one kept copy"
    assert manifest.loc[manifest.status != "duplicate", "file"].is_unique


@needs_raw
def test_raw_files_untouched():
    files = X.find_raw_files(RAW)[:20]
    before = {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in files}
    X.build_manifest(RAW, X.load_config())
    after = {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in files}
    assert before == after and all(os.path.exists(f) for f in files)


# ---------------------------------------------------------------- synthetic, no raw data needed
def _write(tmp, name, p402, load, fs=500):
    n = len(p402)
    d = pd.DataFrame({"TIME": np.arange(n) / fs})
    for c in ["PT001", "PT002", "PT101", "PT102", "PT301", "PT302", "PT401", "PT403", "PT404"]:
        d[c] = 0.0
    d["PT402"] = p402
    for i, c in enumerate(X.LOAD_COLS):
        d[c] = load / 4
    path = os.path.join(tmp, name)
    d.to_csv(path, index=False)
    return path


def _flow(fs=500, dur=10.0, p=200.0, rate=1.0):
    t = np.arange(int(14 * fs)) / fs
    on = (t > 2) & (t < 2 + dur)
    return np.where(on, p, 0.0), 10 + rate * np.clip(t - 2, 0, dur)


def test_sentinels_masked_not_deleted(tmp_path):
    p, load = _flow()
    p[100:110] = -4000.0
    path = _write(tmp_path, "test_Jan-01-2026_[00_00_00]", p, load)
    raw = pd.read_csv(path)
    raw.loc[200:204, "LC401"] = -130000.5
    masked = X.mask_sentinels(raw, X.load_config())
    assert len(masked) == len(raw)
    assert masked.PT402.iloc[100:110].isna().all() and masked.LC401.iloc[200:205].isna().all()
    assert masked.PT402.iloc[:100].notna().all()


def test_each_rule(tmp_path):
    cfg = X.load_config()
    p, load = _flow()
    assert X.evaluate_file(_write(tmp_path, "test_Jan-01-2026_[00_00_01]", p, load), cfg)["status"] == "accept"
    flat = np.full_like(p, 10.0)
    r = X.evaluate_file(_write(tmp_path, "test_Jan-01-2026_[00_00_02]", np.zeros_like(p), flat), cfg)
    assert r["reason"] == "no_flow_event"
    r = X.evaluate_file(_write(tmp_path, "test_Jan-01-2026_[00_00_03]", p, flat - 0.01 * np.arange(len(p)) / 500), cfg)
    assert r["reason"] == "no_load_increase"
    r = X.evaluate_file(_write(tmp_path, "test_Jan-01-2026_[00_00_04]", np.full_like(p, -1.0), load), cfg)
    assert r["reason"] == "nonpositive_dp"


def test_thresholds_come_from_config(tmp_path):
    p, load = _flow(p=20.0)                     # 20 psi rise: below the default 25 psi threshold
    path = _write(tmp_path, "test_Jan-01-2026_[00_00_05]", p, np.full_like(p, 10.0))
    cfg = X.load_config()
    assert X.evaluate_file(path, cfg)["reason"] == "no_flow_event"
    cfg["flow_event"]["pressure_rise_psi"] = 15.0
    assert X.evaluate_file(path, cfg)["reason"] != "no_flow_event"


def test_duplicates_detected(tmp_path):
    p, load = _flow()
    a = _write(tmp_path, "test_Jan-01-2026_[00_00_06]", p, load)
    os.makedirs(tmp_path / "Jan_aggregate")
    b = shutil.copy(a, tmp_path / "Jan_aggregate" / "test_Jan-01-2026_[00_00_06]")
    man = X.build_manifest(str(tmp_path), X.load_config())
    assert (man.status == "duplicate").sum() == 1
    assert "aggregate" in man.loc[man.status == "duplicate", "path"].iloc[0]
