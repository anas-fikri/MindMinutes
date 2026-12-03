"""Model data database utama. Biometrik TIDAK di sini (lihat vault.py)."""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:12]}"


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))


class Person(Base):
    """Karyawan (direktori). Tamu bukan Person."""
    __tablename__ = "people"
    __table_args__ = (UniqueConstraint("email", name="uq_people_email"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(200))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Hanya untuk mengikat akun SSO pertama kali (email terverifikasi dari IdP). Setelah itu dicocokkan lewat iss+sub.
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)  # disimpan huruf kecil
    # Ps. 11 (menunda/membatasi): identifikasi suara dijeda tanpa menghapus voiceprint.
    voiceprint_paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PersonIdentity(Base):
    """Akun SSO yang terikat ke Person. Dicocokkan lewat (issuer, subject), bukan email yang bisa berubah."""
    __tablename__ = "person_identities"
    __table_args__ = (UniqueConstraint("issuer", "subject", name="uq_person_identities_issuer_subject"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("idn"))
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), index=True)
    issuer: Mapped[str] = mapped_column(String(300))
    subject: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class WebSession(Base):
    """Sesi web (cookie HttpOnly). Yang disimpan hanya SHA-256 dari ID sesi."""
    __tablename__ = "web_sessions"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("ws"))
    session_hash: Mapped[str] = mapped_column(String(64), unique=True)
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), index=True)
    method: Mapped[str] = mapped_column(String(16), default="oidc")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # batas absolut
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # ID token IdP, TERENKRIPSI (AES-256-GCM, AAD = id sesi). Hanya untuk id_token_hint saat logout supaya sesi SSO di IdP
    # ikut berakhir tanpa halaman konfirmasi. Dihapus saat logout/pencabutan.
    id_token_enc: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)


class LoginTransaction(Base):
    """Transaksi login OIDC yang sedang berjalan (state/nonce/PKCE). Sekali pakai, kedaluwarsa 10 menit."""
    __tablename__ = "login_transactions"
    state_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(100))
    code_verifier: Mapped[str] = mapped_column(String(128))
    redirect_uri: Mapped[str] = mapped_column(String(500))
    return_to: Mapped[str] = mapped_column(String(500), default="/")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class DataRequest(Base):
    """Permintaan hak subjek data (DSR) yang butuh keputusan DPO. Tenggat = dibuat + SLA (default 3×24 jam)."""
    __tablename__ = "data_requests"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("dsr"))
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), index=True)
    kind: Mapped[str] = mapped_column(String(24))  # correction | erasure | restriction | objection | other
    meeting_id: Mapped[str | None] = mapped_column(ForeignKey("meetings.id", ondelete="SET NULL"), nullable=True)
    details: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="open")  # open | in_progress | done | rejected
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution: Mapped[str] = mapped_column(Text, default="")


