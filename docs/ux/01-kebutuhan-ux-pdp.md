# MindMinutes — Kebutuhan UX: Patuh UU PDP & Mudah Dipakai

> Status: draf v0.1, 30 Nov 2026. Ruang lingkup: semua yang dilihat dan dilakukan user. Penegakan teknisnya ada di Engine (lihat `docs/architecture/00-pemisahan-engine-dan-uiux.md`).
> **Bukan nasihat hukum.** Rujukan pasal UU No. 27/2022 di bawah perlu divalidasi tim legal/DPO.

## 1. Kesimpulan

1. **Fitur voiceprint (biometrik) harus opsional, opt-in, dan aplikasi tetap 100% berguna tanpanya.** Di lingkungan kerja, ada ketimpangan posisi atasan–karyawan. Persetujuan hanya kuat kalau menolak benar-benar tanpa konsekuensi.
2. **Tidak ada biometrik untuk tamu eksternal dan tidak ada auto-enroll.** Pembicara tak dikenal tetap "Tamu 1/2/…" dan tidak pernah dibuatkan voiceprint otomatis.
3. **Transparansi dibuat di momen yang tepat**, bukan di halaman syarat & ketentuan:
   - pemberitahuan sebelum rekam,
   - indikator rekam yang selalu terlihat,
   - consent biometrik saat enrollment,
   - badge retensi di setiap rapat.
4. **Manusia memegang keputusan akhir.** AI hanya memberi *saran*. Nama pembicara dan PIC action item wajib dikonfirmasi sebelum MoM dipublikasi.
5. **Hak subjek data harus bisa dilakukan sendiri dalam beberapa klik** di halaman "Privasi Saya": lihat, unduh, koreksi, hapus voiceprint, tarik persetujuan. Status SLA-nya terlihat.
6. **Mudah dipakai = sedikit keputusan.** Satu tombol rekam, peserta otomatis dari kalendar, dan review fokus hanya pada hal yang perlu dicek (review queue berbasis confidence).

## 2. Konteks & asumsi

| Asumsi | Implikasi UX |
|---|---|
| Dipakai internal perusahaan; peserta = karyawan + kadang tamu (vendor, pelanggan) | Dua jalur notice: karyawan (kebijakan internal + consent) dan tamu (notice singkat + hak menolak direkam) |
| **Target biaya: nol biaya berulang, hanya server** (self-hosted, open-source) | Tidak ada SaaS pihak ketiga di alur UX (bot rapat berbayar, analytics SaaS, CDN font berbayar). Font, ikon, dan komponen harus berlisensi bebas. |
| Akurasi nama pembicara tidak pernah 100% (lihat riset engine) | UI dirancang untuk **koreksi cepat**, bukan menyembunyikan ketidakpastian |
| Rapat dari tiga sumber: ruang rapat (perekam), online (upload rekaman / integrasi), hybrid | Alur rekam harus konsisten di ketiganya |
| Bahasa utama: Indonesia, dengan istilah Inggris & logistik | Microcopy Indonesia sederhana. Glosarium perusahaan bisa diedit admin. |

### 2.1 Fakta engine yang membentuk UX (dari `docs/engine/02-hasil-eksperimen.md`)

| Fakta terukur | Konsekuensi UX |
|---|---|
| 75% giliran bicara dalam percakapan Indonesia **<2 detik** (median 1.2 s) | Nama per ucapan pendek berasal dari cluster. UI menampilkan nama per **blok pembicara**, bukan per kalimat. |
| Mic jauh: WER 4.8% → 12.6%. Bising + bergema: **54.9%** dengan halusinasi kalimat palsu | Audio quality coach saat rekam. Setiap butir MoM wajib bisa diputar dari sumber. Segmen berisiko ditandai. |
| Threshold tetap → nama salah ≤0.7%, tapi di ruangan buruk **24–44% cluster tetap "tidak dikenal"** | "Tidak dikenal" adalah state normal. Rename sekali-klik per cluster harus sangat cepat (keyboard). |
| Ucapan **overlap** hanya 62% benar walau cuma 2 kandidat | Penanda "bicara bersamaan" + masuk review queue |
| Suara mirip (cos 0.94) bisa lolos dan salah nama | Tombol "Ini bukan saya" untuk peserta setelah MoM terbit |

