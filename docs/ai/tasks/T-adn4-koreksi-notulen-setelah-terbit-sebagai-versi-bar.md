---
id: T-adn4
title: Koreksi notulen setelah terbit sebagai versi baru
status: blocked
profile: strict
created: "2026-12-03T01:15:39Z"
updated: "2026-12-03T04:17:18Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: c3a72d70c66317c516a0a6ab32d0692ed382104a
paths:
  - engine/README.md
  - engine/migrations/versions/0006_versi_notulen_unik_per_rapat.py
  - engine/src/mindminutes_engine/api/notulis.py
  - engine/src/mindminutes_engine/api/privacy.py
  - engine/src/mindminutes_engine/models.py
  - engine/src/mindminutes_engine/review.py
  - engine/src/mindminutes_engine/schemas.py
  - engine/tests/test_minutes_correction.py
  - ui/review-web/README.md
  - ui/review-web/src/App.tsx
  - ui/review-web/src/api/http.ts
  - ui/review-web/src/api/mock.ts
  - ui/review-web/src/api/types.ts
  - ui/review-web/src/i18n/id.json
  - ui/review-web/src/screens/ReviewScreen.tsx
  - ui/review-web/src/screens/Screens.tsx
  - ui/review-web/tests/e2e/review.spec.ts
  - ui/review-web/tests/unit/queue.test.ts
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T01:30:29Z"
      findings: 6
      tree: f2c27ee5a24fa1e383cb6c4a663e6ff16380cbecffc792681219ee3f3b2ecc0f
    - "n": 2
      by: claude-code
      at: "2026-12-03T01:33:46Z"
      findings: 3
      tree: 3e40f841295ec2958c0a293c84b7a46eb15b756d1486f8dbcfa2191b8c4f79a1
    - "n": 3
      by: claude-code
      at: "2026-12-03T01:34:22Z"
      findings: 0
      tree: 3e40f841295ec2958c0a293c84b7a46eb15b756d1486f8dbcfa2191b8c4f79a1
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 31419
    summary: |-
      …e RFC 7518 Section 3.2.
          return self._jws.encode(

      tests/test_session_status.py::test_extend_requires_csrf_and_resets_idle
        /home/user/MindMinutes/engine/tests/test_session_status.py:44: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          assert idle > datetime.utcnow() + timedelta(minutes=59)

      tests/test_session_status.py::test_extend_cannot_pass_absolute_limit
        /home/user/MindMinutes/engine/tests/test_session_status.py:51: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          ws.expires_at = datetime.utcnow() + timedelta(minutes=2)

      tests/test_session_status.py::test_extend_cannot_pass_absolute_limit
        /home/user/MindMinutes/engine/tests/test_session_status.py:57: DeprecationWarning: datetime.datetime.utcnow() is deprecated and scheduled for removal in a future version. Use timezone-aware objects to represent datetimes in UTC: datetime.datetime.now(datetime.UTC).
          s.query(WebSession).one().expires_at = datetime.utcnow() - timedelta(seconds=1)

      -- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/review-web


       Test Files  4 passed (4)
            Tests  24 passed (24)
         Start at  01:34:48
         Duration  1.30s (transform 432ms, setup 230ms, import 1.06s, tests 588ms, environment 1.14s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  01:34:52
         Duration  866ms (transform 191ms, setup 248ms, import 236ms, tests 127ms, environment 1.08s)
    at: "2026-12-03T01:34:53Z"
    tree: 3e40f841295ec2958c0a293c84b7a46eb15b756d1486f8dbcfa2191b8c4f79a1
  commits:
    - 1254d8e
    - 5bec4b8
    - 82c4c6e
  acceptance:
    total: 4
    done: 4
  audit:
    at: "2026-12-03T01:34:53Z"
    passed: true
    tree: 3e40f841295ec2958c0a293c84b7a46eb15b756d1486f8dbcfa2191b8c4f79a1
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
Kesalahan di notulen terbit bisa dikoreksi tanpa menghapus jejak: organizer membuka lagi notulen, menerbitkan versi baru dengan catatan koreksi wajib, peserta melihat versi lama sampai koreksi terbit dan bisa membuka riwayat versi.

## Acceptance criteria
- [x] Given notulen terbit dan pengguna adalah organizer, when memilih Koreksi notulen, then rapat kembali bisa direview, peserta tetap melihat versi terakhir yang terbit, dan aksi tercatat di audit
- [x] Given rapat sedang dikoreksi, when terbit ulang tanpa catatan koreksi (>=10 karakter), then ditolak 422 correction_note_required; dengan catatan, then versi N+1 terbit dengan catatan koreksi di snapshot dan audit
- [x] Given peserta membuka notulen, when ada lebih dari satu versi, then terlihat catatan koreksi versi terbaru dan riwayat versi yang bisa dibuka satu per satu
- [x] Given bukan organizer atau notulen belum terbit, when POST reopen, then 403/409

## Risk
Impact: endpoint baru POST /reopen, GET /minutes?version & /minutes/versions; publish menerima correctionNote; migrasi 0006 menambah UNIQUE(meeting_id, version) pada tabel minutes. UI halaman notulen & review.
Security (STRIDE):
- Spoofing/Elevation: reopen hanya organizer (organizer_meeting, 403 untuk peserta); versi hanya untuk organizer/peserta (403 lainnya), dicari dengan meeting_id (tanpa IDOR).
- Tampering: catatan koreksi divalidasi server (10–500 karakter); snapshot dibangun ulang dari data saat terbit, tidak menyalin versi lama; versi lama tidak bisa diubah.
- Repudiation: minutes.reopened (meeting, version) dan minutes.published (+ correction_note) di audit berantai hash; reopen tampil di riwayat akses peserta.
- Information disclosure: peserta hanya melihat notulen terbit, bukan draf koreksi.
- DoS: catatan dibatasi 500 karakter (snapshot, audit, /versions tidak membengkak).
- Integritas: terbit bersamaan -> UNIQUE + savepoint -> 409 concurrent_publish (diuji dengan bacaan basi); with_for_update untuk PostgreSQL.
Rollback: alembic downgrade 0005 (melepas constraint, data tetap) lalu revert commit. Upgrade gagal bila sudah ada versi ganda: periksa dengan query di kepala migrasi.
Validation: engine test_minutes_correction (4) + test_review_api + test_privacy_api; migrasi upgrade/check/downgrade/upgrade di SQLite; e2e review.spec (koreksi end-to-end) + 12/12; aitk check/audit; review independen.

## Notes

- 2026-12-03T04:17:18Z Blocked: Menunggu review bersih oleh tool lain (strict); 3 pass claude-code: 6, 3, 0

## Security checklist (OWASP ASVS 4.0.3)
<!-- Check each item when verified, or write "N/A: <reason>" after the text and check it. -->
- [x] V1 Architecture: trust boundaries and the components handling sensitive data are identified for this change (engine notulis API + migrasi minutes; lihat Risk)
- [x] V2 Authentication: credentials are verified server-side; no default, hard-coded, or weak secrets N/A: tidak ada perubahan autentikasi
- [x] V3 Session management: session tokens are random, protected, invalidated on logout and expiry N/A: tidak ada perubahan sesi
- [x] V4 Access control: every endpoint/action checks authorization server-side, deny by default (no IDOR) (reopen hanya organizer; versi hanya organizer/peserta, dicari dengan meeting_id; diuji 403)
- [x] V5 Validation, sanitization and encoding: all input validated; output encoded; no injection (SQL, OS, template) (correctionNote 10–500 karakter di server; version Query ge=1; ORM tanpa SQL mentah)
- [x] V6 Stored cryptography: sensitive data at rest uses approved algorithms; keys are not in the code N/A: tidak ada data kriptografi baru
- [x] V7 Error handling and logging: errors reveal no internals; security events are logged without secrets (409/422 dengan reason, tanpa detail internal; reopen & publish diaudit)
- [x] V8 Data protection: personal/sensitive data is minimized, not cached or logged, and removable (peserta hanya melihat versi terbit; ekspor data memuat versi terbit terakhir)
- [x] V9 Communication: TLS for all external traffic; certificates validated N/A: tidak ada komunikasi eksternal baru
- [x] V10 Malicious code: no backdoors, time bombs, or unexplained network calls; dependencies are trusted (tanpa dependensi baru)
- [x] V11 Business logic: flows cannot be abused (limits, ordering, replay, race conditions) (terbit bersamaan -> UNIQUE + rollback -> 409; status dicek setelah kunci; reopen ganda 409)
- [x] V12 Files and resources: uploads are type/size limited and stored safely; no path traversal or SSRF N/A: tidak ada unggahan/file
- [x] V13 API and web service: API inputs/outputs are schema-validated; CORS and rate limits are deliberate (skema Pydantic untuk input/output; CSRF pada POST lewat current_user)
- [x] V14 Configuration: secure defaults, security headers, no debug in production, dependencies up to date (migrasi bisa di-rollback; aitk audit lolos)

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-03T01:34:53Z (31419 ms)
- Acceptance criteria: 4/4 satisfied
- Commits: 1254d8e, 5bec4b8, 82c4c6e
- Review pass 1 by claude-code: 6 findings
- Review pass 2 by claude-code: 3 findings
- Review pass 3 by claude-code: 0 findings
