---
id: T-rjcz
title: Peringatan sesi akan habis + draf catatan tidak hilang
status: in_review
profile: standard
created: "2026-12-02T19:33:33Z"
updated: "2026-12-02T19:49:49Z"
created_by: claude-code
workers:
  - claude-code
branch: claude/ecstatic-cori-jm9pxw
base: e7d68c3adb873e273c125ae646b8fdb73f6d6ec3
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
evidence:
  check:
    cmd: ./scripts/check.sh
    exit_code: 0
    duration_ms: 27029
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
         Start at  19:49:44
         Duration  1.24s (transform 334ms, setup 172ms, import 942ms, tests 597ms, environment 1.06s)

      tokens: 38 warna, 2 tema → src/styles/generated/
      tokens: 38 warna, 2 tema → src/styles/generated/

       RUN  v4.1.12 /home/user/MindMinutes/ui/room-recorder


       Test Files  5 passed (5)
            Tests  25 passed (25)
         Start at  19:49:48
         Duration  862ms (transform 195ms, setup 206ms, import 274ms, tests 142ms, environment 1.04s)
    at: "2026-12-02T19:49:49Z"
    tree: 65f435a4b3158e01dfaf9131df1fe4af58033e44142bd319adb073358369a216
  audit:
    at: "2026-12-02T19:46:34Z"
    passed: true
    tree: 00fa5cd9c818d77cac0141f9ec06a892b8a33abd5ab7374024f2e282299f1e66
    results:
      - name: aitk secret scan (tracked files)
        exit_code: 0
---

## Objective
Notulis tidak kehilangan catatan saat sesi habis: peringatan 5 menit sebelum batas idle/absolut dengan pilihan tetap masuk atau keluar, catatan review tersimpan otomatis, dan sesi habis membawa kembali ke halaman yang sama setelah masuk.

## Acceptance criteria
- [ ] Given sesi cookie tinggal <=5 menit (idle atau absolut), when pengguna di aplikasi, then dialog peringatan dengan hitung mundur, 'Tetap masuk' memperpanjang sesi (bila belum melewati batas absolut) dan 'Keluar'
- [ ] Given status sesi dicek, when GET /auth/session, then engine mengembalikan waktu habis idle & absolut tanpa memperpanjang sesi; POST /auth/session/extend (CSRF) memperpanjang idle
- [ ] Given notulis mengetik catatan review, when berhenti mengetik beberapa detik, then catatan tersimpan ke server tanpa perlu blur
- [ ] Given sesi sudah habis, when request berikutnya 401, then layar meminta masuk lagi dengan pesan sesi berakhir dan kembali ke halaman yang sama setelah masuk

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