## 3. Persona & job-to-be-done

| Persona | Tujuan | Kekhawatiran | Yang dibutuhkan dari UX |
|---|---|---|---|
| **Pemimpin/notulis rapat** | MoM jadi <10 menit setelah rapat | Salah atribusi, salah PIC, ribet | Satu tombol rekam, review queue, publish cepat |
| **Peserta internal** | Ucapannya tercatat benar, tugasnya jelas | Diawasi, suaranya disalahgunakan | Kendali data sendiri, opsi menolak voiceprint, koreksi "bukan saya" |
| **Tamu eksternal** | Rapat lancar | Direkam tanpa tahu, data dipakai untuk hal lain | Notice jelas sebelum rekam, hak menolak, tanpa biometrik |
| **Manajer** | Tindak lanjut action item | Tugas terlewat | Daftar action item lintas rapat, status, pengingat |
| **Admin TI / DPO** | Patuh PDP, aman, bisa diaudit | Kebocoran, permintaan hak subjek data lewat SLA | Konsol kebijakan retensi, audit log, antrean DSR dengan SLA, laporan |

## 4. Pemetaan UU PDP → kebutuhan UX

| Pasal (UU 27/2022) | Kewajiban | Kebutuhan UX | Komponen/pola | Ditegakkan Engine? |
|---|---|---|---|---|
| Ps. 4 | Biometrik = data pribadi **spesifik** | Voiceprint diperlakukan khusus: consent terpisah, ikon & warna privasi, tidak ada di alur default | `VoiceEnrollment`, token `--mm-privacy` | Ya (vault terpisah) |
| Ps. 5, 21 | Hak atas informasi; isi minimal permintaan persetujuan (tujuan, jenis data, retensi, hak) | **Layered notice**: ringkas 1–2 kalimat + detail (tujuan, data, retensi, hak, kontak DPO) | `ConsentNotice` (layered) | Simpan `notice_version` |
| Ps. 20, 22 | Dasar pemrosesan; persetujuan **eksplisit**, tertulis/terekam, **dapat dibedakan** dari hal lain, bahasa jelas | Satu tujuan = satu persetujuan. Tidak dibundel dengan login/ToS. Pilihan "Setuju" dan "Tidak" setara. | `ConsentGate`, pola *equal-weight choice* | Ya (`ConsentRecord` per tujuan) |
| Ps. 24 | Bukti persetujuan | Tanda terima persetujuan (tanggal, versi, tujuan) bisa dilihat & diunduh subjek | `ConsentReceipt` di "Privasi Saya" | Ya |
| Ps. 6, 30 | Hak memperbaiki data tidak akurat (pengendali wajib memperbarui ≤3×24 jam) | Koreksi transkrip & atribusi oleh subjek: **"Ini bukan saya" / "Ini saya"** | `SpeakerChip` actions, `DataRequestForm` | Ya (SLA timer) |
| Ps. 7, 32 | Hak akses & salinan (≤3×24 jam) | "Lihat data saya": daftar rapat tempat saya teridentifikasi, status voiceprint, consent | `PrivacyCenter` | Ya |
| Ps. 13 | Portabilitas (format umum/terstruktur) | Unduh JSON + DOCX/PDF ucapan & action item milik saya | `PrivacyCenter` export | Ya |
| Ps. 8, 43–45 | Hak hapus/musnahkan; pemberitahuan penghapusan | "Hapus voiceprint saya" (instan) dan permintaan hapus data rapat (alur DPO, karena menyangkut catatan bisnis) | `DataRequestForm`, `DestructiveConfirm` | Ya (bukti pemusnahan) |
| Ps. 9, 40 | Tarik persetujuan → hentikan pemrosesan (≤3×24 jam) | Tombol **"Tarik persetujuan"** semudah memberi persetujuan. Efeknya dijelaskan. | `ConsentToggle` | Ya (event `consent.withdrawn`) |
| Ps. 10 | Keberatan atas keputusan otomatis/profiling yang berdampak signifikan | **Tidak ada** skor/peringkat individu (talk-time leaderboard, sentimen per orang). Analitik hanya agregat rapat. | Larangan desain (bagian 8) | Ya (fitur tidak ada) |
| Ps. 11, 41 | Hak menunda/membatasi pemrosesan | "Jeda identifikasi saya": tetap ikut rapat, tapi tidak diidentifikasi | `ConsentToggle` (paused) | Ya |
| Ps. 16 | Prinsip: terbatas & spesifik, sesuai tujuan, akurat, aman, retensi | Tujuan tertulis di notice ("untuk notulen rapat"). Badge retensi di tiap rapat. Penggunaan untuk melatih model = consent terpisah. | `RetentionBadge`, `ConsentNotice` | Ya |
| Ps. 31 | Rekam aktivitas pemrosesan | Audit log terbaca untuk DPO; subjek melihat riwayat akses data dirinya | `AuditLogTable`, `AccessHistory` | Ya |
| Ps. 34 | DPIA untuk pemrosesan berisiko tinggi (data spesifik, teknologi baru) | Bukan UI, tapi UI wajib mendukung kontrol hasil DPIA (mode rahasia, retensi, roster tertutup) | Konsol admin | Proses |
| Ps. 46 | Notifikasi kegagalan pelindungan data (≤3×24 jam) | Template notifikasi insiden ke subjek (in-app + email) yang siap pakai | `IncidentNotice` (admin) | Ya |
| Ps. 56 | Transfer lintas negara | Dengan stack self-hosted, data tidak keluar. Kalau suatu saat pakai API luar, wajib terlihat sebagai label region di rapat. | `ProcessingRegionBadge` | Ya |

