# User interface

Dashboard ini dibuat untuk pekerjaan Planner di laptop. Susunan menunya mengikuti dokumentasi [Atlas CMMS](https://github.com/Grashjs/cmms), supaya mudah dipahami kalau Atlas nanti ikut dipakai. Kodenya ditulis sendiri, tidak menyalin source Atlas.

## Halaman

| Halaman | Dipakai oleh | Isi | Acuan di Atlas |
|---|---|---|---|
| Pekerjaan | Planner, SPV, Foreman | Alert sebagai daftar kerja. Bisa disaring menurut PIC, dengan tampilan kolom atau daftar | Work Orders |
| Jadwal PS | Planner | Satu baris satu unit, satu kotak satu PS. PS yang seharusnya ada menurut hour meter tetapi tidak direncanakan muncul sebagai kotak merah putus-putus | Preventive Maintenance |
| Prioritas | Planner, SPV | Unit dengan oli CRITICAL di atas, lalu urutan menurut perkiraan jam berhenti. Peluang breakdown hanya tampil setelah modelnya lolos uji | Work Orders, prioritas |
| Unit | Semua | Hour meter, PS berikutnya, KPI, oil analysis terhadap batas lab, biaya, MO, dan breakdown satu unit | Assets |
| Hour meter | Mekanik | Laporan harian berformat tetap, lalu satu lembar untuk semua unit. Enter pindah ke unit berikutnya | Meters |
| Biaya | SPV, Planner | Realisasi dan budget kumulatif, cost range Monte Carlo, lalu per unit | Analytics |
| KPI | SPV | PA, MTBF, MTTR, dan PM tepat waktu | Analytics |

![Sketsa halaman Jadwal PS](images/schedule-board.svg)

## Aturan tampilan

- Latar terang dan tabel rapat, karena dipakai lama di laptop. Di HP, menu samping pindah ke atas.
- Warna PS makin gelap untuk PS yang makin besar. Merah hanya untuk hal yang perlu tindakan.
- Huruf: IBM Plex Sans, dan versi Condensed di papan jadwal.

## Mengubah tampilan

| File di `src/pbmm/api/static` | Isi |
|---|---|
| `index.html` | Kerangka halaman dan form masuk |
| `app.js` | Semua halaman. Daftarnya ada di `PAGES` |
| `style.css` | Warna dan tata letak. Warna utama ada di `:root` |
| `ui.js` | Akses API, format angka, dan dialog |

Tidak ada proses build. Simpan file, lalu muat ulang browser. Tombol yang tidak boleh dipakai suatu role disembunyikan atau dimatikan, dan server tetap memeriksa ulang perannya.
