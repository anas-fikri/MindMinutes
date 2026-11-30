# MindMinutes — Kebutuhan UX: Patuh UU PDP & Mudah Dipakai

> Status: v0.2, 30 Nov 2026. Ruang lingkup: semua yang dilihat dan dilakukan user. Penegakan teknisnya ada di Engine (`docs/architecture/00-pemisahan-engine-dan-uiux.md`).
> Keputusan yang berlaku: **D-003** rekam berbasis persetujuan semua peserta · **D-004** React · **D-005** ruang rapat dulu · **D-006** minimalisasi AI · **D-007** campuran bahasa ID–EN (`docs/architecture/keputusan.md`).
> **Bukan nasihat hukum.** Rujukan pasal UU No. 27/2022 perlu divalidasi tim legal/DPO.

## 1. Kesimpulan

1. **Rekam hanya bila semua yang hadir setuju (D-003).** Sebelum rekam ada *consent check-in* di ruang rapat. Kalau ada satu orang saja yang tidak setuju, rapat tetap jalan dalam **mode Catatan Manual** (template MoM tanpa audio). Menolak tidak boleh menghambat rapat atau berdampak ke orangnya.
2. **Voiceprint = persetujuan kedua yang terpisah dan opsional.** Tamu tidak pernah di-enroll, dan tidak ada auto-enroll. Pembicara tak dikenal tetap "Pembicara n".
3. **Ruang rapat dulu (D-005).** Pusat pengalamannya adalah **perekam di tablet/laptop ruangan** (React PWA, mode kiosk), dengan tombol besar: Rekam, **Tandai Keputusan**, **Tandai Tugas**, Jeda.
4. **Minim AI (D-006).** MoM disusun dari **template + aturan + tombol Tandai + konfirmasi manusia**. Satu-satunya AI yang mendengar rapat adalah ASR lokal. Ringkasan naratif oleh LLM lokal hanya opsional, nonaktif secara default, butuh persetujuan semua peserta, dan selalu berlabel "AI lokal".
5. **Campuran bahasa (D-007).** Transkrip menampilkan istilah Inggris apa adanya ("deadline", "follow up"). Glosarium dan aturan deteksi tugas/tanggal dibuat dwibahasa, dan pencarian bekerja di kedua bahasa.
6. **Manusia memegang keputusan akhir.** Nama, PIC, dan tenggat dari aturan tampil sebagai *saran* dengan alasannya, dan wajib dikonfirmasi sebelum MoM terbit.
7. **Hak subjek data swalayan** di halaman "Privasi Saya": lihat, unduh, koreksi, hapus voiceprint, tarik persetujuan (rekaman/voiceprint/AI), dengan status SLA terlihat.

## 2. Konteks & asumsi

| Asumsi | Implikasi UX |
|---|---|
| Internal perusahaan. Peserta karyawan + kadang tamu (vendor, pelanggan). | Karyawan memberi **persetujuan rekaman standing** (bisa dicabut) lewat aplikasi. Tamu memberi persetujuan per rapat lewat **QR** atau **persetujuan lisan terekam**. |
| **Tanpa biaya berulang** (D-001) | Tidak ada SaaS pihak ketiga. Font, ikon, dan komponen berlisensi bebas. |
| **Ruang rapat dulu** (D-005) | Perangkat perekam bersama di ruangan (tablet/laptop). Peserta online/hybrid menyusul. |
| **React** (D-004) | Satu basis kode untuk perekam (PWA, kiosk), web review, dan konsol admin |
| **Minim AI** (D-006) | Notulis aktif menandai momen penting. Review berbasis kandidat dari aturan, bukan ringkasan AI. |
| Akurasi nama tidak pernah 100% (lihat riset engine) | UI dirancang untuk **koreksi cepat** |
| Bahasa Indonesia dengan sisipan Inggris & istilah logistik (D-007) | Microcopy UI berbahasa Indonesia. Transkrip menghormati bahasa aslinya. Glosarium dwibahasa diedit admin. |

### 2.1 Fakta engine yang membentuk UX (dari `docs/engine/02-hasil-eksperimen.md`)

