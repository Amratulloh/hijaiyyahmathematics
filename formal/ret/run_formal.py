"""
Run SymbiYosys + Bitwuzla formal verification on production HCPU RTL (after fix)
AND negative control on pre-fix buggy RTL (evidence/ret/before/rtl_before).

Stages temporary copies with identical `ifdef FORMAL observation wires so
production rtl/*.v stays 100% untouched and both fixed and buggy RTL are
checked against the exact same formal properties P1–P10, with ZERO cross-module
hierarchical dotted references (which Yosys -formal treats as undriven wires).

Enforces strict log validation on every SBY run:
- ZERO "implicitly declared" warnings
- ZERO "has no driver" warnings
- Expected PASS / expected FAIL verified programmatically.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
FORMAL_DIR = REPO_ROOT / "formal" / "ret"


def _instrument_execute(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    port_inject = (
        "    output reg  [`XLEN-1:0]        ex_mem_wdata    // Data to write\n"
        "`ifdef FORMAL\n"
        "    , output wire [`RA_PTR_W-1:0]   f_ra_sp\n"
        "    , output wire [`CODE_ADDR_W-1:0] f_ra_top\n"
        "    , output wire                   f_ra_underflow\n"
        "    , output wire                   f_ra_overflow\n"
        "`endif\n"
    )
    assert "    output reg  [`XLEN-1:0]        ex_mem_wdata    // Data to write\n" in text
    text = text.replace(
        "    output reg  [`XLEN-1:0]        ex_mem_wdata    // Data to write\n",
        port_inject,
        1,
    )
    assign_inject = (
        "`ifdef FORMAL\n"
        "    assign f_ra_sp        = ra_sp;\n"
        "    assign f_ra_top       = ra_top;\n"
        "    assign f_ra_underflow = ra_underflow;\n"
        "    assign f_ra_overflow  = ra_overflow;\n"
        "`endif\n"
        "endmodule\n"
    )
    assert text.rstrip().endswith("endmodule")
    idx = text.rfind("endmodule")
    text = text[:idx] + assign_inject
    dst.write_text(text, encoding="utf-8")


def _instrument_top(src: Path, dst: Path) -> None:
    text = src.read_text(encoding="utf-8")
    wire_inject = (
        "    wire [`DATA_ADDR_W-1:0] ex_mem_addr;\n"
        "    wire [`XLEN-1:0] ex_mem_wdata;\n"
        "`ifdef FORMAL\n"
        "    wire [`RA_PTR_W-1:0]    f_ra_sp;\n"
        "    wire [`CODE_ADDR_W-1:0] f_ra_top;\n"
        "    wire                    f_ra_underflow;\n"
        "    wire                    f_ra_overflow;\n"
        "`endif\n"
    )
    target_w = "    wire [`DATA_ADDR_W-1:0] ex_mem_addr;\n    wire [`XLEN-1:0] ex_mem_wdata;\n"
    assert target_w in text
    text = text.replace(target_w, wire_inject, 1)

    port_target = "        .ex_mem_wdata   (ex_mem_wdata)\n"
    port_rep = (
        "        .ex_mem_wdata   (ex_mem_wdata)\n"
        "`ifdef FORMAL\n"
        "        , .f_ra_sp        (f_ra_sp)\n"
        "        , .f_ra_top       (f_ra_top)\n"
        "        , .f_ra_underflow (f_ra_underflow)\n"
        "        , .f_ra_overflow  (f_ra_overflow)\n"
        "`endif\n"
    )
    assert port_target in text
    text = text.replace(port_target, port_rep, 1)

    idx = text.rfind("endmodule")
    text = text[:idx] + '\n`include "hcpu_ret_top_props.vh"\n\nendmodule\n'
    dst.write_text(text, encoding="utf-8")


def _stage_rtl(stage_dir: Path, override_dir: Path | None) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    stage_dir.mkdir(parents=True)
    rtl_dir = REPO_ROOT / "rtl"
    for p in [*rtl_dir.glob("hcpu_*.v"), rtl_dir / "hcpu_pkg.vh"]:
        src = (override_dir / p.name) if (override_dir and (override_dir / p.name).is_file()) else p
        dst = stage_dir / p.name
        if p.name == "hcpu_execute.v":
            _instrument_execute(src, dst)
        elif p.name == "hcpu_top.v":
            _instrument_top(src, dst)
        else:
            shutil.copyfile(src, dst)
    shutil.copyfile(FORMAL_DIR / "hcpu_ret_top_props.vh", stage_dir / "hcpu_ret_top_props.vh")


def _validate_sby_log(log_text: str, name: str, expect: str) -> None:
    for bad in ("implicitly declared", "has no driver"):
        if bad in log_text:
            raise RuntimeError(f"Formal wiring defect in {name}: found '{bad}' in SBY log!")
    expected_marker = f"DONE ({expect.upper()}, rc=0)"
    if expected_marker not in log_text:
        raise RuntimeError(f"Missing expected outcome '{expected_marker}' in {name}!")


def _run_sby(sby_path: Path, workdir: Path, log_path: Path, expect: str) -> int:
    env = os.environ.copy()
    env["PATH"] = r"D:\oss-cad-suite\bin;D:\oss-cad-suite\lib;" + env.get("PATH", "")
    cmd = ["sby", "-f", "-d", str(workdir), str(sby_path)]
    proc = subprocess.run(cmd, cwd=REPO_ROOT, env=env, capture_output=True, text=True)
    full_log = proc.stdout + proc.stderr
    log_path.write_text(full_log, encoding="utf-8")
    tail = "\n".join(full_log.splitlines()[-8:])
    print(f"=== {sby_path.name} (rc={proc.returncode}) ===\n{tail}\n")
    _validate_sby_log(full_log, sby_path.name, expect)
    return proc.returncode


def main() -> int:
    top_srcs = [
        "hcpu_top.v", "hcpu_fetch.v", "hcpu_decode.v", "hcpu_execute.v",
        "hcpu_memory.v", "hcpu_writeback.v", "hcpu_regfile.v", "hcpu_forward.v",
        "hcpu_controller.v", "hcpu_rom.v", "hcpu_guard.v", "hcpu_codex_alu.v",
        "hcpu_hisab.v", "hcpu_uart_tx.v", "hcpu_uart_rx.v", "hcpu_timer.v",
        "hcpu_mmio.v", "hcpu_trap.v", "hcpu_dataram.v", "hcpu_mul.v", "hcpu_sdio.v",
    ]

    # 1. Stage fixed production RTL
    stage_after = REPO_ROOT / "evidence" / "ret" / "after" / "sby_stage"
    _stage_rtl(stage_after, override_dir=None)

    # 2. Stage pre-fix buggy RTL for negative control
    stage_before = REPO_ROOT / "evidence" / "ret" / "before" / "sby_stage"
    _stage_rtl(stage_before, override_dir=REPO_ROOT / "evidence" / "ret" / "before" / "rtl_before")

    def write_top_sby(out_sby: Path, stage: Path, mode: str, depth: int, expect: str) -> None:
        files = "\n".join(
            [str((stage / f).relative_to(REPO_ROOT).as_posix()) for f in [
                "hcpu_pkg.vh", "hcpu_ret_top_props.vh", *top_srcs
            ]]
        )
        content = (
            f"[options]\nmode {mode}\ndepth {depth}\nexpect {expect}\n\n"
            f"[engines]\nsmtbmc bitwuzla\n\n"
            f"[script]\nread_verilog -formal -I. {' '.join(top_srcs)}\n"
            f"prep -top hcpu_top\n\n"
            f"[files]\n{files}\n"
        )
        out_sby.write_text(content, encoding="utf-8")

    sby_bmc = FORMAL_DIR / "ret_top_bmc.sby"
    sby_cov = FORMAL_DIR / "ret_top_cover.sby"
    sby_neg = FORMAL_DIR / "ret_top_neg_control.sby"
    write_top_sby(sby_bmc, stage_after, "bmc", 12, "pass")
    write_top_sby(sby_cov, stage_after, "cover", 12, "pass")
    write_top_sby(sby_neg, stage_before, "bmc", 12, "fail")

    # Copy clean hcpu_ret_inductive.sv (already uses explicit f_ra_* ports, zero dotted refs)
    shutil.copyfile(FORMAL_DIR / "hcpu_ret_inductive.sv", stage_after / "hcpu_ret_inductive.sv")
    sby_ind = FORMAL_DIR / "ret_inductive_prove.sby"
    ind_files = "\n".join(
        str((stage_after / f).relative_to(REPO_ROOT).as_posix())
        for f in [
            "hcpu_ret_inductive.sv",
            "hcpu_pkg.vh",
            "hcpu_decode.v",
            "hcpu_execute.v",
            "hcpu_controller.v",
            "hcpu_mul.v",
        ]
    )
    sby_ind.write_text(
        "[options]\nmode prove\ndepth 8\nexpect pass\n\n"
        "[engines]\nsmtbmc bitwuzla\n\n"
        "[script]\nread_verilog -formal -I. hcpu_ret_inductive.sv hcpu_decode.v hcpu_execute.v hcpu_controller.v hcpu_mul.v\n"
        "prep -top hcpu_ret_inductive\n\n"
        f"[files]\n{ind_files}\n",
        encoding="utf-8",
    )

    rcs = [
        _run_sby(sby_ind, REPO_ROOT / "evidence/ret/after/sby_inductive", REPO_ROOT / "evidence/ret/after/sby_inductive.log", "pass"),
        _run_sby(sby_bmc, REPO_ROOT / "evidence/ret/after/sby_bmc", REPO_ROOT / "evidence/ret/after/sby_bmc.log", "pass"),
        _run_sby(sby_cov, REPO_ROOT / "evidence/ret/after/sby_cover", REPO_ROOT / "evidence/ret/after/sby_cover.log", "pass"),
        _run_sby(sby_neg, REPO_ROOT / "evidence/ret/before/sby_neg_control", REPO_ROOT / "evidence/ret/before/sby_neg_control.log", "fail"),
    ]
    print("SUMMARY RCs (inductive, bmc, cover, neg_control):", rcs)
    return 0 if all(rc == 0 for rc in rcs) else 1


if __name__ == "__main__":
    raise SystemExit(main())
