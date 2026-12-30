# PBMM Sistem Maintenance

**PS yang terlewat ketahuan sebelum unit berhenti.** Sistem ini membaca hour meter, rencana PS, biaya, dan hasil oil analysis, lalu menyusunnya menjadi satu daftar pekerjaan untuk Planner.

[![ci](https://github.com/Ozaann0001/pbmm-sistem-maintenance/actions/workflows/ci.yml/badge.svg)](https://github.com/Ozaann0001/pbmm-sistem-maintenance/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-3776ab)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![PostgreSQL 16](https://img.shields.io/badge/database-PostgreSQL%2016-4169e1)

![Hour meter melewati batas PS, dan satu PS yang belum direncanakan ditandai merah](docs/images/ps-schedule.svg)

## Background

Data maintenance alat berat biasanya tersebar di beberapa file. Rencana PS ada di satu Excel, budget di Excel lain, dan hasil lab di PDF. Akibatnya PS yang terlewat, biaya yang melebihi budget, atau oli yang kritis baru terlihat setelah terlambat. Sistem ini menghitung semuanya dengan aturan yang bisa dibaca di file konfigurasi.

## Features

| Fitur | Penjelasan |
|---|---|
| Jadwal PS dari hour meter | Menghitung batas 250, 500, 1.000, dan 2.000 jam, lalu menandai PS yang tidak ada di rencana |
| Laporan harian | Teks `UNIT \| HM \| PEKERJAAN \| STATUS` diperiksa, masuk ke riwayat unit, dan tidak tersimpan dobel |
| Alert per PIC | Tujuh kelompok aturan, dari hour meter yang tidak diperbarui sampai kerusakan berulang |
| Cost range | Simulasi Monte Carlo untuk rentang biaya setahun, P10 sampai P90 |
| Prioritas inspeksi | Peluang breakdown Bayesian (Gamma-Poisson) dikali jam berhenti. Hanya tampil setelah modelnya lolos uji |
| KPI | PA, MTBF, MTTR, dan PM tepat waktu |
| Integrasi | Import export SAP lewat CSV atau Excel, dan pengisian Atlas CMMS lewat API |

## How it works

```mermaid
flowchart LR
  A[Export SAP] --> I[Import dan pengecekan]
  B[Rencana PS, budget, APP] --> I
  C[Hasil lab oli] --> I
  I --> D[(Database)]
  D --> R[Aturan alert]
  D --> M[Cost range dan prioritas]
  R --> W[Dashboard]
  M --> W
  R --> N[Webhook]
  W --> P[Planner membuat MO di SAP]
```

## Screenshots

![Sketsa halaman Jadwal PS](docs/images/schedule-board.svg)

Gambar di atas adalah sketsa susunan halaman. Unit dan angkanya bukan data perusahaan. Isi tiap halaman dijelaskan di [docs/USER_INTERFACE.md](docs/USER_INTERFACE.md).

## Getting started

Butuh Python 3.12 atau lebih baru.

```bash
git clone https://github.com/Ozaann0001/pbmm-sistem-maintenance.git
cd pbmm-sistem-maintenance
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -c requirements.lock -e ".[dev]"
pytest -q

pbmm init
PBMM_DEV=1 uvicorn pbmm.api.app:app --port 8001
```

Buka http://localhost:8001. Dashboard masih kosong sampai datanya dimuat.
`PBMM_DEV=1` membuka semua akses tanpa API key, jadi pakai hanya di laptop developer.
Di PowerShell, jalankan `$env:PBMM_DEV=1` lebih dulu, lalu perintah `uvicorn` tanpa awalan itu.

### Memuat data asli

Repository ini tidak berisi data perusahaan. Data dan konfigurasi asli dikirim terpisah lewat paket serah terima internal.

1. Salin isi folder `03_Data_PBMM` dari paket ke folder `data`. Semua isinya selain `data/templates` diabaikan git.
2. Arahkan aplikasi ke konfigurasi asli: `export PBMM_CONFIGS=data/configs`.
3. Muat datanya:

```bash
pbmm import-draft-ps "data/<file Draft PS>.xlsx" --year 2027
pbmm import-budget "data/<file Budget Maintenance>.xlsx"
pbmm import-app "data/<file Annual Purchase Plan>.xlsx" --year 2026
pbmm import oil_sample data/<file oil sample>.csv
pbmm run-rules
```

## Deployment

```bash
cp .env.example .env          # isi POSTGRES_PASSWORD, PBMM_API_KEYS, dan CONFIG_DIR=./data/configs
docker compose up -d --build
docker compose ps             # web harus healthy
```

Aplikasi hanya terbuka di `127.0.0.1:8001`. Pasang reverse proxy HTTPS di depannya. Backup dan restore ada di [docs/OPERATIONS.md](docs/OPERATIONS.md).

## Commands

| Command | Kegunaan |
|---|---|
| `pbmm run-rules` | Hitung ulang semua alert |
| `pbmm import hour_meter file.csv` | Import hour meter. Jenis lain: breakdown, maintenance_order, cost, oil_sample |
| `pbmm cost-range --year 2026` | Rentang biaya setahun |
| `pbmm priority` | Urutan inspeksi menurut risiko |
| `pbmm train-breakdown` | Latih model breakdown |

## Status

| Bagian | Kondisi sekarang |
|---|---|
| Jadwal PS, alert, budget, cost range | Berjalan dengan file asli perusahaan |
| Prioritas inspeksi dan model breakdown | Kode siap. Menunggu riwayat breakdown dan hour meter |
| Koneksi SAP | Lewat file export. Nama kolomnya perlu dicocokkan di `import_columns.yaml` |
| Nilai bertanda `USULAN` di konfigurasi | Perlu disepakati sebelum dipakai penuh |

## Documentation

| Dokumen | Isi |
|---|---|
| [PRD](docs/PRD.md) | Tujuan, pengguna, contoh input dan output, serta batas cakupan |
| [SCHEMA](docs/SCHEMA.md) | Semua tabel dan kolom database |
| [ARCHITECTURE](docs/ARCHITECTURE.md) | Arsitektur dan struktur project |
| [USER_INTERFACE](docs/USER_INTERFACE.md) | Isi dan pengguna tiap halaman |
| [API](docs/API.md) | Daftar endpoint dan role yang boleh memakainya |
| [SAP_INTEGRATION](docs/SAP_INTEGRATION.md) | Template data dan koneksi SAP |
| [MODEL_TRAINING](docs/MODEL_TRAINING.md) | Model breakdown, cost range, dan prioritas |
| [OPERATIONS](docs/OPERATIONS.md) | Operasi harian, backup, dan restore |
| [LICENSES](docs/LICENSES.md) | Lisensi kode dan komponen |

Cara ikut mengembangkan ada di [CONTRIBUTING.md](CONTRIBUTING.md), pelaporan vulnerability di [SECURITY.md](SECURITY.md), dan riwayat perubahan di [CHANGELOG.md](CHANGELOG.md).

## Related repositories

Setiap sistem berdiri sendiri, dengan database dan dashboard sendiri.

- [PBMM Pengendalian Korosi](https://github.com/Ozaann0001/pbmm-pengendalian-korosi)
- [PBMM Computer Vision QHSE](https://github.com/Ozaann0001/pbmm-computer-vision-qhse)

## License

Belum ada lisensi terbuka untuk kode di repository ini. Kode boleh dibaca, tetapi pemakaian di luar perusahaan perlu izin pemiliknya. Komponen pihak ketiga mengikuti lisensinya masing-masing, lihat [docs/LICENSES.md](docs/LICENSES.md).
