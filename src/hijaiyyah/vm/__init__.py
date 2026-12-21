"""
HVM — Hybit Virtual Machine
=============================
Facade module: execute .hbc bytecode

5 components (Bab III §3.30):
  1. Loader      — parse .hbc, verify header and CRC
  2. Interpreter — fetch-decode-execute loop
  3. Hybit Engine — native ops (HCADD, HPROJ, etc.)
  4. Guard System — G1–G4, T1–T2 per-operation
  5. HCHECK      — periodic runtime integrity

Re-exports from hisa/machine.py + hisa/hcheck.py + core/guards.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

from hijaiyyah.assembler import HBC_HEADER_SIZE, HBC_MAGIC_INT, HBCHeader

# hisa.hcheck exports HCHECK, not HCheck, and its scan() takes raw v18
# vectors where this class works in HybitRegister objects. The delegation
# below asked for a .check() method that HCHECK does not have, so it could
# never have fired even with the name spelled correctly. The implementation
# in this file is the one that runs.
# core.guards exports guard_check, full_guard_check and guard_detail — there
# has never been a check_guards or a GuardResult. The guarded import failed
# silently, so GuardSystem fell back to its own copy of G1-G4 and T1-T2.
from hijaiyyah.core.guards import compute_U, full_guard_check
from hijaiyyah.core.master_table import MASTER_TABLE

# ── Re-export existing implementations ────────────────────────
# First-party and always importable — the try/except that used to wrap this
# guarded against nothing, and assigning None to a class name is what mypy
# was objecting to. tests/test_integrity/test_no_dead_delegation.py keeps
# every remaining guarded import honest.
from hijaiyyah.hisa.machine import HISAMachine as _Machine
from hijaiyyah.hisa.opcodes import InstructionWord, OpCode

# ── Register & flags ──────────────────────────────────────────

NUM_REGISTERS = 16
HYBIT_DIM = 18
STACK_MAX = 1024


class ExitCode(IntEnum):
    SUCCESS = 0
    GUARD_FAIL = 1
    IDENTITY_FAIL = 2
    CORRUPTION = 3
    RUNTIME_ERROR = 255


@dataclass
class HybitRegister:
    """One HVM register — holds a full 18D hybit vector."""
    value: List[int] = field(default_factory=lambda: [0] * HYBIT_DIM)
    has_hybit: bool = False

    def load(self, v18: List[int]):
        if len(v18) != HYBIT_DIM:
            raise ValueError(f"Expected {HYBIT_DIM}D, got {len(v18)}D")
        self.value = list(v18)
        self.has_hybit = True

    def clear(self):
        self.value = [0] * HYBIT_DIM
        self.has_hybit = False


@dataclass
class VMFlags:
    """HVM comparison/status flags."""
    zero: bool = False
    equal: bool = False
    guard_pass: bool = True
    guard_fail_id: str = ""
    guard_strict: bool = False


# ── Guard System ──────────────────────────────────────────────

@dataclass
class GuardStatus:
    passed: bool = True
    failed_guards: List[str] = field(default_factory=list)

    @property
    def failed(self) -> bool:
        return not self.passed


class GuardSystem:
    """
    Per-operation guard validation: G1–G4, T1–T2.
    O(1) per check — from Bab III §3.4.
    """

    def check(self, v18: List[int]) -> GuardStatus:
        """
        Validate a single hybit vector.

        Delegates to core.guards.full_guard_check, which is the definition the
        RTL, the JavaScript engine and the language all diff against. This
        class used to carry its own transcription of G1-G4 and T1-T2 because
        the import above was reaching for a name that does not exist.
        """
        if len(v18) < HYBIT_DIM:
            return GuardStatus(False, ["DIMENSION"])

        results = full_guard_check(v18)
        return GuardStatus(
            passed=results["all_pass"],
            failed_guards=[
                name
                for name in ("G1", "G2", "G3", "G4", "T1", "T2")
                if not results[name]
            ],
        )


# ── HCHECK — Runtime Integrity Monitor ───────────────────────

@dataclass
class HCheckResult:
    passed: bool = True
    failures: List[str] = field(default_factory=list)


class HCheck:
    """
    Runtime integrity monitor — periodic state scan.
    Different from Guard: Guard = per-operation, HCHECK = periodic.
    Bab III §3.31.
    """

    def __init__(self):
        self._guard = GuardSystem()

    def scan(self, registers: List[HybitRegister],
             stack: Optional[List] = None) -> HCheckResult:
        """Scan all registers and stack for corruption."""
        failures = []
        for i, reg in enumerate(registers):
            if reg.has_hybit:
                status = self._guard.check(reg.value)
                if not status.passed:
                    failures.append(
                        f"R{i}: {status.failed_guards}"
                    )

        if stack:
            for i, entry in enumerate(stack):
                if isinstance(entry, list) and len(entry) == HYBIT_DIM:
                    status = self._guard.check(entry)
                    if not status.passed:
                        failures.append(
                            f"Stack[{i}]: {status.failed_guards}"
                        )

        return HCheckResult(
            passed=len(failures) == 0,
            failures=failures,
        )


# ── Hybit Engine ──────────────────────────────────────────────

class HybitEngine:
    """Native hybit operations: HCADD, HPROJ, HDCMP, etc."""

    def __init__(self, guard: GuardSystem):
        self.guard = guard

    def cadd(self, a: List[int], b: List[int]) -> List[int]:
        """HCADD: component-wise addition."""
        return [a[i] + b[i] for i in range(HYBIT_DIM)]

    def proj(self, v: List[int], layer: str) -> Any:
        """HPROJ: project to subspace Θ/N/K/Q."""
        mapping = {
            "THETA": (0, 1),
            "N": (1, 4),
            "K": (4, 9),
            "Q": (9, 14),
        }
        if layer.upper() not in mapping:
            raise ValueError(f"Unknown layer: {layer}")
        lo, hi = mapping[layer.upper()]
        return v[lo:hi]

    def decompose(self, v: List[int]) -> Tuple[int, int]:
        """HDCMP: decompose into (U, ρ)."""
        theta = v[0]
        U = compute_U(v)
        rho = theta - U
        return U, rho

    def norm2(self, v: List[int]) -> int:
        """HNRM2: squared norm of v₁₄."""
        return sum(x * x for x in v[:14])

    def dist(self, a: List[int], b: List[int]) -> float:
        """HDIST: Euclidean distance."""
        return float(sum((a[i] - b[i]) ** 2 for i in range(14)) ** 0.5)


# ── Static Control-Flow Verifier (4-B′) ──────────────────────

_ABSOLUTE_JUMP_OPS: frozenset[OpCode] = frozenset({
    OpCode.JMP,
    OpCode.CALL,
    OpCode.JGP,
    OpCode.JGF,
    OpCode.JNP,
})
_CONDITIONAL_ABSOLUTE_OPS: frozenset[OpCode] = frozenset({
    OpCode.JGP,
    OpCode.JGF,
    OpCode.JNP,
})
_RELATIVE_BRANCH_OPS: frozenset[OpCode] = frozenset({
    OpCode.JEQ,
    OpCode.JNE,
    OpCode.JGD,
    OpCode.JNGD,
})
_TERMINATING_OPS: frozenset[OpCode] = frozenset({
    OpCode.HALT,
    OpCode.HALT_ERR,
    OpCode.RET,
    OpCode.ERET,
})


def _sext12(imm: int) -> int:
    """Sign-extend a 12-bit immediate field (matching HISAMachine._sext12)."""
    return imm - 0x1000 if imm & 0x800 else imm


@dataclass(frozen=True)
class ControlFlowReport:
    """Structured result of static H-ISA control-flow verification (4-B′)."""

    valid: bool
    words: int
    entry_word: Optional[int] = None
    first_bad: Optional[int] = None
    reason: str = ""


def verify_control_flow(
    words: Sequence[int],
    entry_point: int = 0,
    *,
    base: int = 0,
) -> ControlFlowReport:
    """Verify static control-flow safety of an H-ISA instruction stream.

    Checks:
      1. The code section is non-empty and ``entry_point`` resolves to a valid
         instruction word in ``[base, base + len(words))``.
      2. Every branch, jump, and call instruction across the program names an
         in-bounds target word (absolute ``imm`` for ``JMP``, ``CALL``,
         ``JGP``, ``JGF``, ``JNP``; PC-relative ``own_pc + _sext12(imm)`` for
         ``JEQ``, ``JNE``, ``JGD``, ``JNGD``), and every ``CALL`` has a valid
         continuation word at ``own_pc + 1``.
      3. Starting from ``entry_point``, no reachable control-flow path (walking
         both legs of conditional branches and both the target and continuation
         of ``CALL``) can fall through past the end of the program without
         reaching a valid terminator (``HALT``, ``HALT_ERR``, ``RET``,
         ``ERET``) or an intentional loop.
    """
    n = len(words)
    if n == 0:
        return ControlFlowReport(
            valid=False,
            words=0,
            entry_word=None,
            first_bad=0,
            reason="code section is empty (0 instruction words)",
        )

    lo, hi = base, base + n
    entry_word = entry_point - base
    if not (0 <= entry_word < n):
        return ControlFlowReport(
            valid=False,
            words=n,
            entry_word=entry_word,
            first_bad=entry_word,
            reason=(
                f"entry_point {entry_point} (word {entry_word}) is outside "
                f"program bounds [{lo}, {hi})"
            ),
        )

    for idx, raw in enumerate(words):
        own_pc = base + idx
        iw = InstructionWord(raw)
        try:
            op = OpCode(iw.opcode)
        except ValueError:
            return ControlFlowReport(
                valid=False,
                words=n,
                entry_word=entry_word,
                first_bad=idx,
                reason=(
                    f"word {idx} (pc {own_pc}) holds undefined opcode "
                    f"{iw.opcode:#04x}"
                ),
            )

        if op in _ABSOLUTE_JUMP_OPS:
            target_addr = iw.imm
            target_word = target_addr - base
            if not (0 <= target_word < n):
                return ControlFlowReport(
                    valid=False,
                    words=n,
                    entry_word=entry_word,
                    first_bad=idx,
                    reason=(
                        f"word {idx} (pc {own_pc}): {op.name} target "
                        f"{target_addr} (word {target_word}) is "
                        f"outside program bounds [{lo}, {hi})"
                    ),
                )
            if op == OpCode.CALL:
                return_word = idx + 1
                return_addr = own_pc + 1
                if not (0 <= return_word < n):
                    return ControlFlowReport(
                        valid=False,
                        words=n,
                        entry_word=entry_word,
                        first_bad=idx,
                        reason=(
                            f"word {idx} (pc {own_pc}): CALL return address "
                            f"{return_addr} (word {return_word}) is outside "
                            f"program bounds [{lo}, {hi})"
                        ),
                    )
        elif op in _RELATIVE_BRANCH_OPS:
            offset = _sext12(iw.imm)
            target_addr = own_pc + offset
            target_word = idx + offset
            if not (0 <= target_word < n):
                return ControlFlowReport(
                    valid=False,
                    words=n,
                    entry_word=entry_word,
                    first_bad=idx,
                    reason=(
                        f"word {idx} (pc {own_pc}): {op.name} relative offset "
                        f"{offset:+d} targets {target_addr} (word "
                        f"{target_word}), outside program bounds [{lo}, {hi})"
                    ),
                )

    visited: set[int] = set()
    worklist: List[int] = [entry_word]
    while worklist:
        idx = worklist.pop(0)
        if idx in visited:
            continue
        visited.add(idx)

        own_pc = base + idx
        iw = InstructionWord(words[idx])
        op = OpCode(iw.opcode)

        if op in _TERMINATING_OPS:
            continue

        if op == OpCode.JMP:
            successors = [iw.imm - base]
        elif op in _CONDITIONAL_ABSOLUTE_OPS:
            successors = [iw.imm - base, idx + 1]
        elif op in _RELATIVE_BRANCH_OPS:
            successors = [idx + _sext12(iw.imm), idx + 1]
        elif op == OpCode.CALL:
            successors = [iw.imm - base, idx + 1]
        else:
            successors = [idx + 1]

        for succ in successors:
            if not (0 <= succ < n):
                return ControlFlowReport(
                    valid=False,
                    words=n,
                    entry_word=entry_word,
                    first_bad=idx,
                    reason=(
                        f"word {idx} (pc {own_pc}): {op.name} falls through "
                        f"to {base + succ} (word {succ}) past program bounds "
                        f"[{lo}, {hi}) without a valid terminator"
                    ),
                )
            if succ not in visited:
                worklist.append(succ)

    return ControlFlowReport(
        valid=True,
        words=n,
        entry_word=entry_word,
    )


# ── HVM — Main Virtual Machine ───────────────────────────────

class HVM:
    """
    Hybit Virtual Machine — executes .hbc bytecode.

    5 components:
      Loader, Interpreter, HybitEngine, GuardSystem, HCheck

    Bab III §3.30.
    """

    VERSION = "1.0.0"

    def __init__(
        self,
        har_path: Optional[str] = None,
        *,
        hardware_mode: bool = False,
    ):
        self.hardware_mode = bool(hardware_mode)
        self.registers = [HybitRegister() for _ in range(NUM_REGISTERS)]
        self.hreg_ovf: List[bool] = [False] * NUM_REGISTERS
        self.stack: List[Any] = []
        self.flags = VMFlags()
        self.guard = GuardSystem()
        self.hcheck = HCheck()
        self.engine = HybitEngine(self.guard)
        self.pc = 0
        self.running = False
        self.exit_code = ExitCode.SUCCESS
        self._machine = self._try_init_machine()

    # ── Component 1: Loader ─────────────────────────────────────

    def load_bytecode(
        self, data: bytes, *, byteorder: Optional[str] = None
    ) -> HBCHeader:
        """Parse a .hbc image, verify it, and hand the code to the interpreter.

        The loader Bab III §IIIH.3.1.1 names, and the one that was missing.
        The assembler had been writing .hbc files with a correct HBYT header
        and a real instruction stream since the dialect was unified, and
        nothing read them back: HVM held a hybit engine, a guard system and
        HCHECK, but no loader and no interpreter, so the format had a writer
        and no reader.

        Args:
            data: The whole .hbc image, header included.

        Returns:
            The parsed header.

        Raises:
            ValueError: If the image is truncated, is not HBYT, fails its
                CRC, names a code section that runs past the file, or fails
                static control-flow verification (4-B′). A bad image is
                refused rather than executed.
        """
        if len(data) < HBC_HEADER_SIZE:
            raise ValueError(
                f"not a .hbc image: {len(data)} bytes, header alone is "
                f"{HBC_HEADER_SIZE}"
            )

        header = HBCHeader.unpack(data[:HBC_HEADER_SIZE])
        if not header.verify():
            raise ValueError(
                "header failed verification — wrong magic or a CRC32 that "
                "does not match the bytes it covers"
            )

        start = header.code_offset or HBC_HEADER_SIZE
        end = start + header.code_size
        if end > len(data):
            raise ValueError(
                f"code section runs to {end} but the image is {len(data)} bytes"
            )
        if header.code_size % 4:
            raise ValueError(
                f"code section is {header.code_size} bytes, not a whole number "
                "of 32-bit instructions"
            )

        from hijaiyyah.hisa.hbc_format import HbcFile

        hbc = HbcFile.from_bytes(data)
        words = hbc.to_instructions(byteorder=byteorder)

        report = verify_control_flow(words, entry_point=header.entry_point)
        if not report.valid:
            raise ValueError(
                f"bytecode control-flow verification failed: {report.reason}"
            )

        if self._machine is None:
            raise ValueError("no interpreter available")
        self._machine.load_program(words)
        assert report.entry_word is not None
        self._machine.regs.pc = report.entry_word
        for reg in self.registers:
            reg.clear()
        self.hreg_ovf = [False] * NUM_REGISTERS
        self.stack.clear()
        self.flags = VMFlags(guard_strict=bool(header.flags & 0x04))
        self.pc = header.entry_point
        self.exit_code = ExitCode.SUCCESS
        return header

    def load_file(self, path: str) -> HBCHeader:
        """Load a .hbc file from disk."""
        return self.load_bytecode(Path(path).read_bytes())

    # ── Component 2: Interpreter ────────────────────────────────

    def run(self) -> List[Any]:
        """Execute the loaded program.

        Returns:
            The interpreter's trace, one entry per instruction retired.
        """
        if self._machine is None:
            raise ValueError("nothing loaded")
        self.running = True
        try:
            if not self.hardware_mode:
                trace: List[Any] = self._machine.run()
            else:
                trace = []
                while not self._machine._halted and self._machine.regs.pc < len(self._machine.code):
                    pc_now = self._machine.regs.pc
                    iw = InstructionWord(self._machine.code[pc_now])
                    entry = self._machine.step()
                    if entry is None:
                        break
                    trace.append(entry)
                    op = iw.opcode
                    if op in (int(OpCode.HLOAD), int(OpCode.CZERO)):
                        self.hreg_ovf[iw.dst] = False
                    elif op == int(OpCode.CMOV):
                        self.hreg_ovf[iw.dst] = self.hreg_ovf[iw.src1]
                    elif op == int(OpCode.CSET):
                        if iw.imm <= 17:
                            val = self._machine.regs.gpr[iw.src1] & 0xFF
                            self._machine.regs.hreg[iw.dst][iw.imm] = val
                    elif op == int(OpCode.HCADD) or (0xE0 <= op <= 0xFB):
                        dst = 0 if (0xE0 <= op <= 0xFB) else iw.dst
                        s1 = 0 if (0xE0 <= op <= 0xFB) else iw.src1
                        s2_ovf = False if (0xE0 <= op <= 0xFB) else self.hreg_ovf[iw.src2]
                        raw_vec = self._machine.regs.hreg[dst]
                        ovf = any(x > 0xFF for x in raw_vec)
                        self.hreg_ovf[dst] = self.hreg_ovf[s1] or s2_ovf or ovf
                        self._machine.regs.hreg[dst] = [x & 0xFF for x in raw_vec]
                    elif op == int(OpCode.HGRD):
                        v = self._machine.regs.hreg[iw.src1]
                        h_star_ok = (v[17] == v[7]) and (v[17] <= (v[0] >> 1))
                        hw_pass = (
                            bool(self._machine.regs.sr.guard_pass)
                            and h_star_ok
                            and not self.hreg_ovf[iw.src1]
                        )
                        self._machine.regs.sr.guard_pass = hw_pass
                        entry.guard_ok = hw_pass
                    elif op == int(OpCode.CGET) and iw.imm > 17:
                        self._machine.regs.gpr[iw.dst] = 0
            for i in range(NUM_REGISTERS):
                vec = list(self._machine.regs.hreg[i])
                self.registers[i].value = vec
                self.registers[i].has_hybit = any(x != 0 for x in vec)
            self.pc = self._machine.regs.pc
            self.flags.zero = bool(self._machine.regs.sr.zero)
            self.flags.guard_pass = bool(self._machine.regs.sr.guard_pass)
            self.stack = list(self._machine.regs.stack)
            return trace
        finally:
            self.running = False

    def state(self) -> dict:
        """Register and flag state after a run."""
        if self._machine is None:
            raise ValueError("nothing loaded")
        state: dict = self._machine.dump_state()
        state["hreg_ovf"] = list(self.hreg_ovf)
        state["hardware_mode"] = self.hardware_mode
        return state

    @staticmethod
    def _try_init_machine() -> Any:
        """Construct the interpreter.

        This used to call ``_Machine()`` with no arguments behind a bare
        ``except Exception: return None``. HISAMachine takes the Master Table,
        so the call raised TypeError every time and was swallowed — the VM
        silently had no interpreter at all, and said so only when something
        finally asked it to run.
        """
        return _Machine(MASTER_TABLE)

    def load_hybit(self, reg_idx: int, v18: List[int]):
        """HLOAD: load hybit into register."""
        vec = [x & 0xFF for x in v18] if self.hardware_mode else list(v18)
        self.registers[reg_idx].load(vec)
        self.hreg_ovf[reg_idx] = False
        if self._machine is not None and 0 <= reg_idx < len(self._machine.regs.hreg):
            self._machine.regs.hreg[reg_idx] = list(vec)

    def cadd(self, dst: int, src1: int, src2: int):
        """HCADD: codex addition with optional guard."""
        a = self.registers[src1].value
        b = self.registers[src2].value
        raw = self.engine.cadd(a, b)
        if self.hardware_mode:
            ovf = any(x > 0xFF for x in raw)
            self.hreg_ovf[dst] = self.hreg_ovf[src1] or self.hreg_ovf[src2] or ovf
            result = [x & 0xFF for x in raw]
        else:
            result = raw
        if self.flags.guard_strict:
            status = self.guard.check(result)
            if self.hardware_mode:
                h_star_ok = (result[17] == result[7]) and (result[17] <= (result[0] >> 1))
                if not h_star_ok or self.hreg_ovf[dst]:
                    status = GuardStatus(False, [*status.failed_guards, "H_STAR_OR_OVF"])
            if not status.passed:
                self.flags.guard_pass = False
                self.flags.guard_fail_id = str(status.failed_guards)
                if self._machine is not None:
                    self._machine.regs.sr.guard_pass = False
                return
        self.registers[dst].load(result)
        if self._machine is not None and 0 <= dst < len(self._machine.regs.hreg):
            self._machine.regs.hreg[dst] = list(result)

    def guard_check(self, reg_idx: int) -> GuardStatus:
        """HGRD: explicit guard check."""
        vec = self.registers[reg_idx].value
        status = self.guard.check(vec)
        if self.hardware_mode:
            h_star_ok = (vec[17] == vec[7]) and (vec[17] <= (vec[0] >> 1))
            if not h_star_ok:
                status = GuardStatus(False, [*status.failed_guards, "H_STAR"])
            if self.hreg_ovf[reg_idx]:
                status = GuardStatus(False, [*status.failed_guards, "HREG_OVF"])
        self.flags.guard_pass = status.passed
        if self._machine is not None:
            self._machine.regs.sr.guard_pass = status.passed
        return status

    def proj(self, dst: int, src: int, layer: str):
        """HPROJ: projection."""
        result = self.engine.proj(self.registers[src].value, layer)
        padded = list(result) + [0] * (HYBIT_DIM - len(result))
        self.registers[dst].value = padded
        self.registers[dst].has_hybit = True
        if self._machine is not None and 0 <= dst < len(self._machine.regs.hreg):
            self._machine.regs.hreg[dst] = list(padded)

    def run_hcheck(self) -> HCheckResult:
        """Run periodic integrity scan."""
        return self.hcheck.scan(self.registers, self.stack)

    def reset(self):
        """Reset VM state (both facade and underlying HISAMachine)."""
        for reg in self.registers:
            reg.clear()
        self.hreg_ovf = [False] * NUM_REGISTERS
        self.stack.clear()
        self.flags = VMFlags()
        self.pc = 0
        self.running = False
        self.exit_code = ExitCode.SUCCESS
        if self._machine is not None:
            self._machine.reset()


__all__ = [
    "HVM",
    "HYBIT_DIM",
    "NUM_REGISTERS",
    "STACK_MAX",
    "ControlFlowReport",
    "ExitCode",
    "GuardStatus",
    "GuardSystem",
    "HCheck",
    "HCheckResult",
    "HybitEngine",
    "HybitRegister",
    "VMFlags",
    "verify_control_flow",
]
