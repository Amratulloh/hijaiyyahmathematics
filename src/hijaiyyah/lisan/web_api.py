"""Local HTTP API bridge exposing the complete 28-letter Bahasa Hijaiyyah (Lisan) stack.

Provides zero-dependency JSON endpoints for ``hom-gui`` (React/Vite) so users can
edit, format, inspect, compile, and execute 100% pure 28-letter Hijaiyyah programs
— including the 2-counter Minsky Turing-completeness interpreter — directly against
the canonical Evaluator, HVM, CellIR, HPG1 v2, and optional HCPU RTL simulator.

Run locally:
    PYTHONPATH=src python -m hijaiyyah.lisan.web_api --host 127.0.0.1 --port 8788
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from hijaiyyah.core.guards import compute_U
from hijaiyyah.core.master_table import MASTER_TABLE
from hijaiyyah.lisan.alphabet import (
    ALPHABET_28,
    LETTER_MNEMONIC_BY_CHAR,
    LETTER_NAMES,
    LETTER_OPCODE_BY_CHAR,
    TAG_TABLE,
    LisanCodecError,
    assert_pure_hijaiyyah,
    encode_numeral,
    encode_string,
)
from hijaiyyah.lisan.ast_nodes import (
    ArrayDecl,
    IndexAssignStmt,
    PrintIntStmt,
    PrintStrStmt,
    Stmt,
)
from hijaiyyah.lisan.cell_ir_lower import lower_to_cell_ir
from hijaiyyah.lisan.lexer import LisanLexError, strip_whitespace, tokenize, whitespace_invariant
from hijaiyyah.lisan.parser import HijBuilder, LisanParseError, format_hij, parse_program
from hijaiyyah.lisan.pipeline import (
    PRINT32_LOADER_SHA256,
    ROOT_DIR,
    evaluate_hij,
    run_full_chain,
)
from hijaiyyah.lisan.semantic import STDLIB_MODULE_MAP, LisanSemanticError, analyze_program

BAHASA_DIR = ROOT_DIR / "bahasa-hijaiyyah"
EXAMPLES_DIR = BAHASA_DIR / "examples"
STDLIB_DIR = BAHASA_DIR / "stdlib"

#: Family metadata for the 8 syntactic families of the 99 2-letter composite tags.
FAMILY_INFO: Dict[str, Dict[str, str]] = {
    "ن": {
        "name": "Literal & Identifier",
        "en": "Literals & Identifiers",
        "desc": (
            "Pengidentifikasi berpenutup ا, numeral basis-28 (نب/نت), boolean "
            "(نح/نخ), string (نس..اا), dan literal Hybit 18D (نك/نم)."
        ),
    },
    "ص": {
        "name": "Struktur & Deklarasi",
        "en": "Program, Modules & Declarations",
        "desc": (
            "Pembatas program (صا/صي), blok (صب/صت), impor modul (صث), "
            "deklarasi konstanta, variabel, array, matriks, struct, dan fungsi."
        ),
    },
    "ط": {
        "name": "Tipe Data",
        "en": "Type Specifiers",
        "desc": (
            "Spesifier tipe statis: void (طا), int (طب), bool (طت), str (طث), "
            "hybit 18D (طج), pointer (طح), dan struct (طخ)."
        ),
    },
    "ف": {
        "name": "Kontrol Alur & Pernyataan",
        "en": "Control Flow & Statements",
        "desc": (
            "Assignment, IF/ELSE (فج), WHILE (فح), FOR (فخ), BREAK/CONTINUE, "
            "RETURN, STORE/PUSH/FREE, PRINT/EMITS/UART, TRY/THROW, HALT."
        ),
    },
    "ح": {
        "name": "Aritmetika & Bitwise",
        "en": "Arithmetic & Bitwise Operators",
        "desc": "Operator Polandia prefiks: +, -, *, /, %, negasi, AND, OR, XOR, NOT, SHL, SHR.",
    },
    "ق": {
        "name": "Perbandingan & Logika",
        "en": "Comparison & Logical Operators",
        "desc": (
            "Operator perbandingan bertanda 32-bit (==, !=, <, <=, >, >=) "
            "serta logika (AND, OR, NOT)."
        ),
    },
    "م": {
        "name": "Referensi, Memori & I/O",
        "en": "Refs, Calls, Memory, Stack/Heap & UART",
        "desc": (
            "Akses variabel, panggilan fungsi, indeks array/matriks/field, "
            "alamat (&), LOAD, POP, ALLOC, struct constructor, dan pembacaan UART."
        ),
    },
    "ك": {
        "name": "Codex 18D & Geometri",
        "en": "Canonical 18D Codex & Geometry",
        "desc": (
            "Operasi kanonik HM-28: HLOAD, HCADD, CGET/CSET, CZERO, CEQ, "
            "HGRD/ASSERT (HMCL A1), CTHETA, CU, CRHO, CMOD4, HNRM2, HDIST, "
            "HDOT, HPACK, HCRC."
        ),
    },
}

#: Metadata for the 16 canonical pure 28-letter example programs.
EXAMPLE_META: Dict[str, Dict[str, Any]] = {
    "01_hello_world.hij": {
        "title": "01 · Hello World & Kata بسم",
        "category": "Dasar & I/O",
        "desc": (
            "Mencetak string 'HELLO HIJAIYYAH!' via EMITS dan norma kuadrat "
            "14D dari kata Hybit kanonik بسم (= 112)."
        ),
        "rx_default": "",
    },
    "02_calculator.hij": {
        "title": "02 · Kalkulator Aritmetika & Bitwise",
        "category": "Operator Lengkap",
        "desc": (
            "Menguji seluruh operator +, -, *, /, %, negasi (-8 = 4294967288), "
            "bitwise (&, |, ^, <<, >>), dan perbandingan bertanda."
        ),
        "rx_default": "",
    },
    "03_factorial.hij": {
        "title": "03 · Faktorial (Iteratif & Rekursif)",
        "category": "Fungsi & Loop",
        "desc": "Menghitung 0!, 1!, 5! (= 120), dan 10! (= 3.628.800) via fungsi & loop.",
        "rx_default": "",
    },
    "04_fibonacci.hij": {
        "title": "04 · Deret Fibonacci (13 Suku)",
        "category": "Perulangan",
        "desc": "Menghasilkan deret Fibonacci 0..144 (13 suku) secara deterministik.",
        "rx_default": "",
    },
    "05_nested_branching.hij": {
        "title": "05 · Percabangan Bertingkat & Logika",
        "category": "Kontrol Alur",
        "desc": (
            "Menguji blok IF/ELSE bersarang eksplisit bebas dangling-else "
            "bersama operator logika AND, OR, NOT."
        ),
        "rx_default": "",
    },
    "06_nested_loops.hij": {
        "title": "06 · Perulangan Bersarang, BREAK & CONTINUE",
        "category": "Kontrol Alur",
        "desc": (
            "Perulangan FOR dan WHILE bersarang dengan BREAK (فد) dan "
            "CONTINUE (فذ) menghasilkan akumulasi 48."
        ),
        "rx_default": "",
    },
    "07_recursion.hij": {
        "title": "07 · Rekursi Dalam (Kedalaman 41 > RA_DEPTH=32)",
        "category": "Rekursi & Frame RAM",
        "desc": (
            "Faktorial rekursif, Fibonacci rekursif, GCD Euclid, dan penjumlahan "
            "rekursif kedalaman 41 berbasis frame RAM (menembus RA_DEPTH=32)."
        ),
        "rx_default": "",
    },
    "08_sorting.hij": {
        "title": "08 · Pengurutan Data (Bubble Sort via Stdlib صفف)",
        "category": "Array & Stdlib",
        "desc": (
            "Mengimpor modul stdlib array.hij (صفف) dan mengurutkan 8 elemen "
            "menjadi [1, 3, 7, 12, 19, 42, 55, 88]."
        ),
        "rx_default": "",
    },
    "09_searching.hij": {
        "title": "09 · Pencarian Linear & Biner (Stdlib صفف)",
        "category": "Algoritma & Stdlib",
        "desc": (
            "Menguji pencarian linear dan biner termasuk sentinel tidak "
            "ditemukan (-1 = 4294967295)."
        ),
        "rx_default": "",
    },
    "10_matrix_ops.hij": {
        "title": "10 · Operasi Matriks Dinamis M×N (Stdlib مصف)",
        "category": "Matriks & Stdlib",
        "desc": (
            "Penjumlahan dan perkalian matriks dinamis membaca dimensi "
            "[rows, cols] langsung dari RAM via modul matrix.hij."
        ),
        "rx_default": "",
    },
    "11_memory_management.hij": {
        "title": "11 · Manajemen Memori, Struct, Stack & Heap",
        "category": "Memori & Struktur Data",
        "desc": (
            "Menguji ADDR_OF (&), LOAD/STORE, stack PUSH/POP, heap ALLOC/FREE, "
            "struct berfield Hybit, serta penanganan galat TRY/THROW."
        ),
        "rx_default": "",
    },
    "12_io_uart.hij": {
        "title": "12 · Komunikasi UART RX → TX",
        "category": "I/O & UART",
        "desc": (
            "Membaca byte masuk dari UART RX (bawaan 'H' = 72), mencetak "
            "'RX:H\\n' serta angka 72 dan 73."
        ),
        "rx_default": "H",
    },
    "13_codex_ops.hij": {
        "title": "13 · Operasi Codex 18D, Guard HMCL A1, HPACK & HCRC",
        "category": "Codex & Guard",
        "desc": (
            "Menguji HCADD, CEQ, CGET(ك, H*=1), HPACK (kata 0..2), HCRC "
            "(2586908108), dan pelanggaran guard CSET via TRY/CATCH (ERR_GUARD=5)."
        ),
        "rx_default": "",
    },
    "14_geometric_ops.hij": {
        "title": "14 · Komputasi Geometris & Identitas Polarisasi",
        "category": "Geometri BAB II",
        "desc": (
            "Menghitung Θ̂, U, ρ, Θ₄, ‖v‖², jarak kuadrat d₂², hasil kali dalam "
            "⟨a,b⟩₁₄, serta membuktikan identitas polarisasi = 0."
        ),
        "rx_default": "",
    },
    "15_all_28_letters.hij": {
        "title": "15 · Komputasi Seluruh 28 Huruf Kanonik (HM-28)",
        "category": "Master Table 28×18",
        "desc": (
            "Mengintegrasikan seluruh 28 huruf kanonik ا..ي via HLOAD dinamis: "
            "ΣΘ̂=89, ΣU=52, Σ‖v‖²=480, 28/28 guard lulus, ΣH*=1 (hanya ك)."
        ),
        "rx_default": "",
    },
    "16_minsky_universal.hij": {
        "title": "16 · Mesin Minsky 2-Pencacah (Bukti Turing-Completeness)",
        "category": "Komputabilitas Universal",
        "desc": (
            "Interpreter universal Mesin Minsky 2-pencacah 100% 28 huruf (منس): "
            "Program A 7+5=12 & Program B 9→18→36. Teruji 4-arah Tang Nano 20K!"
        ),
        "rx_default": "",
    },
}

STDLIB_META: Dict[str, Dict[str, Any]] = {
    "math.hij": {
        "hij_name": "حسبب",
        "title": "Matematika (حسبب)",
        "desc": "Nilai mutlak, minimum, maksimum, pangkat bilangan bulat, dan GCD Euclid.",
    },
    "array.hij": {
        "hij_name": "صفف",
        "title": "Array & Algoritma (صفف)",
        "desc": "Penjumlahan array, pencarian linear, pencarian biner, dan Bubble Sort di tempat.",
    },
    "matrix.hij": {
        "hij_name": "مصف",
        "title": "Matriks Dinamis M×N (مصف)",
        "desc": (
            "Penjumlahan dan perkalian matriks dinamis membaca header dimensi "
            "[baris, kolom] dari RAM."
        ),
    },
    "memory.hij": {
        "hij_name": "ذكر",
        "title": "Utilitas Memori (ذكر)",
        "desc": "Salin blok memori (memcpy) dan isi blok memori (memset) berbasis LOAD/STORE.",
    },
    "io.hij": {
        "hij_name": "دخل",
        "title": "Input/Output UART (دخل)",
        "desc": "Pembungkus baca/tulis karakter dan status UART RX.",
    },
    "codex.hij": {
        "hij_name": "قدس",
        "title": "Codex & Guard (قدس)",
        "desc": "Pembungkus penjumlahan monoid Hybit 18D dan pemeriksaan guard kanonik.",
    },
}

TAG_DESCRIPTIONS: Dict[str, str] = {
    "IDENT": "Nama identifier (huruf ب..ي diakhiri ا)",
    "NUM_POS": "Bilangan bulat non-negatif basis-28 (نب + panjang + digit)",
    "NUM_NEG": "Bilangan bulat negatif basis-28 (نت + panjang + digit)",
    "BOOL_TRUE": "Konstanta boolean benar (1)",
    "BOOL_FALSE": "Konstanta boolean salah (0)",
    "STRING": "Literal string 2-digit basis-28 berpenutup اا",
    "HYBIT_LETTER": "Literal Hybit 1 huruf kanonik (opcode native 0xE0..0xFB)",
    "HYBIT_WORD": "Literal kata Hybit 1..28 huruf (penjumlahan monoid native)",
    "PROG_BEGIN": "Pembuka program",
    "PROG_END": "Penutup program",
    "BLOCK_BEGIN": "Pembuka blok pernyataan",
    "BLOCK_END": "Penutup blok pernyataan",
    "IMPORT": "Impor modul pustaka standar / lokal",
    "CONST_DECL": "Deklarasi konstanta tak berubah",
    "VAR_DECL": "Deklarasi variabel lokal/global",
    "ARRAY_DECL": "Deklarasi array 1D bertipe",
    "MATRIX_DECL": "Deklarasi matriks 2D [baris × kolom]",
    "STRUCT_DEF": "Definisi struktur data komposit",
    "FN_DEF": "Definisi fungsi dengan parameter & tipe balik",
    "TYPE_VOID": "Tipe kosong (void)",
    "TYPE_INT": "Tipe bilangan bulat (32-bit hardware / ℤ abstrak)",
    "TYPE_BOOL": "Tipe boolean (0/1)",
    "TYPE_STR": "Tipe penunjuk string di RAM",
    "TYPE_HYBIT": "Tipe vektor Hybit 18 dimensi",
    "TYPE_PTR": "Tipe alamat memori (pointer kata)",
    "TYPE_STRUCT": "Tipe struct bernama",
    "ASSIGN": "Penugasan variabel",
    "INDEX_ASSIGN": "Penugasan elemen array a[i] = v",
    "MAT_ASSIGN": "Penugasan elemen matriks M[r][c] = v",
    "FIELD_ASSIGN": "Penugasan field struct s.f = v",
    "IF": "Percabangan IF (dua blok eksplisit THEN & ELSE)",
    "WHILE": "Perulangan WHILE",
    "FOR": "Perulangan FOR berhitung (var, awal, akhir, langkah)",
    "BREAK": "Keluar dari perulangan terdalam",
    "CONTINUE": "Lanjut ke iterasi berikutnya",
    "RETURN": "Kembalikan nilai dari fungsi",
    "RETURN_VOID": "Keluar dari fungsi void",
    "EXPR_STMT": "Pernyataan ekspresi (efek samping)",
    "STORE_STMT": "Tulis langsung ke alamat Data RAM",
    "PUSH_STMT": "Dorong nilai ke user stack (0x800..0x8FF)",
    "FREE_STMT": "Bebaskan blok heap",
    "PRINT_INT": "Cetak bilangan bulat 32-bit via PRINT (double dabble BCD)",
    "PRINT_STR": "Cetak string nol-berakhir via EMITS",
    "UART_PUTC": "Kirim 1 byte mentah ke UART TX",
    "TRY": "Blok TRY/CATCH penanganan galat runtime",
    "THROW": "Lempar kode galat runtime",
    "HALT_STMT": "Hentikan eksekusi prosesor (HALT)",
    "ADD": "Penjumlahan (a + b)",
    "SUB": "Pengurangan (a - b)",
    "MUL": "Perkalian (a * b)",
    "DIV": "Pembagian bulat (a / b, galat ERR_DIV_ZERO=1)",
    "MOD": "Sisa bagi (a % b, galat ERR_DIV_ZERO=1)",
    "NEG": "Negasi aritmetika (-a)",
    "BIT_AND": "Bitwise AND (a & b)",
    "BIT_OR": "Bitwise OR (a | b)",
    "BIT_XOR": "Bitwise XOR (a ^ b)",
    "BIT_NOT": "Bitwise NOT (~a)",
    "SHL": "Geser bit ke kiri (a << b)",
    "SHR": "Geser bit ke kanan (a >> b)",
    "EQ": "Sama dengan (a == b)",
    "NE": "Tidak sama dengan (a != b)",
    "LT": "Kurang dari bertanda (a < b)",
    "LE": "Kurang dari atau sama dengan (a <= b)",
    "GT": "Lebih dari bertanda (a > b)",
    "GE": "Lebih dari atau sama dengan (a >= b)",
    "LOG_AND": "Logika DAN (a && b)",
    "LOG_OR": "Logika ATAU (a || b)",
    "LOG_NOT": "Negasi logika (!a)",
    "VAR_REF": "Baca nilai variabel",
    "CALL": "Panggil fungsi (berbasis frame RAM)",
    "INDEX_GET": "Baca elemen array a[i] (cek batas ERR_BOUNDS=2)",
    "MAT_GET": "Baca elemen matriks M[r][c] (cek batas ERR_BOUNDS=2)",
    "FIELD_GET": "Baca field struct s.f",
    "ADDR_OF": "Ambil alamat RAM variabel global/lokal (&x)",
    "LOAD_EXPR": "Baca langsung dari alamat Data RAM",
    "POP_EXPR": "Ambil nilai teratas dari user stack",
    "ALLOC_EXPR": "Alokasi blok memori dinamis dari heap (0x900..0xEFF)",
    "STRUCT_NEW": "Konstruktor alokasi struct baru",
    "UART_RX_STATUS": "Status ketersediaan byte UART RX (0/1)",
    "UART_GETC_POLL": "Baca 1 byte UART RX (menunggu hingga tersedia)",
    "UART_GETC_TRY": "Baca 1 byte UART RX non-blocking (-1 jika kosong)",
    "READ_INPUT": "Baca masukan bilangan/byte dari antrean input",
    "HLOAD_IDX": "Muat Hybit kanonik berdasarkan indeks 1..28",
    "HCADD": "Penjumlahan monoid 18D (h1 + h2)",
    "CGET": "Baca komponen ke-i (0..17) dari Hybit 18D",
    "CSET": "Ubah komponen ke-i (0..17) pada salinan Hybit 18D",
    "CZERO": "Identitas monoid nol 0 ∈ ℕ₀¹⁸",
    "CEQ": "Kesamaan penuh 18 komponen Hybit (termasuk H*)",
    "HGRD": "Periksa seluruh guard G1–G4, T1–T2 & HMCL A1 (0/1)",
    "HGRD_ASSERT": "Pastikan guard lulus atau lempar ERR_GUARD=5",
    "CTHETA": "Invarian Θ̂ (komponen 0)",
    "CU": "Invarian U = Qx + Qs + Qa + 4·Qc",
    "CRHO": "Invarian ρ = Θ̂ - U",
    "CMOD4": "Invarian kelas putaran Θ₄ = Θ̂ mod 4",
    "HNRM2": "Norma kuadrat 14D ‖v‖₂²",
    "HDIST": "Jarak Euclidean kuadrat 14D d₂²(a, b)",
    "HDOT": "Hasil kali dalam 14D ⟨a, b⟩₁₄",
    "HPACK": "Serialisasi HISAB kata 0, 1, atau 2",
    "HCRC": "Checksum CRC-32 paket HISAB 144-bit",
}


def _find_iverilog() -> Tuple[bool, str]:
    iv = shutil.which("iverilog")
    vvp = shutil.which("vvp")
    if iv and vvp:
        return True, iv
    for candidate_dir in (
        Path(r"D:\oss-cad-suite\bin"),
        Path("/root/opt/oss-cad-suite/bin"),
    ):
        iv_p = candidate_dir / ("iverilog.exe" if os.name == "nt" else "iverilog")
        vvp_p = candidate_dir / ("vvp.exe" if os.name == "nt" else "vvp")
        if iv_p.is_file() and vvp_p.is_file():
            os.environ["PATH"] = str(candidate_dir) + os.pathsep + os.environ.get("PATH", "")
            return True, str(iv_p)
    return False, ""


def _decode_utf8_from_hex(uart_hex: Optional[str]) -> str:
    if not uart_hex:
        return ""
    try:
        return bytes.fromhex(uart_hex).decode("utf-8", errors="replace")
    except ValueError:
        return ""


def build_catalog() -> Dict[str, Any]:
    """Build complete catalog of 28 letters, 99 tags, 16 examples, and 6 stdlib modules."""
    letters: List[Dict[str, Any]] = []
    for idx, ch in enumerate(ALPHABET_28):
        entry = MASTER_TABLE.get_by_index(idx + 1)
        assert entry is not None
        vec = list(entry.vector)
        u_val = compute_U(entry.vector)
        letters.append({
            "ord28": idx,
            "hm28_index": idx + 1,
            "letter": ch,
            "name": LETTER_NAMES[idx],
            "opcode_hex": f"0x{int(LETTER_OPCODE_BY_CHAR[ch]):02X}",
            "mnemonic": LETTER_MNEMONIC_BY_CHAR[ch],
            "theta_hat": vec[0],
            "u_val": u_val,
            "rho": vec[0] - u_val,
            "hstar": vec[17],
            "v18": vec,
        })

    tags: List[Dict[str, Any]] = []
    for tag, kind in TAG_TABLE.items():
        fam = tag[0]
        tags.append({
            "tag": tag,
            "kind": kind,
            "family": fam,
            "family_name": FAMILY_INFO.get(fam, {}).get("name", fam),
            "desc": TAG_DESCRIPTIONS.get(kind, kind),
        })

    examples: List[Dict[str, Any]] = []
    if EXAMPLES_DIR.is_dir():
        for p in sorted(EXAMPLES_DIR.glob("*.hij")):
            raw = p.read_text(encoding="utf-8")
            ast = parse_program(raw, strict_no_whitespace=True)
            spaced = format_hij(ast, compact=False)
            meta = EXAMPLE_META.get(p.name, {})
            examples.append({
                "file": p.name,
                "title": meta.get("title", p.name),
                "category": meta.get("category", "Contoh"),
                "desc": meta.get("desc", ""),
                "rx_default": meta.get("rx_default", ""),
                "utf8_default": False,
                "letters": len(raw),
                "compact": raw,
                "spaced": spaced,
            })

    bism_ast = HijBuilder.prog(body=[PrintStrStmt(HijBuilder.utf8("بسم"))])
    bism_compact = format_hij(bism_ast, compact=True)
    bism_spaced = format_hij(bism_ast, compact=False)
    examples.append({
        "file": "demo_bism_utf8.hij",
        "title": "17 · Demo Teks Arab UTF-8 (بسم)",
        "category": "UTF-8 & EMITS",
        "desc": (
            "Sumber murni 22 huruf Hijaiyyah yang memancarkan 6 byte UTF-8 "
            "(d8 a8 d8 b3 d9 85) = 'بسم' via EMITS. Aktifkan toggle UTF-8!"
        ),
        "rx_default": "",
        "utf8_default": True,
        "letters": len(bism_compact),
        "compact": bism_compact,
        "spaced": bism_spaced,
    })

    stdlib: List[Dict[str, Any]] = []
    if STDLIB_DIR.is_dir():
        for p in sorted(STDLIB_DIR.glob("*.hij")):
            raw = p.read_text(encoding="utf-8")
            ast = parse_program(raw, strict_no_whitespace=True)
            meta = STDLIB_META.get(p.name, {})
            stdlib.append({
                "file": p.name,
                "hij_name": meta.get("hij_name", p.stem),
                "title": meta.get("title", p.name),
                "desc": meta.get("desc", ""),
                "letters": len(raw),
                "functions": [fn.name for fn in ast.functions],
                "compact": raw,
                "spaced": format_hij(ast, compact=False),
            })

    return {
        "alphabet_28": letters,
        "families": [{"prefix": k, **v} for k, v in FAMILY_INFO.items()],
        "tags": tags,
        "tag_count": len(tags),
        "stdlib_module_map": dict(STDLIB_MODULE_MAP),
        "examples": examples,
        "stdlib": stdlib,
        "hardware_verified": {
            "board": "Tang Nano 20K (GW2A(R)-18(C))",
            "profile": "PRINT32 (Double-Dabble 32-cycle BCD, promoted to rtl/hcpu_top.v)",
            "fmax_mhz": 29.86,
            "target_mhz": 27.00,
            "margin_ns": 3.55,
            "parity_4way": "16/16 PASS (27/27 physical captures)",
            "loader_sha256": PRINT32_LOADER_SHA256,
        },
    }


def execute_source(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Compile, analyze, lower to CellIR, and execute a 28-letter Hijaiyyah program."""
    t0 = time.perf_counter()
    source = str(payload.get("source", ""))
    mode = str(payload.get("mode", "hardware"))
    if mode not in ("hardware", "abstract"):
        mode = "hardware"
    with_rtl = bool(payload.get("with_rtl", False))
    strict_no_ws = bool(payload.get("strict_no_whitespace", False))
    rx_raw = payload.get("rx_input", "")
    if isinstance(rx_raw, str):
        rx_bytes = list(rx_raw.encode("utf-8"))
    elif isinstance(rx_raw, list):
        rx_bytes = [int(x) & 0xFF for x in rx_raw]
    else:
        rx_bytes = []

    if not source.strip():
        return {
            "ok": False,
            "stage": "LEXER",
            "error_type": "EmptySource",
            "error": (
                "Enter a program or select an example."
                if payload.get("lang") == "en"
                else "Kode sumber masih kosong. Pilih contoh atau ketik huruf Hijaiyyah kanonik."
            ),
        }

    # Stage 0: Purity Firewall
    try:
        assert_pure_hijaiyyah(source, allow_whitespace=not strict_no_ws)
    except LisanCodecError as exc:
        return {
            "ok": False,
            "stage": "FIREWALL",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }

    compact_raw = strip_whitespace(source)
    pure_no_ws = compact_raw == source

    # Stage 1–2: Lexer + Parser
    try:
        tokens = tokenize(source, strict_no_whitespace=strict_no_ws)
        ws_ok = whitespace_invariant(source)
        ast = parse_program(source, strict_no_whitespace=strict_no_ws)
    except (LisanLexError, LisanParseError, LisanCodecError) as exc:
        return {
            "ok": False,
            "stage": "PARSER",
            "error_type": type(exc).__name__,
            "error": str(exc),
        }

    compact_fmt = format_hij(ast, compact=True)
    spaced_fmt = format_hij(ast, compact=False)

    token_rows = [
        {
            "index": i,
            "kind": tok.kind,
            "raw": tok.raw,
            "tag": tok.raw[:2],
            "value": str(tok.value) if tok.value is not None else "",
            "desc": TAG_DESCRIPTIONS.get(tok.kind, tok.kind),
        }
        for i, tok in enumerate(tokens[:400])
    ]

    # Stage 3: Semantic Analysis
    search_dirs = [EXAMPLES_DIR, STDLIB_DIR]
    try:
        sem = analyze_program(ast, search_dirs=search_dirs)
    except LisanSemanticError as exc:
        return {
            "ok": False,
            "stage": "SEMANTIC",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "compact_source": compact_fmt,
            "spaced_source": spaced_fmt,
            "tokens": token_rows,
            "token_count": len(tokens),
        }

    # Stage 4: CellIR Lowering
    cell_ir_info: Dict[str, Any] = {}
    try:
        ir_graph = lower_to_cell_ir(sem)
        provenance_letters = sorted({
            str(n.provenance_note)
            for n in ir_graph.nodes.values()
            if n.provenance_note
        })
        cell_ir_info = {
            "ok": True,
            "source_language": ir_graph.source_language,
            "node_count": len(ir_graph.nodes),
            "subroutine_count": len(ir_graph.subroutines),
            "provenance_ids": provenance_letters,
        }
    except Exception as exc:
        cell_ir_info = {"ok": False, "error": str(exc)}

    # Abstract mode (unbounded Z & memory, e.g., Minsky > 32-bit)
    if mode == "abstract":
        try:
            ev = evaluate_hij(
                compact_fmt,
                search_dirs=search_dirs,
                mode="abstract",
                rx_input=rx_bytes,
                max_steps=800_000,
            )
        except Exception as exc:
            return {
                "ok": False,
                "stage": "EVALUATOR",
                "error_type": type(exc).__name__,
                "error": str(exc),
            }
        uart_hex = bytes(ev.uart).hex()
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "ok": True,
            "mode": "abstract",
            "elapsed_ms": elapsed_ms,
            "purity": {
                "pure_28_letters": True,
                "pure_no_whitespace": pure_no_ws,
                "ws_invariant": ws_ok,
                "letter_count": len(compact_fmt),
                "input_chars": len(source),
            },
            "compact_source": compact_fmt,
            "spaced_source": spaced_fmt,
            "token_count": len(tokens),
            "tokens": token_rows,
            "semantic": {
                "loaded_modules": list(sem.loaded_modules),
                "functions": [fn.name for fn in sem.linked_program.functions],
                "structs": [st.name for st in sem.linked_program.structs],
                "globals_count": len(sem.linked_program.globals),
            },
            "cell_ir": cell_ir_info,
            "compilation": None,
            "evaluator": {
                "engine": "Evaluator (Abstract ℤ)",
                "halted": ev.halted,
                "prints": [str(v) for v in ev.prints],
                "text": ev.text,
                "utf8_text": _decode_utf8_from_hex(uart_hex),
                "uart_hex": uart_hex,
                "cycles": ev.steps,
                "error": "" if ev.exit_code == 0 else f"exit_code={ev.exit_code}",
            },
            "hvm": None,
            "rtl": None,
            "two_way_parity": None,
            "three_way_parity": None,
        }

    # Hardware mode: full chain Eval -> HVM -> optional HCPU RTL
    rtl_avail, _ = _find_iverilog()
    run_rtl = with_rtl and rtl_avail
    try:
        res = run_full_chain(
            compact_fmt,
            search_dirs=search_dirs,
            rx_input=rx_bytes,
            with_rtl=run_rtl,
            with_fpga=False,
            max_cycles=300_000,
            max_hvm_steps=600_000,
            strict_no_whitespace=True,
        )
    except Exception as exc:
        return {
            "ok": False,
            "stage": "COMPILER_OR_RUNTIME",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "compact_source": compact_fmt,
            "spaced_source": spaced_fmt,
            "tokens": token_rows,
            "token_count": len(tokens),
        }

    two_way = (
        res.evaluator.halted
        and res.hvm.halted
        and res.evaluator.uart_hex is not None
        and res.evaluator.uart_hex == res.hvm.uart_hex
        and res.evaluator.prints == res.hvm.prints
        and res.evaluator.text == res.hvm.text
    )

    def _pack_eng(eng: Any) -> Optional[Dict[str, Any]]:
        if eng is None:
            return None
        return {
            "engine": eng.engine,
            "halted": eng.halted,
            "prints": [str(v) for v in eng.prints],
            "text": eng.text,
            "utf8_text": _decode_utf8_from_hex(eng.uart_hex),
            "uart_hex": eng.uart_hex or "",
            "cycles": eng.cycles,
            "error": eng.error,
        }

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    return {
        "ok": True,
        "mode": "hardware",
        "elapsed_ms": elapsed_ms,
        "rtl_available": rtl_avail,
        "rtl_requested": with_rtl,
        "purity": {
            "pure_28_letters": True,
            "pure_no_whitespace": pure_no_ws,
            "ws_invariant": ws_ok,
            "letter_count": len(compact_fmt),
            "input_chars": len(source),
        },
        "compact_source": compact_fmt,
        "spaced_source": spaced_fmt,
        "token_count": res.token_count,
        "tokens": token_rows,
        "semantic": {
            "loaded_modules": list(res.semantic.loaded_modules),
            "functions": [fn.name for fn in res.semantic.linked_program.functions],
            "structs": [st.name for st in res.semantic.linked_program.structs],
            "globals_count": len(res.semantic.linked_program.globals),
        },
        "cell_ir": cell_ir_info,
        "compilation": {
            "code_words": res.compiled.code_words,
            "static_ram_words": res.compiled.static_ram_words,
            "hpg1_sha256": res.hpg1_sha256,
            "hpg1_raw_ok": res.hpg1_raw_ok,
            "hpg1_raw_reason": res.hpg1_raw_reason,
            "hpg1_overlay_ok": res.hpg1_overlay_ok,
            "hpg1_overlay_reason": res.hpg1_overlay_reason,
            "native_opcodes": list(res.compiled.used_native_opcodes),
            "helpers": list(res.compiled.used_helpers),
            "assembly": "\n".join(res.compiled.assembly_lines),
        },
        "evaluator": _pack_eng(res.evaluator),
        "hvm": _pack_eng(res.hvm),
        "rtl": _pack_eng(res.rtl),
        "two_way_parity": two_way,
        "three_way_parity": res.three_way_parity if res.rtl is not None else None,
    }


