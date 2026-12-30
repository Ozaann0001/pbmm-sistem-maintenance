# PRD: Sistem Maintenance

## Masalah

Rencana PS, hour meter, budget, dan hasil lab tersebar di beberapa file. PS yang terlewat atau oli yang kritis baru terlihat setelah terlambat.

## Tujuan

Planner membuka satu daftar pekerjaan, lalu tahu apa yang harus dikerjakan, siapa PIC-nya, dan sudah berapa lama terbuka.

## Pengguna

| Peran | Kebutuhan utama |
|---|---|
| Mekanik | Mengisi hour meter dan laporan harian dengan cepat |
| Planner | Mengatur PS, part, dan MO |
| SPV | Melihat biaya, KPI, dan pekerjaan yang tertahan |

## Fitur dan contoh

Unit dan angka di tabel ini karangan.

| Fitur | Input | Output yang benar |
|---|---|---|
| PS berikutnya | HM 5.240 | PS 250 di HM 5.250 |
| Tahap PS | HM 6.000 | PS 2000, karena tahap terbesar yang habis dibagi dipakai |
| Hour meter | HM 4.240, lalu 4.000 di hari berikutnya | Disimpan sebagai tidak valid dengan alasan HM turun. HM terakhir tetap 4.240 |
| Laporan harian | `WL-82 \| 4.240,5 \| Ganti hose \| RFU` | HM 4.240,5 dan pekerjaan masuk ke riwayat WL-82 |
| Laporan harian | Laporan yang sama dikirim dua kali | Tersimpan sekali |
| Laporan harian | Satu baris salah dari tiga baris | Dua baris tersimpan, satu baris ditolak dengan alasannya |
| Budget | Realisasi kumulatif lebih dari 10% di atas budget | Alert ke SPV |

## Di luar cakupan

- Membuat atau menutup MO. Itu tetap dilakukan di SAP.
- Membaca laporan berbentuk kalimat bebas. Format tetap membuat angka tidak perlu ditebak.
- Menampilkan peluang breakdown sebelum model lolos uji.

## Diterima kalau

- Semua test lolos dan setiap contoh di atas berlaku.
- Planner sudah menyetujui nilai bertanda `USULAN` di `configs/maintenance.yaml`.