| Fakta terukur | Konsekuensi UX |
|---|---|
| 75% giliran bicara dalam percakapan Indonesia **<2 detik** (median 1.2 s) | Nama per ucapan pendek berasal dari cluster. UI menampilkan nama per **blok pembicara**, bukan per kalimat. |
| Mic jauh: WER 4.8–4.9% → 7.7% (Qwen) / 12.6% (Whisper). Bising + bergema: **42–55%**, dengan kalimat hilang/palsu. | Audio quality coach saat rekam, panduan penempatan perangkat, setiap butir MoM bisa diputar dari sumber |
| Threshold tetap → nama salah ≤0.7%, tapi di ruangan buruk **24–44% cluster tetap "tidak dikenal"** | "Tidak dikenal" adalah state normal. Rename sekali-klik per cluster harus sangat cepat. |
| Ucapan **overlap** hanya 62% benar walau cuma 2 kandidat | Penanda "bicara bersamaan" + masuk review queue |
| Suara mirip (cos 0.94) bisa lolos dan salah nama | Tombol "Ini bukan saya" untuk peserta setelah MoM terbit |

## 3. Persona & job-to-be-done

| Persona | Tujuan | Kekhawatiran | Yang dibutuhkan dari UX |
|---|---|---|---|
| **Pemimpin/notulis rapat** | MoM jadi <10 menit setelah rapat | Ribet, salah PIC | Check-in cepat, tombol Tandai saat rapat, review queue, publish |
| **Peserta internal** | Ucapannya tercatat benar, tugasnya jelas | Diawasi, suaranya/isi rapat dibaca AI | Persetujuan yang jelas & bisa dicabut, opsi menolak voiceprint, badge "tanpa AI generatif" |
| **Tamu eksternal** | Rapat lancar | Direkam tanpa tahu | Penjelasan singkat + QR/persetujuan lisan, hak menolak tanpa konsekuensi, tanpa biometrik |
| **Manajer** | Tindak lanjut action item | Tugas terlewat | Daftar tugas lintas rapat, status, pengingat |
| **Admin TI / DPO** | Patuh PDP, aman, bisa diaudit | Kebocoran, SLA hak subjek data | Konsol kebijakan, perangkat ruangan, glosarium, audit log, antrean DSR |

## 4. Pemetaan UU PDP → kebutuhan UX

| Pasal (UU 27/2022) | Kewajiban | Kebutuhan UX | Komponen/pola | Ditegakkan Engine? |
|---|---|---|---|---|
| Ps. 4 | Biometrik = data pribadi **spesifik** | Voiceprint diperlakukan khusus: consent terpisah, ikon & warna privasi, tidak ada di alur default | `VoiceEnrollment`, token `--mm-privacy` | Ya (vault terpisah) |
| Ps. 5, 21 | Hak atas informasi; isi minimal permintaan persetujuan | **Layered notice** untuk rekaman, voiceprint, AI lokal: tujuan, data, retensi, siapa akses, hak, kontak DPO | `ConsentNotice` | Simpan `notice_version` |
| **Ps. 20, 22** | **Dasar pemrosesan = persetujuan (D-003)**: eksplisit, tertulis **atau terekam**, dapat dibedakan per tujuan | *Consent check-in* semua peserta sebelum rekam. Kanal: aplikasi (karyawan), QR (tamu), **lisan terekam**. Satu tujuan = satu persetujuan. | `ConsentCheckIn`, `ConsentGate` | Ya: engine menolak rekam (409) bila ada yang belum setuju |
| Ps. 24 | Bukti persetujuan | Tanda terima bisa dilihat/diunduh. Persetujuan lisan disimpan sebagai klip bukti terpisah. | `ConsentReceipt` | Ya |
| Ps. 6, 30 | Hak memperbaiki (≤3×24 jam) | "Ini bukan saya" / "Ini saya", koreksi teks ucapan sendiri | `SpeakerChip`, `DataRequestForm` | Ya (SLA timer) |
| Ps. 7, 32 | Hak akses & salinan (≤3×24 jam) | "Lihat data saya" | `PrivacyCenter` | Ya |
| Ps. 13 | Portabilitas | Unduh JSON + DOCX/PDF | `PrivacyCenter` | Ya |
| Ps. 8, 43–45 | Hak hapus; pemberitahuan penghapusan | Hapus voiceprint instan. Permintaan hapus data rapat lewat alur DPO. | `DataRequestForm`, `DestructiveConfirm` | Ya |
| **Ps. 9, 40** | Tarik persetujuan → hentikan pemrosesan (≤3×24 jam) | Toggle tarik persetujuan **rekaman**, **voiceprint**, **AI lokal**, semudah memberi | `ConsentToggle` | Ya (`consent.withdrawn`) |
| Ps. 10 | Keberatan atas keputusan otomatis/profiling | Tidak ada skor/peringkat individu. Tidak ada keputusan otomatis atas orang. | Larangan desain | Ya (fitur tidak ada) |
| Ps. 11, 41 | Hak menunda/membatasi | "Jeda identifikasi saya" | `ConsentToggle` (paused) | Ya |
| Ps. 16 | Prinsip terbatas, sesuai tujuan, minim data | Tujuan tunggal: notulen. **Minimisasi AI (D-006)**: LLM default nonaktif, input terbatas. Badge retensi & badge AI di tiap rapat. | `RetentionBadge`, `AIUsageBadge` | Ya |
| Ps. 31 | Rekam aktivitas pemrosesan | Audit log terbaca DPO. Riwayat akses data diri. | `AuditLogTable`, `AccessHistory` | Ya |
| Ps. 34 | DPIA | UI mendukung kontrol hasil DPIA (mode rahasia, retensi, roster tertutup, AI off) | Konsol admin | Proses |
| Ps. 46 | Notifikasi insiden (≤3×24 jam) | Template notifikasi in-app + email | `IncidentNotice` | Ya |
| Ps. 56 | Transfer lintas negara | Self-hosted, data tidak keluar. Badge "Diproses di server internal". | `ProcessingRegionBadge` | Ya |

