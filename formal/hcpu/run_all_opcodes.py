#!/usr/bin/env python3
"""
Phase P4 — Complete 84-Opcode HCPU Symbolic Formal Verification Runner
======================================================================
Runs SymbiYosys + Bitwuzla over production HCPU RTL (`rtl/hcpu_decode.v`,
`rtl/hcpu_execute.v`, `rtl/hcpu_mul.v`, `rtl/hcpu_rom.v`, `rtl/hcpu_guard.v`,
`rtl/hcpu_hisab.v`) across ALL 5 instruction families covering all 84
RTL-implemented opcodes, PLUS 5 mandatory negative controls (1 per family).

Produces:
  - formal/hcpu/opcode_coverage.json
  - evidence/hcpu/OPCODE_MATRIX.csv
  - evidence/hcpu/OPCODE_VERIFICATION_REPORT.md
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "src"))
from hijaiyyah.hisa.opcodes import RTL_IMPLEMENTED, OpCode  # noqa: E402

OUT_DIR = REPO_ROOT / "evidence" / "hcpu"
COV_PATH = REPO_ROOT / "formal" / "hcpu" / "opcode_coverage.json"

FAMILIES: list[dict[str, Any]] = [
    {
        "id": 0,
        "name": "System_Arithmetic_Bitwise_Shift",
        "opcodes": [
            "NOP", "HALT", "MOV", "MOVI", "ERET", "SYSCALL", "FRD", "FWR",
            "ADD", "ADDI", "SUB", "MUL",
            "AND", "OR", "XOR", "NOT", "SHL", "SHR",
            "ANDI", "ORI", "XORI", "SHLI", "SHRI",
        ],
        "neg_desc": "XOR specification mutated to OR -> MUST FAIL",
    },
    {
        "id": 1,
        "name": "Compare_Branch_ControlFlow",
        "opcodes": ["CMP", "CMPI", "JMP", "JEQ", "JNE", "JGD", "JNGD", "CALL", "RET"],
        "neg_desc": "CMP FLAG_Z polarity inverted -> MUST FAIL",
    },
    {
        "id": 2,
        "name": "Memory_Stack_IO_HaltErr",
        "opcodes": ["LOAD", "STORE", "PUSH", "POP", "PRINT", "EMITS", "HALT_ERR"],
        "neg_desc": "EMITS enable negated -> MUST FAIL",
    },
    {
        "id": 3,
        "name": "Codex_Guard_HISAB",
        "opcodes": [
            "HLOAD", "HCADD", "CGET", "CSET", "CMOV", "CZERO", "CEQ",
            "CRHO", "CU", "CTHETA", "CMOD4", "HNRM2", "HDIST", "HDOT",
            "HPACK", "HCRC", "HGRD",
        ],
        "neg_desc": "CZERO identity mutated to 1 -> MUST FAIL",
    },
    {
        "id": 4,
        "name": "Native_28_Hijaiyyah_Letters",
        "opcodes": [
            "L_ALIF", "L_BA", "L_TA", "L_TSA", "L_JIM", "L_HA", "L_KHA", "L_DAL",
            "L_DZAL", "L_RA", "L_ZAY", "L_SIN", "L_SYIN", "L_SHAD", "L_DHAD",
            "L_THA", "L_ZHA", "L_AIN", "L_GHAIN", "L_FA", "L_QAF", "L_KAF",
            "L_LAM", "L_MIM", "L_NUN", "L_WAW", "L_HAA", "L_YA",
        ],
        "neg_desc": "Letter ROM 1-based offset dropped (+0 instead of +1) -> MUST FAIL",
    },
]


def run_sby_family(fam_id: int, sabotage: int, expect: str) -> dict[str, Any]:
    env = os.environ.copy()
    oss = r"D:\oss-cad-suite\bin;D:\oss-cad-suite\lib"
    if oss not in env.get("PATH", ""):
        env["PATH"] = oss + ";" + env.get("PATH", "")

    srcs = [
        "formal/hcpu/instruction_properties.sv",
        "rtl/hcpu_pkg.vh",
        "rtl/hcpu_decode.v",
        "rtl/hcpu_execute.v",
        "rtl/hcpu_mul.v",
        "rtl/hcpu_rom.v",
        "rtl/hcpu_guard.v",
        "rtl/hcpu_hisab.v",
    ]
    with tempfile.TemporaryDirectory(prefix=f"p4-fam{fam_id}-sab{sabotage}-") as tmp:
        tdir = Path(tmp)
        files_block = "\n".join((REPO_ROOT / s).as_posix() for s in srcs)
        sby_text = (
            f"[options]\nmode bmc\ndepth 5\nexpect {expect}\n\n"
            "[engines]\nsmtbmc bitwuzla\n\n"
            "[script]\n"
            "read_verilog -formal -I. instruction_properties.sv hcpu_decode.v hcpu_execute.v hcpu_mul.v hcpu_rom.v hcpu_guard.v hcpu_hisab.v\n"
            f"chparam -set FAMILY {fam_id} -set SABOTAGE {sabotage} hcpu_opcode_formal\n"
            "prep -top hcpu_opcode_formal\n\n"
            f"[files]\n{files_block}\n"
        )
        sby_file = tdir / f"fam{fam_id}.sby"
        sby_file.write_text(sby_text, encoding="utf-8")
        wdir = tdir / "work"
        proc = subprocess.run(
            ["sby", "-f", "-d", str(wdir), str(sby_file)],
            cwd=tdir,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
            check=False,
        )
        log = proc.stdout + "\n" + proc.stderr
        wired_ok = ("implicitly declared" not in log) and ("has no driver" not in log)
        marker = f"DONE ({expect.upper()}, rc=0)"
        ok = (proc.returncode == 0) and wired_ok and (marker in log)
        return {
            "pass": ok,
            "returncode": proc.returncode,
            "expected": expect.upper(),
            "zero_undriven_warnings": wired_ok,
            "tail": log.splitlines()[-6:] if not ok else log.splitlines()[-2:],
        }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rtl_set = {op.name for op in RTL_IMPLEMENTED}
    covered_set = {name for f in FAMILIES for name in f["opcodes"]}
    assert covered_set == rtl_set, f"Mismatch vs RTL_IMPLEMENTED: diff={rtl_set ^ covered_set}"

    fam_results = []
    for fam in FAMILIES:
        fid = fam["id"]
        print(f"[P4] Family {fid}: {fam['name']} ({len(fam['opcodes'])} opcodes)...", flush=True)
        pos = run_sby_family(fid, sabotage=0, expect="pass")
        neg = run_sby_family(fid, sabotage=1, expect="fail")
        print(f"     proof={'PASS' if pos['pass'] else 'FAIL'} | neg_control={'PASS (refuted)' if neg['pass'] else 'FAIL'}", flush=True)
        fam_results.append({
            "family_id": fid,
            "name": fam["name"],
            "opcode_count": len(fam["opcodes"]),
            "opcodes": fam["opcodes"],
            "proof": pos,
            "negative_control": {"description": fam["neg_desc"], **neg},
        })

    all_enum = sorted(set(OpCode), key=lambda o: int(o))
    fam_by_op = {op_name: fr for fr in fam_results for op_name in fr["opcodes"]}

    matrix_rows = []
    for op in all_enum:
        if op.name in fam_by_op:
            fr = fam_by_op[op.name]
            st = "BOUNDED_PROOF" if (fr["proof"]["pass"] and fr["negative_control"]["pass"]) else "FAILED"
            scope = "2-stage decode+execute symbolic BMC (depth 5, Bitwuzla)"
            if op.name in ("CALL", "RET", "HALT"):
                scope += " + unbounded k-induction (formal/ret/ret_inductive_prove.sby)"
            matrix_rows.append({
                "opcode_hex": f"0x{int(op):02X}",
                "mnemonic": op.name,
                "rtl_implemented": True,
                "family": fr["name"],
                "status": st,
                "proof_scope": scope,
            })
        else:
            matrix_rows.append({
                "opcode_hex": f"0x{int(op):02X}",
                "mnemonic": op.name,
                "rtl_implemented": False,
                "family": "Software_Only_Not_In_RTL",
                "status": "NOT_IN_RTL",
                "proof_scope": "Software-only (HVM / deferred per cosmictera-build/OFF.md)",
            })

    with (OUT_DIR / "OPCODE_MATRIX.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["opcode_hex", "mnemonic", "rtl_implemented", "family", "status", "proof_scope"])
        w.writeheader()
        w.writerows(matrix_rows)

    proved_ops = sum(1 for r in matrix_rows if r["status"] == "BOUNDED_PROOF")
    all_ok = all(fr["proof"]["pass"] and fr["negative_control"]["pass"] for fr in fam_results)

    cov = {
        "schema_version": "1.0",
        "phase": "P4",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "status": "BOUNDED_PROOF" if all_ok else "FAILED",
        "total_enum_opcodes": len(all_enum),
        "rtl_implemented_opcodes": len(rtl_set),
        "rtl_opcodes_symbolically_verified": proved_ops,
        "software_only_opcodes": len(all_enum) - len(rtl_set),
        "families": fam_results,
    }
    COV_PATH.write_text(json.dumps(cov, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "# Phase P4 — Complete HCPU Opcode Formal Verification Report",
        "",
        f"- **Generated (UTC):** `{cov['generated_utc']}`",
        "- **Engine:** SymbiYosys + Bitwuzla over production `rtl/hcpu_decode.v`, `rtl/hcpu_execute.v`, `rtl/hcpu_mul.v`, `rtl/hcpu_rom.v`, `rtl/hcpu_guard.v`, `rtl/hcpu_hisab.v`.",
        f"- **Coverage:** **`{proved_ops}/{len(rtl_set)}` RTL-implemented opcodes symbolically verified** (`{len(all_enum) - len(rtl_set)}` software-only opcodes explicitly separated).",
        "- **Proof Scope (Honest Boundary):** Symbolic single-instruction 2-stage decode+execute BMC (depth 5, all symbolic 32-bit/144-bit operands, supervisor mode, no stall/flush). Unbounded sequential k-induction additionally holds for `CALL`/`RET`/`HALT` in `formal/ret/ret_inductive_prove.sby`. Full 5-stage pipeline retirement induction belongs to Phase P9.",
        "",
        "## Family Summary & Negative Controls",
        "",
        "| Family | Opcodes | Symbolic Proof | Negative Control | Description |",
        "|---|---:|---|---|---|",
    ]
    for fr in fam_results:
        lines.append(
            f"| `{fr['name']}` | {fr['opcode_count']} | **{'PASS' if fr['proof']['pass'] else 'FAIL'}** | **{'PASS (refuted)' if fr['negative_control']['pass'] else 'FAIL'}** | {fr['negative_control']['description']} |"
        )
    lines += ["", "Full per-opcode table: `evidence/hcpu/OPCODE_MATRIX.csv`.", ""]
    (OUT_DIR / "OPCODE_VERIFICATION_REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"[P4] DONE: {proved_ops}/{len(rtl_set)} RTL opcodes verified, all_neg_controls={all_ok}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
