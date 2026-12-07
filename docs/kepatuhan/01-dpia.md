# Penilaian Dampak Pelindungan Data Pribadi (DPIA): MindMinutes

> **Status: DRAF untuk direview DPO dan Legal.** Disusun tim pengembang dari desain dan kode yang ada (Desember 2026). Bagian bertanda **[DPO]** harus diisi atau disetujui DPO. Dokumen ini bukan pendapat hukum.

| | |
|---|---|
| Pengendali data | PT (nama badan hukum) **[DPO]** |
| Sistem | MindMinutes: notulen rapat otomatis, on-premise |
| Dasar kewajiban | UU No. 27/2022 Pasal 34 dan Penjelasannya (isi DPIA huruf a–d; rincian lebih lanjut diatur peraturan pelaksana **[Legal: konfirmasi]**): pemrosesan berisiko tinggi, antara lain data pribadi spesifik (biometrik, Pasal 4 ayat 2) |
| Cakupan | Fase 1 (pilot): rapat di ruang rapat kantor, karyawan + tamu |
| Pemilik DPIA | DPO **[DPO, belum ditunjuk: O-004]** |
| Tinjau ulang | Sebelum produksi penuh, dan setiap ada perubahan besar (mis. LLM diaktifkan, rapat online, data keluar server) |

## 1. Deskripsi sistematis pemrosesan (Penjelasan Ps. 34, huruf a)

### 1.1 Tujuan

Tunggal: **menyusun notulen rapat** (transkrip, siapa bicara, keputusan, tugas tindak lanjut) agar notulis tidak mencatat manual. Bukan untuk menilai kinerja, memantau karyawan, atau keputusan otomatis atas orang. Larangan ini ditegakkan di desain: tidak ada skor, peringkat, atau statistik bicara per orang (`docs/ux/01-kebutuhan-ux-pdp.md` §8).

### 1.2 Data yang diproses

| Kategori | Contoh | Jenis (UU PDP) | Asal | Retensi default |
|---|---|---|---|---|
| Identitas akun | nama, email kantor, peran | umum | karyawan / admin | selama akun aktif |
| Audio rapat | potongan audio rekaman | umum (berisi suara orang) | perekam tablet di ruang rapat | **30 hari** lalu dihapus otomatis (per rapat, bisa diubah) |
| Transkrip & notulen | teks ucapan, keputusan, tugas | umum (isi bisa memuat data pribadi pihak lain) | hasil olah + koreksi notulis | ikut kebijakan arsip perusahaan **[DPO: O-003]** |
| Bukti persetujuan | waktu, kanal, versi pemberitahuan; klip suara persetujuan lisan | umum | peserta / tamu | selama rapat terkait disimpan **[DPO]** |
| **Sidik suara (voiceprint)** | vektor embedding suara | **spesifik (biometrik)** | pendaftaran sukarela oleh karyawan | dihapus bila **365 hari** tidak dipakai, atau kapan saja oleh pemiliknya |
| Log audit | siapa mengakses/mengubah apa | umum | sistem | append-only, berantai hash **[DPO: retensi]** |
| Permintaan hak subjek (DSR) | jenis permintaan, alasan, jawaban DPO | umum | subjek data | **[DPO]** |

Tidak diproses: lokasi, kamera/video, kontak pribadi, data kesehatan, data anak (tamu anak di bawah umur tidak direkam **[DPO: konfirmasi kebijakan]**).

### 1.3 Subjek data

Karyawan peserta rapat, tamu (vendor, mitra) yang hadir di ruang rapat, dan orang yang **disebut** dalam rapat tapi tidak hadir (hanya muncul di transkrip).

### 1.4 Alur data

```
Tablet ruang rapat ──HTTPS (TLS)──▶ Caddy ──▶ Engine API ──▶ PostgreSQL (data rapat)
  audio dienkripsi AES-GCM                     │                └─ database terpisah: vault sidik suara
  di perangkat sampai terunggah                ▼
                                       Worker (transkripsi & identifikasi pembicara, CPU lokal)
                                               │
Notulis/peserta (browser) ◀──HTTPS── aplikasi web: review, terbit, Privasi Saya
DPO ◀── konsol DPO: DSR + log audit          Admin ◀── konsol Admin: pengguna, perangkat, domain
```

- Semua komponen di **satu server internal kantor**. Tidak ada layanan cloud, API AI eksternal, atau transfer ke luar negeri (Ps. 56 tidak berlaku selama ini dijaga).
- Email kode verifikasi (pendaftaran dan reset sandi) dikirim lewat **server email kantor** (`mail.pcpexpress.com`, TLS port 465). Isi email hanya kode 6 digit, tanpa isi rapat.
- AI yang dipakai: model transkripsi (Whisper/Qwen3-ASR) dan model sidik suara, **berjalan lokal**. AI generatif (LLM) **tidak diimplementasikan** dan nilai selain "off" ditolak sistem (D-006).

