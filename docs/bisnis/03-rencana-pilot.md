# Rencana pilot MindMinutes

## 1. Tujuan

Membuktikan, dengan angka, bahwa MindMinutes **menghemat waktu notulis**, **cukup akurat untuk rapat kantor Bahasa Indonesia**, dan **bisa dijalankan patuh UU PDP oleh tim internal**. Hasilnya menjadi dasar keputusan lanjut/berhenti.

## 2. Cakupan

| | |
|---|---|
| Durasi | **6 minggu** setelah server dan transkripsi nyata siap (T-rh6j) |
| Ruang | 2–3 ruang rapat (satu ruang kecil, satu ruang besar/bergema) |
| Peserta | ±20–30 karyawan yang rutin rapat + 3–5 notulis tetap; tamu bila ada |
| Peran | 2 admin (TI), 1 DPO (bukan admin), 1 pemilik produk |
| Di luar cakupan | rapat online (Zoom/Teams), rapat direksi/rahasia, rapat dengan tamu di bawah umur |

## 3. Prasyarat (go/no-go sebelum minggu 1)

- [ ] DPO ditunjuk dan DPIA ditandatangani ([`docs/kepatuhan/01-dpia.md`](../kepatuhan/01-dpia.md)).
- [ ] CT khusus + firewall terpasang, `smoke.sh` lulus ([`deploy/PROXMOX-LXC.md`](../../deploy/PROXMOX-LXC.md)).
- [ ] Transkripsi nyata jalan di server, kecepatan terukur (T-rh6j).
- [ ] Root CA terpasang di tablet dan laptop peserta.
- [ ] Mic dan tablet terpasang di ruang pilot.
- [ ] Kebijakan internal: rekaman tidak dipakai untuk penilaian kinerja (DPIA R5).
- [ ] Backup harian berjalan dan **satu kali uji restore lulus**.

## 4. Jadwal

| Minggu | Kegiatan |
|---|---|
| 0 | Prasyarat; pelatihan 30 menit untuk notulis & admin; peserta mendaftar akun (sidik suara sukarela) |
| 1–2 | Rapat berjalan seperti biasa; notulis tetap mencatat manual **paralel** untuk pembanding (baseline) |
| 3–5 | Notulis memakai MindMinutes saja; catat waktu review per rapat |
| 6 | Survei peserta & notulis; laporan hasil ke direksi; keputusan lanjut/berhenti |

## 5. Ukuran keberhasilan

| KPI | Cara ukur | Target lanjut |
|---|---|---|
| KPI-1 Waktu notulen siap | selisih rapat selesai → notulen terbit (dicatat sistem) | ≤ 1 hari kerja, median ≤ 2 jam |
| KPI-2 Waktu kerja notulis | menit per jam rapat: manual (minggu 1–2) vs review MindMinutes (minggu 3–5) | hemat ≥ 40% |
| KPI-3 Akurasi transkrip | sampel 10 rapat, hitung kata yang dikoreksi notulis | ≤ 15% kata dikoreksi di ruang dengan mic memadai |
| KPI-4 Nama pembicara | % ucapan yang namanya diubah notulis | nama **salah** ≤ 2% (sisa "tidak dikenal" boleh) |
| KPI-5 Kepatuhan | rapat terekam tanpa persetujuan lengkap; DSR lewat tenggat; insiden data | **nol** |
| KPI-6 Adopsi | % rapat di ruang pilot yang memakai MindMinutes | ≥ 70% di minggu 5 |
| KPI-7 Kepuasan | survei notulis & peserta (skala 1–5) | ≥ 4 |
| KPI-8 Operasional | waktu TI per minggu, alert kritis, downtime | ≤ 2 jam/minggu, tanpa kehilangan data |

**Keputusan minggu 6:**
- Semua target tercapai → lanjut ke lebih banyak ruang (anggaran mic per ruang).
- KPI-5 gagal → **berhenti**, perbaiki dulu.
- KPI-2/3 gagal tapi kepatuhan aman → perbaiki (mic, glosarium istilah perusahaan, model ASR), ulang 4 minggu.

## 6. Risiko pilot

| Risiko | Penanganan |
|---|---|
| Ruang bergema membuat transkrip buruk | Ruang besar memakai speakerphone; bandingkan dengan ruang kecil; hasil jadi dasar O-001 |
| Peserta enggan direkam | Mode Catatan Manual tetap tersedia; hitung berapa rapat jatuh ke mode ini |
| Notulis tidak sempat review | Notulen tetap draf sampai direview; tidak ada terbit otomatis |
| Server bermasalah | Runbook + alert email; rekaman tersimpan terenkripsi di tablet sampai server pulih |
| Istilah internal (nama cabang, produk) salah ditulis | Admin mengisi glosarium dwibahasa di minggu 0 dan selama pilot |

## 7. Pelaporan

Laporan minggu 6 berisi angka KPI-1 sampai KPI-8 dari sistem dan survei, contoh notulen (dengan izin peserta), insiden dan DSR, serta rekomendasi. Tim tidak mengklaim penghematan sebelum angka KPI-2 tersedia.