## 5. Prinsip UX

| # | Prinsip | Contoh konkret |
|---|---|---|
| U1 | **Privasi sebagai default** | Voiceprint off, audio auto-hapus, akses MoM hanya peserta |
| U2 | **Jujur soal ketidakpastian** | "Tidak dikenal" lebih baik daripada nama salah. Confidence & sumber nama selalu terlihat. |
| U3 | **Satu keputusan per layar** | Consent biometrik tidak digabung dengan onboarding akun |
| U4 | **Kerjakan yang penting dulu** | Review queue hanya memuat yang perlu dicek, diurutkan berdasar dampak (PIC > nama > angka > kata) |
| U5 | **Setiap klaim AI bisa ditelusuri** | Klik ringkasan/keputusan → loncat ke timestamp transkrip & audio |
| U6 | **Reversibel, kecuali yang memang final** | Undo untuk edit. Konfirmasi ketik-ulang hanya untuk penghapusan permanen. |
| U7 | **Konsisten & dapat diakses** | WCAG 2.2 AA, keyboard-first untuk review, tidak bergantung warna saja |
| U8 | **Bantu kualitas di sumbernya** | Audio quality coach saat rekam ("Perangkat terlalu jauh, dekatkan ke tengah meja"). Kualitas audio adalah tuas akurasi terbesar. |

## 6. User journey utama (dengan titik PDP)

### J1 — Onboarding & enrollment suara (opsional)
1. Login SSO, lalu tur singkat 3 layar (rekam → review → publish). **Tidak ada consent biometrik di sini.**
2. Di profil muncul kartu "Bantu MindMinutes mengenali suara Anda (opsional)".
3. Klik, lalu `ConsentGate` (tujuan, data yang disimpan, retensi 12 bulan tidak aktif, hak tarik). Pilihan **"Setuju & rekam"** dan **"Tidak sekarang"** sama bobotnya.
4. Rekam ±30 detik membaca teks, dengan meter kualitas (diam/bising/terlalu pelan). Engine menolak sampel yang buruk dan memberi saran.
5. Selesai: tanda terima consent tersimpan di "Privasi Saya".

### J2 — Mulai rapat
1. Pilih rapat dari kalendar (peserta terisi otomatis) atau "Rapat cepat".
2. **Notice sebelum rekam** muncul di layar perekam, plus opsi pengumuman suara otomatis: *"Rapat ini direkam oleh MindMinutes untuk membuat notulen. Beri tahu pemimpin rapat jika Anda keberatan."*
3. Daftar peserta menampilkan status: ikon voiceprint (aktif/tidak), "Tamu".
4. Mode **Rapat rahasia** (toggle): diproses lokal saja, audio dihapus begitu MoM terbit, akses terbatas.
5. Rekam: `RecordingIndicator` selalu terlihat. Ada jeda/lanjut, dan quality coach.

