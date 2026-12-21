"""Resolve the local English launcher and shared engine."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in [ROOT / "src", ROOT / "hom-gui-en"]:
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