### 1.5 Pihak yang mengakses

| Peran | Akses |
|---|---|
| Peserta rapat | notulen rapat yang ia hadiri setelah terbit; data dirinya di "Privasi Saya" |
| Notulis / organizer | review dan menerbitkan notulen rapatnya |
| Admin | pengguna, perangkat, domain, glosarium. Dengan peran admin saja **tidak bisa** membaca log audit maupun isi DSR (pemisahan tugas, D-010). **Celah:** admin bisa memberi peran DPO ke dirinya atau orang lain; perubahan peran tercatat di audit (`role.changed`) dan harus dipantau DPO (task T-h9a8: larang satu orang memegang keduanya) |
| DPO | DSR dan log audit. Bukan admin |
| Tim TI (server) | **akses root ke server = akses ke kunci (`.env`) dan data dalam bentuk terbaca.** Kunci hanya dipisah dari backup, bukan dari server. Akses root/SSH **harus** dibatasi ke 2 admin TI dan dicatat (tindakan §4) |
| Vendor | tidak ada |

## 2. Kebutuhan dan proporsionalitas (Penjelasan Ps. 34, huruf b)

| Pertanyaan | Jawaban |
|---|---|
| Apakah tujuan bisa dicapai tanpa rekaman? | Bisa, dengan notulis manual. Rekaman dipilih untuk akurasi dan menghemat waktu notulis. **Mode Catatan Manual** (tanpa audio) tetap tersedia dan menjadi satu-satunya pilihan (tombol rekam nonaktif) bila ada peserta yang belum setuju. |
| Dasar pemrosesan | **Persetujuan eksplisit semua peserta yang hadir** (Ps. 20 ayat 2 huruf a, D-003), dicatat per rapat sebelum rekaman bisa dimulai. Engine menolak merekam (409) bila ada yang belum setuju. Sidik suara: persetujuan **terpisah dan opsional**. |
| Apakah sidik suara perlu? | Tidak wajib. Tanpa sidik suara, pembicara tampil sebagai "Pembicara 1/2/…" dan notulis memberi nama manual. Sidik suara hanya mempercepat. Karyawan yang tidak mendaftar tidak dirugikan. |
| Minimisasi | Audio dihapus otomatis (30 hari). Transkripsi lokal. Tidak ada LLM. Sidik suara disimpan sebagai vektor (bukan rekaman suara) di database terpisah dan terenkripsi. |
| Akurasi (Ps. 16) | Hasil mesin **selalu direview manusia** sebelum terbit. Nama pembicara di bawah ambang yakin ditampilkan "tidak dikenal", bukan ditebak. Namun ambang tidak melindungi dari suara yang sangat mirip: uji sidik suara pada ucapan bacaan bersih salah nama ≤0,7%, tetapi uji end-to-end pertama engine salah memberi nama **4 dari 28 segmen** (`docs/engine/02-hasil-eksperimen.md`). Karena itu review notulis wajib. Peserta bisa menandai "Ini bukan saya". |
| Hak subjek | Swalayan di "Privasi Saya": lihat, unduh data diri (JSON), koreksi, hapus sidik suara seketika, tarik persetujuan, jeda identifikasi. Permintaan lain ke DPO dengan tenggat **3×24 jam** yang dihitung sistem. |

## 3. Penilaian risiko terhadap hak subjek (Penjelasan Ps. 34, huruf c)

Skala: Kemungkinan (K) dan Dampak (D) 1–3. Nilai = K × D. Risiko sisa dinilai setelah kontrol.

