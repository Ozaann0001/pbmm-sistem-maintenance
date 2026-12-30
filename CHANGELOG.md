# Changelog

## Unreleased

- Nama file dokumentasi, heading, dan istilah developer memakai istilah standar, misalnya `ARCHITECTURE.md` dan API key.
- HM dan biaya yang bukan angka biasa (NaN, Infinity) serta tahun di luar 2000 sampai 2100 ditolak. Sebelumnya satu HM bernilai Infinity membuat daftar unit gagal dibuka.
- Alert tidak lagi tercatat atau terkirim ganda saat beberapa proses menghitung ulang bersamaan di PostgreSQL.
- Pekerjaan rutin tetap berjalan setelah satu putaran gagal.
- Versi dependency dikunci di `requirements.lock`.

## 0.1.0, 29 Desember 2026

Versi pertama yang dibuka.

- Jadwal PS, alert per PIC, budget, oil analysis, dan KPI.
- Cost range Monte Carlo dan prioritas inspeksi Bayesian.
- Pengisian Atlas CMMS lewat API.
- Data dan konfigurasi asli perusahaan dipisah dari repository.
