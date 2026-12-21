"""
HOM — Hijaiyyah Operating Machine (v1.2.0 — English Edition)
============================================================
Interactive HM-28 atlas, LISAN IDE, two-counter experiments and local diagnostics.

Run from repository root:
    python hom-gui-en/launch_hom_en.py
    python hom-gui-en/launch_hom_en.py --view lisan_ide
    python hom-gui-en/launch_hom_en.py --view release
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent

for p in (str(HERE), str(REPO_ROOT / "src")):
    if p not in sys.path:
        sys.path.insert(0, p)

from hom_en.app import HOMAppEN  # noqa: E402


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Launch HOM — Hijaiyyah Operating Machine (English Edition)"
    )
    parser.add_argument(
        "--view",
        default="overview",
        help="Initial workbench view key (overview, lisan_ide, release, audit, ...)",
    )
    startup = parser.add_mutually_exclusive_group()
    startup.add_argument("--guide", action="store_true", help="Open the selected 3D guide")
    startup.add_argument(
        "--tour", action="store_true", help="Start the automatic 3D tour from Overview"
    )
    args = parser.parse_args(argv)
    app = HOMAppEN(initial_view=args.view)
    if args.tour:
        app._root.after_idle(app.lab.tour)
    elif args.guide:
        app._root.after_idle(app.lab.show)
    app.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
