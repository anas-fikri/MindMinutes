"""Skema API v1 (camelCase, cocok dengan ui/room-recorder/src/engine/types.ts)."""
from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel


class Camel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class ParticipantOut(Camel):
    id: str
    display_name: str
    kind: Literal["employee", "guest"]
    present: bool
    recording_consent: Literal["granted", "pending", "declined"]
    voiceprint_active: bool


class MeetingOut(Camel):
    id: str
    title: str
    room_name: str
    starts_at: datetime
    sensitivity: Literal["normal", "confidential"]
    retention_days_audio: int
    ai_usage: Literal["default", "local-ai", "manual"]
    notice_version: str
    participants: list[ParticipantOut]


class AttendanceIn(Camel):
    present: bool


class GuestIn(Camel):
    display_name: str = Field(default="", max_length=60)


class GuestLinkOut(Camel):
    url: str
    short_code: str
    expires_at: datetime


class StartRecordingOut(Camel):
    recording_id: str
    next_seq: int = 0  # rekaman aktif dilanjutkan (tablet di-reload): potongan baru mulai dari sini, tidak menimpa


class BookmarkIn(Camel):
    id: str = Field(min_length=8, max_length=64)
    kind: Literal["decision", "action", "important"]
    at: float = Field(ge=0, le=24 * 3600)
    note: str | None = Field(default=None, max_length=500)


class FinishIn(Camel):
    total_chunks: int = Field(ge=0, le=100_000)


class ManualNotesIn(Camel):
    notes: str = Field(default="", max_length=50_000)
    bookmarks: list[BookmarkIn] = Field(default_factory=list, max_length=500)


class SegmentOut(Camel):
    id: str
    start: float
    end: float
    text: str
    cluster_id: str
    display_name: str
    identity_source: Literal["voiceprint", "name_mention", "manual", "unknown"]
    confidence: float | None
    overlap: bool
    needs_review: bool
    flags: list[str]
    corrections: list[dict]


class CandidateOutSchema(Camel):
    id: str
    kind: Literal["decision", "action"]
    quote: str
    segment_ids: list[str]
    owner_name: str | None
    owner_source: str | None
    due_date: date | None
    matched_rules: list[str]
    score: int
    origin: Literal["bookmark", "rule", "manual"]
    status: Literal["suggested", "confirmed", "dismissed"]


class MeetingStatusOut(Camel):
    id: str
    status: str
    mode: str | None
    recording_status: str | None
    chunks_received: int
    total_chunks: int | None


# ---------- review (aplikasi notulis) ----------

class ReviewMeetingSummary(Camel):
    id: str
    title: str
    starts_at: datetime
    room_name: str
    status: str
    mode: str | None
    pending_items: int


class ReviewParticipant(Camel):
    id: str
    person_id: str | None
    display_name: str
    kind: str


class ReviewMeetingDetail(Camel):
    id: str
    title: str
    starts_at: datetime
    room_name: str
    status: str
    mode: str | None
    sensitivity: str
    ai_usage: str
    retention_days_audio: int
    agenda: str
    review_notes: str
    audio_available: bool
    participants: list[ReviewParticipant]
    published_version: int | None = None  # versi terbit terakhir; terisi saat rapat dibuka lagi untuk koreksi


class ReviewCandidate(CandidateOutSchema):
    owner_participant_id: str | None


class CandidatePatch(Camel):
    status: Literal["suggested", "confirmed", "dismissed"] | None = None
    quote: str | None = Field(default=None, min_length=1, max_length=2000)
    owner_participant_id: str | None = None
    clear_owner: bool = False
    due_date: date | None = None
    clear_due: bool = False


class CandidateCreate(Camel):
    kind: Literal["decision", "action"]
    quote: str = Field(min_length=1, max_length=2000)
    owner_participant_id: str | None = None
    due_date: date | None = None


class ClusterIdentityIn(Camel):
    participant_id: str | None = None
    display_name: str | None = Field(default=None, max_length=200)


class SegmentPatch(Camel):
    text: str = Field(min_length=1, max_length=5000)


class NotesIn(Camel):
    notes: str = Field(default="", max_length=20_000)


class CheckOut(Camel):
    id: str
    label: str
    ok: bool
    required: bool
    count: int


class PublishCheckOut(Camel):
    ok: bool
    checks: list[CheckOut]


class MinutesOut(Camel):
    id: str
    version: int
    published_at: datetime
    snapshot: dict
    can_reopen: bool = False  # pemanggil = organizer dan notulen sedang terbit (bukan sedang dikoreksi)


class MinutesVersionOut(Camel):
    version: int
    published_at: datetime
    published_by: str
    correction_note: str | None


class PublishIn(Camel):
    """Wajib untuk versi kedua dan seterusnya: alasan koreksi, terlihat peserta dan tercatat di audit."""
    correction_note: str | None = Field(default=None, max_length=500)


# --- Privasi Saya (hak subjek data, UU PDP) ---------------------------------------------------------
class ConsentItem(Camel):
    id: str
    purpose: str
    scope: str  # standing | meeting:<id>
    meeting_title: str | None = None
    granted: bool
    channel: str
    notice_version: str
    decided_at: datetime
    withdrawn_at: datetime | None = None


class VoiceprintStatus(Camel):
    enrolled: bool
    created_at: datetime | None = None
    last_used_at: datetime | None = None
    auto_delete_at: datetime | None = None
    paused: bool
    consent: Literal["granted", "not_granted", "none"]
    enroll_available: bool = False   # server punya model embedding lokal → wizard bisa dipakai
    notice_version: str = ""         # versi pemberitahuan yang harus disetujui di wizard


class MyMeeting(Camel):
    meeting_id: str
    title: str
    starts_at: datetime
    status: str
    role: Literal["organizer", "participant"]
    my_segments: int
    by_source: dict[str, int]
    not_me_reported: int


class MySegment(Camel):
    id: str
    start: float
    end: float
    text: str
    identity_source: str
    confidence: float | None


class DataRequestOut(Camel):
    id: str
    kind: str
    meeting_id: str | None
    meeting_title: str | None = None
    details: str
    status: str
    created_at: datetime
    due_at: datetime
    resolved_at: datetime | None = None
    resolution: str


class DataRequestIn(Camel):
    kind: Literal["correction", "erasure", "restriction", "objection", "other"]
    meeting_id: str | None = None
    details: str = Field(min_length=10, max_length=2000)


class AccessEvent(Camel):
    at: datetime
    actor: str
    action: str
    meeting_title: str | None = None
    detail: dict


class PrivacyOverview(Camel):
    person_id: str
    display_name: str
    email: str | None
    standing: dict[str, Literal["granted", "not_granted", "none"]]
    voiceprint: VoiceprintStatus
    consents: list[ConsentItem]
    meetings: list[MyMeeting]
    requests: list[DataRequestOut]
    dsr_sla_hours: int
