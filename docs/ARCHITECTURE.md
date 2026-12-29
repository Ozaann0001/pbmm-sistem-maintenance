# Architecture

```
SAP export (CSV/Excel) ─┐
Draft PS, budget, APP ──┼─> importers ─> database ─> rules ─> alerts ─> dashboard, webhook
Laporan lab ────────────┘                                        └────> Atlas CMMS (usulan work order)
```

Prinsip yang perlu dijaga saat kode dikembangkan:

1. MO tetap dibuat dan ditutup di SAP. Aplikasi ini membaca data dan memberi usulan.
2. Angka dan alert dihitung dengan rumus. Model hanya mengusulkan score atau menandai gambar.
3. Data yang tidak wajar dikembalikan ke pengisi, tidak diperbaiki diam-diam.
4. Semua batas ada di `configs/*.yaml`, tidak ditulis di kode.
5. Nilai yang belum ada ditampilkan kosong, tidak ditebak.

## Project structure

| File | Tugas |
|---|---|
| `core/db.py` | Koneksi database, tabel unit dan alert |
| `maintenance/tables.py` | Tabel maintenance |
| `maintenance/routes.py` | API maintenance |
| `maintenance/commands.py` | Perintah `pbmm` tambahan |
| `core/alerts.py` | Buat, selesaikan, dan kirim alert. Alert yang sama tidak dibuat dua kali |
| `core/runner.py` | Jalankan semua aturan |
| `maintenance/ps.py` | Hitung PS berikutnya dari hour meter (250, 500, 1.000, 2.000 jam) |
| `maintenance/importers.py` | Baca Draft PS, budget, APP, dan template CSV |
| `maintenance/rules.py` | Aturan alert |
| `maintenance/kpi.py` | PA, MTBF, MTTR, dan PM tepat waktu |
| `maintenance/breakdown_model.py` | Model peluang breakdown 30 hari ke depan |
| `maintenance/cost_range.py` | Monte Carlo untuk rentang biaya setahun |
| `maintenance/rbi.py` | Peluang breakdown Bayesian dan urutan inspeksi menurut loss-opportunity |
| `integrations/atlas.py` | Isi Atlas CMMS lewat API |
| `core/units.py` | Format kode unit dan import daftar unit |
| `core/modules.py` | Temukan modul yang terpasang |
| `api/app.py` | API bersama |
| `api/static/` | Dashboard khusus sistem ini, lihat [USER_INTERFACE.md](USER_INTERFACE.md) |

## User roles

| Role | Akses utama |
|---|---|
| mekanik | Isi hour meter |
| foreman | Isi hour meter, tindak lanjuti alert |
| planner | Update PS, hitung ulang alert, isi hour meter |
| spv | Lihat semua dashboard |
| sistem | Kirim data otomatis dari integrasi |
| admin | Semua |

Dokumentasi API otomatis tersedia di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`. Di server halaman itu ditutup.

API key cukup untuk pilot. Sebelum dipakai semua unit, ganti `api/auth.py` dengan login perusahaan (misalnya Microsoft Entra ID).
Semua pemeriksaan role lewat file tersebut, jadi bagian lain tidak perlu diubah.

## Database migration

Tabel dibuat otomatis saat pertama kali jalan, tetapi kolom baru tidak ditambahkan otomatis.
Pasang Alembic sebelum mengubah tabel di server yang sudah berisi data.

## Hubungan dengan dua sistem lain

Sistem korosi dan QHSE berdiri sendiri, dengan database dan server masing-masing. Alert dari sistem korosi bisa dibaca lewat `GET /api/alerts` di alamat sistem itu, dengan API key ber-role `sistem`. Untuk pilot, Planner cukup membuka kedua dashboard.

Ketiga sistem memakai nama paket Python `pbmm` dan perintah `pbmm`. Pasang di virtual environment atau container yang berbeda.

Kalau nanti ingin digabung, salin dari repository lain ke sini: folder modulnya di `src/pbmm/`, isi `configs/` dan `data/templates/`, serta test-nya. Tambahkan juga dependency-nya di `pyproject.toml`. API modul yang terpasang dikenali otomatis. Dashboard tidak ikut tergabung, karena setiap sistem punya antarmuka sendiri. Data di database lama perlu dipindahkan sendiri.