## 5. Prinsip UX

| # | Prinsip | Contoh konkret |
|---|---|---|
| U1 | **Privasi sebagai default** | Voiceprint off, AI generatif off, audio auto-hapus, akses MoM hanya peserta |
| U2 | **Jujur soal ketidakpastian** | "Tidak dikenal" lebih baik daripada nama salah. Sumber & keyakinan nama selalu terlihat. |
| U3 | **Satu keputusan per layar** | Persetujuan rekaman, voiceprint, dan AI lokal tidak pernah digabung |
| U4 | **Kerjakan yang penting dulu** | Review queue diurutkan: PIC > keputusan > nama > angka |
| U5 | **Setiap butir bisa ditelusuri & dijelaskan** | Klik keputusan/tugas → loncat ke audio. Kandidat menampilkan alasannya ("terdeteksi: 'paling lambat Jumat'"). |
| U6 | **Reversibel, kecuali yang memang final** | Undo untuk edit. Konfirmasi ketik-ulang hanya untuk hapus permanen. |
| U7 | **Konsisten & dapat diakses** | WCAG 2.2 AA, keyboard-first, tidak bergantung warna |
| U8 | **Bantu kualitas di sumbernya** | Panduan penempatan perangkat + audio quality coach |
| U9 | **Manusia menandai, mesin merapikan** (D-006) | Tombol Tandai saat rapat adalah sinyal terkuat. Aturan hanya melengkapi. |
| U10 | **Hormati bahasa asli** (D-007) | Istilah Inggris tidak "di-Indonesiakan". Glosarium menyeragamkan ejaan. |

## 6. User journey utama (ruang rapat dulu)

### J1 — Onboarding karyawan
1. Login SSO, lalu tur 3 layar (check-in → rekam & tandai → review & publish).
2. **Persetujuan rekaman standing** (`ConsentGate` purpose=`recording`, scope=`standing`): "Saya setuju rapat yang saya hadiri direkam untuk notulen." Pilihan setara: [Setuju] [Tidak]. Bisa dicabut kapan saja. Kalau tidak setuju, setiap rapat yang dihadiri otomatis jadi mode Catatan Manual atau meminta persetujuan per rapat.
3. Kartu terpisah, opsional: "Kenali suara saya" lalu `VoiceEnrollment` (30 detik, meter kualitas).

