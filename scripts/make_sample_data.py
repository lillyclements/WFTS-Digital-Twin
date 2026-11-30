"""Generate the committed synthetic sample dataset."""

from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))

from src.sample_data import write_synthetic_run  # noqa: E402


if __name__ == "__main__":
    target = PROJECT_ROOT / "tests" / "data" / "sample" / "synthetic_april_run.csv"
    print(write_synthetic_run(target))

