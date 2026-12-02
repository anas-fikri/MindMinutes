# Conventions

<!-- Every agent sees the first lines of this file in its brief. Keep it short and specific. -->

- Stack and versions: engine Python 3.11, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 (camelCase), SQLite dev; UI React 18 + Vite + TypeScript strict, react-i18next; Playwright + axe; Vitest.
- Structure: engine/src/mindminutes_engine (api/, auth/, pipeline/, rules/), engine/tests, engine/migrations; ui/review-web, ui/room-recorder, ui/shared, ui/design-system (tokens.json -> generated CSS); keputusan di docs/architecture/keputusan.md (D-xxx, O-xxx).
- Naming and style: istilah domain (rapat, notulen, ucapan, sidik suara, DSR), bukan manager/helper; semua teks UI di src/i18n/id.json (Bahasa Indonesia).
- Errors: engine mengembalikan {detail, reason}; UI memetakan reason ke teks aman; jangan menelan error tanpa alasan tertulis.
- Data: waktu UTC di DB, tampil WIB; audio diproses di memori bila bisa; vektor sidik suara hanya di vault terpisah; audit append-only berantai hash.
- Tests: engine pytest (tests/), UI vitest (unit) + Playwright e2e mock dengan axe (terang/gelap, 390 px); integrasi engine sungguhan via MM_E2E_* env. Gate: ./scripts/check.sh.
- Security: sesi cookie __Host- HttpOnly SameSite=Strict, CSRF X-Requested-With + Origin; RBAC admin/dpo dipisah; rahasia hanya lewat env; UU PDP: persetujuan dicatat sebelum proses.
- Git and versioning: Conventional Commits; aitk release for versions and the changelog
- UI consistency: token & komponen dari ui/design-system (mm-*); token terkunci (recording, privacy, unknown) hanya untuk maknanya; anti-slop: tanpa kartu bertumpuk, garis aksen kiri, ikon dekoratif di judul, paragraf intro, KPI tile, pil di mana-mana; kontras AA wajib.
