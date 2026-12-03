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
    sub.add_parser("init-db", help="buat skema (dev). Produksi: migrate")
    sub.add_parser("migrate", help="produksi: alembic upgrade head (DB utama) + skema vault biometrik; idempoten")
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
    sub.add_parser("verify-keys", help="setelah restore: MM_STORAGE_KEY/MM_VAULT_KEY bisa membuka data yang ada?")
    sub.add_parser("backup-mac", help="HMAC stdin dengan kunci turunan MM_STORAGE_KEY+MM_VAULT_KEY (keaslian backup)")
    p = sub.add_parser("has-revision", help="exit 0 bila revisi alembic dikenal image ini"); p.add_argument("revision")
    p = sub.add_parser("show", help="tampilkan transkrip & kandidat rapat"); p.add_argument("meeting_id")
    p = sub.add_parser("set-email", help="email direktori untuk mengikat akun SSO pertama kali")
    p.add_argument("--person", required=True); p.add_argument("--email", required=True)
    p = sub.add_parser("unbind-sso", help="lepas ikatan akun SSO (mis. akun IdP diganti)"); p.add_argument("--person", required=True)
    p = sub.add_parser("finish-recording", help="selesaikan rekaman macet dengan potongan yang sudah diterima")
    p.add_argument("--recording", required=True)
    p = sub.add_parser("deactivate", help="nonaktifkan akun + cabut sesinya tanpa web (pasca restore/insiden)")
    p.add_argument("--person", required=True, help="id atau email")
    p.add_argument("--force", action="store_true", help="izinkan menonaktifkan admin aktif terakhir")
    p = sub.add_parser("activate", help="aktifkan kembali akun tanpa web"); p.add_argument("--person", required=True, help="id atau email")
    p = sub.add_parser("revoke-sessions", help="cabut sesi web seseorang atau semua orang (insiden/offboarding)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--person", help="id orang atau email"); g.add_argument("--all", action="store_true", help="semua sesi aktif (semua orang masuk ulang)")
    p = sub.add_parser("grant-role", help="beri peran admin/dpo (bootstrap; selanjutnya lewat konsol admin)")
    p.add_argument("--person", required=True, help="id orang atau email"); p.add_argument("--role", choices=["admin", "dpo"], required=True)
    p = sub.add_parser("revoke-role"); p.add_argument("--person", required=True); p.add_argument("--role", choices=["admin", "dpo"], required=True)
    p = sub.add_parser("allow-domain", help="izinkan domain email untuk daftar/masuk"); p.add_argument("domain")
    p = sub.add_parser("disallow-domain"); p.add_argument("domain")
    p = sub.add_parser("set-registration", help="kebijakan pendaftaran"); p.add_argument("policy", choices=["open", "directory", "off"])
    p = sub.add_parser("dsr-list", help="antrean permintaan hak subjek data (DPO)")
    p.add_argument("--all", action="store_true", help="termasuk yang sudah selesai")
    p = sub.add_parser("dsr-resolve", help="tutup permintaan hak subjek data")
    p.add_argument("request_id"); p.add_argument("--status", choices=["in_progress", "done", "rejected"], required=True)
    p.add_argument("--note", required=True, help="keputusan/penjelasan untuk pemohon"); p.add_argument("--by", default="dpo")
    a = ap.parse_args(argv)

    from . import audit
    from .db import SessionLocal, VaultSession, create_all, session_scope

    if a.cmd == "init-db":
        create_all(); print("skema dibuat"); return 0
    if a.cmd == "migrate":
        import os

        from alembic import command
        from alembic.config import Config

        from . import vault  # noqa: F401  (registrasi tabel vault)
        from .db import VaultBase, vault_engine
        command.upgrade(Config(os.environ.get("MM_ALEMBIC_INI", "alembic.ini")), "head")
        VaultBase.metadata.create_all(vault_engine())  # vault terpisah, tanpa alembic (lihat migrations/env.py)
        print("migrasi selesai"); return 0
    if a.cmd == "seed-demo":
        create_all()
        from .seed import seed_demo, seed_review_sample
        with session_scope() as s:
            out = seed_demo(s)
            if a.review_sample:
                out["review_sample"] = seed_review_sample(s)
        if a.review_sample:
            # Sidik suara DEMO (vektor acak, bukan suara siapa pun) untuk yang setuju, agar "Privasi Saya" bisa dicoba.
            import numpy as np
            from .vault import Vault
            vs = VaultSession()
            try:
                vault = Vault(vs)
                for i, pid in enumerate(("u-rina", "u-budi")):
                    if not vault.has(pid):
                        vault.enroll(pid, np.random.default_rng(100 + i).standard_normal(256).astype(np.float32), model="demo-random")
                vs.commit()
            finally:
                vs.close()
            out["demo_voiceprints"] = ["u-rina", "u-budi"]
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
        from .config import get_settings
        from .worker import loop
        get_settings().check_keys()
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
    if a.cmd == "verify-keys":
        return _verify_keys()
    if a.cmd == "backup-mac":
        import hashlib
        import hmac

        from .config import get_settings as _settings
        cfg = _settings()
        # Kunci MAC diturunkan dari kedua kunci data: MAC cocok = backup tidak diubah DAN .env memakai kunci yang sama.
        mac_key = hashlib.sha256(b"mindminutes-backup-mac-v1\0" + cfg.key("storage") + cfg.key("vault")).digest()
        print(hmac.new(mac_key, sys.stdin.buffer.read(), hashlib.sha256).hexdigest()); return 0
    if a.cmd == "has-revision":
        import os

        from alembic.config import Config
        from alembic.script import ScriptDirectory
        if not a.revision.strip():
            print("revisi kosong (manifest backup tidak lengkap)", file=sys.stderr); return 1
        try:
            found = ScriptDirectory.from_config(Config(os.environ.get("MM_ALEMBIC_INI", "alembic.ini"))).get_revision(a.revision)
        except Exception:  # alembic melempar CommandError/AssertionError/KeyError tergantung bentuk string
            found = None
        if found is None:
            print(f"revisi {a.revision} tidak dikenal image ini (backup dari versi lebih baru?)", file=sys.stderr); return 1
        return 0
    if a.cmd == "set-email":
        from .models import Person
        with session_scope() as s:
            p = s.get(Person, a.person)
            if p is None:
                print(f"orang {a.person} tidak ada", file=sys.stderr); return 2
            p.email = a.email.strip().lower()
            audit.record(s, "admin:cli", "person.email_set", f"person:{p.id}")
        print(json.dumps({"personId": a.person, "email": a.email.strip().lower()})); return 0
    if a.cmd == "unbind-sso":
        from .models import PersonIdentity
        from .auth.sessions import revoke_all
        with session_scope() as s:
            n = 0
            for ident in s.scalars(select(PersonIdentity).where(PersonIdentity.person_id == a.person)):
                s.delete(ident); n += 1
            revoked = revoke_all(s, a.person)
            audit.record(s, "admin:cli", "auth.identity_unbound", f"person:{a.person}", identities=n, sessions_revoked=revoked)
        print(json.dumps({"identities": n, "sessionsRevoked": revoked})); return 0
    if a.cmd == "finish-recording":  # jalur admin untuk alert mm-recording-stale (sinyal selesai dari tablet hilang)
        from .models import Recording
        from .recordings import FinishConflict, finish_with_received, received_seqs
        with session_scope() as s:
            rec = s.get(Recording, a.recording)
            if rec is None:
                print(f"rekaman {a.recording} tidak ada", file=sys.stderr); return 2
            if rec.status in ("recording", "finishing"):
                try:
                    total = finish_with_received(s, rec, "admin:cli")
                except FinishConflict as e:  # tablet menyelesaikan dengan total lain tepat saat ini
                    print(str(e), file=sys.stderr); return 3
                if total is None:
                    # job menunggu potongan yang tak akan datang; buka perekam di tablet agar sisa antrean terkirim dulu
                    seqs = received_seqs(s, rec.id)
                    print(f"rekaman {rec.id}: urutan potongan bolong atau kosong (diterima {len(seqs)}, tertinggi {seqs[-1] if seqs else '-'})",
                          file=sys.stderr)
                    return 3
            result = {"recording": rec.id, "totalChunks": rec.total_chunks, "status": rec.status}
        print(json.dumps(result)); return 0
    if a.cmd in ("deactivate", "activate"):  # sama dengan PATCH /v1/admin/users/{id} active=false/true
        from .auth.sessions import revoke_all
        from .models import Person, PersonRole
        on = a.cmd == "activate"
        with session_scope() as s:
            ref = a.person.strip()
            p = s.query(Person).filter(Person.email == ref.lower()).first() if "@" in ref else s.get(Person, ref)
            if p is None:
                print(f"orang {ref} tidak ada", file=sys.stderr); return 1 if "@" in ref else 2
            n = 0
            if p.active != on:
                if not on and not a.force:
                    admins = set(s.scalars(select(PersonRole.person_id).join(Person, Person.id == PersonRole.person_id)
                                           .where(PersonRole.role == "admin", Person.active.is_(True))))
                    if admins == {p.id}:  # tanpa admin aktif, konsol Admin tidak bisa dibuka untuk memulihkannya
                        print(f"{ref} admin aktif terakhir; beri peran admin ke orang lain dulu (grant-role) atau pakai --force", file=sys.stderr)
                        return 3
                p.active = on
                n = 0 if on else revoke_all(s, p.id)
                audit.record(s, "admin:cli", "person.activated" if on else "person.deactivated", f"person:{p.id}", sessions_revoked=n)
            out = {"person": p.id, "active": on, "sessions_revoked": n}
        print(json.dumps(out)); return 0
    if a.cmd == "revoke-sessions":
        from sqlalchemy import update

        from .auth.sessions import revoke_all
        from .models import Person, WebSession, utcnow
        with session_scope() as s:
            if a.all:
                n = s.execute(update(WebSession).where(WebSession.revoked_at.is_(None))
                              .values(revoked_at=utcnow(), id_token_enc=None)).rowcount or 0
                audit.record(s, "admin:cli", "auth.sessions_revoked_all", "system", count=n)
            else:
                if "@" in a.person:
                    p = s.query(Person).filter(Person.email == a.person.strip().lower()).first()
                    if p is None:
                        print(f"tidak ada orang dengan email {a.person}", file=sys.stderr); return 1
                    a.person = p.id
                if s.get(Person, a.person) is None:  # salah ketik id tidak boleh tampak sukses ("revoked": 0)
                    print(f"orang {a.person} tidak ada", file=sys.stderr); return 2
                n = revoke_all(s, a.person)
                audit.record(s, "admin:cli", "auth.sessions_revoked", f"person:{a.person}", count=n)
        print(json.dumps({"revoked": n})); return 0
    if a.cmd in ("grant-role", "revoke-role"):
        from .auth.roles import roles_of, set_roles
        if "@" in a.person:  # bootstrap admin pertama setelah ia mendaftar dengan email kantor
            from .models import Person
            with session_scope() as s:
                p = s.query(Person).filter(Person.email == a.person.strip().lower()).first()
                if p is None:
                    print(f"tidak ada orang dengan email {a.person}", file=sys.stderr); return 1
                a.person = p.id
        from .models import Person
        with session_scope() as s:
            if not s.get(Person, a.person):
                print(f"orang {a.person} tidak ada", file=sys.stderr); return 2
            cur = set(roles_of(s, a.person))
            cur = cur | {a.role} if a.cmd == "grant-role" else cur - {a.role}
            added, removed = set_roles(s, a.person, sorted(cur), "admin:cli")
            audit.record(s, "admin:cli", "role.changed", f"person:{a.person}", added=added, removed=removed)
            print(json.dumps({"personId": a.person, "roles": roles_of(s, a.person)}))
        return 0
    if a.cmd in ("allow-domain", "disallow-domain"):
        from .auth.emailauth import DOMAIN_RE
        from .models import AllowedDomain
        d = a.domain.strip().lower().lstrip("@")
        if not DOMAIN_RE.match(d):
            print("format domain tidak valid", file=sys.stderr); return 2
        with session_scope() as s:
            row = s.get(AllowedDomain, d)
            if a.cmd == "allow-domain" and row is None:
                s.add(AllowedDomain(domain=d, added_by="admin:cli"))
            elif a.cmd == "disallow-domain" and row is not None:
                s.delete(row)
            audit.record(s, "admin:cli", "domain.allowed" if a.cmd == "allow-domain" else "domain.removed", f"domain:{d}")
        print(json.dumps({"domain": d, "allowed": a.cmd == "allow-domain"})); return 0
    if a.cmd == "set-registration":
        from .models import AppSetting
        with session_scope() as s:
            st = s.get(AppSetting, "registration") or AppSetting(key="registration")
            st.value, st.updated_by = {"policy": a.policy}, "admin:cli"
            s.add(st)
            audit.record(s, "admin:cli", "settings.registration", "settings:registration", policy=a.policy)
        print(json.dumps({"registration": a.policy})); return 0
    if a.cmd == "dsr-list":
        from .models import DataRequest, utcnow
        with session_scope() as s:
            q = select(DataRequest).order_by(DataRequest.due_at)
            if not a.all:
                q = q.where(DataRequest.status.in_(["open", "in_progress"]))
            now = utcnow()
            for r in s.scalars(q):
                due = r.due_at if r.due_at.tzinfo else r.due_at.replace(tzinfo=now.tzinfo)
                left = (due - now).total_seconds() / 3600
                flag = "TERLAMBAT" if left < 0 and r.status in ("open", "in_progress") else f"{left:.0f} jam lagi"
                print(f"{r.id}  {r.status:<11} {r.kind:<11} {r.person_id:<10} tenggat {due:%Y-%m-%d %H:%M} ({flag})  {r.details[:60]}")
        return 0
    if a.cmd == "dsr-resolve":
        from .models import DataRequest, utcnow
        with session_scope() as s:
            r = s.get(DataRequest, a.request_id)
            if r is None:
                print("permintaan tidak ada", file=sys.stderr); return 2
            r.status, r.resolution = a.status, a.note
            if a.status in ("done", "rejected"):
                r.resolved_at = utcnow()
            audit.record(s, f"admin:{a.by}", "dsr.updated", f"dsr:{r.id}", status=a.status)
        print(json.dumps({"id": a.request_id, "status": a.status})); return 0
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


