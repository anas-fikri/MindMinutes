# RoomRecorder

Layar kiosk untuk tablet/laptop bersama di ruang rapat (D-005): status rekam, timer, tombol Tandai, quality coach, jeda/selesai.

**Area:**
- **Atas:** nama rapat & ruangan, `AIUsageBadge`, `RetentionBadge`.
- **Tengah:** `RecordingIndicator` besar + timer `recorder-timer`, tiga `MarkButtons`.
- **Bawah:** status persetujuan (✓ 6/6), jumlah tanda, Jeda, Selesai. `AudioQualityCoach` muncul hanya saat ada masalah.

**State:** `checkin` (ConsentCheckIn) → `ready` → `recording` ⇄ `paused` → `uploading` → `done`. Ditambah `manual_notes` (tanpa audio).

**Teknis (React PWA):** Web Audio + MediaRecorder, wake-lock layar, buffer chunk terenkripsi di IndexedDB saat jaringan putus dan dikirim ulang otomatis. Mode kiosk dipasangkan ke ruangan oleh admin.

**Aksesibilitas:** semua kontrol ≥44px. Tombol Tandai ≥96px. Kontras teks ≥4.5:1 di kedua tema. Terbaca dari jarak 1–2 m.
