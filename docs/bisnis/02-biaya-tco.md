# Biaya & TCO: MindMinutes vs layanan notulen berbayar

> Harga dikumpulkan 7 Des 2026. **Hanya harga Microsoft 365 Copilot yang diambil langsung dari halaman resmi vendor**; harga lain dari hasil pencarian (sebagian situs pihak ketiga) dan wajib dicek ulang di halaman vendor sebelum dipakai untuk keputusan. Kurs: USD 1 = Rp18.392 (JISDOR 30 Nov 2026 menurut laporan pihak ketiga; laporan yang sama menyebut Rp18.385 untuk 1 Des). **Wajib dicek di bi.go.id sebelum presentasi.**

## 1. Kesimpulan

- **MindMinutes: tanpa biaya langganan.** Biaya nyata = sekali beli mic per ruang (~Rp3,4 juta) + porsi server Proxmox yang sudah ada + waktu tim TI.
- **Layanan berbayar: Rp154–320 juta per tahun untuk 50 pengguna berlisensi**, naik linear dengan jumlah pengguna, dibayar dalam USD (risiko kurs).
- **Semua layanan pembanding memproses data di luar negeri (umumnya AS) dan tidak bisa dipasang di server sendiri.** Untuk rekaman suara karyawan + sidik suara, ini menambah kewajiban transfer lintas negara (UU PDP Ps. 56). MindMinutes tidak mengirim data keluar kantor.
- Dukungan Bahasa Indonesia baru terkonfirmasi untuk Otter dan Notta. Fitur notulen Google Meet kemungkinan besar belum mendukung Bahasa Indonesia.

## 2. Biaya MindMinutes

| Komponen | Sekali | Berulang / tahun | Catatan |
|---|---|---|---|
| Lisensi perangkat lunak | Rp0 | Rp0 | Semua komponen open-source dengan lisensi yang boleh dipakai bisnis (D-001) |
| Server | Rp0 tambahan | Rp0 tambahan | CT di host Proxmox yang sudah ada: 8 vCPU, 16 GB RAM, 100 GB disk (D-013). Biaya riil = porsi listrik dan umur hardware host, tidak dihitung terpisah |
| Mic ruang rapat | ~Rp3,4 juta / ruang | – | Jabra Speak2 55 (Rp2,9–3,8 juta) atau Poly Sync 20 (Rp2,6–3,5 juta). Alternatif hemat: mic boundary USB Rp0,5–0,65 juta. Keputusan O-001 |
| Tablet perekam | Rp0 bila memakai tablet yang ada | – | Satu tablet/laptop per ruang, browser modern |
| Email | Rp0 | Rp0 | Server email kantor (`mail.pcpexpress.com`) |
| Waktu tim TI | pemasangan ±2 hari kerja | **estimasi** ±4 jam/bulan | Update, cek backup, tanggapi alert. Angka estimasi, diukur selama pilot |
| Waktu pengembangan lanjutan | – | sesuai prioritas | Tim internal |

**Contoh:** 5 ruang rapat dengan Jabra Speak2 55 = **±Rp17 juta sekali**, lalu ±Rp0 per tahun di luar waktu TI.

## 3. Pembanding: layanan berbayar (per pengguna berlisensi)

| Layanan | Paket | Harga / pengguna / bulan (bayar tahunan) | 50 pengguna / tahun | 150 pengguna / tahun | Bahasa Indonesia | Lokasi data | Pasang di server sendiri |
|---|---|---|---|---|---|---|---|
| Otter.ai | Business | USD 19,99 | Rp220,6 jt | Rp661,8 jt | Ya (sejak Nov 2026) | AS | Tidak |
| Fireflies.ai | Business | USD 19 | Rp209,7 jt | Rp629,0 jt | belum terkonfirmasi | AS | Tidak |
| Notta | Business | USD 16,67 | Rp184,0 jt | Rp551,9 jt | Ya | AS (default) | Tidak |
| tl;dv | Business | USD 29 | Rp320,0 jt | Rp960,1 jt | belum terkonfirmasi | UE | Tidak |
| Microsoft 365 Copilot Business | add-on, harga daftar | USD 21 (promo USD 18 sampai 31 Des 2026) | Rp231,7 jt | Rp695,2 jt | umum ya; ringkasan rapat belum pasti | ada region Indonesia untuk M365; pemrosesan Copilot di Indonesia belum terkonfirmasi | Tidak |
| Google Workspace + Gemini | Business Standard | USD 14 | Rp154,5 jt | Rp463,5 jt | kemungkinan **tidak** untuk "Take notes for me" | tidak dinyatakan (region data hanya paket Enterprise) | Tidak |