def _verify_keys() -> int:
    """Dekripsi satu sampel per kunci. Kunci salah setelah restore = audio & sidik suara tak terbaca, jadi harus gagal keras."""
    from cryptography.exceptions import InvalidTag

    from .db import VaultSession
    from .storage import audio_store, evidence_store
    from .vault import Vault, Voiceprint
    bad = 0
    for label, store in (("audio", audio_store()), ("bukti persetujuan", evidence_store())):
        sample = next((p for p in sorted(store.root.rglob("*")) if p.is_file() and not p.name.endswith(".tmp")), None)
        if sample is None:
            print(f"{label}: kosong, tidak diuji"); continue
        try:
            store.read(sample.relative_to(store.root).as_posix())
            print(f"{label} ok")
        except (InvalidTag, ValueError):
            print(f"{label}: MM_STORAGE_KEY tidak cocok dengan data ({sample.name})", file=sys.stderr); bad = 1
    vs = VaultSession()
    try:
        vp = vs.query(Voiceprint).first()
        if vp is None:
            print("sidik suara: kosong, tidak diuji")
        else:
            try:
                Vault(vs)._dec(vp); print("sidik suara ok")
            except InvalidTag:
                print("sidik suara: MM_VAULT_KEY tidak cocok dengan data", file=sys.stderr); bad = 1
    finally:
        vs.close()
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
