"""Allow ``python -m hijaiyyah.lisan`` execution."""

from __future__ import annotations

from hijaiyyah.lisan.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
