# Changelog

## Unreleased

- Laporan harian berformat tetap di halaman Hour meter. Teks asli disimpan, dan laporan yang sama tidak tersimpan dua kali.
- Halaman Pekerjaan menampilkan umur pekerjaan dan mengurutkan yang paling lama di atas. Pekerjaan selesai pindah ke daftar yang bisa dibuka.
- "Hari ini" mengikuti lokasi kerja lewat `PBMM_UTC_OFFSET`. Sebelumnya isian tanggal hari ini ditolak sebelum jam 08.00 WITA.
- Di HP, menu bergeser ke halaman yang sedang dibuka.
- Rollback dan savepoint di SQLite sekarang bekerja penuh.
- Dokumen PRD dan SCHEMA. SCHEMA dibuat dari kode dan dicek oleh test.
- Test untuk nilai yang tepat di batas aturan.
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
