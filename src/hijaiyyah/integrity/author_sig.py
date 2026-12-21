"""
RFC 8032 Ed25519 Author Signature Verification for MA-SIG.
==========================================================
Zero-dependency, pure-Python Ed25519 signature verifier used to
cryptographically verify the ``MA-SIG`` author release seal
(``release/HL-18E-v1.0/RELEASE_SEAL.txt`` + ``RELEASE_SEAL.txt.sig`` +
``MA-SIG.pub.pem``) against the live Master Table, ROM, and release files.

The private signing key lives strictly outside the repository; only the
Ed25519 public key and detached signature are stored here.
"""

from __future__ import annotations

import base64
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple

from ..core.master_table import MASTER_TABLE, MasterTable
from ..core.rom import pack_rom, rom_sha256

# ── Canonical MA-SIG public key metadata ─────────────────────────

AUTHOR_KEY_ID = "MA-SIG"
AUTHOR_NAME = "Maulana Amratulloh"
AUTHOR_ROLE = "Inventor & Chief Architect"
RELEASE_ID = "HM-28-v1.0-HC18D-B84D025"
AUTHOR_KEY_ALGORITHM = "Ed25519"
AUTHOR_PUBKEY_HEX = "0a7d4d4e56787a1e99add43b25bad2ff02ee687f2bbe6933ea5c184959d28c6d"
AUTHOR_KEY_SHA256 = "b89633a5c324a3bf380d6ac66401629d1592411fa766272f015c8eb8d103d410"

_ED25519_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")

# ── RFC 8032 Ed25519 field & curve constants ─────────────────────

