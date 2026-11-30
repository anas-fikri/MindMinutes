"""CLI admin: `mm-engine <perintah>`."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mm-engine", description="MindMinutes Engine — CLI admin")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db", help="buat skema (dev). Produksi: alembic upgrade head")
    p = sub.add_parser("seed-demo", help="isi data demo fiktif (ruang Merapi, 2 rapat)")
    p.add_argument("--review-sample", action="store_true", help="tambah rapat kemarin yang sudah diproses (untuk aplikasi review)")
    p = sub.add_parser("issue-user-token", help="token pengguna dev/PoC untuk aplikasi review (produksi: OIDC)")
    p.add_argument("--person", required=True); p.add_argument("--label", default="dev")
    p = sub.add_parser("pair-device", help="pasangkan perangkat ruang rapat; token tampil SEKALI")
    p.add_argument("--room", required=True); p.add_argument("--label", default="Tablet ruang rapat")
    p = sub.add_parser("revoke-device"); p.add_argument("device_id")
    p = sub.add_parser("enroll-voiceprint", help="buat voiceprint dari audio bersih (butuh consent voiceprint)")
    p.add_argument("--person", required=True); p.add_argument("--audio", required=True, type=Path)
    p = sub.add_parser("delete-voiceprint"); p.add_argument("--person", required=True)
    sub.add_parser("worker", help="jalankan worker pipeline + retensi")
    p = sub.add_parser("run-once", help="proses semua job yang antre lalu keluar")
    sub.add_parser("purge", help="jalankan retensi sekarang")
    sub.add_parser("verify-audit", help="periksa integritas rantai hash audit")
    p = sub.add_parser("show", help="tampilkan transkrip & kandidat rapat"); p.add_argument("meeting_id")
    a = ap.parse_args(argv)

    from . import audit
    from .db import SessionLocal, VaultSession, create_all, session_scope

    if a.cmd == "init-db":
        create_all(); print("skema dibuat"); return 0
    if a.cmd == "seed-demo":
        create_all()
        from .seed import seed_demo, seed_review_sample
        with session_scope() as s:
            out = seed_demo(s)
            if a.review_sample:
                out["review_sample"] = seed_review_sample(s)
            print(json.dumps(out))
        return 0
    if a.cmd == "issue-user-token":
        from .models import Person
        from .security import issue_user_token
        with session_scope() as s:
            if not s.get(Person, a.person):
                print(f"orang {a.person} tidak ada", file=sys.stderr); return 2
            ut, token = issue_user_token(s, a.person, a.label)
            audit.record(s, "admin:cli", "user_token.issued", f"person:{a.person}", token_id=ut.id)
        print(json.dumps({"personId": a.person, "token": token}))
        print("Token tampil sekali. Produksi: ganti dengan SSO/OIDC.", file=sys.stderr)
        return 0
    if a.cmd == "pair-device":
        from .models import Room
        from .security import pair_device
        with session_scope() as s:
            if not s.get(Room, a.room):
                print(f"ruangan {a.room} tidak ada", file=sys.stderr); return 2
            dev, token = pair_device(s, a.room, a.label)
            audit.record(s, "admin:cli", "device.paired", f"device:{dev.id}", room=a.room)
        print(json.dumps({"deviceId": dev.id, "room": a.room, "token": token}))
        print("Simpan token di perangkat (localStorage 'mm.deviceToken'). Token tidak bisa ditampilkan lagi.", file=sys.stderr)
        return 0
    if a.cmd == "revoke-device":
        from .models import Device, utcnow
        with session_scope() as s:
            d = s.get(Device, a.device_id)
            if not d:
                print("tidak ada", file=sys.stderr); return 2
            d.revoked_at = utcnow(); audit.record(s, "admin:cli", "device.revoked", f"device:{d.id}")
        print("dicabut"); return 0
    if a.cmd in ("enroll-voiceprint", "delete-voiceprint"):
        from .consent import VOICEPRINT, person_consent
        from .vault import Vault
        with session_scope() as s:
            vs = VaultSession()
            try:
                if a.cmd == "delete-voiceprint":
                    ok = Vault(vs).delete(a.person); vs.commit()
                    audit.record(s, "admin:cli", "voiceprint.deleted", f"person:{a.person}", existed=ok)
                    print("dihapus" if ok else "tidak ada"); return 0
                if not person_consent(s, a.person, VOICEPRINT):
                    print("DITOLAK: tidak ada persetujuan voiceprint aktif (Ps. 20–22, data biometrik)", file=sys.stderr); return 3
                from .config import get_settings
                from .pipeline.audio import decode_any
                from .pipeline.providers import make_embedder
                from .pipeline.run import embed_for_enrollment
                emb = make_embedder(get_settings().wespeaker_onnx)
                if emb is None:
                    print("MM_WESPEAKER_ONNX belum diset", file=sys.stderr); return 2
                vec = embed_for_enrollment(decode_any(a.audio.read_bytes()), emb)
                Vault(vs).enroll(a.person, vec, emb.name); vs.commit()
                audit.record(s, "admin:cli", "voiceprint.enrolled", f"person:{a.person}", model=emb.name)
                print("voiceprint tersimpan (terenkripsi di vault)"); return 0
            finally:
                vs.close()
    if a.cmd == "worker":
        from .worker import loop
        loop(); return 0
    if a.cmd == "run-once":
        from .worker import run_one
        n = 0
        while run_one():
            n += 1
        print(f"{n} job diproses"); return 0
    if a.cmd == "purge":
        from .worker import purge_expired
        with session_scope() as s:
            vs = VaultSession()
            print(json.dumps(purge_expired(s, vs))); vs.close()
        return 0
    if a.cmd == "verify-audit":
        s = SessionLocal()
        ok, bad = audit.verify_chain(s); s.close()
        print("rantai audit utuh" if ok else f"RUSAK mulai event #{bad}"); return 0 if ok else 1
    if a.cmd == "show":
        from .models import Candidate, Meeting, Segment
        s = SessionLocal()
        m = s.get(Meeting, a.meeting_id)
        if not m:
            print("tidak ada", file=sys.stderr); return 2
        print(f"# {m.title} [{m.status}]")
        for sg in s.scalars(select(Segment).where(Segment.meeting_id == m.id).order_by(Segment.start)):
            tag = {"voiceprint": "", "name_mention": " (saran)", "unknown": ""}.get(sg.identity_source, "")
            print(f"{sg.start:7.1f}s  {sg.display_name}{tag}: {sg.text}")
        for c in s.scalars(select(Candidate).where(Candidate.meeting_id == m.id)):
            print(f"[{c.kind}/{c.origin}] {c.quote} | PIC={c.owner_name} tenggat={c.due_date} | {'; '.join(c.matched_rules)}")
        s.close(); return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
