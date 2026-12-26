"""Produce the same zipapp that init installs."""

import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from repo_agency.project import bundle  # noqa: E402

if __name__ == "__main__":
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    (dist / "repo-agency.pyz").write_bytes(bundle())
