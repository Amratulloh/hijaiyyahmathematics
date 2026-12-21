"""Rebuild local evidence. No board, private key or network access required."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "formal"
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "hom-gui-en"), str(HERE)]
from hom_en.refinement import DEMO, validate
from literals import verify


def run(*args, timeout=180, negative=False):
    result = subprocess.run(
        args,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        check=False,
        timeout=timeout,
    )
    log = result.stdout + "\n" + result.stderr
    if bool(result.returncode) != negative:
        raise RuntimeError(f"{args[0]} returned {result.returncode}\n{log[-1200:]}")
    return log.strip()


def fingerprint():
    files = [
        "formal/*.lean",
        "formal/*.v",
        "formal/*.ys",
        "formal/*.py",
        "bahasa-hijaiyyah/hasil/formal/Simulation.lean",
        "hom-gui-en/hom_en/refinement.py",
        "src/hijaiyyah/lisan/*.py",
        "src/hijaiyyah/hisa/*.py",
        "rtl/scripts/build_container.py",
        "rtl/hcpu_decode.v",
        "rtl/hcpu_execute.v",
        "rtl/hcpu_mul.v",
        "rtl/hcpu_pkg.vh",
    ]
    return {
        p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for pat in files
        for p in sorted(ROOT.glob(pat))
    }


def prove(lean):
    inputs = fingerprint()
    version = run(lean, "--version")
    if "version 3.51.1" not in version:
        raise RuntimeError("Select Lean 3.51.1 with --lean or HOM_LEAN")
    result = {
        "scope": "PARTIAL / arithmetic PRINT and constrained HCPU stages",
        "lean": version,
        "z3": run("z3", "--version"),
        "yosys": run("yosys", "-V"),
    }
    for path in (
        "bahasa-hijaiyyah/hasil/formal/Simulation.lean",
        "formal/Boundary.lean",
        "formal/Arithmetic.lean",
    ):
        code = (ROOT / path).read_text("utf8")
        if re.search(
            r"\b(sorry|admit|axiom|axioms? +[A-Z])\b", code.replace("#print axioms", "")
        ):
            raise ValueError("Unexpected declaration or placeholder in " + path)
        log = run(lean, "-j1", "-T", "200000", "-s", "65536", path)
        if not log or any(
            line.strip() not in {"no axioms", "propext", "quot.sound"}
            for line in log.splitlines()
        ):
            raise RuntimeError("Unexpected Lean output\n" + log)
        result[path] = sorted(set(log.splitlines()))
        print("LEAN OK   ", path, ", ".join(result[path]), flush=True)
    result["literal"] = verify()
    print(result["literal"], flush=True)
    with tempfile.TemporaryDirectory(prefix="hom-proof-") as tmp:
        d = Path(tmp)
        script = d / "prove.ys"
        net = d / "mapped.v"
        config = (
            (HERE / "prove.ys")
            .read_text("ascii")
            .replace("@NETLIST@", f'"{net.as_posix()}"')
        )
        script.write_text(config, "ascii")
        log = run("yosys", "-Q", "-s", str(script), timeout=420)
        if (
            log.count("SAT proof finished - no model found: SUCCESS!") != 2
            or not net.is_file()
        ):
            raise RuntimeError("Expected both RTL and mapped checks")
        result["sat"] = re.findall(
            r"Solving problem with (\d+ variables and \d+ clauses)", log
        )
        result["mapped_sha256"] = hashlib.sha256(net.read_bytes()).hexdigest()
        print(
            "SAT OK    Decode + execute, then mapped GW2A cells (11 opcodes)",
            flush=True,
        )
        # Force the independent reference for ADD to subtract. The solver must refute it.
        wrong = d / "wrong.v"
        wrong.write_text(
            (HERE / "check.v").read_text("ascii").replace("value=x+y;", "value=x-y;"),
            "ascii",
        )
        control = config.split("design -load orig")[0].replace(
            "formal/check.v", f'"{wrong.as_posix()}"'
        )
        script.write_text(control, "ascii")
        log = run("yosys", "-Q", "-s", str(script), negative=True)
        if "model found: FAIL" not in log and "proof did fail" not in log:
            raise RuntimeError("Counterexample was not confirmed")
        result["wrong_add"] = "refuted"
        print("CONTROL   Wrong ADD reference rejected", flush=True)
    result["demo"] = validate(DEMO, rtl=True)
    print("EXAMPLE   Evaluator, HVM and Icarus RTL agree on", result["demo"]["prints"])
    if inputs != fingerprint():
        raise ValueError("Inputs changed during verification")
    result["inputs"] = inputs
    print(
        "OPEN      Full language, pipeline, loader, routed bitstream and physical FPGA"
    )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--lean", default=os.environ.get("HOM_LEAN", "lean"))
    parser.add_argument(
        "--record",
        action="store_true",
        help="Replace the local run record after success",
    )
    args = parser.parse_args()
    try:
        evidence = prove(args.lean)
        if args.record:
            (HERE / "evidence.json").write_text(
                json.dumps(evidence, indent=2, ensure_ascii=False) + "\n", "utf8"
            )
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        print("INCOMPLETE", exc, file=sys.stderr)
        sys.exit(1)