### J2 — Mulai rapat di ruangan (consent check-in)
1. Tablet ruangan menampilkan rapat terjadwal (dari kalendar ruangan). Notulis ketuk rapat → daftar peserta.
2. **Check-in kehadiran**: notulis menandai siapa yang hadir (default dari undangan), lalu tambah tamu (nama saja).
3. **Status persetujuan** per peserta hadir: ✓ setuju (standing) · ⏳ perlu persetujuan · ✕ tidak setuju.
4. Bagi yang ⏳:
   - **Karyawan**: notifikasi di ponsel/aplikasi, atau QR.
   - **Tamu**: **QR** ke halaman persetujuan tanpa login, atau **persetujuan lisan terekam**. Notulis membacakan teks singkat, tiap orang menyebut nama + "setuju". Klip ±10 detik disimpan sebagai bukti, terpisah dari rekaman rapat.
5. Semua ✓ → tombol **Mulai rekam** aktif. Ada satu ✕ → tombol berubah jadi **Mulai Catatan Manual** (template MoM yang sama, tanpa audio). Tidak ada tekanan, tidak ada nama yang menolak ditampilkan di layar besar.
6. (Opsional) Organizer mengaktifkan **Ringkasan AI lokal**. Ini butuh persetujuan `local_ai_summary` dari semua yang hadir, dan tidak tersedia untuk rapat rahasia.
7. Notice terakhir + pengumuman suara otomatis, lalu rekam.

### J3 — Selama rapat
- `RecordingIndicator` selalu terlihat.
- Tombol besar **Tandai Keputusan**, **Tandai Tugas**, **Tandai Penting** (sekali ketuk, menyimpan timestamp, bisa diberi catatan singkat).
- **Audio quality coach** muncul hanya saat ada masalah ("Suara terdengar jauh, letakkan perangkat di tengah meja").
- **Jeda** kapan saja (mis. saat ada yang meminta bagian tertentu tidak direkam).
- Peserta yang datang terlambat masuk check-in mini. Rekaman otomatis dijeda sampai statusnya ✓.

### J4 — Review & publish MoM (inti ease-of-use)
1. Notifikasi: "Draf notulen siap. 6 hal perlu dicek."
2. Layar review (web): kiri transkrip (nama per blok pembicara), kanan **template MoM** yang sudah terisi kandidat:
   - **Keputusan**: dari tombol Tandai (tinggal rapikan) + kandidat aturan (saran)
   - **Tugas**: kandidat dengan PIC & tenggat hasil aturan, dan alasannya ("‘nanti saya kirim … Jumat’ → PIC: pembicara, tenggat: Jum 4 Des")
   - **Angka penting**, **Catatan tambahan**
3. **Review queue**: PIC belum pasti → keputusan kandidat → pembicara tak dikenal → nama saran (dari sebutan) → angka/istilah ragu.
4. `PublishGate` → Terbitkan. Peserta menerima MoM dan bisa menandai "Ini bukan saya".

### J5 — Tindak lanjut action item
Daftar "Tugas saya" lintas rapat dengan tautan ke kutipan sumber, status, dan pengingat. Tanpa skor kinerja individu.

### J6 — Hak subjek data (swalayan)
"Privasi Saya": lihat data, unduh, koreksi atribusi, hapus voiceprint (instan), tarik/jeda persetujuan **rekaman / voiceprint / AI lokal**, ajukan permintaan lain dengan tenggat SLA terlihat.

### J7 — Admin/DPO
Kebijakan retensi, **perangkat ruangan** (pairing tablet ↔ ruangan, mode kiosk), roster & **glosarium dwibahasa**, antrean DSR + SLA, audit log, template insiden, laporan aktivitas pemrosesan.

## 7. Kebutuhan fungsional UX (prioritas)

