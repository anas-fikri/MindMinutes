# Pemisahan Engine dan UI/UX

> Status: draf arsitektur v0.1, 30 Nov 2026. Dokumen ini menetapkan **batas tanggung jawab** dan **kontrak** antara Engine dan UI/UX, supaya keduanya bisa dikembangkan, diganti, dan diaudit secara terpisah.

## 1. Prinsip pemisahan

| # | Prinsip | Alasan |
|---|---|---|
| P1 | **Engine headless.** Engine tidak tahu apa pun soal tampilan, cuma bicara lewat API + event. | Vendor ASR/diarization bisa diganti tanpa menyentuh UI, dan UI bisa dibangun ulang tanpa menyentuh model. |
| P2 | **Kepatuhan PDP ditegakkan di Engine, bukan di UI.** UI hanya *mengumpulkan* persetujuan dan *menampilkan* status. | UI bukan batas keamanan: client bisa dimodifikasi, di-bypass, atau di-scrape. Engine wajib **menolak** identifikasi biometrik tanpa `ConsentRecord` yang valid. |
| P3 | **Biometrik tidak pernah keluar dari Engine.** UI tidak pernah menerima vektor voiceprint/embedding, hanya status dan handle opak. | Minimisasi data (Pasal 16 UU PDP), mengecilkan permukaan serangan dan risiko deepfake. |
| P4 | **Engine mengembalikan ketidakpastian secara eksplisit** (confidence, sumber identitas, `needs_review`). UI wajib menampilkannya apa adanya. | Error akurasi tidak bisa dihilangkan (lihat riset engine), jadi harus terlihat dan bisa dikoreksi manusia. |
| P5 | **Kontrak berversi** (`/v1`). Perubahan breaking hanya lewat versi baru + masa transisi. | Engine dan UI dirilis independen. |

## 2. Peta tanggung jawab

```mermaid
flowchart LR
  subgraph UI["UI/UX — clients"]
    W[Web app<br/>review & publish MoM]
    M[Mobile/desktop recorder]
    B[Meeting bot persona<br/>Zoom/Teams]
    A[Admin & DPO console]
  end
  subgraph ENG["Engine — headless services"]
    GW[API Gateway<br/>authN/Z, rate limit, audit]
    ING[Ingest & capture<br/>stream/upload]
    PIPE[Pipeline<br/>VAD → Diarization → ASR per segmen]
    ID[Identity service<br/>closed-roster matching]
    VAULT[(Biometric vault<br/>voiceprints, KMS terpisah)]
    LLM[LLM service<br/>koreksi glosarium, MoM, saran nama]
    POL[Policy & consent engine<br/>retensi, tujuan, DSR]
    STORE[(Meeting store<br/>transkrip, MoM, action item)]
    AUD[(Audit log<br/>append-only)]
  end
  W & M & B & A -->|REST / WebSocket v1| GW
  GW --> ING --> PIPE --> ID
  ID <--> VAULT
  PIPE --> LLM --> STORE
  ID --> STORE
  POL -. enforce .-> ID & PIPE & STORE & VAULT
  GW --> AUD
  POL --> AUD
```

| Area | Engine (headless) | UI/UX (clients) |
|---|---|---|
| Rekaman | Terima stream/upload, simpan terenkripsi, hitung **metrik kualitas audio** (level, SNR, jarak estimasi) | Tombol rekam, indikator rekam, **audio quality coach** berbasis metrik dari engine |
| Transkripsi | VAD, ASR (adapter: Qwen3-ASR utama, Whisper cadangan), **dijalankan per segmen hasil diarization** (forced aligner Qwen belum mendukung Indonesia), confidence kata bila tersedia | Tampilkan transkrip, sorot kata confidence rendah, editor koreksi |
| Diarization | Cluster pembicara per rekaman. Embedding cluster **ephemeral** (tidak dipersist, tidak ditautkan ke identitas). | Tampilkan "Pembicara 1/2/…", split/merge cluster |
| Identifikasi | Matching **hanya** ke peserta yang diundang **dan** punya consent aktif. Threshold → nama atau `unknown`. | Chip pembicara + sumber identitas + confidence, aksi rename / "bukan saya" |
| Voiceprint | Enrollment, quality check, penyimpanan di **vault terpisah**, gated update, hapus/kadaluarsa otomatis | Wizard enrollment opsional, status voiceprint di "Privasi Saya" |
| LLM | Koreksi glosarium, ringkasan, keputusan, action item, **saran** PIC/nama + kutipan sumber | Tampilkan sebagai *saran*, konfirmasi PIC, tautan ke timestamp sumber |
| Persetujuan | Simpan `ConsentRecord` (bukti, versi notice), **tolak** pemrosesan bila tidak ada | Layered notice, consent just-in-time, pilihan setara (tanpa dark pattern) |
| Hak subjek data | Eksekusi akses/ekspor/koreksi/hapus/batasi, SLA timer, notifikasi | Pusat "Privasi Saya", formulir permintaan, status SLA |
| Retensi | Job otomatis hapus audio/transkrip/voiceprint sesuai kebijakan, bukti pemusnahan | Badge retensi ("audio dihapus 27 hari lagi"), pengaturan admin |
| Audit | Log append-only semua akses & perubahan data pribadi | Viewer audit untuk admin/DPO |
| Keamanan | AuthN (SSO/OIDC), RBAC/ABAC per rapat, enkripsi, KMS, region pemrosesan | Hanya tampilkan yang diizinkan token. Tidak ada logika otorisasi di client. |

## 3. Kontrak API v1 (ringkas)

