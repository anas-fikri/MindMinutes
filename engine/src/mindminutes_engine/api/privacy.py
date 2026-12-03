"""API "Privasi Saya": hak subjek data swalayan (UU PDP No. 27/2022, lihat docs/ux/01-kebutuhan-ux-pdp.md §4).

| Hak | Endpoint | Efek |
|---|---|---|
| Akses & salinan (Ps. 7) | GET /v1/privacy, /meetings/{id}/segments, /export | Hanya data MILIK pemohon (bukan ucapan orang lain) |
| Portabilitas (Ps. 13) | GET /v1/privacy/export | JSON terstruktur |
| Tarik persetujuan (Ps. 9) | POST /consents/{purpose}/withdraw | Berlaku seketika; voiceprint langsung dihapus |
| Menunda/membatasi (Ps. 11) | POST /voiceprint/pause, /resume | Identifikasi suara dijeda, vektor tetap ada |
| Hapus biometrik (Ps. 8) | DELETE /voiceprint | Instan, tercatat di audit |
| Pendaftaran sidik suara (Ps. 20–22, data spesifik Ps. 4) | POST /voiceprint/enroll | Persetujuan eksplisit + versi notice; audio diproses di memori lalu dibuang |
| Koreksi (Ps. 6) | POST /v1/review/segments/{id}/not-me | Atribusi dicabut seketika |
| Lainnya (hapus data rapat, keberatan, …) | POST /requests | Antrean DPO dengan tenggat SLA (default 3×24 jam) |
| Riwayat akses (Ps. 31) | GET /access-log | Dari audit berantai hash |
"""
from __future__ import annotations

import json
from datetime import timedelta, timezone

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import JSONResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .. import audit
from ..config import get_settings
from ..consent import CURRENT_NOTICE, LOCAL_AI, RECORDING, STANDING_PURPOSES, VOICEPRINT, grant_standing, standing_state, withdraw_standing
from ..pipeline.audio import decode_any
from ..pipeline.providers import EmbeddingProvider, make_embedder
from ..voiceprint_quality import DEFAULT as QUALITY, assess
from ..models import AuditEvent, Candidate, ConsentRecord, DataRequest, Meeting, Participant, Person, Segment, utcnow
from ..review import latest_minutes
from ..schemas import (
    AccessEvent, ConsentItem, DataRequestIn, DataRequestOut, MyMeeting, MySegment, PrivacyOverview, VoiceprintStatus,
)
from ..vault import Vault, Voiceprint
from .auth import actor, current_user
from .deps import get_db, get_vault_db

router = APIRouter(prefix="/v1/privacy")

# Aksi audit yang menyangkut data pemohon bila terjadi di rapat yang ia hadiri.
MEETING_ACTIONS = ("audio.played", "speaker.renamed", "segment.edited", "segment.not_me", "minutes.published", "minutes.reopened", "minutes.exported",
                   "retention.audio_purged")
SELF_ACTIONS = ("auth.login", "auth.logout", "privacy.exported", "dsr.created")


def _aware(d):
    return d if d is None or d.tzinfo else d.replace(tzinfo=timezone.utc)


def _my_meetings(s: Session, u: Person) -> list[tuple[Meeting, str]]:
    part = select(Participant.meeting_id).where(Participant.person_id == u.id)
    q = select(Meeting).where(or_(Meeting.organizer_person_id == u.id, Meeting.id.in_(part))).order_by(Meeting.starts_at.desc())
    return [(m, "organizer" if m.organizer_person_id == u.id else "participant") for m in s.scalars(q)]


_UNSET = object()
_embedder: object = _UNSET


def enrollment_embedder() -> EmbeddingProvider | None:
    """Model embedding lokal (WeSpeaker, MM_WESPEAKER_ONNX). None → pendaftaran lewat aplikasi tidak tersedia."""
    global _embedder
    if _embedder is _UNSET:
        _embedder = make_embedder(get_settings().wespeaker_onnx)
    return _embedder  # type: ignore[return-value]


def set_enrollment_embedder(e: EmbeddingProvider | None | object) -> None:
    """Untuk tes: suntikkan embedder (mis. ToneEmbedder) atau kembalikan ke default dengan _UNSET."""
    global _embedder
    _embedder = e


