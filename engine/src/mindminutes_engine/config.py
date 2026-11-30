"""Konfigurasi dari environment (prefix MM_). Semua default aman untuk dev lokal."""
from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(f"MM_{name}", default)


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA_DIR", "./data")).resolve())
    database_url: str = field(default_factory=lambda: _env("DATABASE_URL", ""))
    # Vault biometrik: database TERPISAH (P3). Di produksi: instance/kredensial berbeda.
    vault_database_url: str = field(default_factory=lambda: _env("VAULT_DATABASE_URL", ""))
    public_base_url: str = field(default_factory=lambda: _env("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/"))
    cors_origins: tuple[str, ...] = field(default_factory=lambda: tuple(o for o in _env("CORS_ORIGINS", "http://localhost:5173,http://localhost:4173,http://localhost:5174,http://localhost:4174").split(",") if o))
    # Pipeline (semua lokal, D-001 & D-006)
    asr: str = field(default_factory=lambda: _env("ASR", "fake"))  # fake | whisper | qwen
    asr_model: str = field(default_factory=lambda: _env("ASR_MODEL", ""))
    vad: str = field(default_factory=lambda: _env("VAD", "auto"))  # auto (Silero bila ada) | silero | energy
    diarizer: str = field(default_factory=lambda: _env("DIARIZER", "auto"))  # auto | simple | single
    # Glosarium sebagai hotwords/context ASR. DEFAULT MATI: uji 30 Nov 2026 menunjukkan Whisper menghalusinasikan
    # istilah glosarium ("POD Rungkut Surabaya") pada audio tidak jelas. Koreksi glosarium pasca-ASR tetap jalan.
    asr_glossary_hint: bool = field(default_factory=lambda: _env("ASR_GLOSSARY_HINT", "0") == "1")
    wespeaker_onnx: str = field(default_factory=lambda: _env("WESPEAKER_ONNX", ""))
    identify_threshold: float = field(default_factory=lambda: float(_env("IDENTIFY_THRESHOLD", "0.60")))
    identify_margin: float = field(default_factory=lambda: float(_env("IDENTIFY_MARGIN", "0.08")))
    max_chunk_bytes: int = field(default_factory=lambda: int(_env("MAX_CHUNK_BYTES", str(5 * 1024 * 1024))))
    timezone: str = field(default_factory=lambda: _env("TIMEZONE", "Asia/Jakarta"))
    guest_link_minutes: int = field(default_factory=lambda: int(_env("GUEST_LINK_MINUTES", "15")))
    voiceprint_idle_days: int = field(default_factory=lambda: int(_env("VOICEPRINT_IDLE_DAYS", "365")))
    # LLM generatif: TIDAK diimplementasikan; nilai selain "off" ditolak (D-006).
    llm: str = field(default_factory=lambda: _env("LLM", "off"))

    def __post_init__(self) -> None:
        if self.llm != "off":
            raise ValueError("MM_LLM harus 'off' (D-006). Modul LLM lokal opsional belum dibangun.")

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'engine.db'}"

    @property
    def vault_db_url(self) -> str:
        return self.vault_database_url or f"sqlite:///{self.data_dir / 'vault.db'}"

    def key(self, name: str) -> bytes:
        """Kunci AES-256 dari MM_<NAME>_KEY (base64). Dev: dibuat sekali di data/keys/ (JANGAN untuk produksi)."""
        raw = os.environ.get(f"MM_{name.upper()}_KEY")
        if raw:
            k = base64.b64decode(raw)
            if len(k) != 32:
                raise ValueError(f"MM_{name.upper()}_KEY harus 32 byte (base64)")
            return k
        path = self.data_dir / "keys" / f"{name}.key"
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(base64.b64encode(secrets.token_bytes(32)))
            path.chmod(0o600)
        return base64.b64decode(path.read_bytes())


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
        _settings.data_dir.mkdir(parents=True, exist_ok=True)
    return _settings


def override_settings(s: Settings) -> None:
    global _settings
    _settings = s
    s.data_dir.mkdir(parents=True, exist_ok=True)
