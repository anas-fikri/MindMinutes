---
id: T-adn4
title: Koreksi notulen setelah terbit sebagai versi baru
status: in_review
profile: standard
created: "2026-12-03T01:15:39Z"
updated: "2026-12-03T01:33:46Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: c3a72d70c66317c516a0a6ab32d0692ed382104a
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
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 24651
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
         Start at  01:33:42
         Duration  1.04s (transform 294ms, setup 143ms, import 820ms, tests 501ms, environment 939ms)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  01:33:45
         Duration  741ms (transform 139ms, setup 173ms, import 197ms, tests 108ms, environment 938ms)
    at: "2026-12-03T01:33:46Z"
    tree: 3e40f841295ec2958c0a293c84b7a46eb15b756d1486f8dbcfa2191b8c4f79a1
  audit:
    at: "2026-12-03T01:30:05Z"
    passed: true
    tree: f2c27ee5a24fa1e383cb6c4a663e6ff16380cbecffc792681219ee3f3b2ecc0f
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
Kesalahan di notulen terbit bisa dikoreksi tanpa menghapus jejak: organizer membuka lagi notulen, menerbitkan versi baru dengan catatan koreksi wajib, peserta melihat versi lama sampai koreksi terbit dan bisa membuka riwayat versi.

## Acceptance criteria
- [ ] Given notulen terbit dan pengguna adalah organizer, when memilih Koreksi notulen, then rapat kembali bisa direview, peserta tetap melihat versi terakhir yang terbit, dan aksi tercatat di audit
- [ ] Given rapat sedang dikoreksi, when terbit ulang tanpa catatan koreksi (>=10 karakter), then ditolak 422 correction_note_required; dengan catatan, then versi N+1 terbit dengan catatan koreksi di snapshot dan audit
- [ ] Given peserta membuka notulen, when ada lebih dari satu versi, then terlihat catatan koreksi versi terbaru dan riwayat versi yang bisa dibuka satu per satu
- [ ] Given bukan organizer atau notulen belum terbit, when POST reopen, then 403/409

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