| ID | Kebutuhan | Prioritas |
|---|---|---|
| UX-01 | Perekam ruang rapat (React PWA, kiosk) + indikator rekam persisten | P0 |
| UX-02 | **Consent check-in** semua peserta hadir (aplikasi / QR / lisan terekam), status per peserta | P0 |
| UX-03 | **Mode Catatan Manual** bila ada yang tidak setuju (template sama, tanpa audio) | P0 |
| UX-04 | Tombol **Tandai Keputusan / Tugas / Penting** saat rapat | P0 |
| UX-05 | Transkrip dengan chip pembicara (sumber + keyakinan), rename cluster sekali-klik | P0 |
| UX-06 | Template MoM terisi kandidat dari aturan + alasan, tautan sumber per butir | P0 |
| UX-07 | Review queue berbasis dampak & ketidakpastian | P0 |
| UX-08 | PublishGate: PIC wajib dikonfirmasi manusia | P0 |
| UX-09 | "Privasi Saya": lihat/unduh/koreksi/hapus voiceprint/tarik persetujuan (rekaman, voiceprint, AI) | P0 |
| UX-10 | Badge retensi, **badge penggunaan AI**, badge pemrosesan internal di tiap rapat | P0 |
| UX-11 | Enrollment suara opsional dengan ConsentGate & meter kualitas | P1 |
| UX-12 | Audio quality coach + panduan penempatan perangkat | P1 |
| UX-13 | Mode rapat rahasia (audio dihapus saat MoM terbit, AI generatif dilarang) | P1 |
| UX-14 | Konsol DPO: DSR + SLA, audit log, template insiden | P1 |
| UX-15 | "Tugas saya" lintas rapat + pengingat | P1 |
| UX-16 | **Glosarium dwibahasa** (nama, cabang, istilah logistik, istilah Inggris + varian salah dengar) | P1 |
| UX-17 | Pencarian transkrip/MoM dwibahasa (ID/EN, toleran variasi ejaan) | P1 |
| UX-18 | Ringkasan naratif **AI lokal** (opsional, default off, butuh persetujuan semua peserta, berlabel) | P2, hanya bila kriteria PoC terpenuhi (lihat kebijakan AI §5) |
| UX-19 | Integrasi rapat online/hybrid | P2 (setelah ruang rapat) |
| UX-20 | Persetujuan terpisah untuk data pelatihan model | P2 |

## 8. Larangan desain (anti dark pattern & anti pengawasan)

| ❌ Jangan | ✅ Lakukan |
|---|---|
| Persetujuan rekaman/voiceprint/AI dibundel jadi satu | Satu tujuan per persetujuan |
| "Setuju" mencolok, "Tolak" berupa link kecil | Dua tombol bobot setara |
| Menampilkan siapa yang menolak di layar ruangan | Layar hanya menampilkan "1 peserta belum setuju", detailnya di perangkat notulis |
| Menekan peserta ("rapat tidak bisa dimulai karena Anda") | Otomatis tawarkan mode Catatan Manual |
| Checkbox pra-centang | Default tidak tercentang |
| Menarik persetujuan lewat email ke admin | Toggle di "Privasi Saya" |
| Menampilkan saran nama/PIC/tenggat seolah pasti | Gaya *saran* + alasan sampai dikonfirmasi |
| Menyamarkan keluaran AI sebagai buatan manusia | Label "AI lokal" + ikon khusus pada setiap teks yang dibuat AI |
| Leaderboard talk-time / skor partisipasi | Statistik agregat rapat saja |
| Auto-enroll voiceprint pembicara tak dikenal | "Pembicara n" + rename manual |
| Mengubah istilah Inggris menjadi ejaan Indonesia | Pertahankan bahasa asli. Glosarium hanya menyeragamkan. |
| Menghapus permanen tanpa konfirmasi | Konfirmasi ketik-ulang + penjelasan dampak |

## 9. Microcopy kunci (Bahasa Indonesia)