### 3.1 Resource utama

| Resource | Field penting | Catatan PDP |
|---|---|---|
| `Meeting` | id, title, organizer_id, participants[], sensitivity (`normal`/`confidential`), processing_region | `confidential` → hanya pemrosesan lokal, tanpa API luar negeri, retensi audio minimum |
| `Participant` | id, kind (`employee`/`guest`), display_name, `voiceprint_status`, `consent` | Guest **tidak pernah** di-enroll otomatis |
| `ConsentRecord` | subject_id, purpose (`recording`/`voiceprint`/`model_training`), notice_version, granted_at, withdrawn_at, channel, evidence_ref | Satu tujuan = satu record, tidak dibundel (Pasal 20–22, 24) |
| `Recording` | id, meeting_id, quality_metrics, retention_until, storage_region | Audio terenkripsi, retensi pendek |
| `Segment` | id, start, end, text, words[], speaker{…}, overlap, needs_review | Lihat contoh di bawah |
| `SpeakerCluster` | id, meeting_id, segment_ids[], identity_id?, merged_from[] | Embedding tidak pernah diekspos |
| `Identity` | id, person_id, display_name | Hanya handle; voiceprint di vault |
| `ActionItem` | id, text, owner_id?, owner_status (`suggested`/`confirmed`), due, source_segment_ids[] | PIC wajib dikonfirmasi manusia sebelum publish |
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

`identity_source` ∈ `platform` | `voiceprint` | `llm_suggestion` | `manual` | `unknown`. UI **wajib** membedakan keempat sumber secara visual (lihat design system).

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

1. `POST /v1/meetings/{id}/identify` → engine menyaring roster: `participants ∩ consent(voiceprint, active)`. Peserta tanpa consent **tidak dicocokkan**.
2. Pembuatan/pembaruan voiceprint **hanya** lewat endpoint enrollment eksplisit atau koreksi manual oleh subjek sendiri. Tidak ada auto-enroll dari cluster `unknown`.
3. `sensitivity=confidential` → engine memaksa adapter ASR lokal; request ke vendor luar ditolak di level adapter.
4. `consent.withdrawn(voiceprint)` → voiceprint dihapus dari vault, atribusi lama berbasis voiceprint diubah jadi `manual`/`unknown` (sesuai kebijakan), dan event dikirim ke UI.
5. Ekspor data (`export`) berisi data milik subjek saja: transkrip ucapannya, atribusi, consent record. Tidak berisi ucapan orang lain di luar konteks yang diperlukan.

### 3.5 Aturan akurasi di Engine (dari hasil eksperimen, `docs/engine/02-hasil-eksperimen.md`)

| Aturan | Dasar |
|---|---|
| Identifikasi **per cluster**, bukan per segmen. Segmen <2 s mewarisi identitas cluster. | 75% giliran bicara <2 s. Cluster 3×2 s = 100% benar di audio bersih vs 65% untuk segmen 1 s. |
| Threshold tunggal yang dikalibrasi di audio bersih. Di bawahnya `unknown`. **Jangan** turunkan threshold demi mengurangi "tidak dikenal". | Threshold tetap membuat sistem gagal aman: nama salah ≤0.7% di semua kondisi. |
| **Aturan margin:** nama hanya diberikan bila skor #1 − skor #2 ≥ margin. Kalau tidak, `needs_review`. | Suara mirip (cos 0.94) lolos threshold dan menghasilkan nama salah. |
| Segmen overlap → `overlap=true`, confidence diturunkan, `needs_review`. | Atribusi segmen overlap cuma 62% walau hanya 2 kandidat. |
| **Filter halusinasi ASR** (no-speech prob, compression ratio, avg logprob) + tandai segmen berisiko. | Whisper mengarang kalimat lancar / "terima kasih" di audio bising. |
| Kirim `recording.quality` real-time ke UI. | Mic jauh: WER 4.8% → 12.6% (bising + bergema: 54.9%). |

## 4. Abstraksi engine (supaya vendor bisa diganti)

```
ASRProvider        : transcribe(audio, lang, glossary) -> words[] (+conf)
DiarizationProvider: diarize(audio) -> clusters[] (+overlap)
EmbeddingProvider  : embed(audio) -> vector         # hanya dipanggil di dalam vault boundary
IdentityMatcher    : match(cluster_vec, roster_vecs, threshold) -> identity | unknown
LLMProvider        : correct / summarize / extract_actions / suggest_names
```

Implementasi default (self-hosted, tanpa biaya berulang): ASR = Qwen3-ASR-1.7B (utama) / faster-whisper large-v3-turbo (cadangan). Diarization = pyannote community-1 / Nemotron 3 Diarization. Embedding = WeSpeaker. LLM = Qwen3-8B/14B. Adapter API berbayar hanya untuk pembanding PoC. Pemilihan adapter per rapat ditentukan **policy engine** (sensitivity, region, biaya).

## 5. Struktur repo

```
MindMinutes/
├── engine/                 # semua kode headless: pipeline, identity, policy, API
│   └── experiments/        # eksperimen akurasi (reproducible)
├── ui/                     # semua client: web, recorder, admin console
└── docs/
    ├── architecture/       # kontrak & batas (dokumen ini)
    ├── engine/             # riset & hasil eksperimen engine
    └── ux/                 # kebutuhan UX, PDP, design system
```

Kepemilikan: tim engine pegang `engine/` + `docs/engine/`, tim UI/UX pegang `ui/` + `docs/ux/`. Perubahan `docs/architecture/` butuh review dari kedua tim.
