"""End-to-end execution and 4-way parity pipeline for the 28-letter language.

Executes the complete verified chain:
    28 Hijaiyyah Letters -> Lexer -> Parser -> AST -> Semantic Analyzer
    -> CellIR -> H-ISA -> HPG1 Container -> HVM -> HCPU RTL -> Tang Nano 20K FPGA
"""

from __future__ import annotations

import hashlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Sequence, Tuple

from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.hisa.machine import HISAMachine
from hijaiyyah.lisan.alphabet import assert_pure_hijaiyyah
from hijaiyyah.lisan.ast_nodes import ProgramAST
from hijaiyyah.lisan.compiler import CompiledLisanProgram, compile_program_to_hisa
from hijaiyyah.lisan.evaluator import EvalResult, LisanEvaluator
from hijaiyyah.lisan.lexer import strip_whitespace, tokenize, whitespace_invariant
from hijaiyyah.lisan.parser import parse_program
from hijaiyyah.lisan.semantic import SemanticInfo, analyze_program

ROOT_DIR = Path(__file__).resolve().parents[3]
SCRIPTS_DIR = ROOT_DIR / "rtl" / "scripts"
TB_DIR = ROOT_DIR / "rtl" / "tb"

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from build_container import (  # type: ignore[import-not-found]  # noqa: E402, I001
    build as build_hpg1_container,
    card_image,
    container_sha256,
    load_check,
    load_check_raw,
)

HPG1_LOAD_ADDR = 0x900
PRINT32_LOADER = ROOT_DIR / "bahasa-hijaiyyah/fpga/hcpu_loader_print32.fs"
PRINT32_LOADER_SHA256 = "087e3023631b3344051222e3eff9e8bbf3c25235b15c835c7c479210a5a5f053"


@dataclass
class EngineOutput:
    """Normalized observable output from one execution engine."""

    engine: str
    halted: bool
    prints: List[int] = field(default_factory=list)
    text: str = ""
    cycles: int = 0
    error: str = ""
    # None means no capture. An empty captured stream has the value "".
    uart_hex: Optional[str] = None
    # Only physical UART captures include the wrapper's CYCLES footer.
    capture_hex: Optional[str] = None


@dataclass
class FullChainResult:
    """Complete auditable result across the full language-to-silicon chain."""

    pure_no_whitespace: bool
    ws_invariant: bool
    token_count: int
    ast: ProgramAST
    semantic: SemanticInfo
    compiled: CompiledLisanProgram
    hpg1_words: List[int]
    hpg1_sha256: str
    hpg1_raw_ok: bool
    hpg1_raw_reason: str
    hpg1_overlay_ok: bool
    hpg1_overlay_reason: str
    evaluator: EngineOutput
    hvm: EngineOutput
    rtl: Optional[EngineOutput] = None
    fpga: Optional[EngineOutput] = None
    verified_loader_sha256: Optional[str] = None

    @property
    def three_way_parity(self) -> bool:
        if self.rtl is None:
            return False
        return (
            self.evaluator.halted
            and self.hvm.halted
            and self.rtl.halted
            and self.evaluator.uart_hex is not None
            and self.evaluator.uart_hex == self.hvm.uart_hex == self.rtl.uart_hex
            and self.evaluator.prints == self.hvm.prints == self.rtl.prints
            and self.evaluator.text == self.hvm.text == self.rtl.text
        )

    @property
    def four_way_parity(self) -> bool:
        if not self.three_way_parity or self.fpga is None:
            return False
        return (
            self.fpga.halted
            and self.evaluator.uart_hex == self.fpga.uart_hex
            and self.evaluator.prints == self.fpga.prints
            and self.evaluator.text == self.fpga.text
        )


def parse_uart_output(raw_text: str) -> Tuple[List[int], str]:
    """Best-effort display for untyped captures. Never use this to verify bytes."""
    prints: list[int] = []
    text_parts: list[str] = []
    for line in raw_text.replace("\r\n", "\n").splitlines(keepends=True):
        stripped = line.strip()
        if stripped and re.fullmatch(r"[0-9]{1,10}", stripped) and line.endswith("\n"):
            prints.append(int(stripped))
        else:
            text_parts.append(line)
    return prints, "".join(text_parts)


def compile_hij(
    source: str,
    *,
    search_dirs: Sequence[Path] = (),
    strict_no_whitespace: bool = False,
) -> Tuple[ProgramAST, SemanticInfo, CompiledLisanProgram]:
    """Parse, semantically check, lower to CellIR, and compile pure Hijaiyyah source."""
    ast = parse_program(source, strict_no_whitespace=strict_no_whitespace)
    info = analyze_program(ast, search_dirs=search_dirs)
    compiled = compile_program_to_hisa(info)
    return ast, info, compiled