_P = (1 << 255) - 19
_L = (1 << 252) + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_I = pow(2, (_P - 1) // 4, _P)

_Point = Tuple[int, int, int, int]  # Extended twisted Edwards (X, Y, Z, T)


def _point_add(p1: _Point, p2: _Point) -> _Point:
    x1, y1, z1, t1 = p1
    x2, y2, z2, t2 = p2
    a = ((y1 - x1) * (y2 - x2)) % _P
    b = ((y1 + x1) * (y2 + x2)) % _P
    c = (2 * _D * t1 * t2) % _P
    d = (2 * z1 * z2) % _P
    e = (b - a) % _P
    f = (d - c) % _P
    g = (d + c) % _P
    h = (b + a) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _point_double(pt: _Point) -> _Point:
    x1, y1, z1, _ = pt
    a = (x1 * x1) % _P
    b = (y1 * y1) % _P
    c = (2 * z1 * z1) % _P
    h = (a + b) % _P
    e = (h - pow((x1 + y1) % _P, 2, _P)) % _P
    g = (a - b) % _P
    f = (c + g) % _P
    return ((e * f) % _P, (g * h) % _P, (f * g) % _P, (e * h) % _P)


def _scalar_mult(scalar: int, pt: _Point) -> _Point:
    res: _Point = (0, 1, 1, 0)
    addend = pt
    k = scalar
    while k > 0:
        if k & 1:
            res = _point_add(res, addend)
        addend = _point_double(addend)
        k >>= 1
    return res


def _point_equal(p1: _Point, p2: _Point) -> bool:
    x1, y1, z1, _ = p1
    x2, y2, z2, _ = p2
    return (x1 * z2 - x2 * z1) % _P == 0 and (y1 * z2 - y2 * z1) % _P == 0


def _recover_x(y: int, sign: int) -> Optional[int]:
    if y >= _P:
        return None
    u = (y * y - 1) % _P
    v = (_D * y * y + 1) % _P
    v3 = pow(v, 3, _P)
    v7 = (v3 * v3 * v) % _P
    x = (u * v3 * pow((u * v7) % _P, (_P - 5) // 8, _P)) % _P
    vx2 = (v * x * x) % _P
    if vx2 == u:
        pass
    elif vx2 == (-u) % _P:
        x = (x * _I) % _P
    else:
        return None
    if x == 0 and sign == 1:
        return None
    if (x & 1) != sign:
        x = _P - x
    return x


def _decode_point(raw: bytes) -> Optional[_Point]:
    if len(raw) != 32:
        return None
    val = int.from_bytes(raw, "little")
    sign = (val >> 255) & 1
    y = val & ((1 << 255) - 1)
    x = _recover_x(y, sign)
    if x is None:
        return None
    return (x, y, 1, (x * y) % _P)


def _make_base_point() -> _Point:
    by = (4 * pow(5, _P - 2, _P)) % _P
    bx = _recover_x(by, 0)
    assert bx is not None
    return (bx, by, 1, (bx * by) % _P)


_BASE_POINT: _Point = _make_base_point()


def ed25519_verify(public_key: bytes, message: bytes, signature: bytes) -> bool:
    """Verify an RFC 8032 Ed25519 detached signature over ``message``."""
    if len(public_key) != 32 or len(signature) != 64:
        return False
    a_pt = _decode_point(public_key)
    r_pt = _decode_point(signature[:32])
    if a_pt is None or r_pt is None:
        return False
    s_int = int.from_bytes(signature[32:], "little")
    if s_int >= _L:
        return False
    h_digest = hashlib.sha512(signature[:32] + public_key + message).digest()
    k = int.from_bytes(h_digest, "little") % _L
    lhs = _scalar_mult(s_int, _BASE_POINT)
    rhs = _point_add(r_pt, _scalar_mult(k, a_pt))
    return _point_equal(lhs, rhs)


def load_ed25519_pubkey_pem(pem_path: Path) -> bytes:
    """Parse an X.509 SPKI Ed25519 PEM file and return the raw 32-byte key."""
    lines = [
        line.strip()
        for line in pem_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("-----")
    ]
    spki = base64.b64decode("".join(lines), validate=True)
    if len(spki) != 44 or not spki.startswith(_ED25519_SPKI_PREFIX):
        raise ValueError("Invalid Ed25519 SPKI public key")
    return spki[12:]


def parse_release_seal(seal_bytes: bytes) -> Dict[str, str]:
    """Parse ``Key: Value`` fields from ``RELEASE_SEAL.txt``."""
    fields: Dict[str, str] = {}
    for line in seal_bytes.decode("utf-8").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            fields[k.strip()] = v.strip()
    return fields


@dataclass(frozen=True)
class AuthorSigResult:
    """Result of cryptographic verification of the MA-SIG author seal."""

    ok: bool
    key_id: str
    algorithm: str
    pubkey_sha256: str
    seal_sha256: str
    detail: str


def verify_author_signature(
    repo_root: Optional[Path] = None,
    *,
    table: MasterTable = MASTER_TABLE,
    expected_pubkey_sha256: str = AUTHOR_KEY_SHA256,
) -> AuthorSigResult:
    """
    Cryptographically verify the ``MA-SIG`` Ed25519 release seal and ensure
    all bound SHA-256 digests match the live dataset, ROM, and release files.
    """
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[3]
    rel_dir = root / "release" / "HL-18E-v1.0"
    pub_path = rel_dir / "MA-SIG.pub.pem"
    seal_path = rel_dir / "RELEASE_SEAL.txt"
    sig_path = rel_dir / "RELEASE_SEAL.txt.sig"

    for req in (pub_path, seal_path, sig_path):
        if not req.is_file():
            return AuthorSigResult(
                ok=False,
                key_id=AUTHOR_KEY_ID,
                algorithm=AUTHOR_KEY_ALGORITHM,
                pubkey_sha256="",
                seal_sha256="",
                detail=f"Missing signature artifact: {req.relative_to(root).as_posix()}",
            )

    try:
        raw_pub = load_ed25519_pubkey_pem(pub_path)
    except Exception as exc:
        return AuthorSigResult(
            ok=False,
            key_id=AUTHOR_KEY_ID,
            algorithm=AUTHOR_KEY_ALGORITHM,
            pubkey_sha256="",
            seal_sha256="",
            detail=f"Malformed public key: {exc}",
        )

    pub_fp = hashlib.sha256(raw_pub).hexdigest()
    seal_bytes = seal_path.read_bytes()
    seal_fp = hashlib.sha256(seal_bytes).hexdigest()
    sig_bytes = sig_path.read_bytes()

    if pub_fp != expected_pubkey_sha256:
        return AuthorSigResult(
            ok=False,
            key_id=AUTHOR_KEY_ID,
            algorithm=AUTHOR_KEY_ALGORITHM,
            pubkey_sha256=pub_fp,
            seal_sha256=seal_fp,
            detail=f"Public key fingerprint mismatch: {pub_fp[:16]}…",
        )

    if not ed25519_verify(raw_pub, seal_bytes, sig_bytes):
        return AuthorSigResult(
            ok=False,
            key_id=AUTHOR_KEY_ID,
            algorithm=AUTHOR_KEY_ALGORITHM,
            pubkey_sha256=pub_fp,
            seal_sha256=seal_fp,
            detail="Ed25519 cryptographic signature verification FAILED",
        )

    fields = parse_release_seal(seal_bytes)
    live_dataset = table.compute_sha256()
    live_rom = rom_sha256(pack_rom([list(e.vector) for e in table.all_entries()]))

    expected_fields = {
        "Release-ID": RELEASE_ID,
        "Author": AUTHOR_NAME,
        "Role": AUTHOR_ROLE,
        "Author-Key-ID": AUTHOR_KEY_ID,
        "Algorithm": AUTHOR_KEY_ALGORITHM,
        "Public-Key-Hex": raw_pub.hex(),
        "Public-Key-SHA256": pub_fp,
        "Dataset-SHA256": live_dataset,
        "ROM-SHA256": live_rom,
    }
    for key_name, expected_val in expected_fields.items():
        if fields.get(key_name) != expected_val:
            return AuthorSigResult(
                ok=False,
                key_id=AUTHOR_KEY_ID,
                algorithm=AUTHOR_KEY_ALGORITHM,
                pubkey_sha256=pub_fp,
                seal_sha256=seal_fp,
                detail=f"Signed seal field mismatch for {key_name}",
            )

    bound_files = [
        ("Certificate-SHA256", rel_dir / "CERTIFICATE.json"),
        ("Manifest-SHA256", rel_dir / "MANIFEST.json"),
        ("Patent-Release-SHA256", rel_dir / "PATENT_RELEASE.md"),
    ]
    for field_name, fpath in bound_files:
        if not fpath.is_file():
            return AuthorSigResult(
                ok=False,
                key_id=AUTHOR_KEY_ID,
                algorithm=AUTHOR_KEY_ALGORITHM,
                pubkey_sha256=pub_fp,
                seal_sha256=seal_fp,
                detail=f"Missing signed target: {fpath.name}",
            )
        actual_sha = hashlib.sha256(fpath.read_bytes()).hexdigest()
        if fields.get(field_name) != actual_sha:
            return AuthorSigResult(
                ok=False,
                key_id=AUTHOR_KEY_ID,
                algorithm=AUTHOR_KEY_ALGORITHM,
                pubkey_sha256=pub_fp,
                seal_sha256=seal_fp,
                detail=f"Signed artifact modified: {fpath.name}",
            )

    return AuthorSigResult(
        ok=True,
        key_id=AUTHOR_KEY_ID,
        algorithm=AUTHOR_KEY_ALGORITHM,
        pubkey_sha256=pub_fp,
        seal_sha256=seal_fp,
        detail=(
            f"Ed25519 verified ({AUTHOR_KEY_ID})   "
            f"pubkey SHA-256 {pub_fp}\n"
            f"       seal SHA-256   {seal_fp}"
        ),
    )
