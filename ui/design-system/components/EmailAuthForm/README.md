# EmailAuthForm + CodeInput

Masuk, daftar, dan lupa kata sandi dengan email kantor (D-009). SSO jadi opsi sekunder di bawah pemisah "atau". Spesifikasi lengkap: `docs/ux/02-design-system.md` §4.18.

- Tab `mm-segmented` (`role="tablist"`): **Masuk** · **Daftar** (tersembunyi bila pendaftaran ditutup).
- Daftar & reset: 2 langkah. (1) email → (2) kode 6 digit + nama + kata sandi.
- **Anti-enumerasi:** pesan "kode dikirim" dan "email atau kata sandi salah" sama apa pun keadaan akun.
- **Domain gate:** email di luar domain yang diizinkan ditolak sebelum kode dikirim.
- CodeInput = satu input `inputmode="numeric" autocomplete="one-time-code"`, bukan 6 kotak.
- Kata sandi ≥10 karakter, tanpa aturan komposisi (NIST SP 800-63B).
