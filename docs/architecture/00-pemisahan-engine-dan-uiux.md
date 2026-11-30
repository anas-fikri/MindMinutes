# Pemisahan Engine dan UI/UX

> Status: draf arsitektur v0.2, 30 Nov 2026. Dokumen ini menetapkan **batas tanggung jawab** dan **kontrak** antara Engine dan UI/UX, supaya keduanya bisa dikembangkan, diganti, dan diaudit secara terpisah.
> **Status implementasi:** kerangka engine ada di `engine/src/mindminutes_engine/` (FastAPI, 110 tes) dan sudah diuji terintegrasi dengan `ui/room-recorder` (API perangkat) dan `ui/review-web` (review `/v1/review`, hak subjek data `/v1/privacy`, konsol `/v1/admin` & `/v1/dpo`). Masuk: email kantor + batasan domain (D-009, jalur utama) atau SSO/OIDC opsional (D-008, diuji dengan Keycloak 26.0.7); keduanya berakhir di sesi cookie HttpOnly yang sama. Peran admin/DPO ditegakkan engine (D-010).
> Keputusan yang berlaku: D-001 tanpa biaya berulang, D-003 rekam berbasis persetujuan semua peserta, D-004 React, D-005 ruang rapat dulu, D-006 minimalisasi AI, D-007 campuran bahasa ID–EN, D-008 SSO/OIDC opsional pola BFF, D-009 masuk email + batas domain, D-010 menu sesuai peran. Detailnya di `keputusan.md`.

## 1. Prinsip pemisahan

| # | Prinsip | Alasan |
|---|---|---|
| P1 | **Engine headless.** Engine tidak tahu apa pun soal tampilan, cuma bicara lewat API + event. | Vendor ASR/diarization bisa diganti tanpa menyentuh UI, dan UI bisa dibangun ulang tanpa menyentuh model. |
| P2 | **Kepatuhan PDP ditegakkan di Engine, bukan di UI.** UI hanya *mengumpulkan* persetujuan dan *menampilkan* status. | UI bukan batas keamanan: client bisa dimodifikasi, di-bypass, atau di-scrape. Engine wajib **menolak** identifikasi biometrik tanpa `ConsentRecord` yang valid. |
| P3 | **Biometrik tidak pernah keluar dari Engine.** UI tidak pernah menerima vektor voiceprint/embedding, hanya status dan handle opak. | Minimisasi data (Pasal 16 UU PDP), mengecilkan permukaan serangan dan risiko deepfake. |
| P4 | **Engine mengembalikan ketidakpastian secara eksplisit** (confidence, sumber identitas, `needs_review`). UI wajib menampilkannya apa adanya. | Error akurasi tidak bisa dihilangkan (lihat riset engine), jadi harus terlihat dan bisa dikoreksi manusia. |
| P5 | **Kontrak berversi** (`/v1`). Perubahan breaking hanya lewat versi baru + masa transisi. | Engine dan UI dirilis independen. |
| P6 | **Logika dulu, AI lokal bila terpaksa** (D-006). Pemahaman isi rapat (keputusan, tugas, PIC, tanggal) dikerjakan rule engine deterministik. LLM opsional, default nonaktif. | Tidak semua isi rapat boleh dibaca AI. Hasil bisa diaudit. |

## 2. Peta tanggung jawab

```mermaid
flowchart LR
  subgraph UI["UI/UX — clients"]
    R[Room recorder<br/>React PWA di tablet/laptop ruang rapat]
    W[Web app React<br/>review & publish MoM]
    A[Admin & DPO console]
    B[Integrasi rapat online<br/>fase berikutnya]
  end
  subgraph ENG["Engine — headless services"]
    GW[API Gateway<br/>authN/Z, rate limit, audit]
    ING[Ingest & capture<br/>stream/upload]
    PIPE[Pipeline<br/>VAD → Diarization → ASR per segmen]
    ID[Identity service<br/>closed-roster matching]
    VAULT[(Biometric vault<br/>voiceprints, KMS terpisah)]
    RULE[Rule engine deterministik<br/>glosarium ID-EN, tanggal, kandidat keputusan & tugas,<br/>saran nama dari sebutan, template MoM]
    LLM[LLM lokal — OPSIONAL, default OFF<br/>hanya potongan terpilih]
    POL[Policy & consent engine<br/>retensi, tujuan, DSR]
    STORE[(Meeting store<br/>transkrip, MoM, action item)]
    AUD[(Audit log<br/>append-only)]
  end
  R & W & A & B -->|REST / WebSocket v1| GW
  GW --> ING --> PIPE --> ID
  ID <--> VAULT
  PIPE --> RULE --> STORE
  RULE -. kandidat terpilih, bila diaktifkan .-> LLM -.-> STORE
  ID --> STORE
  POL -. enforce .-> ING & ID & PIPE & STORE & VAULT & LLM
  GW --> AUD
  POL --> AUD
```

