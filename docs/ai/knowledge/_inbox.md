# Knowledge inbox

<!-- New entries land here; `aitk knowledge compact` files them by topic. -->

- UI anti-slop MindMinutes: ikuti docs/ux/02-design-system.md §4.25; pemisah baris meta pakai komponen Meta (slash aria-hidden + koma sr-only white-space:pre), jangan ::before; aturan pointer:coarse 44px harus di akhir app.css agar menang urutan; kolom overflow:auto butuh ruang 4px agar cincin fokus tidak terpotong. <!-- aitk:k date=2026-12-02 task=T-sw42 tags=design -->
- npm 10.9.9 crash 'reading edgesOut' saat menambah vitest 4; ubah dependensi dengan 'npx -y npm@11 install' (lockfile v3 tetap bisa npm ci dengan npm 10). npm audit fix bisa diam-diam menurunkan paket transitif; kunci lewat overrides agar tidak naik lagi. vite-plugin-pwa 0.21 membatasi vite <=6. Helper axe yang menunggu document.getAnimations() harus melewati animasi infinite. <!-- aitk:k date=2026-12-02 task=T-w7ht tags=security -->
- Brand MindMinutes hanya dari ui/design-system/tokens.json; aset yang belum bisa membaca token (ikon SVG/PNG, CSS inline halaman tamu engine) dijaga scripts/check_brand.py di aitk check. Ganti brand: ubah tokens.json, edit SVG + guest.py, render ulang PNG dari SVG (Chromium, omitBackground), jalankan aitk check. <!-- aitk:k date=2026-12-02 task=T-ngs2 tags=bug,design -->