### J3 — Review & publish MoM (inti ease-of-use)
1. Notifikasi: "Draf notulen siap. 4 hal perlu dicek."
2. Layar review: kiri transkrip, kanan draf MoM. **Review queue** di atas:
   - Pembicara tidak dikenal (rename sekali, berlaku untuk semua ucapannya)
   - Nama confidence rendah atau saran AI
   - Action item tanpa PIC atau PIC berupa saran
   - Angka/nama/no. dokumen yang confidence-nya rendah
3. Semua item queue selesai, lalu `PublishGate` checklist (PIC terkonfirmasi, peserta benar), lalu Publish.
4. Peserta mendapat MoM dan bisa menandai "Ini bukan saya" bila salah atribusi.

### J4 — Tindak lanjut action item
Daftar "Tugas saya" lintas rapat, tautan ke kutipan sumber, status, dan pengingat. Tanpa skor kinerja individu.

### J5 — Hak subjek data (self-service)
"Privasi Saya" → lihat data, unduh, koreksi atribusi, hapus voiceprint (instan), tarik/jeda consent, ajukan permintaan lain. Status permintaan menampilkan tenggat SLA.

### J6 — Admin/DPO
Kebijakan retensi per jenis data, roster & glosarium, antrean DSR dengan SLA, audit log, template notifikasi insiden, laporan aktivitas pemrosesan.

## 7. Kebutuhan fungsional UX (prioritas)

| ID | Kebutuhan | Prioritas | Persona |
|---|---|---|---|
| UX-01 | Rekam 1 tap + indikator rekam persisten di semua layar perekam | P0 | Notulis |
| UX-02 | Notice sebelum rekam (layar + opsi pengumuman suara) dan notice untuk tamu | P0 | Semua |
| UX-03 | Transkrip dengan chip pembicara (sumber + confidence) dan rename cluster sekali-klik | P0 | Notulis |
| UX-04 | Review queue berbasis confidence & dampak | P0 | Notulis |
| UX-05 | Draf MoM: ringkasan, keputusan, action item, dengan tautan sumber per butir | P0 | Notulis, Manajer |
| UX-06 | PublishGate: PIC wajib dikonfirmasi manusia | P0 | Notulis |
| UX-07 | "Privasi Saya": lihat/unduh/koreksi/hapus voiceprint/tarik consent | P0 | Peserta |
| UX-08 | Badge retensi & akses per rapat | P0 | Semua |
| UX-09 | Enrollment suara opsional dengan ConsentGate & meter kualitas | P1 | Peserta |
| UX-10 | Audio quality coach real-time | P1 | Notulis |
| UX-11 | Mode rapat rahasia | P1 | Notulis, DPO |
| UX-12 | Konsol DPO: antrean DSR + SLA, audit log, template insiden | P1 | DPO |
| UX-13 | "Tugas saya" lintas rapat + pengingat | P1 | Peserta, Manajer |
| UX-14 | Glosarium perusahaan (nama, cabang, istilah logistik) | P1 | Admin |
| UX-15 | Integrasi rapat online (upload rekaman → per-peserta bila tersedia) | P2 | Notulis |
| UX-16 | Consent terpisah untuk memakai transkrip sebagai data pelatihan model | P2 | Peserta |

## 8. Larangan desain (anti dark pattern & anti pengawasan)