| Area | Engine (headless) | UI/UX (clients) |
|---|---|---|
| Rekaman | **Menolak memulai rekaman** sampai semua peserta yang hadir punya `ConsentRecord(recording)` aktif. Terima stream/upload, simpan terenkripsi, hitung **metrik kualitas audio** (level, SNR, clipping). | *Consent check-in* ruang rapat, tombol rekam, indikator rekam, **audio quality coach**, tombol **Tandai Keputusan/Tugas**, fallback **Catatan Manual** |
| Transkripsi | VAD, ASR (adapter: Qwen3-ASR utama, Whisper cadangan), **dijalankan per segmen hasil diarization** (forced aligner Qwen belum mendukung Indonesia), confidence kata bila tersedia | Tampilkan transkrip, sorot kata confidence rendah, editor koreksi |
| Diarization | Cluster pembicara per rekaman. Embedding cluster **ephemeral** (tidak dipersist, tidak ditautkan ke identitas). | Tampilkan "Pembicara 1/2/…", split/merge cluster |
| Identifikasi | Matching **hanya** ke peserta yang hadir **dan** punya consent voiceprint aktif. Threshold + margin → nama atau `unknown`. Saran tambahan dari **sebutan nama** (aturan, bukan AI). | Chip pembicara + sumber identitas + confidence, aksi rename / "bukan saya" |
| Voiceprint | Enrollment, quality check, penyimpanan di **vault terpisah**, gated update, hapus/kadaluarsa otomatis | Wizard enrollment opsional, status voiceprint di "Privasi Saya" |
| Pemahaman isi | **Rule engine**: koreksi glosarium dwibahasa, parser tanggal, kandidat keputusan & tugas + PIC, template MoM. LLM lokal hanya bila diaktifkan per rapat (lihat `01-kebijakan-minimalisasi-ai.md`). | Tampilkan kandidat sebagai *saran* + alasan (pola yang cocok), konfirmasi PIC, tautan ke timestamp sumber, badge penggunaan AI |
| Persetujuan | Simpan `ConsentRecord` (bukti, versi notice), **tolak** pemrosesan bila tidak ada | Layered notice, consent just-in-time, pilihan setara (tanpa dark pattern) |
| Hak subjek data | Eksekusi akses/ekspor/koreksi/hapus/batasi, SLA timer, notifikasi | Pusat "Privasi Saya", formulir permintaan, status SLA |
| Retensi | Job otomatis hapus audio/transkrip/voiceprint sesuai kebijakan, bukti pemusnahan | Badge retensi ("audio dihapus 27 hari lagi"), pengaturan admin |
| Audit | Log append-only semua akses & perubahan data pribadi | Viewer audit untuk admin/DPO |
| Keamanan | AuthN (SSO/OIDC), RBAC/ABAC per rapat, enkripsi, KMS, region pemrosesan | Hanya tampilkan yang diizinkan token. Tidak ada logika otorisasi di client. |

## 3. Kontrak API v1 (ringkas)

### 3.1 Resource utama

