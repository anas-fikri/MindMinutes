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
    pdf_font: str = field(default_factory=lambda: _env("PDF_FONT", ""))
    require_keys: bool = field(default_factory=lambda: _env("REQUIRE_KEYS", "0") == "1")  # produksi: kunci wajib dari env  # .ttf untuk Unicode penuh di ekspor PDF; kosong = Helvetica
    guest_link_minutes: int = field(default_factory=lambda: int(_env("GUEST_LINK_MINUTES", "15")))
    voiceprint_idle_days: int = field(default_factory=lambda: int(_env("VOICEPRINT_IDLE_DAYS", "365")))
    # LLM generatif: TIDAK diimplementasikan; nilai selain "off" ditolak (D-006).
    llm: str = field(default_factory=lambda: _env("LLM", "off"))
    # --- Login pengguna (D-008): SSO/OIDC lewat pola BFF. Token IdP tidak pernah sampai ke browser. ---
    oidc_issuer: str = field(default_factory=lambda: _env("OIDC_ISSUER", "").rstrip("/"))
    oidc_client_id: str = field(default_factory=lambda: _env("OIDC_CLIENT_ID", ""))
    oidc_client_secret: str = field(default_factory=lambda: _env("OIDC_CLIENT_SECRET", ""))  # kosong = public client (tetap PKCE)
    oidc_scopes: str = field(default_factory=lambda: _env("OIDC_SCOPES", "openid profile email"))
    oidc_email_claim: str = field(default_factory=lambda: _env("OIDC_EMAIL_CLAIM", "email"))
    oidc_require_email_verified: bool = field(default_factory=lambda: _env("OIDC_REQUIRE_EMAIL_VERIFIED", "1") == "1")
    # Origin aplikasi web (satu origin dengan API lewat reverse proxy). Dipakai untuk redirect_uri & cek CSRF.
    web_origins: tuple[str, ...] = field(default_factory=lambda: tuple(
        o.rstrip("/") for o in _env("WEB_ORIGINS", "http://localhost:5174,http://localhost:4174").split(",") if o))
    session_idle_minutes: int = field(default_factory=lambda: int(_env("SESSION_IDLE_MINUTES", "60")))
    session_max_hours: int = field(default_factory=lambda: int(_env("SESSION_MAX_HOURS", "10")))
    cookie_secure: bool = field(default_factory=lambda: _env("COOKIE_SECURE", "1") == "1")
    # Token pengguna mmu_ (PoC/otomasi). Default MATI (masuk lewat email atau SSO); aktifkan dengan MM_ALLOW_USER_TOKENS=1.
    allow_user_tokens_env: str = field(default_factory=lambda: _env("ALLOW_USER_TOKENS", ""))
    dsr_sla_hours: int = field(default_factory=lambda: int(_env("DSR_SLA_HOURS", "72")))  # UU PDP: 3×24 jam
    # --- Masuk/daftar dengan email (D-009). Domain & kebijakan bisa diubah admin di konsol; env = nilai awal. ---
    allowed_email_domains: tuple[str, ...] = field(default_factory=lambda: tuple(
        d.strip().lower().lstrip("@") for d in _env("ALLOWED_EMAIL_DOMAINS", "").split(",") if d.strip()))
    registration: str = field(default_factory=lambda: _env("REGISTRATION", "open"))  # open | directory | off
    scrypt_log_n: int = field(default_factory=lambda: int(_env("SCRYPT_LOG_N", "17")))  # OWASP: N=2^17, r=8, p=1
    # Pengirim email: file (dev: .eml di DATA_DIR/outbox) | smtp (server email perusahaan, tanpa biaya berulang)
    mail: str = field(default_factory=lambda: _env("MAIL", "file"))
    smtp_host: str = field(default_factory=lambda: _env("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(_env("SMTP_PORT", "587")))
    smtp_user: str = field(default_factory=lambda: _env("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: _env("SMTP_PASSWORD", ""))
    smtp_tls: str = field(default_factory=lambda: _env("SMTP_TLS", "starttls"))  # starttls | ssl | none
    mail_from: str = field(default_factory=lambda: _env("MAIL_FROM", "MindMinutes <no-reply@localhost>"))

    def __post_init__(self) -> None:
        if self.llm != "off":
            raise ValueError("MM_LLM harus 'off' (D-006). Modul LLM lokal opsional belum dibangun.")
        if self.oidc_issuer and not self.oidc_client_id:
            raise ValueError("MM_OIDC_CLIENT_ID wajib bila MM_OIDC_ISSUER diisi")
        if self.registration not in ("open", "directory", "off"):
            raise ValueError("MM_REGISTRATION harus open | directory | off")
        if self.mail not in ("file", "smtp"):
            raise ValueError("MM_MAIL harus file | smtp")
        if self.mail == "smtp" and not self.smtp_host:
            raise ValueError("MM_SMTP_HOST wajib bila MM_MAIL=smtp")

    @property
    def oidc_enabled(self) -> bool:
        return bool(self.oidc_issuer)

    @property
    def allow_user_tokens(self) -> bool:
        return self.allow_user_tokens_env == "1"

    @property
    def session_cookie(self) -> str:
        # Prefiks __Host- mengunci cookie ke host ini saja (wajib Secure, Path=/, tanpa Domain).
        return "__Host-mm_session" if self.cookie_secure else "mm_session"

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'engine.db'}"

    @property
    def vault_db_url(self) -> str:
        return self.vault_database_url or f"sqlite:///{self.data_dir / 'vault.db'}"

    KEY_NAMES = ("session", "storage", "vault")

    def check_keys(self) -> None:
        """Dipanggil saat start API/worker: dengan MM_REQUIRE_KEYS=1, kunci yang hilang menggagalkan start, bukan request pertama."""
        if self.require_keys:
            for name in self.KEY_NAMES:
                self.key(name)

    def key(self, name: str) -> bytes:
        """Kunci AES-256 dari MM_<NAME>_KEY (base64). Dev: dibuat sekali di data/keys/ (JANGAN untuk produksi)."""
        raw = os.environ.get(f"MM_{name.upper()}_KEY")
        if raw:
            k = base64.b64decode(raw)
            if len(k) != 32:
                raise ValueError(f"MM_{name.upper()}_KEY harus 32 byte (base64)")
            return k
        if self.require_keys:  # produksi: jangan pernah membuat kunci di volume data yang sama dengan data terenkripsinya
            raise ValueError(f"MM_{name.upper()}_KEY wajib diisi (MM_REQUIRE_KEYS=1); buat dengan deploy/gen-secrets.sh")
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
