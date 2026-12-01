"""Vault biometrik (P3): database & kunci TERPISAH, vektor terenkripsi, tidak pernah dikirim lewat API.

Hanya tiga operasi yang keluar dari modul ini: enroll, delete, match (mengembalikan person_id + skor).
Pencocokan HANYA terhadap roster tertutup yang sudah difilter consent oleh pemanggil.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import datetime

import numpy as np
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import DateTime, Integer, LargeBinary, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .config import get_settings
from .db import VaultBase
from .models import utcnow


class Voiceprint(VaultBase):
    __tablename__ = "voiceprints"
    person_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    model: Mapped[str] = mapped_column(String(64))
    dim: Mapped[int] = mapped_column(Integer)
    vector_enc: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


@dataclass
class Match:
    person_id: str | None
    score: float
    second_score: float
    reason: str  # matched | below_threshold | low_margin | no_roster


class Vault:
    def __init__(self, session: Session, key: bytes | None = None):
        self.s = session
        self.aead = AESGCM(key or get_settings().key("vault"))

    def _enc(self, person_id: str, v: np.ndarray) -> bytes:
        nonce = os.urandom(12)
        return nonce + self.aead.encrypt(nonce, v.astype(np.float32).tobytes(), person_id.encode())

    def _dec(self, vp: Voiceprint) -> np.ndarray:
        raw = self.aead.decrypt(vp.vector_enc[:12], vp.vector_enc[12:], vp.person_id.encode())
        return np.frombuffer(raw, dtype=np.float32)

    def enroll(self, person_id: str, vector: np.ndarray, model: str) -> None:
        v = vector / (np.linalg.norm(vector) + 1e-12)
        vp = self.s.get(Voiceprint, person_id) or Voiceprint(person_id=person_id)
        vp.model, vp.dim, vp.vector_enc, vp.created_at = model, int(v.shape[0]), self._enc(person_id, v), utcnow()
        self.s.add(vp)
        self.s.flush()

    def delete(self, person_id: str) -> bool:
        vp = self.s.get(Voiceprint, person_id)
        if vp:
            self.s.delete(vp)
            self.s.flush()
        return vp is not None

    def nearest(self, vector: np.ndarray, exclude: str) -> tuple[str | None, float]:
        """Sidik suara orang LAIN yang paling mirip (untuk menolak pendaftaran dengan suara orang yang sudah terdaftar)."""
        q = vector / (np.linalg.norm(vector) + 1e-12)
        best: tuple[str | None, float] = (None, -1.0)
        for vp in self.s.scalars(select(Voiceprint).where(Voiceprint.person_id != exclude)):
            sc = float(q @ self._dec(vp))
            if sc > best[1]:
                best = (vp.person_id, sc)
        return best

    def has(self, person_id: str) -> bool:
        return self.s.get(Voiceprint, person_id) is not None

    def match(self, vector: np.ndarray, roster: list[str], threshold: float, margin: float) -> Match:
        """Closed-roster: threshold + aturan margin (suara mirip → needs_review, bukan nama salah)."""
        vps = list(self.s.scalars(select(Voiceprint).where(Voiceprint.person_id.in_(roster)))) if roster else []
        if not vps:
            return Match(None, 0.0, 0.0, "no_roster")
        q = vector / (np.linalg.norm(vector) + 1e-12)
        scored = sorted(((float(q @ self._dec(vp)), vp) for vp in vps), key=lambda x: -x[0])
        best, vp = scored[0]
        second = scored[1][0] if len(scored) > 1 else -1.0
        if best < threshold:
            return Match(None, best, second, "below_threshold")
        if best - second < margin:
            return Match(None, best, second, "low_margin")
        vp.last_used_at = utcnow()
        return Match(vp.person_id, best, second, "matched")
