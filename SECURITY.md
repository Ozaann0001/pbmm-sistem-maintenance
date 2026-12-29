# Security

## Reporting a vulnerability

Jangan tulis vulnerability di issue publik. Kirim lewat [laporan privat GitHub](https://github.com/Ozaann0001/pbmm-sistem-maintenance/security/advisories/new), lengkap dengan langkah untuk mengulanginya dan dampaknya. Kalau tombol laporannya tidak muncul, hubungi pemilik repository langsung.

## Aturan data

- Data perusahaan, foto, video, model, dan `.env` tidak boleh masuk git. `.gitignore` sudah menahannya, tetapi tetap periksa `git status` sebelum commit.
- Kalau password atau API key pernah ter-push, ganti segera. Menghapus commit-nya tidak cukup.
- Konfigurasi asli perusahaan disimpan di `data/configs`, bukan di `configs`.

## Yang sudah ada di kode

- Setiap endpoint data memeriksa API key dan role di server.
- API key dibaca dari environment dan minimal 24 karakter.
- Header keamanan browser, termasuk Content Security Policy.
- Halaman dokumentasi API ditutup kecuali `PBMM_DEV=1`.
- Container berjalan sebagai user biasa dan hanya terbuka di `127.0.0.1`.

Langkah untuk server ada di [docs/OPERATIONS.md](docs/OPERATIONS.md).
