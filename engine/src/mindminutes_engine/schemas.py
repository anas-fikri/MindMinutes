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
