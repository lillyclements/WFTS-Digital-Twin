from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


def tracked_files() -> set[str]:
    """Return paths currently tracked by Git."""
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return {
        line.strip().replace("\\", "/")
        for line in result.stdout.splitlines()
        if line.strip()
    }


class RepositoryHygieneTests(unittest.TestCase):
    def test_gitignore_protects_raw_data_and_virtual_environment(self):
        content = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn(".venv/", content)
        self.assertIn("data/raw/*", content)
        self.assertIn("!data/raw/.gitkeep", content)

    def test_no_raw_archives_are_tracked_by_git(self):
        tracked = tracked_files()

        self.assertFalse(
            any(path.lower().endswith(".zip") for path in tracked),
            "A ZIP archive is being tracked by Git.",
        )

        raw_files = {
            path
            for path in tracked
            if path.startswith("data/raw/")
            and path != "data/raw/.gitkeep"
        }
        self.assertEqual(
            raw_files,
            set(),
            f"Raw WFTS files are being tracked: {sorted(raw_files)}",
        )


if __name__ == "__main__":
    unittest.main()