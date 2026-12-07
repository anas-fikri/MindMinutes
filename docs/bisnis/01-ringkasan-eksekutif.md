# Ringkasan eksekutif: MindMinutes

## Masalah

Notulen rapat ditulis manual: lambat, tergantung siapa yang mencatat, keputusan dan tugas tindak lanjut sering tidak tercatat jelas. Layanan notulen AI yang ada di pasar berlangganan per pengguna dalam dolar, memproses rekaman di luar negeri, dan belum semuanya mendukung Bahasa Indonesia.

## Solusi

MindMinutes merekam rapat di ruang rapat (dengan persetujuan semua yang hadir), lalu di **server kantor sendiri** menyusun transkrip, menandai siapa bicara, dan menyarankan keputusan serta tugas. Notulis memeriksa dan menerbitkan. Manusia yang memutuskan; mesin hanya menyarankan.

| Fitur | Status |
|---|---|
| Perekam tablet ruang rapat, tahan gangguan jaringan | Siap, diuji end-to-end |
| Persetujuan semua peserta sebelum rekam, termasuk tamu lewat QR | Siap |
| Transkrip Bahasa Indonesia (+ sisipan Inggris), identifikasi pembicara | Siap di mesin pengembang; **pemasangan di server pilot: T-rh6j** |
| Review & terbit notulen, ekspor DOCX/PDF | Siap |
| "Privasi Saya": lihat & unduh data diri, koreksi, hapus sidik suara, tarik persetujuan; permintaan hapus lain ke DPO | Siap |
| Konsol Admin & DPO, log audit, tenggat 3×24 jam | Siap |
| Backup terenkripsi, monitoring + alert email, runbook | Siap |

## Kenapa layak

- **Biaya:** tanpa langganan. Pilot 2–3 ruang ±Rp7–10 juta sekali (mic). Pembanding berlangganan: Rp154–320 juta per tahun untuk 50 pengguna ([TCO](02-biaya-tco.md)).
- **Data tetap di kantor:** tidak ada cloud, tidak ada AI eksternal, tidak ada transfer lintas negara.
- **Patuh UU PDP sejak desain:** persetujuan ditegakkan sistem, sidik suara opsional dan terpisah, hak subjek data swalayan. Draf DPIA tersedia ([DPIA](../kepatuhan/01-dpia.md)).
- **Akurasi teruji (data publik Bahasa Indonesia):** mic bersih ~5% kata salah; mic jauh 8–13%; ruang bergema tanpa mic memadai 42–55% (tidak layak). Nama pembicara: di uji sidik suara bersih salah ≤0,7%, tetapi di uji end-to-end pertama 4 dari 28 segmen salah nama; karena itu notulis selalu memeriksa sebelum terbit. Kualitas mic adalah faktor terbesar.

## Batasan yang perlu diketahui

- Akurasi di ruang kantor sendiri **belum diukur**: itulah tujuan pilot.
- Kecepatan proses di server pilot belum diukur (di mesin pengembang: rapat 1 jam ±42 menit).
- Fase 1 hanya rapat di ruang fisik, belum rapat online.
- Butuh DPO dan kebijakan penggunaan rekaman sebelum rekaman nyata.

## Yang diminta

Persetujuan pilot 6 minggu, penunjukan DPO, kebijakan penggunaan rekaman, dan anggaran mic. Rincian: [keputusan direksi](04-keputusan-direksi.md) dan [rencana pilot](03-rencana-pilot.md).