Catatan perbandingan:
- Copilot dan Teams Premium **membutuhkan lisensi dasar M365** di atas harga add-on. Google Workspace dihitung sebagai harga paket penuh.
- Layanan di atas dirancang untuk rapat online (Zoom/Teams/Meet). Untuk rapat di ruang fisik umumnya lewat aplikasi ponsel; sidik suara roster tertutup dan persetujuan tamu lewat QR tidak tersedia.
- Lisensi umumnya per pengguna yang merekam (organizer). Jumlah 50/150 adalah skenario, bukan jumlah karyawan.

## 4. TCO 3 tahun (skenario 5 ruang, 50 pengguna berlisensi)

| | Tahun 1 | Tahun 2 | Tahun 3 | Total 3 tahun |
|---|---|---|---|---|
| MindMinutes (mic Jabra, server yang ada) | ±Rp17 jt | Rp0 | Rp0 | **±Rp17 jt** + waktu TI |
| Notta Business (termurah dengan Bahasa Indonesia) | Rp184,0 jt | Rp184,0 jt | Rp184,0 jt | **Rp551,9 jt** |
| Otter Business | Rp220,6 jt | Rp220,6 jt | Rp220,6 jt | **Rp661,8 jt** |

Angka layanan belum termasuk kenaikan harga dan pelemahan rupiah. Waktu TI MindMinutes (estimasi ±48 jam/tahun) dihitung terpisah karena tarif internal bervariasi.

## 5. Yang belum dihitung (jujur)

- **Penghematan waktu notulis** belum diklaim. Diukur di pilot (lihat [rencana pilot](03-rencana-pilot.md), KPI-2).
- Biaya listrik dan depresiasi host Proxmox per CT.
- Biaya bila akurasi di ruang bergema tidak memadai dan perlu mic lebih baik (uji: ruang bergema + banyak suara WER 42–55% tanpa mic yang baik, `docs/engine/02-hasil-eksperimen.md`).

## Sumber harga

| Item | URL |
|---|---|
| Microsoft 365 Copilot (dicek langsung) | https://www.microsoft.com/en-us/microsoft-365-copilot/pricing |
| Otter.ai (pihak ketiga) | https://sonix.ai/resources/otter-ai-pricing/ · bahasa: https://otter.ai/blog/otter-ai-announces-its-biggest-multilingual-leap-yet-27-new-languages-and-multilingual-capabilities |
| Fireflies.ai | https://guide.fireflies.ai/hc/en-us/articles/360020247498 · data: https://guide.fireflies.ai/articles/9596505232 |
| Notta (pihak ketiga) | https://sonix.ai/resources/notta-pricing.md · bahasa: https://www.notta.ai/en/convert-indonesian-to-text |
| tl;dv (pihak ketiga) | https://toolradar.com/tools/tldv/pricing · data: https://tldv.io/features/security-commitment |
| Google Workspace | https://knowledge.workspace.google.com/admin/billing/ai-features-and-pricing-updates-for-google-workspace-business-editions?hl=en · bahasa: https://support.google.com/meet/answer/14925782?hl=en |
| Jabra Speak2 55 | https://bhinneka.com/jabra-speak2-55-ms-2755-109-sku3339962977 |
| Poly Sync 20 | https://hp.com/id-en/shop/poly-sync-20-usb-a-speakerphone.html |
| Mic boundary hemat | https://www.tokopedia.com/audio-technica/audio-technica-atr4650-usb-condenser-boundary-lapel-microphone |
| Kurs JISDOR | https://journalarta.com/news/2026/12/01/dollar-hari-ini-1-desember-2026-rp18385-rupiah-all-time-low-kurs-bi-jisdor-bank/ (konfirmasi: https://www.bi.go.id/id/statistik/informasi-kurs/jisdor) |
