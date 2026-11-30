"""Deterministic synthetic WFTS data for tests and demonstrations."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


RAW_COLUMNS = [
    "TIME", "PT001", "PT002", "PT101", "PT102", "PT301", "PT302",
    "PT401", "PT402", "PT403", "PT404", "LC401", "LC402", "LC403", "LC404",
]


def make_synthetic_run(sample_period_s: float = 0.1, duration_s: float = 20.0) -> pd.DataFrame:
    """Create a small April-style run with a known flow interval.

    Flow begins at 5 s and ends at 15 s. Total collected load increases at
    0.40 lbm/s during flow, divided evenly among four load cells.
    """
    time_s = np.arange(0.0, duration_s + sample_period_s / 2, sample_period_s)
    flowing = (time_s >= 5.0) & (time_s <= 15.0)
    collected_lbm = 0.40 * np.clip(time_s - 5.0, 0.0, 10.0)

    frame = pd.DataFrame(0.0, index=np.arange(time_s.size), columns=RAW_COLUMNS)
    frame["TIME"] = time_s
    frame["PT302"] = np.where(flowing, 300.0, 325.0)
    frame["PT402"] = np.where(flowing, 100.0, 0.0)
    for channel in ("LC401", "LC402", "LC403", "LC404"):
        frame[channel] = collected_lbm / 4.0
    return frame


def write_synthetic_run(output_path: str | Path) -> Path:
    """Write the deterministic sample run and return its resolved path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    make_synthetic_run().to_csv(path, index=False)
    return path.resolve()

