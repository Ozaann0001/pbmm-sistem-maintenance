# Operations

## Jadwal

Container `jobs` menghitung ulang alert setiap jam. Tanpa Docker, jadwalkan `pbmm run-rules`.

| Kapan | Siapa | Apa |
|---|---|---|
| Setiap minggu | Mekanik | Isi hour meter |
| Setiap minggu | Planner | Import MO, biaya, dan hasil lab. Tutup alert yang selesai, dengan catatan |
| Setiap bulan | IT | Uji restore backup, pasang security update |

## API key

Buat satu API key untuk satu orang, bukan satu API key per role. Nama pada API key tercatat saat alert ditangani.
Untuk mencabut akses, hapus API key-nya dari `PBMM_API_KEYS` di `.env`, lalu jalankan `docker compose up -d`.

## Security

- Isi `.env` hanya di server. File itu, data perusahaan, foto, model, dan backup sudah dikecualikan dari git. Jalankan `chmod 600 .env`.
- Kalau API key atau password pernah masuk git atau chat, ganti segera. Menghapus filenya saja tidak cukup.
- Aplikasi hanya terbuka di `127.0.0.1`. Pasang reverse proxy HTTPS di depannya, batasi ukuran upload di proxy (30 MB cukup), dan batasi percobaan masuk per alamat IP.
- `PBMM_DEV=1` membuka semua akses tanpa API key. Jangan dipakai di server.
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

## Notifikasi

Alert keluar lewat satu pintu, yaitu `ALERT_WEBHOOK_URL`. Aplikasi mengirim JSON berisi `text`, `id`, `module`, dan `source`, jadi salurannya bisa diganti tanpa mengubah kode aplikasi.

| Saluran | Catatan |
|---|---|
| Dashboard | Selalu jalan, tanpa pengaturan |
| Chat kerja yang menerima webhook | Paling sederhana. Perlu penghubung kecil kalau format JSON-nya berbeda |
| WhatsApp | Hanya lewat WhatsApp Business Platform resmi, dengan nomor perusahaan, template pesan, dan persetujuan IT. Jangan memakai nomor pribadi atau library tidak resmi, karena nomornya bisa diblokir dan data keluar dari kendali perusahaan |

Mulai dari dashboard. Tambah saluran lain setelah jumlah alert per hari diketahui, supaya pesan tidak diabaikan.

## Troubleshooting

| Gejala | Cek |
|---|---|
| Tanggal hari ini ditolak | `PBMM_UTC_OFFSET` di `.env`, isi 8 untuk WITA |
| Web tidak healthy | `docker compose logs web` |
| Semua orang ditolak masuk | `PBMM_API_KEYS`: format `name:role:key`, API key minimal 24 karakter |
| Alert tidak terkirim | `ALERT_WEBHOOK_URL`. Alert yang gagal dikirim ulang pada jadwal berikutnya |

## Memperbarui dependency

Versi semua paket dikunci di `requirements.lock`, supaya server, CI, dan laptop developer memakai versi yang sama. Untuk memperbarui, jalankan perintah ini, lalu jalankan test sebelum commit.

```bash
uv pip compile pyproject.toml --extra postgres --extra dev --universal --python-version 3.13 --no-header --no-annotate --upgrade -o requirements.lock
```