| Konteks | Teks |
|---|---|
| Persetujuan rekaman (standing) | **Rekam rapat untuk notulen?** Rapat yang Anda hadiri akan direkam dan ditranskrip **di server internal** hanya untuk membuat notulen. Audio dihapus otomatis setelah {N} hari. Anda bisa mencabut persetujuan kapan saja. Menolak tidak berdampak apa pun pada Anda. [Setuju] [Tidak setuju] |
| Check-in (status) | 5 dari 6 peserta sudah setuju · 1 menunggu |
| Ada yang tidak setuju | Tidak semua peserta setuju direkam. Lanjutkan dengan **Catatan Manual** (tanpa rekaman)? [Mulai Catatan Manual] |
| Persetujuan lisan (dibacakan notulis) | "Rapat ini akan direkam untuk notulen dan diproses di server internal perusahaan. Mohon sebutkan nama Anda dan katakan ‘setuju’ bila bersedia." |
| Halaman QR tamu | Anda diundang ke rapat yang direkam untuk notulen. Rekaman diproses di server internal dan dihapus setelah {N} hari. Suara Anda **tidak** dipakai untuk mengenali identitas Anda. [Setuju direkam] [Tidak setuju] |
| Pengumuman suara saat mulai | "Rekaman dimulai. Notulen dibuat oleh MindMinutes di server internal." |
| Tombol tandai | Tandai Keputusan · Tandai Tugas · Tandai Penting |
| Persetujuan voiceprint | **Kenali suara saya (opsional).** Kami membuat "sidik suara" dari rekaman 30 detik agar nama Anda muncul otomatis di notulen. Sidik suara adalah **data biometrik**, disimpan terenkripsi di server perusahaan, tidak dibagikan, dan dihapus jika tidak dipakai 12 bulan atau kapan pun Anda minta. [Setuju & mulai rekam] [Tidak sekarang] |
| Persetujuan AI lokal (per rapat) | **Buat ringkasan naratif dengan AI lokal?** AI berjalan di server internal, tidak terhubung internet, dan **hanya membaca bagian yang ditandai**, bukan seluruh rapat. Hasilnya berlabel "AI lokal" dan harus diperiksa notulis. [Setuju] [Tidak] |
| Badge AI (default) | Transkripsi lokal · Tanpa AI generatif |
| Badge AI (opsi aktif) | Transkripsi lokal · Ringkasan AI lokal |
| Pembicara tak dikenal | Tidak dikenal · Pembicara 3 [Beri nama] |
| Saran nama dari sebutan | Saran: Budi S. (disebut "Pak Budi, silakan" sebelum giliran ini) [Konfirmasi] [Bukan] |
| Kandidat tugas | Saran tugas · PIC: Rina (pembicara) · Tenggat: Jum 4 Des, dari "nanti saya kirim paling lambat Jumat" [Konfirmasi] [Edit] [Abaikan] |
| Tarik persetujuan rekaman | Cabut persetujuan rekaman? Rapat berikutnya yang Anda hadiri akan memakai Catatan Manual kecuali Anda setuju per rapat. Untuk rekaman lama, ajukan permintaan di bawah. [Cabut persetujuan] [Batal] |
| Badge retensi | Audio dihapus otomatis dalam 27 hari · Transkrip disimpan sesuai kebijakan |

## 10. Metrik keberhasilan UX

| Metrik | Target awal | Catatan |
|---|---|---|
| Waktu consent check-in di ruangan | ≤60 detik (semua karyawan standing) / ≤2 menit (ada tamu) | Diukur di PoC |
| Waktu dari rapat selesai → MoM terbit | ≤10 menit (median) | Termasuk review |
| Recall action item (kandidat aturan + tandai) vs notulen manusia | ≥85% | Di bawah ini, pertimbangkan opsi AI lokal (kebijakan AI §5) |
| % action item dengan PIC terkonfirmasi saat publish | 100% | Dipaksa PublishGate |
| Laporan "Ini bukan saya" per 100 segmen | Turun dari waktu ke waktu | Proksi false-name rate |
| SUS | ≥75 | 5–8 user per persona |
| Kepatuhan SLA DSR | 100% ≤3×24 jam | Konsol DPO |
| Tingkat persetujuan rekaman / voiceprint | **Bukan target** | Menargetkannya mendorong tekanan & dark pattern |

## 11. Pertanyaan terbuka

Terjawab: dasar hukum (D-003 persetujuan), framework (D-004 React), prioritas kanal (D-005 ruang rapat).

| ID | Pertanyaan |
|---|---|
| O-001 | Anggaran mic ruang rapat (sekali beli) vs perangkat yang ada |
| O-002 | Efek penarikan persetujuan rekaman terhadap rekaman lampau |
| O-003 | Nilai retensi default (usul: audio 30 hari, voiceprint 12 bulan tidak aktif) |
| O-004 | Penunjukan DPO (Ps. 53) |
| O-005 | Persetujuan lisan terekam: apakah diterima legal sebagai bukti untuk tamu? |
