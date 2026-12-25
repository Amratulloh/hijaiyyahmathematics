#!/usr/bin/env python3
"""
Phase P1 — Independent Bitstream Artifact Validator & Negative Controls
=======================================================================
Validates evidence/bitstream/BUILD_MANIFEST.json against live disk artifacts
and runs mandatory negative controls on disposable temporary copies:
  NC-1: 1-bit flip in copied loader_ret_fixed.fs -> MUST FAIL validation
  NC-2: 1-byte mutation in copied program.hex -> MUST FAIL validation
  NC-3: 1-byte mutation in copied hcpu_gowin.cst -> MUST FAIL validation
  NC-4: missing required artifact in manifest copy -> MUST FAIL validation
"""
from __future__ import annotations

import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
MANIFEST_PATH = REPO_ROOT / "evidence" / "bitstream" / "BUILD_MANIFEST.json"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_manifest(manifest: dict[str, Any], root: Path) -> list[str]:
    errors: list[str] = []
    for name, meta in manifest.get("historical_bitstreams", {}).items():
        p = root / meta["path"]
        if not p.is_file():
            errors.append(f"MISSING bitstream {name}: {meta['path']}")
            continue
        got = sha256_file(p)
        if got != meta["expected_sha256"]:
            errors.append(f"BITSTREAM_HASH_MISMATCH {name}: got {got}, expected {meta['expected_sha256']}")
    for rel, info in manifest.get("source_inputs", {}).items():
        p = root / rel
        if not p.is_file():
            errors.append(f"MISSING source input: {rel}")
            continue
        got = sha256_file(p)
        if got != info["sha256"]:
            errors.append(f"SOURCE_HASH_MISMATCH {rel}: got {got}, expected {info['sha256']}")
    return errors


def run_negative_controls(manifest: dict[str, Any]) -> dict[str, bool]:
    """Copy targeted files into a disposable temp tree, mutate 1 byte each, confirm rejection."""
    results: dict[str, bool] = {}

    def make_mini_root(tmp: Path) -> tuple[Path, dict[str, Any]]:
        sub = tmp / "repo"
        mini = {
            "historical_bitstreams": {
                "loader_ret_fixed.fs": dict(manifest["historical_bitstreams"]["loader_ret_fixed.fs"])
            },
            "source_inputs": {
                k: dict(v)
                for k, v in manifest["source_inputs"].items()
                if k in ("evidence/ret/after/fpga_build/program.hex", "rtl/fpga/gowin/hcpu_gowin.cst")
            },
        }
        for rel in (
            mini["historical_bitstreams"]["loader_ret_fixed.fs"]["path"],
            *mini["source_inputs"].keys(),
        ):
            dst = sub / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO_ROOT / rel, dst)
        return sub, mini

    # NC-0 sanity: unmodified mini root must pass
    with tempfile.TemporaryDirectory(prefix="p1-nc0-") as tmp:
        sub, mini = make_mini_root(Path(tmp))
        assert validate_manifest(mini, sub) == [], "Baseline mini-root copy must validate clean!"

    # NC-1: 1-bit flip in bitstream copy
    with tempfile.TemporaryDirectory(prefix="p1-nc1-") as tmp:
        sub, mini = make_mini_root(Path(tmp))
        target = sub / mini["historical_bitstreams"]["loader_ret_fixed.fs"]["path"]
        data = bytearray(target.read_bytes())
        data[len(data) // 2] ^= 0x01
        target.write_bytes(bytes(data))
        errs = validate_manifest(mini, sub)
        results["nc1_bitstream_1bit_flip_rejected"] = any("BITSTREAM_HASH_MISMATCH" in e for e in errs)

    # NC-2: 1-byte mutation in program.hex copy
    with tempfile.TemporaryDirectory(prefix="p1-nc2-") as tmp:
        sub, mini = make_mini_root(Path(tmp))
        target = sub / "evidence/ret/after/fpga_build/program.hex"
        data = bytearray(target.read_bytes())
        data[0] ^= 0x01
        target.write_bytes(bytes(data))
        errs = validate_manifest(mini, sub)
        results["nc2_program_hex_mutation_rejected"] = any("SOURCE_HASH_MISMATCH" in e for e in errs)

    # NC-3: 1-byte mutation in hcpu_gowin.cst copy
    with tempfile.TemporaryDirectory(prefix="p1-nc3-") as tmp:
        sub, mini = make_mini_root(Path(tmp))
        target = sub / "rtl/fpga/gowin/hcpu_gowin.cst"
        target.write_text(target.read_text("utf-8") + "\n// tampered\n", encoding="utf-8")
        errs = validate_manifest(mini, sub)
        results["nc3_cst_constraint_mutation_rejected"] = any("SOURCE_HASH_MISMATCH" in e for e in errs)

    # NC-4: missing required artifact
    with tempfile.TemporaryDirectory(prefix="p1-nc4-") as tmp:
        sub, mini = make_mini_root(Path(tmp))
        (sub / "rtl/fpga/gowin/hcpu_gowin.cst").unlink()
        errs = validate_manifest(mini, sub)
        results["nc4_missing_artifact_rejected"] = any("MISSING source input" in e for e in errs)

    return results


def main() -> int:
    if not MANIFEST_PATH.is_file():
        print(f"ERROR: manifest missing: {MANIFEST_PATH}", file=sys.stderr)
        return 1
    manifest = json.loads(MANIFEST_PATH.read_text("utf-8"))
    errs = validate_manifest(manifest, REPO_ROOT)
    if errs:
        print("ARTIFACT VALIDATION FAILED:")
        for e in errs:
            print("  -", e)
        return 1
    nc = run_negative_controls(manifest)
    print(f"ARTIFACT VALIDATION: PASS ({len(manifest['source_inputs'])} source inputs + {len(manifest['historical_bitstreams'])} historical bitstreams verified)")
    for k, v in nc.items():
        print(f"  NEGATIVE CONTROL {k}: {'PASS (rejected)' if v else 'FAIL'}")
    if not all(nc.values()):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