def _voiceprint(s: Session, vs: Session, u: Person) -> VoiceprintStatus:
    vp = vs.get(Voiceprint, u.id)
    auto = None
    if vp:
        auto = _aware(vp.last_used_at or vp.created_at) + timedelta(days=get_settings().voiceprint_idle_days)
    return VoiceprintStatus(enrolled=vp is not None, created_at=vp.created_at if vp else None, last_used_at=vp.last_used_at if vp else None,
                            auto_delete_at=auto, paused=u.voiceprint_paused_at is not None, consent=standing_state(s, u.id, VOICEPRINT),
                            enroll_available=enrollment_embedder() is not None, notice_version=CURRENT_NOTICE)


def _consents(s: Session, u: Person) -> list[ConsentItem]:
    out = []
    for c in s.scalars(select(ConsentRecord).where(ConsentRecord.subject_key == f"person:{u.id}").order_by(ConsentRecord.decided_at.desc())):
        title = None
        if c.scope.startswith("meeting:"):
            m = s.get(Meeting, c.scope.split(":", 1)[1])
            title = m.title if m else None
        out.append(ConsentItem(id=c.id, purpose=c.purpose, scope=c.scope, meeting_title=title, granted=c.granted, channel=c.channel,
                               notice_version=c.notice_version, decided_at=c.decided_at, withdrawn_at=c.withdrawn_at))
    return out


def _requests(s: Session, u: Person) -> list[DataRequestOut]:
    out = []
    for r in s.scalars(select(DataRequest).where(DataRequest.person_id == u.id).order_by(DataRequest.created_at.desc())):
        m = s.get(Meeting, r.meeting_id) if r.meeting_id else None
        out.append(DataRequestOut(id=r.id, kind=r.kind, meeting_id=r.meeting_id, meeting_title=m.title if m else None, details=r.details,
                                  status=r.status, created_at=r.created_at, due_at=r.due_at, resolved_at=r.resolved_at, resolution=r.resolution))
    return out


def _meeting_rows(s: Session, u: Person) -> list[MyMeeting]:
    rows = []
    for m, role in _my_meetings(s, u):
        segs = list(s.scalars(select(Segment).where(Segment.meeting_id == m.id, Segment.person_id == u.id)))
        by: dict[str, int] = {}
        for sg in segs:
            by[sg.identity_source] = by.get(sg.identity_source, 0) + 1
        reported = len(list(s.scalars(select(AuditEvent.id).where(AuditEvent.action == "segment.not_me", AuditEvent.actor == actor(u))
                                       .where(AuditEvent.detail["meeting"].as_string() == m.id))))
        rows.append(MyMeeting(meeting_id=m.id, title=m.title, starts_at=m.starts_at, status=m.status, role=role, my_segments=len(segs),
                              by_source=by, not_me_reported=reported))
    return rows


def _overview(s: Session, vs: Session, u: Person) -> PrivacyOverview:
    return PrivacyOverview(person_id=u.id, display_name=u.display_name, email=u.email,
                           standing={p: standing_state(s, u.id, p) for p in STANDING_PURPOSES},
                           voiceprint=_voiceprint(s, vs, u), consents=_consents(s, u), meetings=_meeting_rows(s, u),
                           requests=_requests(s, u), dsr_sla_hours=get_settings().dsr_sla_hours)


def _actor_label(s: Session, a: str, me: Person) -> str:
    if a == actor(me):
        return "Anda"
    if a.startswith("person:"):
        p = s.get(Person, a.split(":", 1)[1])
        return p.display_name if p else "Pengguna terhapus"
    return {"system:retention": "Sistem (retensi otomatis)", "anonymous": "Tidak dikenal"}.get(a, a.split(":", 1)[0].capitalize())


