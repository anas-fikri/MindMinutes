"""Kata sandi: scrypt (stdlib, tanpa dependensi baru) sesuai OWASP Password Storage Cheat Sheet (N=2^17, r=8, p=1).

Format tersimpan: scrypt$<logN>$<r>$<p>$<garam b64>$<hash b64>. Parameter ikut disimpan, jadi biaya bisa dinaikkan
kapan saja tanpa memutus hash lama. Kebijakan: NIST SP 800-63B (panjang minimum, tanpa aturan komposisi, tolak sandi umum).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os

MIN_LEN, MAX_LEN = 10, 128
# Daftar pendek sandi yang paling sering bocor/ditebak (termasuk pola lokal). Bukan pengganti daftar kebocoran lengkap.
COMMON = {
    "password123", "password1234", "1234567890", "12345678910", "qwerty12345", "qwertyuiop", "1q2w3e4r5t", "abcd123456",
    "iloveyou123", "admin12345", "administrator", "welcome123", "passw0rd123", "indonesia123", "bismillah123",
    "jakarta123", "surabaya123", "rahasia123", "sayang12345", "katasandi123", "00000000000", "1111111111", "123123123123",
}
_B64 = lambda b: base64.b64encode(b).decode()  # noqa: E731


def hash_password(password: str, log_n: int = 17) -> str:
    salt = os.urandom(16)
    n, r, p = 2 ** log_n, 8, 1
    dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, maxmem=256 * 1024 * 1024, dklen=32)
    return f"scrypt${log_n}${r}${p}${_B64(salt)}${_B64(dk)}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, log_n, r, p, salt, dk = stored.split("$")
        if algo != "scrypt":
            return False
        got = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt), n=2 ** int(log_n), r=int(r), p=int(p),
                             maxmem=256 * 1024 * 1024, dklen=32)
        return hmac.compare_digest(got, base64.b64decode(dk))
    except (ValueError, TypeError):
        return False


_DUMMY: dict[int, str] = {}


def dummy_verify(log_n: int) -> None:
    """Samakan waktu respons saat akun tidak ada (anti-enumerasi lewat timing)."""
    if log_n not in _DUMMY:
        _DUMMY[log_n] = hash_password("dummy-password-for-timing", log_n)
    verify_password("x" * 12, _DUMMY[log_n])


def password_problem(password: str, email: str) -> str | None:
    """None bila layak; selain itu kode alasan untuk UI."""
    if len(password) < MIN_LEN:
        return "too_short"
    if len(password) > MAX_LEN:
        return "too_long"
    low = password.lower()
    if low in COMMON or len(set(low)) < 4:
        return "too_common"
    local = email.split("@", 1)[0].lower()
    if len(local) >= 4 and local in low:
        return "contains_email"
    return None