def run_minsky_experiment(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Run a two-counter experiment and compare it with its arithmetic oracle."""
    try:
        return _minsky_result(payload)
    except Exception as exc:
        return {"ok": False, "stage": "MINSKY", "error_type": type(exc).__name__, "error": str(exc)}


def _minsky_result(payload: Dict[str, Any]) -> Dict[str, Any]:
    preset = str(payload.get("preset", "add"))
    mode = str(payload.get("mode", "abstract"))
    with_rtl = bool(payload.get("with_rtl", False))
    if preset not in ("add", "full16", "double4x") or mode not in ("abstract", "hardware"):
        raise ValueError("Choose a supported tape and execution mode.")

    def counter(name: str, default: int) -> int:
        raw = str(payload.get(name, default)).strip()
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError(f"{name} must be a non-negative integer.")
        value = int(raw)
        if value >= 28**28:
            raise ValueError(f"{name} exceeds the 28-digit base-28 literal limit.")
        if mode == "hardware" and value > 0xFFFF_FFFF:
            raise ValueError(f"{name} exceeds 32 bits. Choose abstract mode.")
        return value

    c0 = counter("c0", 5000) if preset != "full16" else 0
    c1 = counter("c1", 1 << 35 if mode == "abstract" else 0) if preset == "add" else 0
    if c0 > 20_000:
        raise ValueError("Interactive runs require c0 at most 20,000.")
    minsky_src = (EXAMPLES_DIR / "16_minsky_universal.hij").read_text(encoding="utf-8")
    if preset == "full16":
        result = execute_source({
            "source": minsky_src,
            "mode": "hardware" if mode == "hardware" else "abstract",
            "with_rtl": with_rtl and mode == "hardware",
        })
        result["minsky_meta"] = {
            "preset": "full16",
            "c0": "7 (Prog A), 9 (Prog B)",
            "c1": "5 (Prog A), 0 (Prog B)",
            "out_reg": 0,
            "tape_instructions": 10,
            "expected_formula": "Prog A: 7 + 5 = 12 | Prog B: 9 × 2 × 2 = 36",
            "exceeds_32bit": False,
            "pure_letter_count": len(minsky_src),
        }
        return _compare_minsky(result, ["12", "36"])

    base_ast = parse_program(minsky_src, strict_no_whitespace=True)
    minsky_fn = base_ast.functions[0]  # منس(tape, c0, c1, out_reg)

    if preset == "double4x":
        tape = [
            (2, 0, 3, 1),  # 0: JZDEC(c0, zero->3, nz->1)
            (1, 1, 2, 0),  # 1: INC(c1, ->2)
            (1, 1, 0, 0),  # 2: INC(c1, ->0)
            (2, 1, 6, 4),  # 3: JZDEC(c1, zero->6, nz->4)
            (1, 0, 5, 0),  # 4: INC(c0, ->5)
            (1, 0, 3, 0),  # 5: INC(c0, ->3)
            (0, 0, 0, 0),  # 6: HALT
        ]
        out_reg = 0
        expected_formula = f"4 × {c0} = {4 * c0}"
        c1_init = 0
    else:
        tape = [
            (2, 0, 2, 1),  # 0: JZDEC(c0, zero->2, nz->1)
            (1, 1, 0, 0),  # 1: INC(c1, ->0)
            (0, 0, 0, 0),  # 2: HALT
        ]
        out_reg = 1
        expected_formula = f"{c0} + {c1} = {c0 + c1}"
        c1_init = c1

    body: List[Stmt] = []
    for idx, (op, reg, t0, t1) in enumerate(tape):
        base = idx * 4
        body.append(
            IndexAssignStmt(HijBuilder.v("طب"), HijBuilder.num(base + 0), HijBuilder.num(op))
        )
        body.append(
            IndexAssignStmt(HijBuilder.v("طب"), HijBuilder.num(base + 1), HijBuilder.num(reg))
        )
        body.append(
            IndexAssignStmt(HijBuilder.v("طب"), HijBuilder.num(base + 2), HijBuilder.num(t0))
        )
        body.append(
            IndexAssignStmt(HijBuilder.v("طب"), HijBuilder.num(base + 3), HijBuilder.num(t1))
        )

    body.append(
        PrintIntStmt(
            HijBuilder.call(
                minsky_fn.name,
                HijBuilder.v("طب"),
                HijBuilder.num(c0),
                HijBuilder.num(c1_init),
                HijBuilder.num(out_reg),
            )
        )
    )

    prog = HijBuilder.prog(
        globals_=[ArrayDecl(HijBuilder.t("int"), "طب", max(16, len(tape) * 4))],
        functions=[minsky_fn],
        body=body,
    )
    pure_src = format_hij(prog, compact=True)
    result = execute_source({
        "source": pure_src,
        "mode": mode,
        "with_rtl": with_rtl and mode == "hardware",
        "strict_no_whitespace": True,
    })
    mathematical = 4 * c0 if preset == "double4x" else c0 + c1
    expected = mathematical if mode == "abstract" else mathematical & 0xFFFF_FFFF
    if mathematical != expected:
        expected_formula += f" → {expected} (32-bit wrap)"
    ev_prints = (result.get("evaluator") or {}).get("prints", [])
    exceeds_32 = any(int(v) > 0xFFFF_FFFF for v in ev_prints)
    result["minsky_meta"] = {
        "preset": preset,
        "c0": str(c0),
        "c1": str(c1_init),
        "out_reg": out_reg,
        "tape_instructions": len(tape),
        "expected_formula": expected_formula,
        "exceeds_32bit": exceeds_32,
        "pure_letter_count": len(pure_src),
    }
    return _compare_minsky(result, [str(expected)])


def _compare_minsky(result: Dict[str, Any], expected: List[str]) -> Dict[str, Any]:
    meta = result["minsky_meta"]
    meta["expected_prints"] = expected
    engines = ["evaluator"]
    if result.get("mode") == "hardware":
        engines.append("hvm")
    if result.get("rtl") is not None:
        engines.append("rtl")
    meta["matches_expected"] = all(
        (result.get(name) or {}).get("prints") == expected for name in engines
    )
    if result.get("ok") and not meta["matches_expected"]:
        result.update(ok=False, stage="MINSKY", error="Output differs from the expected result.")
    return result


def encode_helper(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Encode integers, ASCII/UTF-8 strings, or format Hijaiyyah source."""
    kind = str(payload.get("kind", "num"))
    try:
        if kind == "num":
            n = int(str(payload.get("value", "0")).strip())
            encoded = encode_numeral(n)
            return {"ok": True, "kind": "num", "input": str(n), "encoded": encoded}
        if kind == "str_ascii":
            text = str(payload.get("value", ""))
            encoded = encode_string(text)
            return {"ok": True, "kind": "str_ascii", "input": text, "encoded": encoded}
        if kind == "str_utf8":
            text = str(payload.get("value", ""))
            lit = HijBuilder.utf8(text)
            encoded = encode_string(lit.value)
            prog = HijBuilder.prog(body=[PrintStrStmt(lit)])
            return {
                "ok": True,
                "kind": "str_utf8",
                "input": text,
                "utf8_hex": text.encode("utf-8").hex(),
                "encoded": encoded,
                "program_compact": format_hij(prog, compact=True),
                "program_spaced": format_hij(prog, compact=False),
            }
        if kind == "format":
            src = str(payload.get("source", ""))
            compact = bool(payload.get("compact", True))
            ast = parse_program(src, strict_no_whitespace=False)
            return {
                "ok": True,
                "kind": "format",
                "formatted": format_hij(ast, compact=compact),
            }
        return {"ok": False, "error": f"Unknown encode kind: {kind}"}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


_CATALOG_CACHE: Optional[Dict[str, Any]] = None


def get_catalog() -> Dict[str, Any]:
    global _CATALOG_CACHE
    if _CATALOG_CACHE is None:
        _CATALOG_CACHE = build_catalog()
    return _CATALOG_CACHE


class LisanAPIHandler(BaseHTTPRequestHandler):
    """JSON HTTP handler for the local Bahasa Hijaiyyah IDE bridge."""

    def _send_json(self, status: int, body: Dict[str, Any]) -> None:
        raw = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self) -> None:
        self._send_json(HTTPStatus.OK, {"ok": True})

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/lisan/health":
            rtl_ok, iv_path = _find_iverilog()
            self._send_json(HTTPStatus.OK, {
                "ok": True,
                "engine": "hijaiyyah.lisan",
                "python": sys.version.split()[0],
                "rtl_available": rtl_ok,
                "iverilog": iv_path,
                "tag_count": len(TAG_TABLE),
                "alphabet_size": len(ALPHABET_28),
            })
            return
        if path == "/api/lisan/catalog":
            self._send_json(HTTPStatus.OK, get_catalog())
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Not found: {path}"})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8"))
        except json.JSONDecodeError as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return

        if path == "/api/lisan/run":
            self._send_json(HTTPStatus.OK, execute_source(payload))
            return
        if path == "/api/lisan/minsky":
            self._send_json(HTTPStatus.OK, run_minsky_experiment(payload))
            return
        if path == "/api/lisan/encode":
            self._send_json(HTTPStatus.OK, encode_helper(payload))
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"ok": False, "error": f"Not found: {path}"})

    def log_message(self, format: str, *args: Any) -> None:
        return


def serve(host: str = "127.0.0.1", port: int = 8788) -> None:
    """Start the threaded local HTTP API server."""
    _find_iverilog()
    get_catalog()
    server = ThreadingHTTPServer((host, port), LisanAPIHandler)
    print(f"Lisan Web API listening on http://{host}:{port}/api/lisan/health", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Local HTTP API for Bahasa Hijaiyyah (Lisan) in hom-gui"
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8788)
    parser.add_argument(
        "--export-catalog",
        type=Path,
        default=None,
        help="Write static JSON catalog and exit",
    )
    args = parser.parse_args(argv)

    if args.export_catalog is not None:
        args.export_catalog.parent.mkdir(parents=True, exist_ok=True)
        args.export_catalog.write_text(
            json.dumps(get_catalog(), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"WROTE {args.export_catalog}")
        return 0

    serve(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