def _access_log(s: Session, u: Person, limit: int = 300) -> list[AccessEvent]:
    meetings = {m.id: m for m, _ in _my_meetings(s, u)}
    present = {pp.meeting_id for pp in s.scalars(select(Participant).where(Participant.person_id == u.id, Participant.present.is_(True)))}
    mine = {sg.id: sg for sg in s.scalars(select(Segment).where(Segment.person_id == u.id))}
    my_clusters = {(sg.meeting_id, sg.cluster_id) for sg in mine.values()}
    q = (select(AuditEvent)
         .where(or_(AuditEvent.resource == f"person:{u.id}", AuditEvent.actor == actor(u), AuditEvent.action.in_(MEETING_ACTIONS)))
         .order_by(AuditEvent.id.desc()).limit(5000))
    out: list[AccessEvent] = []
    for ev in s.scalars(q):
        mid = (ev.detail or {}).get("meeting")
        keep = ev.resource == f"person:{u.id}" or (ev.actor == actor(u) and ev.action in SELF_ACTIONS)
        if not keep and ev.action in MEETING_ACTIONS and mid in meetings:
            if ev.action in ("audio.played", "retention.audio_purged"):
                keep = mid in present  # suara saya ada di rekaman itu
            elif ev.action == "speaker.renamed":
                keep = (mid, ev.detail.get("cluster")) in my_clusters
            elif ev.action in ("segment.edited", "segment.not_me"):
                keep = ev.resource.split(":", 1)[1] in mine or ev.actor == actor(u)
            else:
                keep = True
        if keep:
            detail = {k: v for k, v in (ev.detail or {}).items() if k in ("start", "end", "version", "reason", "method", "kind", "purpose", "format")}
            out.append(AccessEvent(at=ev.at, actor=_actor_label(s, ev.actor, u), action=ev.action,
                                   meeting_title=meetings[mid].title if mid in meetings else None, detail=detail))
        if len(out) >= limit:
            break
    return out


