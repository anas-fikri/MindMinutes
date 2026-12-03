---
id: T-rjcz
title: Peringatan sesi akan habis + draf catatan tidak hilang
status: blocked
profile: strict
created: "2026-12-02T19:33:33Z"
updated: "2026-12-03T01:14:52Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: e7d68c3adb873e273c125ae646b8fdb73f6d6ec3
paths:
  - engine/README.md
  - engine/devtools/keycloak_dev_realm.py
  - engine/src/mindminutes_engine/api/auth.py
  - engine/src/mindminutes_engine/auth/sessions.py
  - engine/tests/test_session_status.py
  - ui/review-web/README.md
  - ui/review-web/src/App.tsx
  - ui/review-web/src/api/http.ts
  - ui/review-web/src/api/mock.ts
  - ui/review-web/src/api/types.ts
  - ui/review-web/src/components/SessionWatch.tsx
  - ui/review-web/src/flush.ts
  - ui/review-web/src/i18n/id.json
  - ui/review-web/src/screens/ReviewScreen.tsx
  - ui/review-web/src/styles/app.css
  - ui/review-web/tests/e2e/integration.spec.ts
  - ui/review-web/tests/e2e/session.spec.ts
  - ui/review-web/tests/unit/session-watch.test.tsx
review:
  passes:
    - "n": 1
      by: claude-code
      at: "2026-12-02T19:46:50Z"
      findings: 9
      tree: 00fa5cd9c818d77cac0141f9ec06a892b8a33abd5ab7374024f2e282299f1e66
    - "n": 2
      by: claude-code
      at: "2026-12-02T19:49:49Z"
      findings: 3
      tree: 65f435a4b3158e01dfaf9131df1fe4af58033e44142bd319adb073358369a216
    - "n": 3
      by: claude-code
      at: "2026-12-02T19:50:35Z"
      findings: 0
      tree: bf2b42ab74de8537fea21ddb81ce57ff6dae9df6bdb1b0b0abdba6446ab7644d
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 26703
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
         Start at  19:50:57
         Duration  1.21s (transform 420ms, setup 172ms, import 1.03s, tests 552ms, environment 1.03s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:51:01
         Duration  835ms (transform 161ms, setup 199ms, import 234ms, tests 123ms, environment 1.03s)
    at: "2026-12-02T19:51:02Z"
    tree: bf2b42ab74de8537fea21ddb81ce57ff6dae9df6bdb1b0b0abdba6446ab7644d
  commits:
    - 2a5a945
    - 3a7bede
    - 3d9841d
    - ab68f19
    - bccfe0b
  acceptance:
    total: 4
    done: 4
  audit:
    at: "2026-12-02T19:51:02Z"
    passed: true
    tree: bf2b42ab74de8537fea21ddb81ce57ff6dae9df6bdb1b0b0abdba6446ab7644d
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
Notulis tidak kehilangan catatan saat sesi habis: peringatan 5 menit sebelum batas idle/absolut dengan pilihan tetap masuk atau keluar, catatan review tersimpan otomatis, dan sesi habis membawa kembali ke halaman yang sama setelah masuk.

## Acceptance criteria
- [x] Given sesi cookie tinggal <=5 menit (idle atau absolut), when pengguna di aplikasi, then dialog peringatan dengan hitung mundur, 'Tetap masuk' memperpanjang sesi (bila belum melewati batas absolut) dan 'Keluar'
- [x] Given status sesi dicek, when GET /auth/session, then engine mengembalikan waktu habis idle & absolut tanpa memperpanjang sesi; POST /auth/session/extend (CSRF) memperpanjang idle
- [x] Given notulis mengetik catatan review, when berhenti mengetik beberapa detik, then catatan tersimpan ke server tanpa perlu blur
- [x] Given sesi sudah habis, when request berikutnya 401, then layar meminta masuk lagi dengan pesan sesi berakhir dan kembali ke halaman yang sama setelah masuk

## Risk
Impact: dua endpoint baru di engine (GET /auth/session, POST /auth/session/extend) dan penanganan sesi di review-web; tanpa migrasi atau perubahan skema.
Security (STRIDE):
- Spoofing: memakai autentikasi cookie yang sama (authenticate_session); pengguna nonaktif/sesi dicabut -> 401.
- Tampering: extend wajib CSRF (X-Requested-With + Origin di MM_WEB_ORIGINS); cookie SameSite=Strict.
- Repudiation: extend tidak diaudit (setara request biasa yang juga memperpanjang idle); login/logout tetap diaudit.
- Information disclosure: status hanya berisi batas waktu sesi milik pemanggil; respons lintas origin tidak terbaca (tanpa CORS kredensial).
- Denial of service: status murah (satu SELECT), dipanggil jarang (sebelum jendela peringatan, coba-ulang 30 dtk); tanpa rate limit khusus, sama dengan endpoint terautentikasi lain.
- Elevation: extend hanya mengatur ulang idle; batas absolut 10 jam tidak bisa dilewati (diuji). Status tidak memperpanjang sesi (touch=False, diuji), jadi polling tidak menahan sesi hidup.
Rollback: revert commit 3a7bede..HEAD (fitur) secara utuh; tidak ada data yang perlu dipulihkan.
Validation: engine test_session_status.py (5), unit session-watch (8), e2e session.spec (2) + seluruh e2e mock 12/12, aitk check, aitk audit, 3 review pass independen.

## Notes

- 2026-12-03T01:14:52Z Blocked: Menunggu review bersih oleh tool lain (strict); 3 pass claude-code: 9, 3, 0

## Security checklist (OWASP ASVS 4.0.3)
<!-- Check each item when verified, or write "N/A: <reason>" after the text and check it. -->
- [x] V1 Architecture: trust boundaries and the components handling sensitive data are identified for this change (engine auth + UI sesi; lihat Risk)
- [x] V2 Authentication: credentials are verified server-side; no default, hard-coded, or weak secrets (sandi demo Keycloak dihapus dari repo)
- [x] V3 Session management: session tokens are random, protected, invalidated on logout and expiry (idle/absolut ditegakkan server; extend tidak melewati absolut; status tidak memperpanjang)
- [x] V4 Access control: every endpoint/action checks authorization server-side, deny by default (no IDOR) (hanya sesi pemanggil, tanpa parameter id)
- [x] V5 Validation, sanitization and encoding: all input validated; output encoded; no injection (SQL, OS, template) (endpoint tanpa input selain cookie)
- [x] V6 Stored cryptography: N/A: tidak ada data kriptografi baru; id sesi tetap disimpan sebagai SHA-256
- [x] V7 Error handling and logging: errors reveal no internals; security events are logged without secrets (401 hanya reason session_expired/no_session)
- [x] V8 Data protection: personal/sensitive data is minimized, not cached or logged, and removable (catatan disimpan ke server, tidak ke localStorage)
- [x] V9 Communication: N/A: tidak ada komunikasi eksternal baru; cookie __Host- Secure tetap
- [x] V10 Malicious code: no backdoors, time bombs, or unexplained network calls; dependencies are trusted (tanpa dependensi baru)
- [x] V11 Business logic: flows cannot be abused (limits, ordering, replay, race conditions) (PUT catatan diantrekan; race cookie lintas tab dihindari)
- [x] V12 Files and resources: N/A: tidak ada unggahan atau akses file
- [x] V13 API and web service: API inputs/outputs are schema-validated; CORS and rate limits are deliberate (respons JSON tetap; CSRF pada POST)
- [x] V14 Configuration: secure defaults, security headers, no debug in production, dependencies up to date (npm audit 0, aitk audit lolos)

## Evidence
<!-- Generated by aitk close. -->
- Check: `./scripts/check.sh` → exit 0 at 2026-12-02T19:51:02Z (26703 ms)
- Acceptance criteria: 4/4 satisfied
- Commits: 2a5a945, 3a7bede, 3d9841d, ab68f19, bccfe0b
- Review pass 1 by claude-code: 9 findings
- Review pass 2 by claude-code: 3 findings
- Review pass 3 by claude-code: 0 findings
