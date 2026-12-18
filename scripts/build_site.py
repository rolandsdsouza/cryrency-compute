"""Export the browser-only compute page for local previews or IPFS staging."""

import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ("assets/cr-logo.svg", "assets/compute.js", "assets/compute.css")


def build(parent=ROOT / "dist"):
    parent.mkdir(parents=True, exist_ok=True)
    # A fresh directory avoids mixing earlier exports or local user data into the site.
    site = Path(tempfile.mkdtemp(prefix="cr-compute-", dir=parent))
    (site / "assets").mkdir()
    shutil.copyfile(ROOT / "compute.html", site / "index.html")
    for name in FILES:
        shutil.copyfile(ROOT / name, site / name)
    return site


if __name__ == "__main__":
    print(build())
