# StatusBadges

Badge kecil di setiap rapat yang menjelaskan penggunaan AI, retensi, tempat pemrosesan, dan status sidik suara.

| Badge | Varian | Teks | Ikon |
|---|---|---|---|
| AIUsageBadge | default | Transkripsi lokal · Tanpa AI generatif | server |
| AIUsageBadge | local-ai | Transkripsi lokal · Ringkasan AI lokal (`ai`, `ai-tint`) | sparkles |
| AIUsageBadge | manual | Tanpa rekaman · Catatan manual | notebook-pen |
| RetentionBadge | — | Audio dihapus otomatis dalam N hari | timer |
| ProcessingRegionBadge | — | Diproses di server internal | server |
| ConsentBadge | — | Sidik suara aktif (`privacy`) | shield |

**Penanda AI dikunci:** token `ai` + ikon sparkles + label "AI lokal" hanya untuk teks buatan AI generatif lokal (opsional, default OFF, butuh persetujuan semua peserta). Blok teksnya memakai `mm-ai-block` dan berstatus draf sampai dikonfirmasi.

Klik badge membuka penjelasan: model apa, berjalan di mana (server internal, tanpa internet), dan apa yang dibaca (AI lokal: hanya bagian yang ditandai).