| Resource | Field penting | Catatan PDP |
|---|---|---|
| `Meeting` | id, title, organizer_id, room_id, participants[], sensitivity (`normal`/`confidential`), mode (`recorded`/`manual_notes`), `local_ai_summary` (bool, default false), languages (`id`, `en`) | `confidential` → retensi audio minimum, LLM dilarang. `manual_notes` → tanpa audio. |
| `Participant` | id, kind (`employee`/`guest`), display_name, attendance (`present`/`absent`), `voiceprint_status`, consents{} | Guest **tidak pernah** di-enroll voiceprint. Guest tetap wajib consent rekaman (D-003). |
| `ConsentRecord` | subject_id, purpose (`recording`/`voiceprint`/`local_ai_summary`/`model_training`), scope (`standing`/`meeting:{id}`), notice_version, granted_at, withdrawn_at, channel (`app`/`qr`/`verbal_recorded`), evidence_ref | Satu tujuan = satu record, tidak dibundel (Ps. 20–22). Bukti wajib (Ps. 24). Persetujuan lisan disimpan sebagai klip audio bukti yang terpisah dari rekaman rapat. |
| `Recording` | id, meeting_id, quality_metrics, retention_until, storage_region | Audio terenkripsi, retensi pendek |
| `Segment` | id, start, end, text, words[], speaker{…}, overlap, needs_review | Lihat contoh di bawah |
| `SpeakerCluster` | id, meeting_id, segment_ids[], identity_id?, merged_from[] | Embedding tidak pernah diekspos |
| `Identity` | id, person_id, display_name | Hanya handle; voiceprint di vault |
| `Bookmark` | id, meeting_id, kind (`decision`/`action`/`important`), at, created_by | Dari tombol Tandai di perekam. Sinyal terkuat untuk rule engine. |
| `ActionItem` | id, text, owner_id?, owner_status (`suggested`/`confirmed`), due, due_source (`parsed`/`manual`), source_segment_ids[], origin (`bookmark`/`rule`/`manual`/`local_ai`), matched_rules[] | PIC wajib dikonfirmasi manusia sebelum publish. `matched_rules` menjelaskan alasan kandidat. |
| `Minutes` | id, summary, decisions[], action_items[], status (`draft`/`in_review`/`published`), published_by | Publish = keputusan manusia |
| `DataSubjectRequest` | id, subject_id, type (`access`/`export`/`rectify`/`erase`/`restrict`/`withdraw`/`object`), due_at, status | SLA ditampilkan ke subjek data |
| `AuditEvent` | actor, action, resource, at, ip, reason | Append-only |

### 3.2 Contoh `Segment` (kontrak ketidakpastian)

```json
{
  "id": "seg_8f2c",
  "start": 812.42,
  "end": 815.10,
  "text": "Oke, manifest linehaul Surabaya saya kirim besok pagi.",
  "words": [{"w": "manifest", "start": 812.9, "end": 813.3, "conf": 0.94},
            {"w": "linehaul", "start": 813.3, "end": 813.8, "conf": 0.61}],
  "speaker": {
    "cluster_id": "spk_3",
    "identity_id": "idn_budi",
    "display_name": "Budi S.",
    "identity_source": "voiceprint",
    "confidence": 0.82,
    "alternatives": [{"identity_id": "idn_andi", "confidence": 0.41}]
  },
  "overlap": false,
  "needs_review": false
}
```

`identity_source` ∈ `voiceprint` | `name_mention` | `manual` | `unknown` (+ `platform` saat integrasi rapat online, fase berikutnya). Tidak ada sumber nama dari LLM (D-006). UI **wajib** membedakan setiap sumber secara visual (lihat design system).

### 3.3 Event (WebSocket / webhook)

| Event | Kapan | Konsumen UI |
|---|---|---|
| `recording.quality` | Tiap ±2 s selama rekam | Audio quality coach |
| `processing.progress` | Per tahap pipeline | Progress bar |
| `transcript.ready` | Transkrip + diarization selesai | Buka layar review |
| `review.required` | Ada item confidence rendah / unknown / PIC belum dikonfirmasi | Review queue + notifikasi organizer |
| `minutes.published` | MoM dipublikasi | Notifikasi peserta |
| `consent.withdrawn` | Subjek menarik persetujuan | Update status, sembunyikan atribusi biometrik |
| `dsr.due_soon` / `dsr.completed` | SLA hak subjek data | Console DPO |
| `retention.purged` | Data dihapus otomatis | Badge retensi, audit |

### 3.4 Aturan penegakan di Engine (tidak boleh hanya di UI)

0. `POST /v1/meetings/{id}/recordings` → **409** bila ada peserta `present` tanpa `consent(recording)` aktif. Respons berisi daftar yang belum setuju, dan UI menawarkan *check-in* ulang atau mode `manual_notes`.
1. `POST /v1/meetings/{id}/identify` → engine menyaring roster: `participants(present) ∩ consent(voiceprint, active)`. Peserta tanpa consent **tidak dicocokkan**.
2. Pembuatan/pembaruan voiceprint **hanya** lewat endpoint enrollment eksplisit atau koreksi manual oleh subjek sendiri. Tidak ada auto-enroll dari cluster `unknown`.
3. Semua adapter AI berjalan lokal tanpa egress jaringan (D-001, D-006). `sensitivity=confidential` → modul LLM ditolak di level policy.
3a. Modul LLM (opsional) hanya dipanggil bila `meeting.local_ai_summary=true` **dan** semua peserta hadir punya `consent(local_ai_summary)`. Input dibatasi ke agenda + segmen bertanda/kandidat.
4. `consent.withdrawn(voiceprint)` → voiceprint dihapus dari vault, atribusi lama berbasis voiceprint diubah jadi `manual`/`unknown` (sesuai kebijakan), dan event dikirim ke UI.
5. Ekspor data (`export`) berisi data milik subjek saja: transkrip ucapannya, atribusi, consent record. Tidak berisi ucapan orang lain di luar konteks yang diperlukan.