| ❌ Jangan | ✅ Lakukan |
|---|---|
| Consent biometrik di-bundel dengan login/ToS | Consent terpisah, just-in-time |
| Tombol "Setuju" mencolok, "Tolak" berupa link abu-abu kecil | Dua tombol bobot setara |
| Checkbox consent tercentang otomatis | Default tidak tercentang |
| Menarik persetujuan butuh email ke admin | Toggle di "Privasi Saya", efek langsung |
| Menampilkan nama tebakan AI seolah pasti | Gaya *saran* (garis putus, ikon ✨, kata "Saran") sampai dikonfirmasi |
| Leaderboard talk-time / skor partisipasi per orang | Statistik agregat rapat saja (durasi, jumlah keputusan) |
| Auto-enroll voiceprint pembicara tak dikenal | "Tamu n" + rename manual, tanpa biometrik |
| Menyembunyikan bahwa rekaman sedang berlangsung | Indikator merah persisten + pengumuman |
| Memakai rekaman untuk evaluasi kinerja/HR | Tujuan tunggal: notulen. Penggunaan lain butuh dasar hukum & consent baru. |
| Menghapus permanen tanpa konfirmasi | Konfirmasi ketik-ulang + penjelasan dampak |

## 9. Microcopy kunci (Bahasa Indonesia)

| Konteks | Teks |
|---|---|
| Notice sebelum rekam | **Rapat ini akan direkam.** Rekaman dipakai hanya untuk membuat notulen dan dihapus otomatis setelah {N} hari. [Detail privasi] |
| Pengumuman suara | "Rapat ini direkam oleh MindMinutes untuk membuat notulen. Silakan sampaikan ke pemimpin rapat jika Anda keberatan." |
| Tamu | Anda diundang ke rapat yang direkam untuk notulen. Suara Anda **tidak** dipakai untuk mengenali identitas Anda. |
| Judul consent voiceprint | **Kenali suara saya (opsional)** |
| Isi consent (ringkas) | Kami membuat "sidik suara" dari rekaman 30 detik agar nama Anda muncul otomatis di notulen. Sidik suara adalah **data biometrik**, disimpan terenkripsi di server perusahaan, tidak dibagikan, dan dihapus jika tidak dipakai 12 bulan atau kapan pun Anda minta. Menolak tidak berpengaruh apa pun terhadap Anda. |
| Tombol consent | [Setuju & mulai rekam] [Tidak sekarang] |
| Pembicara tak dikenal | Tidak dikenal · Pembicara 3 [Beri nama] |
| Saran AI | ✨ Saran: Budi S. (dari konteks percakapan) [Konfirmasi] [Bukan] |
| Tarik consent | Tarik persetujuan sidik suara? Sidik suara Anda akan dihapus permanen dalam 3×24 jam. Nama Anda di notulen berikutnya harus diisi manual. [Tarik persetujuan] [Batal] |
| Badge retensi | Audio dihapus otomatis dalam 27 hari · Transkrip disimpan sesuai kebijakan |

## 10. Metrik keberhasilan UX

| Metrik | Target awal | Catatan |
|---|---|---|
| Waktu dari rapat selesai → MoM terbit | ≤10 menit (median) | Termasuk review |
| Waktu review per jam rapat | ≤5 menit | Indikator efektivitas review queue |
| % action item dengan PIC terkonfirmasi saat publish | 100% | Dipaksa PublishGate |
| Laporan "Ini bukan saya" per 100 segmen | Turun dari waktu ke waktu | Proksi false-name rate |
| SUS (System Usability Scale) | ≥75 | Uji dengan 5–8 user per persona |
| Kepatuhan SLA permintaan hak subjek data | 100% ≤3×24 jam | Dari konsol DPO |
| Tingkat opt-in voiceprint | **Bukan target** | Menargetkannya mendorong dark pattern |

## 11. Pertanyaan terbuka (butuh keputusan)

1. **Dasar hukum perekaman rapat karyawan**: persetujuan, atau kepentingan yang sah + kebijakan internal? Ini menentukan apakah peserta bisa menolak direkam (bukan hanya menolak voiceprint). Butuh legal/DPO.
2. Nilai retensi default: audio (usul 30 hari), transkrip (usul ikut kebijakan arsip rapat), voiceprint (12 bulan tidak aktif / saat offboarding).
3. Siapa yang boleh menghapus data rapat yang sudah jadi catatan bisnis: subjek, organizer, atau DPO?
4. Apakah DPO wajib ditunjuk (Ps. 53: pemrosesan data spesifik skala besar)?
5. Prioritas kanal: ruang rapat dulu, atau online dulu?
