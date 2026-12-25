#!/usr/bin/env python3
"""
Phase P2 — Multi-Engine Trace & Observable Output Comparator
=============================================================
Compares observable outputs (stdout/UART bytes, halt status, cycle separation)
across:
  - LISAN Evaluator
  - HVM
  - H-ISA Reference Machine (HISAMachine)
  - RTL Simulation (Icarus Verilog)
  - Physical Tang Nano 20K Board (UART capture)

Strictly separates observable UART output from internal architectural states
that physical UART cannot observe (Rule D.8 & P2).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

CYCLES_RE = re.compile(rb"\r?\n?CYCLES=([0-9A-Fa-f]{8})\r?\n+$")


@dataclass(frozen=True)
class UARTParseResult:
    program_bytes: bytes
    cycles_hex: str | None
    cycles_int: int | None
    raw_len: int


def split_board_uart(raw: bytes) -> UARTParseResult:
    """Split Tang Nano 20K wrapper trailer (`CYCLES=XXXXXXXX`) from program bytes."""
    m = CYCLES_RE.search(raw)
    if not m:
        return UARTParseResult(program_bytes=raw, cycles_hex=None, cycles_int=None, raw_len=len(raw))
    cycles_hex = m.group(1).decode("ascii").upper()
    body = raw[: m.start()]
    # Account for documented 1-byte CYCLES= wrapper shift (\nCYCLES=... vs \r\nCYCLES=...)
    return UARTParseResult(
        program_bytes=body,
        cycles_hex=cycles_hex,
        cycles_int=int(cycles_hex, 16),
        raw_len=len(raw),
    )


def normalize_lines(raw: bytes) -> list[str]:
    text = raw.replace(b"\r\n", b"\n").decode("utf-8", errors="replace")
    return [ln for ln in text.splitlines() if ln != ""]


def compare_observables(
    *,
    program_id: str,
    expected_bytes: bytes,
    engine_outputs: dict[str, bytes],
) -> dict[str, Any]:
    exp_lines = normalize_lines(expected_bytes)
    per_engine: dict[str, Any] = {}
    all_match = True
    for name, raw in engine_outputs.items():
        if name == "physical_board":
            parsed = split_board_uart(raw)
            actual_bytes = parsed.program_bytes
            extra = {"cycles_hex": parsed.cycles_hex, "cycles_int": parsed.cycles_int}
        else:
            actual_bytes = raw
            extra = {}
        exact = actual_bytes == expected_bytes
        lines_match = normalize_lines(actual_bytes) == exp_lines
        per_engine[name] = {
            "exact_bytes_match": exact,
            "normalized_lines_match": lines_match,
            "byte_len": len(actual_bytes),
            "preview": actual_bytes[:80].decode("utf-8", errors="replace"),
            **extra,
        }
        if not lines_match:
            all_match = False
    return {
        "program_id": program_id,
        "expected_len": len(expected_bytes),
        "all_engines_agree": all_match,
        "engines": per_engine,
    }
