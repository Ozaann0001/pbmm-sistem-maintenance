# Data dan koneksi SAP

Mulai dari export Excel atau CSV. Koneksi langsung ke SAP dikerjakan setelah pilot lima unit berhasil.

## Template

| Perintah | Kolom wajib |
|---|---|
| `pbmm import hour_meter file.csv` | unit, day, hm |
| `pbmm import breakdown file.csv` | unit, started |
| `pbmm import maintenance_order file.csv` | mo_no, unit, kind, created |
| `pbmm import cost file.csv` | unit, month, amount |
| `pbmm import oil_sample file.csv` | lab_no, unit, component, sampled, lab_status |

Contoh header ada di `data/templates/`. Tanggal boleh ditulis `2026-12-27` atau `27/12/2026`.
Baris yang salah tidak disimpan dan alasannya ditampilkan. File yang sama aman di-import ulang.

## Menyambungkan export SAP

1. Minta satu contoh export untuk tiap template dari Planner.
2. Tambahkan nama kolomnya ke `configs/import_columns.yaml`. Kode tidak perlu diubah.
3. Isi `kind_map` dengan tipe order yang berlaku. PM01 dan PM02 di file itu hanya contoh.
4. Import data tiga bulan, lalu cocokkan jumlah baris dan total biaya dengan SAP.
5. Kalau cocok, jadwalkan export otomatis ke folder khusus dan jalankan `pbmm import` dari scheduler.

Titik awal untuk diskusi dengan tim SAP adalah tabel standar SAP PM berikut. Cek dulu, karena perusahaan bisa memakai tabel atau report sendiri.

| Data | Tabel standar SAP |
|---|---|
| Equipment | EQUI, EQKT |
| Order | AUFK, AFIH |
| Notification dan breakdown | QMEL, QMIH |
| Kode kerusakan | QMFE, QMUR |
| Hour meter (measuring document) | IMPTT, IMRG |

Minta akses read-only. Aplikasi ini tidak menulis ke SAP.

## Pengecekan otomatis

- Hour meter ditolak jika turun atau naik lebih dari 24 jam per hari.
- Unit yang tidak dikenal ditolak.
- PS yang seharusnya ada tetapi tidak ada di rencana menjadi alert.
- Satu item di Annual Purchase Plan (APP) yang nilainya melebihi 20% dari total menjadi alert, supaya satuannya dicek.