class Meeting(Base):
    __tablename__ = "meetings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("m"))
    room_id: Mapped[str] = mapped_column(ForeignKey("rooms.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    agenda: Mapped[str] = mapped_column(Text, default="")
    sensitivity: Mapped[str] = mapped_column(String(16), default="normal")  # normal | confidential
    retention_days_audio: Mapped[int] = mapped_column(Integer, default=30)
    ai_usage: Mapped[str] = mapped_column(String(16), default="default")  # default | local-ai | manual
    notice_version: Mapped[str] = mapped_column(String(32), default="v1.2")
    mode: Mapped[str | None] = mapped_column(String(16), nullable=True)  # recorded | manual_notes
    status: Mapped[str] = mapped_column(String(24), default="scheduled")  # scheduled|recording|processing|ready_for_review|published|failed
    manual_notes: Mapped[str] = mapped_column(Text, default="")
    review_notes: Mapped[str] = mapped_column(Text, default="")  # catatan tambahan notulis saat review
    organizer_person_id: Mapped[str | None] = mapped_column(ForeignKey("people.id"), nullable=True)  # notulis: satu-satunya yang boleh review & terbitkan
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    room: Mapped[Room] = relationship()
    participants: Mapped[list[Participant]] = relationship(back_populates="meeting", order_by="Participant.sort_order", cascade="all, delete-orphan")


class Participant(Base):
    __tablename__ = "participants"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("p"))
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    person_id: Mapped[str | None] = mapped_column(ForeignKey("people.id"), nullable=True)
    display_name: Mapped[str] = mapped_column(String(200))
    kind: Mapped[str] = mapped_column(String(16))  # employee | guest
    present: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    meeting: Mapped[Meeting] = relationship(back_populates="participants")


class ConsentRecord(Base):
    """Bukti persetujuan per tujuan (Ps. 20–22, 24). Append-only: penarikan = record baru/withdrawn_at."""
    __tablename__ = "consent_records"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("c"))
    subject_key: Mapped[str] = mapped_column(String(100), index=True)  # person:<id> | guest:<participant_id>
    purpose: Mapped[str] = mapped_column(String(32))  # recording | voiceprint | local_ai_summary | model_training
    scope: Mapped[str] = mapped_column(String(100))  # standing | meeting:<id>
    granted: Mapped[bool] = mapped_column(Boolean)
    notice_version: Mapped[str] = mapped_column(String(32))
    channel: Mapped[str] = mapped_column(String(24))  # app | qr | verbal_recorded | admin_import
    evidence_ref: Mapped[str | None] = mapped_column(String(200), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GuestLink(Base):
    __tablename__ = "guest_links"
    code: Mapped[str] = mapped_column(String(16), primary_key=True)
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"))
    participant_id: Mapped[str] = mapped_column(ForeignKey("participants.id", ondelete="CASCADE"))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Recording(Base):
    __tablename__ = "recordings"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("rec"))
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    status: Mapped[str] = mapped_column(String(16), default="recording")  # recording|finishing|processed|failed
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    total_chunks: Mapped[int | None] = mapped_column(Integer, nullable=True)
    audio_purged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Chunk(Base):
    __tablename__ = "chunks"
    __table_args__ = (UniqueConstraint("recording_id", "seq"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    recording_id: Mapped[str] = mapped_column(ForeignKey("recordings.id", ondelete="CASCADE"), index=True)
    seq: Mapped[int] = mapped_column(Integer)
    path: Mapped[str] = mapped_column(String(500))
    size: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    mime: Mapped[str] = mapped_column(String(64))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Bookmark(Base):
    __tablename__ = "bookmarks"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # UUID dari client (idempoten)
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # decision | action | important
    at: Mapped[float] = mapped_column(Float)  # detik sejak rekaman/catatan dimulai
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Segment(Base):
    __tablename__ = "segments"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("seg"))
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    start: Mapped[float] = mapped_column(Float)
    end: Mapped[float] = mapped_column(Float)
    text: Mapped[str] = mapped_column(Text)
    cluster_id: Mapped[str] = mapped_column(String(32))
    person_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    display_name: Mapped[str] = mapped_column(String(200))
    identity_source: Mapped[str] = mapped_column(String(16))  # voiceprint | name_mention | manual | unknown
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    overlap: Mapped[bool] = mapped_column(Boolean, default=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    flags: Mapped[list] = mapped_column(JSON, default=list)  # mis. ["hallucination_suspect", "glossary_fixed"]
    edited_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    corrections: Mapped[list] = mapped_column(JSON, default=list)  # [{"from": "lain hol", "to": "linehaul"}]


class Candidate(Base):
    """Kandidat keputusan/tugas dari rule engine. Tidak pernah terbit tanpa konfirmasi manusia."""
    __tablename__ = "candidates"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("cand"))
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(16))  # decision | action
    quote: Mapped[str] = mapped_column(Text)
    segment_ids: Mapped[list] = mapped_column(JSON, default=list)
    owner_person_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_participant_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    owner_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    owner_source: Mapped[str | None] = mapped_column(String(16), nullable=True)  # speaker | mentioned
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    matched_rules: Mapped[list] = mapped_column(JSON, default=list)
    score: Mapped[int] = mapped_column(Integer, default=0)
    origin: Mapped[str] = mapped_column(String(16))  # bookmark | rule | manual
    status: Mapped[str] = mapped_column(String(16), default="suggested")  # suggested | confirmed | dismissed
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Minutes(Base):
    """Snapshot MoM yang diterbitkan (keputusan manusia). Versi baru = koreksi setelah terbit."""
    __tablename__ = "minutes"
    __table_args__ = (UniqueConstraint("meeting_id", "version", name="uq_minutes_meeting_version"),)  # terbit bersamaan tidak boleh menggandakan versi
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("mom"))
    meeting_id: Mapped[str] = mapped_column(ForeignKey("meetings.id", ondelete="CASCADE"), index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    snapshot: Mapped[dict] = mapped_column(JSON)
    published_by: Mapped[str] = mapped_column(String(64))
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class UserToken(Base):
    """Pengganti sementara SSO/OIDC untuk dev & PoC. Produksi: validasi token dari IdP perusahaan."""
    __tablename__ = "user_tokens"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("ut"))
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    label: Mapped[str] = mapped_column(String(200), default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class GlossaryEntry(Base):
    __tablename__ = "glossary"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical: Mapped[str] = mapped_column(String(100), unique=True)
    variants: Mapped[list] = mapped_column(JSON, default=list)
    lang: Mapped[str] = mapped_column(String(8), default="id")
    type: Mapped[str] = mapped_column(String(16), default="term")  # term | person | place | customer | code
    context_hint: Mapped[bool] = mapped_column(Boolean, default=True)


class Device(Base):
    """Perangkat ruang rapat hasil pairing admin. Token disimpan sebagai SHA-256, bukan plaintext."""
    __tablename__ = "devices"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("dev"))
    room_id: Mapped[str] = mapped_column(ForeignKey("rooms.id"))
    label: Mapped[str] = mapped_column(String(200))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Job(Base):
    """Antrean job berbasis database (tanpa Redis): operasional on-prem lebih sederhana."""
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    kind: Mapped[str] = mapped_column(String(48), index=True)
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="queued", index=True)  # queued|running|done|failed
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Lease klaim: worker yang mati berhenti memperpanjang -> job running diambil ulang; token memagari hasil worker lama.
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    claim_token: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)  # running: = waktu klaim


