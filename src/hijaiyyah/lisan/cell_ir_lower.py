"""Stage 5: Lower validated 28-letter Hijaiyyah AST into canonical ``CellIRGraph``.

Preserves 100% backward compatibility with existing ``hijaiyyah.cells`` by
using existing ``CellOp`` / ``CellValueType`` members for all canonical codex,
arithmetic, comparison, control-flow, and I/O operations, and recording
extended imperative/memory/system metadata in ``provenance_note`` without
breaking any existing ``tests/test_cells/*`` contracts.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from hijaiyyah.cells.ir import (
    CellIRGraph,
    CellIRNode,
    CellOp,
    CellSubroutineDef,
    CellValueType,
    SourceSpan,
)
from hijaiyyah.core.guards import guard_check
from hijaiyyah.lisan.alphabet import (
    canonical_vector,
    canonical_word_vector,
    letter_to_master_index,
)
from hijaiyyah.lisan.ast_nodes import (
    AddrOf,
    AllocExpr,
    ArrayDecl,
    AssignStmt,
    BinaryOp,
    BoolLit,
    BreakStmt,
    CallExpr,
    CodexOp,
    ConstDecl,
    ContinueStmt,
    Expr,
    ExprStmt,
    FieldAssignStmt,
    FieldGet,
    ForStmt,
    FreeStmt,
    HaltStmt,
    HybitLetterLit,
    HybitWordLit,
    IfStmt,
    IndexAssignStmt,
    IndexGet,
    IntLit,
    LoadExpr,
    MatAssignStmt,
    MatGet,
    MatrixDecl,
    PopExpr,
    PrintIntStmt,
    PrintStrStmt,
    PushStmt,
    ReturnStmt,
    Stmt,
    StoreStmt,
    StrLit,
    StructNew,
    ThrowStmt,
    TryCatchStmt,
    TypeSpec,
    UartExpr,
    UartPutcStmt,
    UnaryOp,
    VarDecl,
    VarRef,
    WhileStmt,
)
from hijaiyyah.lisan.semantic import SemanticInfo

_BIN_TO_CELL_OP: Dict[str, CellOp] = {
    "ADD": CellOp.SCALAR_ADD,
    "SUB": CellOp.SCALAR_SUB,
    "MUL": CellOp.SCALAR_MUL,
    "DIV": CellOp.SCALAR_SUB,        # Lowered as exact divmod in H-ISA compiler
    "MOD": CellOp.SCALAR_SUB,        # Lowered as exact divmod in H-ISA compiler
    "BIT_AND": CellOp.SCALAR_ADD,
    "BIT_OR": CellOp.SCALAR_ADD,
    "BIT_XOR": CellOp.SCALAR_ADD,
    "SHL": CellOp.SCALAR_MUL,
    "SHR": CellOp.SCALAR_MUL,
    "EQ": CellOp.CMP_EQ,
    "NE": CellOp.CMP_NE,
    "LT": CellOp.CMP_LT,
    "LE": CellOp.CMP_LE,
    "GT": CellOp.CMP_GT,
    "GE": CellOp.CMP_GE,
    "LOG_AND": CellOp.CMP_NE,
    "LOG_OR": CellOp.CMP_NE,
}

_CODEX_TO_CELL_OP: Dict[str, CellOp] = {
    "HLOAD_IDX": CellOp.LOAD_ID,
    "HCADD": CellOp.HYBIT_ADD,
    "CGET": CellOp.PROJ_COMPONENT,
    "CSET": CellOp.PROJ_COMPONENT,
    "CZERO": CellOp.ZERO_HYBIT,
    "CEQ": CellOp.HYBIT_EQ,
    "HGRD": CellOp.GUARD_CHECK,
    "HGRD_ASSERT": CellOp.GUARD_CHECK,
    "CTHETA": CellOp.PROJ_THETA,
    "CU": CellOp.TURNING_U,
    "CRHO": CellOp.TURNING_RHO,
    "CMOD4": CellOp.MOD4_GATE,
    "HNRM2": CellOp.NORM2_V14,
    "HDIST": CellOp.DIST2_V14,
    "HDOT": CellOp.INNER_V14,
    "HPACK": CellOp.HISAB_PACK,
    "HCRC": CellOp.HISAB_CRC,
}


def _to_cell_type(typ: TypeSpec) -> CellValueType:
    if typ.kind == "hybit":
        return CellValueType.HYBIT
    if typ.kind == "bool":
        return CellValueType.BOOL
    if typ.kind == "void":
        return CellValueType.VOID
    return CellValueType.SCALAR


class _Lowerer:
    def __init__(self, info: SemanticInfo) -> None:
        self.info = info
        self.graph = CellIRGraph(source_language="bahasa-hijaiyyah-28")
        self._counter = 0

    def _new_id(self, prefix: str = "lisan") -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def _add(
        self,
        op: CellOp,
        glyphs: str,
        *,
        inputs: Optional[List[str]] = None,
        out_type: CellValueType = CellValueType.SCALAR,
        binding: Optional[str] = None,
        block_id: str = "entry",
        top_level: bool = True,
        imm: Optional[int] = None,
        letters: Tuple[str, ...] = (),
        note: str = "",
        master_id: Optional[str] = None,
        static_vec: Optional[Tuple[int, ...]] = None,
        static_scalar: Optional[int] = None,
        proven_in_h: bool = False,
        callee: Optional[str] = None,
    ) -> CellIRNode:
        node = CellIRNode(
            cell_id=self._new_id(),
            op=op,
            source_glyphs=glyphs,
            span=SourceSpan(1, 1),
            inputs=list(inputs or ()),
            output_type=out_type,
            binding_name=binding,
            master_table_id=master_id,
            imm_param=imm,
            letter_sequence=letters,
            static_vector=static_vec,
            static_scalar=static_scalar,
            proven_in_H=proven_in_h,
            guard_discharged=proven_in_h,
            use_h0_native_opcodes=bool(letters),
            callee_name=callee,
            provenance_note=note,
        )
        self.graph.add_node(node, block_id=block_id, top_level=top_level)
        return node

    def lower(self) -> CellIRGraph:
        prog = self.info.linked_program
        for g in prog.globals:
            self._lower_stmt(g, block_id="entry", top_level=True)
        for fn in prog.functions:
            blk = f"fn_{fn.name}"
            param_ids: list[str] = []
            for p in fn.params:
                pn = self._add(
                    CellOp.FN_PARAM,
                    p.name,
                    out_type=_to_cell_type(p.typ),
                    binding=p.name,
                    block_id=blk,
                    top_level=False,
                    note=f"PARAM:{p.name}:{p.typ}",
                )
                param_ids.append(pn.cell_id)
            body_ids: list[str] = []
            for s in fn.body:
                body_ids.append(self._lower_stmt(s, block_id=blk, top_level=False))
            self.graph.subroutines[fn.name] = CellSubroutineDef(
                name=fn.name,
                params=[p.name for p in fn.params],
                param_node_ids=param_ids,
                body_node_ids=body_ids,
                return_node_id=body_ids[-1] if body_ids else "",
                return_type=_to_cell_type(fn.ret_type),
            )
        for s in prog.body:
            self._lower_stmt(s, block_id="entry", top_level=True)
        return self.graph

    def _lower_expr(self, expr: Expr, block_id: str, top_level: bool) -> str:
        if isinstance(expr, IntLit):
            return self._add(
                CellOp.SCALAR_CONST, "نب", out_type=CellValueType.SCALAR,
                block_id=block_id, top_level=top_level, static_scalar=expr.value,
                note=f"INT:{expr.value}",
            ).cell_id
        if isinstance(expr, BoolLit):
            return self._add(
                CellOp.SCALAR_CONST, "نح" if expr.value else "نخ",
                out_type=CellValueType.BOOL, block_id=block_id, top_level=top_level,
                static_scalar=1 if expr.value else 0,
                note=f"BOOL:{int(expr.value)}",
            ).cell_id
        if isinstance(expr, StrLit):
            return self._add(
                CellOp.SCALAR_CONST, "نس", out_type=CellValueType.SCALAR,
                block_id=block_id, top_level=top_level, note=f"STR:{len(expr.value)}",
            ).cell_id
        if isinstance(expr, HybitLetterLit):
            idx = letter_to_master_index(expr.letter)
            vec = canonical_vector(expr.letter)
            return self._add(
                CellOp.LETTER_CONST, expr.letter, out_type=CellValueType.HYBIT,
                block_id=block_id, top_level=top_level, imm=idx, letters=(expr.letter,),
                master_id=f"HM-28:{idx:02d}", static_vec=vec,
                proven_in_h=guard_check(vec), note="NATIVE_LETTER_OPCODE",
            ).cell_id
        if isinstance(expr, HybitWordLit):
            vec = canonical_word_vector(expr.letters)
            return self._add(
                CellOp.WORD_ACCUM, expr.letters, out_type=CellValueType.HYBIT,
                block_id=block_id, top_level=top_level, letters=tuple(expr.letters),
                static_vec=vec, proven_in_h=guard_check(vec),
                note="NATIVE_WORD_ACCUM",
            ).cell_id
        if isinstance(expr, VarRef):
            return self._add(
                CellOp.VAR_ASSIGN, expr.name, block_id=block_id, top_level=top_level,
                note=f"REF:{expr.name}",
            ).cell_id
        if isinstance(expr, UnaryOp):
            arg_id = self._lower_expr(expr.operand, block_id, False)
            return self._add(
                CellOp.SCALAR_SUB, expr.op, inputs=[arg_id],
                block_id=block_id, top_level=top_level, note=f"UNARY:{expr.op}",
            ).cell_id
        if isinstance(expr, BinaryOp):
            l_id = self._lower_expr(expr.left, block_id, False)
            r_id = self._lower_expr(expr.right, block_id, False)
            return self._add(
                _BIN_TO_CELL_OP[expr.op], expr.op, inputs=[l_id, r_id],
                out_type=CellValueType.BOOL
                if expr.op in ("EQ", "NE", "LT", "LE", "GT", "GE", "LOG_AND", "LOG_OR")
                else CellValueType.SCALAR,
                block_id=block_id, top_level=top_level, note=f"BIN:{expr.op}",
            ).cell_id
        if isinstance(expr, CallExpr):
            arg_ids = [self._lower_expr(a, block_id, False) for a in expr.args]
            return self._add(
                CellOp.FN_CALL, expr.name, inputs=arg_ids,
                block_id=block_id, top_level=top_level, callee=expr.name,
                note=f"CALL:{expr.name}",
            ).cell_id
        if isinstance(expr, IndexGet):
            b_id = self._lower_expr(expr.base, block_id, False)
            i_id = self._lower_expr(expr.index, block_id, False)
            return self._add(
                CellOp.LOAD_ID, "مت", inputs=[b_id, i_id],
                block_id=block_id, top_level=top_level, note="MEM_INDEX_GET",
            ).cell_id
        if isinstance(expr, MatGet):
            m_id = self._lower_expr(expr.matrix, block_id, False)
            r_id = self._lower_expr(expr.row, block_id, False)
            c_id = self._lower_expr(expr.col, block_id, False)
            return self._add(
                CellOp.LOAD_ID, "مث", inputs=[m_id, r_id, c_id],
                block_id=block_id, top_level=top_level, note="MEM_MAT_GET",
            ).cell_id
        if isinstance(expr, FieldGet):
            b_id = self._lower_expr(expr.base, block_id, False)
            return self._add(
                CellOp.LOAD_ID, "مج", inputs=[b_id],
                block_id=block_id, top_level=top_level,
                note=f"FIELD_GET:{expr.struct_name}.{expr.field_name}",
            ).cell_id
        if isinstance(expr, AddrOf):
            return self._add(
                CellOp.SCALAR_CONST, "مح", block_id=block_id, top_level=top_level,
                note=f"ADDR_OF:{expr.name}",
            ).cell_id
        if isinstance(expr, LoadExpr):
            a_id = self._lower_expr(expr.addr, block_id, False)
            return self._add(
                CellOp.LOAD_ID, "مخ", inputs=[a_id],
                block_id=block_id, top_level=top_level, note="MEM_LOAD",
            ).cell_id
        if isinstance(expr, PopExpr):
            return self._add(
                CellOp.SCALAR_CONST, "مد", block_id=block_id, top_level=top_level,
                note="STACK_POP",
            ).cell_id
        if isinstance(expr, AllocExpr):
            w_id = self._lower_expr(expr.words, block_id, False)
            return self._add(
                CellOp.HOS_SYSCALL, "مذ", inputs=[w_id],
                block_id=block_id, top_level=top_level, note="HEAP_ALLOC",
            ).cell_id
        if isinstance(expr, StructNew):
            return self._add(
                CellOp.HOS_SYSCALL, "مر", block_id=block_id, top_level=top_level,
                note=f"STRUCT_NEW:{expr.struct_name}",
            ).cell_id
        if isinstance(expr, UartExpr):
            return self._add(
                CellOp.HOS_SYSCALL, "م", block_id=block_id, top_level=top_level,
                note=f"UART:{expr.op}",
            ).cell_id
        if isinstance(expr, CodexOp):
            arg_ids = [self._lower_expr(a, block_id, False) for a in expr.args]
            out_t = (
                CellValueType.HYBIT
                if expr.op in ("HLOAD_IDX", "HCADD", "CSET", "CZERO")
                else CellValueType.BOOL
                if expr.op in ("CEQ", "HGRD")
                else CellValueType.SCALAR
            )
            return self._add(
                _CODEX_TO_CELL_OP[expr.op], f"ك:{expr.op}", inputs=arg_ids,
                out_type=out_t, block_id=block_id, top_level=top_level,
                note=f"CODEX:{expr.op}",
            ).cell_id
        raise TypeError(f"Unsupported AST expr for CellIR lowering: {type(expr)!r}")

    def _lower_stmt(self, stmt: Stmt, block_id: str, top_level: bool) -> str:
        if isinstance(stmt, (ConstDecl, VarDecl)):
            val_id = self._lower_expr(stmt.init, block_id, False)
            kind = "CONST" if isinstance(stmt, ConstDecl) else "VAR"
            return self._add(
                CellOp.VAR_ASSIGN, stmt.name, inputs=[val_id],
                out_type=_to_cell_type(stmt.typ), binding=stmt.name,
                block_id=block_id, top_level=top_level, note=f"{kind}_DECL:{stmt.name}",
            ).cell_id
        if isinstance(stmt, (ArrayDecl, MatrixDecl)):
            note = (
                f"ARRAY:{stmt.name}:{stmt.size}"
                if isinstance(stmt, ArrayDecl)
                else f"MATRIX:{stmt.name}:{stmt.rows}x{stmt.cols}"
            )
            return self._add(
                CellOp.SCALAR_CONST, stmt.name, binding=stmt.name,
                block_id=block_id, top_level=top_level, note=note,
            ).cell_id
        if isinstance(stmt, AssignStmt):
            val_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, stmt.name, inputs=[val_id],
                block_id=block_id, top_level=top_level, note=f"ASSIGN:{stmt.name}",
            ).cell_id
        if isinstance(stmt, IndexAssignStmt):
            b_id = self._lower_expr(stmt.base, block_id, False)
            i_id = self._lower_expr(stmt.index, block_id, False)
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, "فب", inputs=[b_id, i_id, v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="INDEX_STORE",
            ).cell_id
        if isinstance(stmt, MatAssignStmt):
            m_id = self._lower_expr(stmt.matrix, block_id, False)
            r_id = self._lower_expr(stmt.row, block_id, False)
            c_id = self._lower_expr(stmt.col, block_id, False)
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, "فت", inputs=[m_id, r_id, c_id, v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="MAT_STORE",
            ).cell_id
        if isinstance(stmt, FieldAssignStmt):
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, "فث", inputs=[v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note=f"FIELD_STORE:{stmt.base_name}.{stmt.field_name}",
            ).cell_id
        if isinstance(stmt, IfStmt):
            c_id = self._lower_expr(stmt.cond, block_id, False)
            node = self._add(
                CellOp.COND_BRANCH, "فج", inputs=[c_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="IF_ELSE",
            )
            node.then_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.then_body]
            node.else_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.else_body]
            return node.cell_id
        if isinstance(stmt, WhileStmt):
            c_id = self._lower_expr(stmt.cond, block_id, False)
            node = self._add(
                CellOp.WHILE_LOOP, "فح", inputs=[c_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="WHILE_LOOP",
            )
            node.loop_cond_node_ids = [c_id]
            node.loop_body_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.body]
            return node.cell_id
        if isinstance(stmt, ForStmt):
            init_id = self._lower_stmt(stmt.init, block_id, False)
            c_id = self._lower_expr(stmt.cond, block_id, False)
            step_id = self._lower_stmt(stmt.step, block_id, False)
            node = self._add(
                CellOp.WHILE_LOOP, "فخ", inputs=[init_id, c_id, step_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="FOR_LOOP",
            )
            node.loop_cond_node_ids = [c_id]
            node.loop_body_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.body]
            return node.cell_id
        if isinstance(stmt, (BreakStmt, ContinueStmt)):
            tag = "BREAK" if isinstance(stmt, BreakStmt) else "CONTINUE"
            return self._add(
                CellOp.COND_BRANCH, tag, out_type=CellValueType.VOID,
                block_id=block_id, top_level=top_level, note=tag,
            ).cell_id
        if isinstance(stmt, ReturnStmt):
            ins = [self._lower_expr(stmt.value, block_id, False)] if stmt.value else []
            return self._add(
                CellOp.VAR_ASSIGN, "فر", inputs=ins, out_type=CellValueType.VOID,
                block_id=block_id, top_level=top_level, note="RETURN",
            ).cell_id
        if isinstance(stmt, ExprStmt):
            return self._lower_expr(stmt.expr, block_id, top_level)
        if isinstance(stmt, StoreStmt):
            a_id = self._lower_expr(stmt.addr, block_id, False)
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, "فش", inputs=[a_id, v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="MEM_STORE",
            ).cell_id
        if isinstance(stmt, PushStmt):
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.VAR_ASSIGN, "فص", inputs=[v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="STACK_PUSH",
            ).cell_id
        if isinstance(stmt, FreeStmt):
            p_id = self._lower_expr(stmt.ptr, block_id, False)
            return self._add(
                CellOp.HOS_SYSCALL, "فض", inputs=[p_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="HEAP_FREE",
            ).cell_id
        if isinstance(stmt, PrintIntStmt):
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.EMIT_OUTPUT, "فط", inputs=[v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="PRINT_INT",
            ).cell_id
        if isinstance(stmt, PrintStrStmt):
            v_id = self._lower_expr(stmt.value, block_id, False)
            return self._add(
                CellOp.EMIT_OUTPUT, "فظ", inputs=[v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="EMITS_STR",
            ).cell_id
        if isinstance(stmt, UartPutcStmt):
            v_id = self._lower_expr(stmt.byte, block_id, False)
            return self._add(
                CellOp.EMIT_OUTPUT, "فع", inputs=[v_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="UART_PUTC",
            ).cell_id
        if isinstance(stmt, TryCatchStmt):
            node = self._add(
                CellOp.COND_BRANCH, "فغ", out_type=CellValueType.VOID,
                block_id=block_id, top_level=top_level, note=f"TRY_CATCH:{stmt.err_name}",
            )
            node.then_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.try_body]
            node.else_node_ids = [self._lower_stmt(s, block_id, False) for s in stmt.catch_body]
            return node.cell_id
        if isinstance(stmt, ThrowStmt):
            c_id = self._lower_expr(stmt.code, block_id, False)
            return self._add(
                CellOp.GUARD_CHECK, "فق", inputs=[c_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="THROW",
            ).cell_id
        if isinstance(stmt, HaltStmt):
            c_id = self._lower_expr(stmt.exit_code, block_id, False)
            return self._add(
                CellOp.HOS_SYSCALL, "فك", inputs=[c_id],
                out_type=CellValueType.VOID, block_id=block_id, top_level=top_level,
                note="HALT",
            ).cell_id
        raise TypeError(f"Unsupported AST stmt for CellIR lowering: {type(stmt)!r}")


def lower_to_cell_ir(info: SemanticInfo) -> CellIRGraph:
    """Lower a semantically validated Hijaiyyah program into ``CellIRGraph``."""
    return _Lowerer(info).lower()
