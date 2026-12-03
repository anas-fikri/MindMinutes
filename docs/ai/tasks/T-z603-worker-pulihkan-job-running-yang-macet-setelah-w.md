---
id: T-z603
title: 'Worker: pulihkan job ''running'' yang macet setelah worker crash/restart (claim hanya ambil queued)'
status: in_review
profile: strict
created: "2026-12-03T05:52:57Z"
updated: "2026-12-03T09:12:15Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: b6916b9d397ebcfcc120fd435851a35cb9c98e08
paths:
  - deploy/RUNBOOK.md
  - deploy/restore.sh
  - engine/README.md
  - engine/migrations/versions/0007_lease_job.py
  - engine/src/mindminutes_engine/jobs.py
  - engine/src/mindminutes_engine/models.py
  - engine/src/mindminutes_engine/pipeline/run.py
  - engine/src/mindminutes_engine/worker.py
  - engine/tests/test_jobs_lease.py
  - scripts/check.sh
  - ui/review-web/src/i18n/id.json
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-03T09:04:18Z"
      findings: 7
      tree: 333469765ada8c9cbf03411bd602dcbfeb969f18b008237d368ac28cb38b987e
    - "n": 2
      by: claude-code
      at: "2026-12-03T09:09:44Z"
      findings: 2
      tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
    - "n": 3
      by: claude-code
      at: "2026-12-03T09:10:45Z"
      findings: 0
      tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 36765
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
         Start at  09:11:17
         Duration  1.18s (transform 402ms, setup 160ms, import 951ms, tests 560ms, environment 1.03s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  09:11:21
         Duration  814ms (transform 169ms, setup 194ms, import 256ms, tests 130ms, environment 978ms)
    at: "2026-12-03T09:11:22Z"
    tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
  commits:
    - 03abf70
    - 09ebb39
    - 1959c49
    - 1d57235
    - 25d880d
    - "3166521"
    - 3a869f0
    - 48cdea7
    - 4b627d1
    - 4c0141e
    - 4faeed9
    - 54cd695
    - 6870da7
    - "7294225"
    - 9693a76
    - a2fed25
    - b46afdf
    - b6916b9
    - bd143eb
    - c8e5232
    - d7aee2a
    - d942e83
    - dadef33
    - e3183c6
    - fe59b69
  acceptance:
    total: 6
    done: 6
  audit:
    at: "2026-12-03T09:12:07Z"
    passed: true
    tree: 90248807e8fa504c7c79ec91907f87f3bd5dbb73d9c702a6590a888ec9579538
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
Job yang berstatus running saat worker crash/di-restart/OOM kini macet selamanya: claim hanya mengambil queued, dan admin harus UPDATE manual. Solusi: lease. Claim menulis lease_until dan token klaim; thread denyut worker memperpanjang lease job yang sedang dikerjakan; claim juga mengambil job running yang lease-nya habis (atau NULL, dari versi lama). Penyelesaian/retry dipagari token sehingga worker yang kehilangan lease tidak menimpa hasil worker lain. Job yang terus menjatuhkan worker berhenti di MAX_ATTEMPTS menjadi failed (rapat ikut failed). updated_at tetap = waktu klaim agar alert mm-job-stuck tetap menangkap job yang hidup tapi hang.

## Acceptance criteria
- [x] Given job running dengan lease habis (worker mati), when worker berikutnya claim, then job itu diproses ulang dan selesai tanpa SQL manual; job running tanpa lease (data versi lama) juga diambil
- [x] Given job yang lease-nya masih berlaku (sedang dikerjakan, denyut memperpanjang), when worker lain claim, then job tidak diambil dua kali dan updated_at tidak berubah (alert mm-job-stuck tetap bekerja)
- [x] Given worker kehilangan lease lalu job diambil worker lain, when worker lama selesai, then hasilnya dibatalkan (tidak menimpa) dan tercatat di log
- [x] Given job yang terus menjatuhkan worker, when attempts mencapai MAX_ATTEMPTS, then job failed, rekaman dan rapat failed, tercatat di audit
- [x] Given backup dari skema sebelum 0007, when restore.sh dijalankan, then restore selesai, migrate naik ke 0007, smoke lolos
- [x] Given stack compose, when worker dibunuh (docker kill) di tengah job, then setelah restart job selesai sendiri; runbook diperbarui (langkah SQL manual dihapus)

## Risk
Impact: semua job pipeline (rekaman, catatan manual) lewat antrean baru; migrasi 0007 menambah 2 kolom nullable di jobs (metadata-only di PostgreSQL, tanpa kunci tabel panjang). Job running dari versi lama (lease NULL) langsung diambil ulang setelah upgrade: aman karena compose menghentikan worker lama sebelum yang baru jalan.
Security (STRIDE): Tampering/Repudiation: hasil worker yang kehilangan lease di-rollback (pagar token), kegagalan tercatat di audit (recording.failed, manual_notes.failed). DoS: job beracun dibatasi 6 percobaan; perpanjangan lease di thread terpisah sehingga DB lambat tidak membuat worker tampak mati. Tidak ada data pribadi baru, tidak ada permukaan API baru.
Rollback: git checkout versi sebelumnya + docker compose up -d --build; kolom 0007 nullable dan diabaikan kode lama (alembic downgrade 0006 teruji bolak-balik di PostgreSQL oleh reviewer). Job running yang tertinggal saat rollback perlu langkah SQL lama di runbook versi itu.
Validation: 9 tes lease (gagal pada kode lama, 1 dibuktikan gagal di Python 3.12 pada bug _stop), seluruh suite di venv 3.12 = versi image; reviewer menguji konkurensi 6 thread x 30 putaran di PostgreSQL 17 (0 klaim ganda); drill compose: docker kill worker di tengah job -> selesai setelah lease habis; restore backup 0006 -> migrate 0007 -> smoke lolos.

## Notes

## Security checklist (OWASP ASVS 4.0.3)
<!-- Check each item when verified, or write "N/A: <reason>" after the text and check it. -->
- [x] V1 Architecture: trust boundaries and the components handling sensitive data are identified for this change: hanya worker <-> PostgreSQL di jaringan internal compose; tidak ada batas kepercayaan baru.
- [x] V2 Authentication: N/A: tidak menyentuh autentikasi; claim_token bukan kredensial (pagar konkurensi internal, secrets.token_hex).
- [x] V3 Session management: N/A: tidak menyentuh sesi web.
- [x] V4 Access control: N/A: tidak ada endpoint baru; antrean hanya diakses proses worker dengan role DB mm.
- [x] V5 Validation, sanitization and encoding: semua query lewat SQLAlchemy terparametrisasi; SQL restore.sh konstan tanpa input.
- [x] V6 Stored cryptography: N/A: tidak ada data terenkripsi baru; token klaim acak dari secrets.
- [x] V7 Error handling and logging: log worker hanya id job dan id rekaman/rapat; kehilangan lease dan kegagalan tercatat (log + audit recording.failed/manual_notes.failed); token tidak dicatat.
- [x] V8 Data protection: tidak ada data pribadi baru; hasil worker yang kehilangan lease di-rollback (tidak ada salinan ganda transkrip); vault commit tetap sebelum pagar agar penghapusan sidik suara tidak terblokir.
- [x] V9 Communication: N/A: tidak ada lalu lintas eksternal baru.
- [x] V10 Malicious code: tidak ada dependensi baru; tidak ada panggilan jaringan baru.
- [x] V11 Business logic: balapan klaim/perpanjang/selesai dipagari WHERE status+token (diuji 6 thread x 30 putaran di PostgreSQL 17); job beracun dibatasi MAX_ATTEMPTS=6.
- [x] V12 Files and resources: N/A: tidak menyentuh unggahan atau berkas.
- [x] V13 API and web service: N/A: tidak ada perubahan API (hanya label audit di UI DPO).
- [x] V14 Configuration: tidak ada konfigurasi baru; check.sh kini memaksa versi Python tes = image produksi.

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-03T09:11:22Z (36765 ms)
- Acceptance criteria: 6/6 satisfied
- Commits: 03abf70, 09ebb39, 1959c49, 1d57235, 25d880d, 3166521, 3a869f0, 48cdea7, 4b627d1, 4c0141e, 4faeed9, 54cd695, 6870da7, 7294225, 9693a76, a2fed25, b46afdf, b6916b9, bd143eb, c8e5232, d7aee2a, d942e83, dadef33, e3183c6, fe59b69
- Review pass 1 by claude-code: 7 findings
- Review pass 2 by claude-code: 2 findings
- Review pass 3 by claude-code: 0 findings