| # | Risiko | K | D | Nilai | Kontrol (ada di sistem) | Sisa |
|---|---|---|---|---|---|---|
| R1 | Peserta direkam tanpa persetujuan | 2 | 3 | 6 | Gerbang persetujuan di engine (409), QR persetujuan tamu, persetujuan lisan terekam, indikator rekam di tablet | 2 (rendah) |
| R2 | Kebocoran sidik suara (biometrik tidak bisa diganti) | 1 | 3 | 3 | Database vault terpisah dengan role DB sendiri, enkripsi AES-256-GCM, kunci di luar backup, tidak ikut ekspor | 2 (rendah) |
| R3 | Kebocoran audio/transkrip dari server | 2 | 3 | 6 | Port 22 hanya dari IP admin (firewall D-013); pembatasan & pencatatan akses root = tindakan organisasi §4; enkripsi audio at-rest, TLS, port DB/engine tidak terbuka, sesi HttpOnly + CSRF, RBAC, log audit berantai hash, server khusus (D-013) | 3 (sedang) |
| R4 | Salah atribusi ucapan ke orang yang salah (uji end-to-end: 4/28 segmen) | 3 | 2 | 6 | Ambang yakin ("tidak dikenal"), review notulis wajib sebelum terbit, "Ini bukan saya", koreksi DSR. Ukur di pilot (KPI-4) | 4 (sedang) |
| R5 | Fungsi melebar (function creep): rekaman dipakai menilai karyawan | 2 | 3 | 6 | Tidak ada fitur skor/statistik orang; tujuan tunggal di pemberitahuan; akses terbatas per rapat. **Butuh kebijakan internal tertulis [DPO]** | 3 (sedang) |
| R6 | Data orang yang disebut tapi tidak hadir | 2 | 1 | 2 | Notulis bisa menyunting transkrip sebelum terbit; DSR terbuka untuk siapa pun | 2 (rendah) |
| R7 | Audio tertahan di tablet (hilang/dicuri) | 2 | 2 | 4 | Audio di perangkat terenkripsi AES-GCM dengan kunci non-extractable, dihapus setelah terunggah; pencabutan perangkat dari konsol admin | 2 (rendah) |
| R8 | Restore backup menghidupkan lagi data yang sudah dihapus/dicabut | 2 | 2 | 4 | Prosedur restore mengekspor dan memutar ulang pencabutan & tindakan privasi sebelum web dinyalakan (`deploy/RUNBOOK.md`) | 1 (rendah) |
| R9 | Kehilangan kunci enkripsi = data tak terbaca | 1 | 2 | 2 | Kunci dicadangkan terpisah (lemari besi/password manager tim), diuji saat restore | 1 (rendah) |
| R10 | Server dipakai bersama aplikasi lain dengan port DB terbuka | 3 | 3 | 9 | **Mitigasi: CT/LXC khusus MindMinutes + firewall** (D-013). Sebelum itu risiko tinggi | 2 (rendah) bila D-013 dijalankan |
| R11 | Insiden tidak terdeteksi / terlambat dilaporkan (Ps. 46: 3×24 jam) | 2 | 3 | 6 | Alert Grafana (engine/DB mati, error, disk, backup), runbook insiden, log audit | 3 (sedang) — butuh prosedur notifikasi **[DPO]** |

## 4. Langkah pelindungan (Penjelasan Ps. 34, huruf d)

**Teknis (sudah diimplementasikan dan diuji):**
- Enkripsi: TLS untuk semua lalu lintas; audio dan bukti persetujuan AES-256-GCM at-rest; vault sidik suara AES-256-GCM di database terpisah; audio di tablet terenkripsi sampai terunggah.
- Akses: masuk dengan email kantor + sandi (scrypt) atau SSO; kode 6 digit untuk verifikasi pendaftaran dan reset sandi; kunci akun 15 menit setelah 5 kali gagal; sesi cookie `__Host-` HttpOnly SameSite=Strict, CSRF; RBAC dengan peran admin dan DPO terpisah (admin masih bisa memberi peran DPO, tercatat di audit).
- Jejak: log audit append-only berantai hash, dicek `smoke.sh`.
- Retensi otomatis: audio 30 hari, sidik suara 365 hari tidak aktif.
- Hak subjek swalayan + tenggat DSR 3×24 jam dengan alert lewat tenggat.
- Infrastruktur: satu server internal, port DB/engine tidak terbuka, header keamanan (CSP, HSTS), backup terenkripsi ke kunci publik + MAC, restore teruji.

**Organisasi (harus diputuskan/dibuat):**
- [ ] Tunjuk DPO (O-004) dan pemegang peran admin (O-008).
- [ ] Tetapkan retensi transkrip, bukti persetujuan, log audit, DSR (O-003).
- [ ] Kebijakan internal: rekaman rapat **dilarang** dipakai untuk penilaian kinerja atau disiplin (R5).
- [ ] Prosedur notifikasi insiden 3×24 jam ke subjek dan lembaga (Ps. 46) (R11).
- [ ] Setujui teks pemberitahuan persetujuan (versi `v1.2` di aplikasi) dan teks tamu.
- [ ] Putuskan efek penarikan persetujuan atas rapat lampau (O-002) dan ekspor vektor sidik suara (O-006).
- [ ] Jalankan D-013 (server khusus + firewall) sebelum data rapat nyata masuk; batasi akses root/SSH.
- [ ] DPO memantau perubahan peran (`role.changed`) sampai satu orang dilarang memegang admin + DPO di kode.

## 5. Kesimpulan

Dengan kontrol teknis yang ada dan **tindakan organisasi di §4 selesai**, risiko sisa dinilai **rendah–sedang** dan pemrosesan dapat dilanjutkan ke pilot. Risiko yang perlu perhatian: **salah atribusi pembicara (R4, sisa tertinggi, diukur di pilot)**, **penyalahgunaan tujuan (R5)**, dan **infrastruktur bersama (R10, sampai D-013 dijalankan)**.

| Persetujuan | Nama | Tanggal | Tanda tangan |
|---|---|---|---|
| DPO | | | |
| Pemilik proses (pemilik produk) | | | |
| Direksi (bila disyaratkan) | | | |