### 3.5 Aturan akurasi di Engine (dari hasil eksperimen, `docs/engine/02-hasil-eksperimen.md`)

| Aturan | Dasar |
|---|---|
| Identifikasi **per cluster**, bukan per segmen. Segmen <2 s mewarisi identitas cluster. | 77% giliran bicara Indonesia <2 s. Cluster 3×2 s = 100% benar di audio bersih vs 65% untuk segmen 1 s. |
| Threshold tunggal yang dikalibrasi di audio bersih. Di bawahnya `unknown`. **Jangan** turunkan threshold demi mengurangi "tidak dikenal". | Threshold tetap membuat sistem gagal aman: nama salah ≤0.7% di semua kondisi. |
| **Aturan margin:** nama hanya diberikan bila skor #1 − skor #2 ≥ margin. Kalau tidak, `needs_review`. | Suara mirip (cos 0.94) lolos threshold dan menghasilkan nama salah. |
| Segmen overlap → `overlap=true`, confidence diturunkan, `needs_review`. | Atribusi segmen overlap cuma 53% walau hanya 2 kandidat. |
| **Filter halusinasi ASR** (no-speech prob, compression ratio, avg logprob) + tandai segmen berisiko. | Whisper mengarang kalimat lancar / "terima kasih" di audio bising. |
| Kirim `recording.quality` real-time ke UI. | Mic jauh: WER 4.8% → 12.6% (bising + bergema: 54.9%). |
| Glosarium dwibahasa dipakai untuk **koreksi deterministik pasca-ASR**. Tidak disuntikkan ke ASR (default `MM_ASR_GLOSSARY_HINT=0`) karena hotwords terbukti memicu halusinasi istilah glosarium. Bahasa ASR **dipaksa Indonesia**: deteksi otomatis dimatikan karena salah mengira Indonesia sebagai Melayu/Spanyol. Kata Inggris tetap tertulis Inggris. | D-007, `docs/engine/03-campuran-bahasa-id-en.md` |

## 4. Abstraksi engine (supaya vendor bisa diganti)

```
ASRProvider        : transcribe(audio, lang, glossary) -> words[] (+conf)
DiarizationProvider: diarize(audio) -> clusters[] (+overlap)
EmbeddingProvider  : embed(audio) -> vector         # hanya dipanggil di dalam vault boundary
IdentityMatcher    : match(cluster_vec, roster_vecs, threshold) -> identity | unknown
RuleEngine         : correct_glossary / parse_dates / decision_candidates / action_candidates / name_mentions / assemble_minutes
LLMProvider (ops.) : summarize_selected(segments)   # default OFF, lokal, input terbatas
```

Implementasi default (self-hosted, tanpa biaya berulang): ASR = Qwen3-ASR-1.7B (utama) / faster-whisper large-v3-turbo (cadangan), keduanya tanpa petunjuk glosarium secara default. Diarization = pyannote community-1 / Nemotron 3 Diarization. Embedding = WeSpeaker. Rule engine = Python murni (+ `dateparser`, BSD-3). LLM opsional = Qwen3-8B lokal. Adapter API berbayar hanya untuk pembanding PoC. Pemilihan adapter per rapat ditentukan **policy engine** (sensitivity, region, biaya).

## 5. Struktur repo

```
MindMinutes/
├── engine/                 # semua kode headless: pipeline, identity, policy, API
│   └── experiments/        # eksperimen akurasi (reproducible)
├── ui/                     # semua client React: room recorder (PWA), web review, admin console
└── docs/
    ├── architecture/       # kontrak & batas (dokumen ini)
    ├── engine/             # riset & hasil eksperimen engine
    └── ux/                 # kebutuhan UX, PDP, design system
```

Kepemilikan: tim engine pegang `engine/` + `docs/engine/`, tim UI/UX pegang `ui/` + `docs/ux/`. Perubahan `docs/architecture/` butuh review dari kedua tim.
