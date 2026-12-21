"""Execution outcomes shared by the LISAN and Minsky panels."""

from __future__ import annotations


def outcome(result: dict) -> str:
    if not result.get("ok"):
        return "ERROR"
    if result.get("minsky_meta", {}).get("matches_expected") is False:
        return "MISMATCH"
    if result.get("two_way_parity") is False or result.get("three_way_parity") is False:
        return "MISMATCH"
    for key in ("evaluator", "hvm", "rtl"):
        engine = result.get(key)
        if engine and (not engine.get("halted") or engine.get("error")):
            return "ENGINE ERROR"
    if not result.get("evaluator"):
        return "INCOMPLETE"
    if result.get("mode") == "abstract":
        return "COMPLETE"
    if not result.get("hvm") or result.get("two_way_parity") is not True:
        return "INCOMPLETE"
    comp = result.get("compilation") or {}
    if not (comp.get("hpg1_raw_ok") and comp.get("hpg1_overlay_ok")):
        return "HPG1 FAILED"
    if result.get("rtl_requested") or result.get("rtl") is not None:
        if not result.get("rtl_available"):
            return "RTL SKIPPED"
        if not result.get("rtl") or result.get("three_way_parity") is not True:
            return "INCOMPLETE"
    return "PASS"