def evaluate_hij(
    source: str,
    *,
    mode: str = "hardware",
    search_dirs: Sequence[Path] = (),
    rx_input: Sequence[int] = (),
    max_steps: int = 2_000_000,
) -> EvalResult:
    """Parse, analyze, and evaluate pure Hijaiyyah source in the reference evaluator."""
    ast = parse_program(source)
    info = analyze_program(ast, search_dirs=search_dirs)
    return LisanEvaluator(info, mode=mode, rx_input=rx_input, max_steps=max_steps).run()


def _run_hvm(
    words: Sequence[int],
    *,
    rx_input: Sequence[int] = (),
    max_steps: int = 500_000,
) -> EngineOutput:
    vm = HISAMachine(MASTER_TABLE, hcheck_interval=0)
    vm.load_program(list(words))
    vm.rx_queue = [b & 0xFF for b in rx_input]
    wire = bytearray()
    for _ in range(max_steps):
        # PRINT and EMITS are separate H-ISA instructions. Observe the two
        # independent VM buffers after each step to retain their interleaving.
        numbers, chars = len(vm.output), len(vm.chars)
        step = vm.step()
        if len(vm.output) > numbers:
            wire.extend(f"{vm.output[-1]}\n".encode("ascii"))
        if len(vm.chars) > chars:
            wire.extend(vm.chars[chars:])
        if step is None:
            break
    return EngineOutput(
        engine="HVM",
        halted=vm._halted,
        prints=list(vm.output),
        text=bytes(vm.chars).decode("latin-1"),
        cycles=vm.cycle,
        uart_hex=wire.hex(),
    )


_RTL_SIM_CACHE: Optional[Path] = None


