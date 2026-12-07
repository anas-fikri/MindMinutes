# Keputusan yang diminta dari direksi

Ringkasan dari [log keputusan](../architecture/keputusan.md). Tanpa keputusan 1–3, pilot belum boleh memakai rekaman nyata.

| # | Keputusan | Pilihan | Rekomendasi tim | Kenapa perlu sekarang |
|---|---|---|---|---|
| 1 | **Setujui pilot 6 minggu** (2–3 ruang, ±30 orang) | ya / tidak / ubah cakupan | Ya | Dasar semua langkah berikut ([rencana pilot](03-rencana-pilot.md)) |
| 2 | **Tunjuk DPO** (O-004) | pejabat internal yang **bukan** admin sistem | Dari Legal/Kepatuhan | DPIA harus ditandatangani DPO sebelum rekaman nyata; DPO menjawab permintaan hak subjek ≤3×24 jam |
| 3 | **Kebijakan penggunaan rekaman** | rekaman hanya untuk notulen; dilarang untuk penilaian kinerja/disiplin | Setujui tertulis | Risiko tertinggi DPIA (R5) bersifat organisasi, bukan teknis |
| 4 | **Anggaran mic ruang rapat** (O-001) | (a) speakerphone ±Rp3,4 jt/ruang, (b) mic boundary ±Rp0,6 jt/ruang, (c) perangkat yang ada | (a) untuk 2–3 ruang pilot: **±Rp7–10 jt** | Mic adalah faktor akurasi terbesar ([TCO](02-biaya-tco.md)) |
| 5 | **Retensi data** (O-003) | audio 30 hari; transkrip ikut arsip; sidik suara 365 hari tidak aktif | Setujui default, DPO boleh ubah | Mengisi DPIA §1.2 dan pemberitahuan persetujuan |
| 6 | **Pemegang peran** (O-008) | 2 admin TI + 1 DPO | Setujui; admin dan DPO orang berbeda | Pemisahan tugas (ISO 27001 A.5.3). Sistem belum melarang satu orang memegang keduanya; DPO memantau perubahan peran |
| 7 | **Sumber daya server** (D-013) | CT khusus di Proxmox: 8 vCPU, 16 GB RAM, 100 GB | Setujui | Memisahkan data biometrik dari aplikasi lain (DPIA R10) |

Tidak diminta: anggaran langganan perangkat lunak. MindMinutes tidak memiliki biaya langganan (D-001).
