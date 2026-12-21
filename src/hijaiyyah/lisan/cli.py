"""Command-line interface for the 28-letter Hijaiyyah programming language."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from hijaiyyah.lisan.alphabet import assert_pure_hijaiyyah
from hijaiyyah.lisan.lexer import strip_whitespace, tokenize, whitespace_invariant
from hijaiyyah.lisan.pipeline import compile_hij, evaluate_hij, run_full_chain


def _read_source(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        prog="lisan",
        description="100% 28-Letter Hijaiyyah Programming Language toolchain",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_check = sub.add_parser("check", help="Validate 28-letter purity, syntax & semantics")
    p_check.add_argument("file", type=Path)
    p_check.add_argument("--strict-no-ws", action="store_true")

    p_eval = sub.add_parser("eval", help="Execute in the reference evaluator")
    p_eval.add_argument("file", type=Path)
    p_eval.add_argument("--mode", choices=("hardware", "abstract"), default="hardware")
    p_eval.add_argument("--rx", default="", help="Optional ASCII input string for UART RX")

    p_comp = sub.add_parser("compile", help="Compile to H-ISA assembly (.hasm) or hex words")
    p_comp.add_argument("file", type=Path)
    p_comp.add_argument("--hex", action="store_true")
    p_comp.add_argument("--base", type=int, default=0, choices=(0, 64))

    p_run = sub.add_parser("run", help="Run full chain (Evaluator + HVM + optional RTL/FPGA)")
    p_run.add_argument("file", type=Path)
    p_run.add_argument("--rtl", action="store_true")
    p_run.add_argument("--fpga", action="store_true")
    p_run.add_argument("--port", default="COM7")
    p_run.add_argument("--loader-fs", type=Path, help="Load this image into volatile SRAM")
    p_run.add_argument(
        "--print32", action="store_true",
        help="With --fpga, require RTL parity and the verified PRINT32 SRAM loader",
    )
    p_run.add_argument("--rx", default="")
    p_run.add_argument("--json", action="store_true")

    p_strip = sub.add_parser("strip-ws", help="Emit zero-whitespace canonical 28-letter form")
    p_strip.add_argument("file", type=Path)

    for cmd in (p_eval, p_run):
        cmd.add_argument("--utf8", action="store_true", help="Use UTF-8 for UART text and RX")

    args = parser.parse_args(argv)
    if args.cmd == "run" and args.print32:
        if not args.fpga:
            parser.error("--print32 requires --fpga")
        args.rtl = True
    src = _read_source(args.file)
    sdirs = [args.file.resolve().parent]

    if args.cmd == "strip-ws":
        sys.stdout.write(strip_whitespace(src))
        return 0

    if args.cmd == "check":
        if args.strict_no_ws:
            assert_pure_hijaiyyah(src, allow_whitespace=False)
        else:
            assert_pure_hijaiyyah(src, allow_whitespace=True)
        toks = tokenize(src, strict_no_whitespace=args.strict_no_ws)
        _, info, comp = compile_hij(src, search_dirs=sdirs, strict_no_whitespace=args.strict_no_ws)
        print(
            f"OK: {args.file.name} | tokens={len(toks)-1} | ws_inv={whitespace_invariant(src)} "
            f"| code_words={comp.code_words} | static_ram={comp.static_ram_words} "
            f"| modules={info.loaded_modules}"
        )
        return 0

    if args.cmd == "eval":
        rx = list(args.rx.encode("utf-8")) if args.utf8 else [ord(c) for c in args.rx]
        res = evaluate_hij(src, mode=args.mode, search_dirs=sdirs, rx_input=rx)
        try:
            message = res.uart.decode("utf-8" if args.utf8 else "latin-1")
        except UnicodeDecodeError as exc:
            print(f"Invalid UTF-8 UART output: {exc}", file=sys.stderr)
            return 1
        sys.stdout.write(message)
        return 0

    if args.cmd == "compile":
        _, _, comp = compile_hij(src, search_dirs=sdirs)
        if args.hex:
            words = comp.words_base64 if args.base == 64 else comp.words_base0
            for w in words:
                print(f"{w:08X}")
        else:
            sys.stdout.write(comp.assembly_text)
        return 0

    if args.cmd == "run":
        rx = list(args.rx.encode("utf-8")) if args.utf8 else [ord(c) for c in args.rx]
        out = run_full_chain(
            src,
            search_dirs=sdirs,
            rx_input=rx,
            with_rtl=args.rtl,
            with_fpga=args.fpga,
            fpga_port=args.port,
            loader_bitstream=args.loader_fs,
            use_print32=args.print32,
        )
        if args.utf8:
            for result in (out.evaluator, out.hvm, out.rtl, out.fpga):
                if result is not None:
                    try:
                        result.text = result.text.encode("latin-1").decode("utf-8")
                    except UnicodeDecodeError as exc:
                        print(f"Invalid UTF-8 on {result.engine}: {exc}", file=sys.stderr)
                        return 1
        if args.json:
            payload = {
                "pure_no_ws": out.pure_no_whitespace,
                "ws_invariant": out.ws_invariant,
                "tokens": out.token_count,
                "code_words": out.compiled.code_words,
                "static_ram_words": out.compiled.static_ram_words,
                "hpg1_sha256": out.hpg1_sha256,
                "hpg1_raw_ok": out.hpg1_raw_ok,
                "hpg1_overlay_ok": out.hpg1_overlay_ok,
                "native_opcodes": out.compiled.used_native_opcodes,
                "evaluator": out.evaluator.__dict__,
                "hvm": out.hvm.__dict__,
                "rtl": out.rtl.__dict__ if out.rtl else None,
                "fpga": out.fpga.__dict__ if out.fpga else None,
                "three_way_parity": out.three_way_parity,
                "four_way_parity": out.four_way_parity,
            }
            if args.print32:
                payload["verified_loader_sha256"] = out.verified_loader_sha256
            print(json.dumps(payload, indent=2))
        else:
            print(
                f"tokens={out.token_count} code={out.compiled.code_words}W "
                f"sha={out.hpg1_sha256[:12]}"
            )
            print(f"eval: prints={out.evaluator.prints} text={out.evaluator.text!r}")
            print(f"hvm : prints={out.hvm.prints} text={out.hvm.text!r} cycles={out.hvm.cycles}")
            if out.rtl:
                print(
                    f"rtl : prints={out.rtl.prints} text={out.rtl.text!r} "
                    f"cycles={out.rtl.cycles}"
                )
            if out.fpga:
                print(
                    f"fpga: prints={out.fpga.prints} text={out.fpga.text!r} "
                    f"err={out.fpga.error!r}"
                )
        if args.rtl and not out.three_way_parity:
            print("RTL parity failed or simulation unavailable", file=sys.stderr)
            return 1
        if args.fpga and (
            out.fpga is None
            or not out.fpga.halted
            or out.fpga.uart_hex != out.evaluator.uart_hex
            or (args.print32 and not out.four_way_parity)
        ):
            message = out.fpga.error if out.fpga else ""
            print(message or "FPGA output incomplete or mismatched", file=sys.stderr)
            return 1
        if args.print32 and not args.json:
            print("PRINT32 SRAM | four_way_parity=True")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