def _get_rtl_sim() -> Optional[Path]:
    global _RTL_SIM_CACHE
    if shutil.which("iverilog") is None or shutil.which("vvp") is None:
        return None
    out_dir = Path(tempfile.gettempdir()) / "hijaiyyah_lisan_rtl_sim"
    out_dir.mkdir(parents=True, exist_ok=True)
    vvp_path = out_dir / "tb_parity_lisan.vvp"
    rtl_files = [
        TB_DIR / "tb_parity.v",
        *sorted((ROOT_DIR / "rtl").glob("*.v")),
        *sorted((ROOT_DIR / "rtl").glob("*.vh")),
    ]
    newest = max(p.stat().st_mtime for p in rtl_files if p.is_file())
    if (
        _RTL_SIM_CACHE is not None
        and _RTL_SIM_CACHE.is_file()
        and _RTL_SIM_CACHE.stat().st_mtime >= newest
    ):
        return _RTL_SIM_CACHE
    if not vvp_path.is_file() or vvp_path.stat().st_mtime < newest:
        sources = [
            str(TB_DIR / "tb_parity.v"),
            *sorted(str(p) for p in (ROOT_DIR / "rtl").glob("*.v")),
        ]
        proc = subprocess.run(
            ["iverilog", "-g2012", "-I", str(ROOT_DIR / "rtl"), "-o", str(vvp_path), *sources],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            return None
    _RTL_SIM_CACHE = vvp_path
    return vvp_path


def _align_capture(output: Optional[EngineOutput], reference: EvalResult) -> None:
    r"""Interpret PRINT boundaries only after byte-for-byte verification.

    An unframed wire cannot distinguish PRINT 7 from EMITS "7\n". Use
    evaluator offsets to slice the *observed* stream, retaining its raw hex.
    """
    if output is None or output.uart_hex is None:
        return
    data = bytes.fromhex(output.uart_hex)
    if data != reference.uart:
        return
    chars = bytearray()
    values = []
    offset = 0
    for start, end in reference.print_spans:
        chars.extend(data[offset:start])
        values.append(int(data[start:end]))
        offset = end
    chars.extend(data[offset:])
    output.prints = values
    output.text = chars.decode("latin-1")


def _capture(engine: str, data: bytes, halted: bool, cycles: int, error: str = "") -> EngineOutput:
    prints, text = parse_uart_output(data.decode("latin-1"))
    return EngineOutput(engine, halted, prints, text, cycles, error, data.hex())


# The Gowin wrapper specifies CR LF ... CR LF. Archived parity-board
# captures start at LF and end with an extra LF. Both frames are 19 bytes.
_CYCLES = re.compile(rb"\r\nCYCLES=([0-9A-Fa-f]{8})\r\n|\nCYCLES=([0-9A-Fa-f]{8})\r\n\n")


def _decode_fpga_capture(data: bytes) -> EngineOutput:
    marker = _CYCLES.fullmatch(data[-19:])
    if marker is None:
        result = _capture("FPGA", data, False, 0, "Missing or incomplete CYCLES footer")
    else:
        result = _capture("FPGA", data[:-19], True, int(marker[1] or marker[2], 16))
    result.capture_hex = data.hex()
    return result


def run_rtl(
    words: Sequence[int],
    *,
    max_cycles: int = 200_000,
    expected_prints: Optional[Sequence[int]] = None,
    expected_text: Optional[str] = None,
) -> Optional[EngineOutput]:
    sim = _get_rtl_sim()
    if sim is None:
        return None
    with tempfile.NamedTemporaryFile("w", suffix=".hex", delete=False) as fh:
        fh.write("".join(f"{w & 0xFFFFFFFF:08X}\n" for w in words))
        hex_path = fh.name
    try:
        proc = subprocess.run(
            ["vvp", str(sim), f"+PROGRAM={hex_path}", f"+CYCLES={max_cycles}", "+TRACE"],
            capture_output=True,
            text=True,
            timeout=120,
        )
    finally:
        Path(hex_path).unlink(missing_ok=True)

    tx_bytes = bytearray()
    cycles = 0
    halted = False
    for line in proc.stdout.splitlines():
        s = line.strip()
        if s.startswith("T ") and " TX " in s:
            tx_bytes.append(int(s.split()[-1], 16))
        elif m := re.fullmatch(r"CYCLES=(\d+)", s):
            cycles = int(m.group(1))
        elif m := re.fullmatch(r"HALTED=(\d+)", s):
            halted = m.group(1) == "1"

    if proc.returncode:
        return _capture("RTL", bytes(tx_bytes), False, cycles, proc.stderr[:400])
    output = _capture("RTL", bytes(tx_bytes), halted, cycles)
    # Preserve the standalone text-only display hint. Mixed streams need
    # event boundaries from run_full_chain; no hint can override raw bytes.
    if expected_prints is not None and not expected_prints and expected_text:
        output.prints = []
        output.text = tx_bytes.decode("latin-1")
    return output


def run_rtl_with_rx(
    words: Sequence[int],
    rx_bytes: Sequence[int],
    *,
    max_cycles: int = 200_000,
) -> Optional[EngineOutput]:
    """Run RTL simulation injecting real serial RX bytes into ``hcpu_gowin_top`` UART."""
    if shutil.which("iverilog") is None or shutil.which("vvp") is None:
        return None
    rtl_dir = ROOT_DIR / "rtl"
    gowin_dir = rtl_dir / "fpga" / "gowin"
    with tempfile.TemporaryDirectory(prefix="lisan_uart_rtl_") as td:
        tmp = Path(td)
        hex_file = tmp / "prog.hex"
        hex_file.write_text("".join(f"{w & 0xFFFFFFFF:08X}\n" for w in words), encoding="ascii")
        # Build RX stimulus: send rx_bytes at 115200 baud (27MHz -> 234 clocks/bit)
        rx_stmts = []
        for b in rx_bytes:
            rx_stmts.append(f"        send_byte(8'h{b & 0xFF:02X});")
        tb_src = f"""`timescale 1ns / 1ps
module tb_lisan_uart;
    reg clk = 0;
    always #18.5 clk = ~clk;
    reg rst_n = 0;
    reg rx = 1;
    wire tx;
    wire [5:0] led;
    hcpu_gowin_top #(
        .USE_PLL(0), .USE_DSP(0), .BAUD(115200), .PROGRAM_HEX("{hex_file.as_posix()}")
    ) u_dut (
        .clk_27m(clk), .btn_rst_n(rst_n), .uart_rxd(rx), .uart_txd(tx), .led(led),
        .sd_clk(), .sd_cmd(), .sd_dat()
    );
    localparam integer BIT_CLKS = 27_000_000 / 115_200;
    task send_byte(input [7:0] b);
        integer k;
        begin
            rx = 0;
            repeat (BIT_CLKS) @(posedge clk);
            for (k = 0; k < 8; k = k + 1) begin
                rx = b[k];
                repeat (BIT_CLKS) @(posedge clk);
            end
            rx = 1;
            repeat (BIT_CLKS * 2) @(posedge clk);
        end
    endtask
    integer cyc;
    always @(posedge clk) if (rst_n && u_dut.u_core.u_hcpu.uart_start)
        $display("TX %02X", u_dut.u_core.u_hcpu.uart_data);
    initial begin
        rst_n = 0;
        repeat (10) @(posedge clk);
        rst_n = 1;
        repeat (200) @(posedge clk);
{chr(10).join(rx_stmts)}
        cyc = 0;
        while (!u_dut.u_core.u_hcpu.halted && cyc < {max_cycles}) begin
            @(posedge clk);
            cyc = cyc + 1;
        end
        repeat (5000) @(posedge clk);
        $display("HALTED=%0d", u_dut.u_core.u_hcpu.halted ? 1 : 0);
        $display("CYCLES=%0d", cyc);
        $finish(0);
    end
endmodule
"""
        tb_file = tmp / "tb_lisan_uart.v"
        tb_file.write_text(tb_src, encoding="utf-8")
        vvp = tmp / "tb.vvp"
        sources = [
            str(tb_file),
            str(gowin_dir / "hcpu_gowin_top.v"),
            *sorted(str(p) for p in rtl_dir.glob("hcpu_*.v")),
        ]
        comp = subprocess.run(
            ["iverilog", "-g2012", "-I", str(rtl_dir), "-o", str(vvp), *sources],
            capture_output=True, text=True, timeout=120,
        )
        if comp.returncode != 0:
            return EngineOutput(engine="RTL_UART", halted=False, error=comp.stderr[:400])
        run = subprocess.run(["vvp", str(vvp)], capture_output=True, text=True, timeout=180)
        tx = bytearray()
        halted = False
        cycles = 0
        for line in run.stdout.splitlines():
            s = line.strip()
            if s.startswith("TX "):
                tx.append(int(s.split()[1], 16))
            elif m := re.fullmatch(r"HALTED=(\d+)", s):
                halted = m.group(1) == "1"
            elif m := re.fullmatch(r"CYCLES=(\d+)", s):
                cycles = int(m.group(1))
        if run.returncode:
            return _capture("RTL_UART", bytes(tx), False, cycles, run.stderr[:400])
        return _capture("RTL_UART", bytes(tx), halted, cycles)


def run_fpga_tang_nano(
    words_base64: Sequence[int],
    *,
    port: str = "COM7",
    baud: int = 115200,
    loader_bitstream: Optional[Path] = None,
    rx_input: Sequence[int] = (),
    timeout_s: float = 3.0,
    flash_before_send: bool = True,
) -> EngineOutput:
    """Optionally load SRAM, then stream words assembled for address 64."""
    if not 0 < len(words_base64) <= 4096 - 64:
        return EngineOutput("FPGA", False, error="Expected 1 to 4032 loader words")
    try:
        import serial  # type: ignore[import-untyped]
    except ImportError:
        return EngineOutput(engine="FPGA", halted=False, error="pyserial not installed")

    if flash_before_send and loader_bitstream is not None:
        if not loader_bitstream.is_file():
            return EngineOutput(
                engine="FPGA", halted=False, error=f"Missing bitstream {loader_bitstream}"
            )
        try:
            flash = subprocess.run(
                ["openFPGALoader", "-b", "tangnano20k", "-m", str(loader_bitstream.resolve())],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=60,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            return EngineOutput("FPGA", False, error=f"openFPGALoader failed: {exc}")
        if flash.returncode != 0:
            return EngineOutput(
                engine="FPGA",
                halted=False,
                error=f"openFPGALoader failed: {(flash.stderr or flash.stdout)[-300:]}",
            )
        time.sleep(0.25)

    payload = bytearray(struct.pack(">I", len(words_base64)))
    for w in words_base64:
        payload += struct.pack(">I", w & 0xFFFFFFFF)

    try:
        with serial.Serial(port, baud, timeout=0.25, write_timeout=2) as link:
            link.reset_input_buffer()
            # Send program in small chunks so the 1-byte UART RX register never overruns
            chunk_sz = 16
            for i in range(0, len(payload), chunk_sz):
                chunk = payload[i : i + chunk_sz]
                if link.write(chunk) != len(chunk):
                    raise OSError("Incomplete program write")
                link.flush()
                time.sleep(0.003)
            if rx_input:
                time.sleep(0.05)
                for b in rx_input:
                    if link.write(bytes([b & 0xFF])) != 1:
                        raise OSError("Incomplete RX write")
                    link.flush()
                    time.sleep(0.005)
            deadline = time.monotonic() + timeout_s
            received = bytearray()
            while time.monotonic() < deadline:
                data = link.read(512)
                if data:
                    received.extend(data)
                elif _CYCLES.fullmatch(received[-19:]):
                    break
    except Exception as exc:
        return EngineOutput(engine="FPGA", halted=False, error=str(exc))

    return _decode_fpga_capture(bytes(received))


def build_hpg1_for_program(
    compiled: CompiledLisanProgram,
) -> Tuple[List[int], str, bool, str, bool, str]:
    """Package compiled H-ISA assembly into an HPG1 container and verify checksum/4-B'."""
    asm_text = compiled.assembly_text
    container = build_hpg1_container(asm_text, ROOT_DIR, HPG1_LOAD_ADDR)
    sha = container_sha256(container)
    sectors = card_image(container)
    raw_ok, raw_reason = load_check_raw(sectors)
    ov_ok, ov_reason = load_check(sectors, overlay=True)
    return container, sha, raw_ok, raw_reason, ov_ok, ov_reason


def run_full_chain(
    source: str,
    *,
    search_dirs: Sequence[Path] = (),
    rx_input: Sequence[int] = (),
    with_rtl: bool = True,
    with_fpga: bool = False,
    fpga_port: str = "COM7",
    loader_bitstream: Optional[Path] = None,
    use_print32: bool = False,
    max_cycles: int = 200_000,
    max_hvm_steps: int = 500_000,
    strict_no_whitespace: bool = False,
) -> FullChainResult:
    """Execute a pure 28-letter program through every available stage of the stack."""
    if use_print32 and not (with_rtl and with_fpga):
        raise ValueError("PRINT32 requires both RTL and FPGA execution")
    pure_no_ws = True
    try:
        assert_pure_hijaiyyah(source, allow_whitespace=False)
    except Exception:
        pure_no_ws = False

    ws_inv = whitespace_invariant(source)
    toks = tokenize(source, strict_no_whitespace=strict_no_whitespace)
    ast, info, compiled = compile_hij(
        source,
        search_dirs=search_dirs,
        strict_no_whitespace=strict_no_whitespace,
    )

    hpg1, sha, raw_ok, raw_reason, ov_ok, ov_reason = build_hpg1_for_program(compiled)

    eval_res = LisanEvaluator(info, mode="hardware", rx_input=rx_input).run()
    eval_out = EngineOutput(
        engine="Evaluator",
        halted=eval_res.halted,
        prints=list(eval_res.prints),
        text=eval_res.text,
        cycles=eval_res.steps,
        uart_hex=eval_res.uart.hex(),
    )

    hvm_out = _run_hvm(compiled.words_base0, rx_input=rx_input, max_steps=max_hvm_steps)

    rtl_out: Optional[EngineOutput] = None
    if with_rtl:
        if rx_input:
            rtl_out = run_rtl_with_rx(compiled.words_base0, rx_input, max_cycles=max_cycles)
        else:
            rtl_out = run_rtl(
                compiled.words_base0,
                max_cycles=max_cycles,
                expected_prints=eval_out.prints,
                expected_text=eval_out.text,
            )

    _align_capture(rtl_out, eval_res)
    result = FullChainResult(
        pure_no_whitespace=pure_no_ws,
        ws_invariant=ws_inv,
        token_count=len(toks) - 1,  # exclude EOF
        ast=ast,
        semantic=info,
        compiled=compiled,
        hpg1_words=hpg1,
        hpg1_sha256=sha,
        hpg1_raw_ok=raw_ok,
        hpg1_raw_reason=raw_reason,
        hpg1_overlay_ok=ov_ok,
        hpg1_overlay_reason=ov_reason,
        evaluator=eval_out,
        hvm=hvm_out,
        rtl=rtl_out,
    )
    if use_print32:
        if not (result.three_way_parity and raw_ok and ov_ok):
            result.fpga = EngineOutput("FPGA", False, error="PRINT32 skipped: RTL or HPG1 failed")
            return result
        loader_bitstream = loader_bitstream or PRINT32_LOADER
        try:
            with loader_bitstream.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
        except OSError as exc:
            result.fpga = EngineOutput("FPGA", False, error=f"Cannot open PRINT32 loader: {exc}")
            return result
        if digest != PRINT32_LOADER_SHA256:
            result.fpga = EngineOutput("FPGA", False, error=f"Unexpected PRINT32 SHA-256: {digest}")
            return result
        result.verified_loader_sha256 = digest
    if with_fpga:
        result.fpga = run_fpga_tang_nano(
            compiled.words_base64,
            port=fpga_port,
            loader_bitstream=loader_bitstream,
            rx_input=rx_input,
        )
        _align_capture(result.fpga, eval_res)
    return result


def strip_source_file(path: Path) -> str:
    """Read a ``.hij`` file and return its strictly whitespace-free 28-letter form."""
    return strip_whitespace(path.read_text(encoding="utf-8"))
