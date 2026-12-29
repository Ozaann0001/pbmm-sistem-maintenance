# Operasi harian

## Jadwal

Container `jobs` menghitung ulang alert setiap jam. Tanpa Docker, jadwalkan `pbmm run-rules`.

| Kapan | Siapa | Apa |
|---|---|---|
| Setiap minggu | Mekanik | Isi hour meter |
| Setiap minggu | Planner | Import MO, biaya, dan hasil lab. Tutup alert yang selesai, dengan catatan |
| Setiap bulan | IT | Uji restore backup, pasang update keamanan |

## Kunci akses

Buat satu kunci untuk satu orang, bukan satu kunci per peran. Nama pada kunci tercatat saat alert ditangani.
Untuk mencabut akses, hapus kuncinya dari `PBMM_API_KEYS` di `.env`, lalu jalankan `docker compose up -d`.

## Keamanan

- Isi `.env` hanya di server. File itu, data perusahaan, foto, model, dan backup sudah dikecualikan dari git. Jalankan `chmod 600 .env`.
- Kalau kunci atau password pernah masuk git atau chat, ganti segera. Menghapus filenya saja tidak cukup.
- Aplikasi hanya terbuka di `127.0.0.1`. Pasang reverse proxy HTTPS di depannya, batasi ukuran upload di proxy (30 MB cukup), dan batasi percobaan masuk per alamat IP.
- `PBMM_DEV=1` membuka semua akses tanpa kunci. Jangan dipakai di server.
- Buka file model hanya dari sumber internal, karena file `.joblib` dan `.pt` bisa menjalankan kode saat dibuka.

## Backup dan restore

```bash
docker compose exec -T db pg_dump -U pbmm pbmm | gzip > backup_$(date +%F).sql.gz
docker run --rm -v pbmm-maintenance_storage:/s -v "$PWD":/b alpine tar czf /b/storage_$(date +%F).tgz -C /s .

# Restore. Perintah ini menghapus isi database yang sekarang.
docker compose stop web jobs
docker compose exec -T db dropdb -U pbmm pbmm
docker compose exec -T db createdb -U pbmm pbmm
gunzip -c backup_2027-01-31.sql.gz | docker compose exec -T db psql -q -U pbmm pbmm
docker compose start web jobs
```

Simpan backup di server lain dengan akses terbatas.

## Kalau ada masalah

| Gejala | Cek |
|---|---|
| Web tidak healthy | `docker compose logs web` |
| Semua orang ditolak masuk | `PBMM_API_KEYS`: format `nama:peran:kunci`, kunci minimal 24 karakter |
| Alert tidak terkirim | `ALERT_WEBHOOK_URL`. Alert yang gagal dikirim ulang pada jadwal berikutnya |