class AuditEvent(Base):
    """Log audit append-only dengan rantai hash (deteksi perubahan/penghapusan)."""
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    actor: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(64), index=True)
    resource: Mapped[str] = mapped_column(String(200))
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    prev_hash: Mapped[str] = mapped_column(String(64))
    hash: Mapped[str] = mapped_column(String(64), unique=True)


# --- Masuk dengan email (D-009) & peran (D-010) ---------------------------------------------------
class AllowedDomain(Base):
    """Domain email yang boleh mendaftar/masuk. Dicocokkan PERSIS (tanpa subdomain otomatis)."""
    __tablename__ = "allowed_email_domains"
    domain: Mapped[str] = mapped_column(String(253), primary_key=True)
    added_by: Mapped[str] = mapped_column(String(100), default="")
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PasswordCredential(Base):
    """Kata sandi (scrypt, garam unik). Kunci sementara setelah percobaan gagal berulang."""
    __tablename__ = "password_credentials"
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    failed_count: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class EmailCode(Base):
    """Kode 6 digit untuk verifikasi email (daftar) & reset sandi. Disimpan sebagai HMAC, berlaku 15 menit, maks 5 percobaan."""
    __tablename__ = "email_codes"
    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: new_id("code"))
    email: Mapped[str] = mapped_column(String(320), index=True)
    purpose: Mapped[str] = mapped_column(String(16))  # register | reset
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class PersonRole(Base):
    """Peran aplikasi: admin (kelola sistem) | dpo (awasi: DSR & audit). Pemisahan tugas, D-010."""
    __tablename__ = "person_roles"
    person_id: Mapped[str] = mapped_column(ForeignKey("people.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(16), primary_key=True)
    granted_by: Mapped[str] = mapped_column(String(100), default="")
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AppSetting(Base):
    """Pengaturan yang bisa diubah admin tanpa restart (mis. kebijakan pendaftaran)."""
    __tablename__ = "app_settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_by: Mapped[str] = mapped_column(String(100), default="")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
