"""Penyimpanan berkas terenkripsi at-rest (AES-256-GCM) untuk audio rapat & bukti persetujuan.

Format berkas: b"MM1" + nonce(12) + ciphertext+tag. AAD = path relatif, sehingga berkas
tidak bisa ditukar diam-diam antar rekaman.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import get_settings

MAGIC = b"MM1"


class EncryptedFileStore:
    def __init__(self, root: Path, key: bytes):
        self.root = root
        self.aead = AESGCM(key)
        root.mkdir(parents=True, exist_ok=True)

    def _abs(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root.resolve() not in p.parents:
            raise ValueError("path di luar storage")
        return p

    def write(self, rel: str, data: bytes) -> tuple[int, str]:
        p = self._abs(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        nonce = os.urandom(12)
        blob = MAGIC + nonce + self.aead.encrypt(nonce, data, rel.encode())
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_bytes(blob)
        tmp.replace(p)  # atomik
        return len(data), hashlib.sha256(data).hexdigest()

    def read(self, rel: str) -> bytes:
        blob = self._abs(rel).read_bytes()
        if not blob.startswith(MAGIC):
            raise ValueError("format berkas tidak dikenal")
        return self.aead.decrypt(blob[3:15], blob[15:], rel.encode())

    def delete_tree(self, rel_dir: str) -> int:
        d = self._abs(rel_dir)
        n = 0
        if d.exists():
            for f in sorted(d.rglob("*"), reverse=True):
                if f.is_file():
                    f.unlink(); n += 1
                else:
                    f.rmdir()
            d.rmdir()
        return n


def audio_store() -> EncryptedFileStore:
    s = get_settings()
    return EncryptedFileStore(s.data_dir / "audio", s.key("storage"))


def evidence_store() -> EncryptedFileStore:
    """Bukti persetujuan lisan: terpisah dari audio rapat, retensi mengikuti kebijakan bukti consent."""
    s = get_settings()
    return EncryptedFileStore(s.data_dir / "consent-evidence", s.key("storage"))