# --- endpoint ---------------------------------------------------------------------------------------
@router.get("", response_model=PrivacyOverview)
def overview(u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    return _overview(s, vs, u)


@router.get("/meetings/{meeting_id}/segments", response_model=list[MySegment])
def my_segments(meeting_id: str, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Hanya ucapan yang diatribusikan ke pemohon. Ucapan orang lain bukan data pribadinya."""
    q = select(Segment).where(Segment.meeting_id == meeting_id, Segment.person_id == u.id).order_by(Segment.start)
    return [MySegment(id=sg.id, start=sg.start, end=sg.end, text=sg.text, identity_source=sg.identity_source, confidence=sg.confidence)
            for sg in s.scalars(q)]


@router.post("/consents/{purpose}/withdraw", response_model=PrivacyOverview)
def withdraw(purpose: str, u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    if purpose not in STANDING_PURPOSES:
        raise HTTPException(404, "tujuan tidak dikenal")
    rec = withdraw_standing(s, u.id, purpose)
    if rec:
        audit.record(s, actor(u), "consent.withdrawn", f"person:{u.id}", purpose=purpose, consent=rec.id)
    if purpose == VOICEPRINT:
        _delete_voiceprint(s, vs, u, reason="consent_withdrawn")
    return _overview(s, vs, u)


@router.post("/consents/{purpose}/grant", response_model=PrivacyOverview)
def grant(purpose: str, u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    if purpose not in (RECORDING, LOCAL_AI):
        raise HTTPException(422, "persetujuan sidik suara hanya lewat wizard rekam suara (bukan sakelar)")
    if standing_state(s, u.id, purpose) != "granted":
        rec = grant_standing(s, u.id, purpose)
        audit.record(s, actor(u), "consent.granted", f"person:{u.id}", purpose=purpose, consent=rec.id)
    return _overview(s, vs, u)


def _delete_voiceprint(s: Session, vs: Session, u: Person, reason: str) -> bool:
    deleted = Vault(vs).delete(u.id)
    u.voiceprint_paused_at = None
    if deleted:
        audit.record(s, actor(u), "voiceprint.deleted", f"person:{u.id}", reason=reason)
    return deleted


@router.post("/voiceprint/pause", response_model=PrivacyOverview)
def pause(u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    if u.voiceprint_paused_at is None:
        u.voiceprint_paused_at = utcnow()
        audit.record(s, actor(u), "voiceprint.paused", f"person:{u.id}")
    return _overview(s, vs, u)


@router.post("/voiceprint/resume", response_model=PrivacyOverview)
def resume(u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    if u.voiceprint_paused_at is not None:
        u.voiceprint_paused_at = None
        audit.record(s, actor(u), "voiceprint.resumed", f"person:{u.id}")
    return _overview(s, vs, u)


@router.delete("/voiceprint", response_model=PrivacyOverview)
def delete_voiceprint(u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    """Hapus permanen: vektor dihapus dari vault & persetujuan standing ditarik (tanpa dasar, biometrik tidak boleh disimpan)."""
    rec = withdraw_standing(s, u.id, VOICEPRINT)
    if rec:
        audit.record(s, actor(u), "consent.withdrawn", f"person:{u.id}", purpose=VOICEPRINT, consent=rec.id)
    _delete_voiceprint(s, vs, u, reason="subject_request")
    return _overview(s, vs, u)


MAX_AUDIO_BYTES = 4 * 1024 * 1024
MAX_AMBIENT_BYTES = 1024 * 1024
MAX_ATTEMPTS_PER_HOUR = 5


def _reject(reason: str, status: int = 422, quality: dict | None = None) -> JSONResponse:
    return JSONResponse({"reason": reason, "detail": reason, "quality": quality or {}}, status_code=status)


def _read(f: UploadFile, limit: int) -> bytes | None:
    data = f.file.read(limit + 1)
    return None if len(data) > limit else data


@router.post("/voiceprint/enroll")
def enroll_voiceprint(audio: UploadFile = File(...), ambient: UploadFile = File(...), consent: str = Form(""),
                      notice_version: str = Form("", alias="noticeVersion"), u: Person = Depends(current_user),
                      s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    """Wizard sidik suara (design system §4.10). Persetujuan dicatat SEBELUM audio diproses.

    Audio dibaca ke memori, diperiksa (voiceprint_quality.assess), lalu dibuang: tidak pernah ditulis ke disk/penyimpanan.
    Yang disimpan hanya vektor terenkripsi di vault + metrik kualitas (angka) di audit.
    """
    if consent != "granted":
        return _reject("consent_required")
    if notice_version != CURRENT_NOTICE:
        return _reject("notice_outdated", 409)  # pengguna harus melihat pemberitahuan versi terkini
    since = utcnow() - timedelta(hours=1)
    tries = len(list(s.scalars(select(AuditEvent.id).where(AuditEvent.actor == actor(u), AuditEvent.at >= since,
                                                          AuditEvent.action.in_(("voiceprint.enrolled", "voiceprint.rejected"))))))
    if tries >= MAX_ATTEMPTS_PER_HOUR:
        return _reject("too_many_attempts", 429)
    emb = enrollment_embedder()
    if emb is None:
        return _reject("voiceprint_unavailable", 503)
    raw, amb_raw = _read(audio, MAX_AUDIO_BYTES), _read(ambient, MAX_AMBIENT_BYTES)
    if raw is None or amb_raw is None:
        return _reject("too_large", 413)
    if standing_state(s, u.id, VOICEPRINT) != "granted":
        rec = grant_standing(s, u.id, VOICEPRINT)
        audit.record(s, actor(u), "consent.granted", f"person:{u.id}", purpose=VOICEPRINT, consent=rec.id, via="enrollment")
    try:
        x, amb = decode_any(raw), decode_any(amb_raw)
    except Exception:  # noqa: BLE001 - format apa pun yang tidak bisa dibaca
        return _reject("undecodable")
    finally:
        del raw, amb_raw
    q, vec = assess(x, emb, ambient=amb, prefer_silero=get_settings().vad != "energy")
    del x, amb
    if not q.ok or vec is None:
        audit.record(s, actor(u), "voiceprint.rejected", f"person:{u.id}", reason=q.reason, **q.metrics())
        return _reject(q.reason or "rejected", quality=q.metrics())
    vault = Vault(vs)
    _, score = vault.nearest(vec, exclude=u.id)
    if score >= QUALITY.max_similarity_other:  # suara orang yang sudah terdaftar; siapa orangnya tidak diungkap
        audit.record(s, actor(u), "voiceprint.rejected", f"person:{u.id}", reason="similar_to_other", similarity=round(score, 3))
        return _reject("similar_to_other", quality=q.metrics())
    replaced = vault.has(u.id)
    vault.enroll(u.id, vec, emb.name)
    u.voiceprint_paused_at = None
    audit.record(s, actor(u), "voiceprint.enrolled", f"person:{u.id}", model=emb.name, replaced=replaced, **q.metrics())
    return {"overview": _overview(s, vs, u).model_dump(mode="json", by_alias=True), "quality": q.metrics()}


@router.get("/consents/{consent_id}/receipt")
def receipt(consent_id: str, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    """Tanda terima persetujuan (Ps. 24). Rujukan audit menautkannya ke rantai hash."""
    c = s.get(ConsentRecord, consent_id)
    if c is None or c.subject_key != f"person:{u.id}":
        raise HTTPException(404, "tanda terima tidak ditemukan")
    m = s.get(Meeting, c.scope.split(":", 1)[1]) if c.scope.startswith("meeting:") else None
    body = {
        "format": "mindminutes.consent-receipt.v1", "receiptId": c.id, "subject": {"personId": u.id, "displayName": u.display_name},
        "purpose": c.purpose, "scope": c.scope, "meeting": {"id": m.id, "title": m.title, "startsAt": m.starts_at.isoformat()} if m else None,
        "decision": "granted" if c.granted else "declined", "channel": c.channel, "noticeVersion": c.notice_version,
        "decidedAt": c.decided_at.isoformat(), "withdrawnAt": c.withdrawn_at.isoformat() if c.withdrawn_at else None,
        "controller": "Lihat kebijakan privasi perusahaan · kontak DPO",
    }
    return Response(json.dumps(body, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="tanda-terima-{c.id}.json"', "Cache-Control": "no-store"})


@router.get("/export")
def export(u: Person = Depends(current_user), s: Session = Depends(get_db), vs: Session = Depends(get_vault_db)):
    """Salinan data saya (Ps. 7) dalam format terstruktur (Ps. 13). Vektor sidik suara sengaja TIDAK disertakan (P3)."""
    meetings = []
    for m, role in _my_meetings(s, u):
        segs = list(s.scalars(select(Segment).where(Segment.meeting_id == m.id, Segment.person_id == u.id).order_by(Segment.start)))
        mom = latest_minutes(s, m.id)  # termasuk saat sedang dikoreksi: versi terbit terakhir tetap milik peserta
        tasks = list(s.scalars(select(Candidate).where(Candidate.meeting_id == m.id, Candidate.owner_person_id == u.id,
                                                       Candidate.status == "confirmed")))
        meetings.append({
            "meetingId": m.id, "title": m.title, "startsAt": m.starts_at.isoformat(), "role": role, "status": m.status,
            "mySegments": [{"start": sg.start, "end": sg.end, "text": sg.text, "identitySource": sg.identity_source} for sg in segs],
            "tasksAssignedToMe": [{"text": c.quote, "due": c.due_date.isoformat() if c.due_date else None} for c in tasks],
            "publishedMinutes": {"version": mom.version, "publishedAt": mom.published_at.isoformat(), "snapshot": mom.snapshot} if mom else None,
        })
    vp = _voiceprint(s, vs, u)
    body = {
        "format": "mindminutes.export.v1", "generatedAt": utcnow().isoformat(),
        "subject": {"personId": u.id, "displayName": u.display_name, "email": u.email},
        "standingConsents": {p: standing_state(s, u.id, p) for p in STANDING_PURPOSES},
        "consents": [c.model_dump(mode="json", by_alias=True) for c in _consents(s, u)],
        "voiceprint": {**vp.model_dump(mode="json", by_alias=True),
                       "note": "Vektor biometrik tidak diekspor (keamanan). Hapus kapan saja di Privasi Saya."},
        "meetings": meetings,
        "dataRequests": [r.model_dump(mode="json", by_alias=True) for r in _requests(s, u)],
        "accessLog": [e.model_dump(mode="json", by_alias=True) for e in _access_log(s, u)],
    }
    audit.record(s, actor(u), "privacy.exported", f"person:{u.id}", meetings=len(meetings))
    return Response(json.dumps(body, ensure_ascii=False, indent=2), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="data-saya-{u.id}.json"', "Cache-Control": "no-store"})


@router.post("/requests", response_model=DataRequestOut, status_code=201)
def create_request(body: DataRequestIn, u: Person = Depends(current_user), s: Session = Depends(get_db)):
    title = None
    if body.meeting_id:
        mine = {m.id: m for m, _ in _my_meetings(s, u)}
        if body.meeting_id not in mine:
            raise HTTPException(422, "rapat bukan rapat Anda")
        title = mine[body.meeting_id].title
    now = utcnow()
    r = DataRequest(person_id=u.id, kind=body.kind, meeting_id=body.meeting_id, details=body.details.strip(), created_at=now,
                    due_at=now + timedelta(hours=get_settings().dsr_sla_hours))
    s.add(r)
    s.flush()
    audit.record(s, actor(u), "dsr.created", f"dsr:{r.id}", kind=r.kind, meeting=r.meeting_id)
    return DataRequestOut(id=r.id, kind=r.kind, meeting_id=r.meeting_id, meeting_title=title, details=r.details, status=r.status,
                          created_at=r.created_at, due_at=r.due_at, resolved_at=None, resolution="")


@router.get("/access-log", response_model=list[AccessEvent])
def access_log(u: Person = Depends(current_user), s: Session = Depends(get_db)):
    return _access_log(s, u)
