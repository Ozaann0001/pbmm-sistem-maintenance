# API

Kirim kunci akses di header `X-API-Key`. Peran `admin` boleh memakai semua endpoint. Skema lengkapnya ada di `/docs` kalau aplikasi dijalankan dengan `PBMM_DEV=1`.

```bash
curl -H "X-API-Key: $KUNCI" http://localhost:8001/api/alerts
```

| Metode | Alamat | Isi | Peran |
|---|---|---|---|
| GET | `/api/health` | Cek aplikasi hidup | terbuka |
| GET | `/api/me` | Nama dan peran pemilik kunci | semua yang masuk |
| GET | `/api/units` | Daftar unit aktif | semua yang masuk |
| GET | `/api/alerts` | Daftar alert | semua yang masuk |
| POST | `/api/alerts/{alert_id}` | Tindak lanjuti atau tutup alert | mekanik, foreman, planner, spv, qhse |
| POST | `/api/rules/run` | Hitung ulang alert | planner, spv, sistem |
| POST | `/api/hour-meters` | Isi hour meter | mekanik, foreman, planner, sistem |
| GET | `/api/unit-status` | Hour meter terakhir dan PS berikutnya | semua yang masuk |
| GET | `/api/ps-plan` | Rencana PS setahun | semua yang masuk |
| GET | `/api/years` | Tahun yang punya data | semua yang masuk |
| GET | `/api/ps-board` | Papan jadwal, termasuk PS yang belum direncanakan | semua yang masuk |
| GET | `/api/unit-detail/{code}` | Semua data satu unit | semua yang masuk |
| PATCH | `/api/ps-plan/{plan_id}` | Ubah satu PS | planner |
| GET | `/api/budget` | Realisasi dan budget | semua yang masuk |
| GET | `/api/cost-range` | Rentang biaya Monte Carlo | semua yang masuk |
| GET | `/api/priority` | Urutan inspeksi | semua yang masuk |
| GET | `/api/kpi` | PA, MTBF, MTTR, dan PM tepat waktu | semua yang masuk |

| Kode | Arti |
|---|---|
| 401 | Kunci tidak ada atau salah |
| 403 | Peran tidak boleh memakai endpoint ini |
| 404 | Data tidak ditemukan |
| 422 | Isian tidak valid |
