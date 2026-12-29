# Model dan metode perhitungan

Sistem tetap jalan tanpa model ini. Jadwal PS, budget, dan alert dihitung dengan rumus. Latihannya cukup di laptop, tanpa GPU.

## Model breakdown

Model menghitung peluang satu unit breakdown dalam 30 hari ke depan.

```bash
pbmm train-breakdown --synthetic --out runs/uji      # uji alur, tanpa data PBMM
pbmm train-breakdown                                 # data PBMM di database
pbmm rank-units
```

- Data dibagi menurut waktu: bulan lama untuk latihan, bulan terbaru untuk uji.
- Hasilnya dibandingkan dengan cara sederhana, yaitu mengurutkan unit dari yang paling sering breakdown setahun terakhir.
- `lolos: false` berarti model belum lebih baik dari cara sederhana. Pakai cara sederhana dulu.
- Pada data buatan, model memang tidak lolos. Dengan armada kecil, hal yang sama bisa terjadi pada data asli. Jangan memaksakan model ini.

## Cost range dengan Monte Carlo

`cost_range.py` mengisi bulan yang belum terjadi dengan bulan nyata yang diambil acak, 10.000 kali. Biaya semua unit di satu bulan terambil bersama. Kalau data setahun sudah lengkap, hasilnya adalah rentang untuk tahun berikutnya dengan pola yang sama.

Angka hasil dari budget asli tidak ditulis di repository.

- Uji mundur memakai biaya nyata setahun: realisasi masuk rentang di 5 dari 6 titik (data sampai Juni hingga November).
- Dengan data 3 bulan, rentangnya meleset karena satu bulan yang mahal terlalu berpengaruh. Karena itu minimal 6 bulan.
- Rentang per unit tidak ditampilkan. Saat dicoba, realisasi hanya masuk rentang di 37% sampai 57% unit.
- Baru satu tahun data. Perubahan harga, jumlah unit, dan overhaul besar di luar pola tahun itu belum terbaca.

## Risk based inspection dengan Bayesian

`rbi.py` menghitung laju breakdown per jam kerja dengan model Gamma-Poisson. Unit yang datanya sedikit ditarik ke rata-rata armada. Risiko = perkiraan jumlah breakdown dalam 250 jam x lama perbaikan x kerugian per jam.

- Butuh minimal 30 breakdown dan 180 hari hour meter (usulan). Import lewat template `breakdown` dan `hour_meter`.
- Model dihitung dari 70% waktu awal, lalu diuji pada 30% akhir. Angka hanya tampil kalau lebih baik daripada rata-rata armada dan hitungan breakdown unit itu sendiri.
- Isi `rbi.loss_per_hour` di `configs/maintenance.yaml` setelah disetujui Operasional. Selama kosong, risiko ditulis dalam jam.
- Unit dengan oli CRITICAL selalu di atas, karena itu hasil pengukuran, bukan perkiraan.

## Yang tidak dibuat

Machine learning untuk budgeting tidak dibuat. Data biaya baru satu tahun, jadi model tidak bisa diuji pada tahun yang belum dilihat. Kebutuhannya sudah dijawab oleh cost range.
