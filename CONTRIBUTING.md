# Contributing

## Workflow

1. Buat branch dari `main`, misalnya `feature/nama-singkat` atau `fix/nama-singkat`.
2. Ubah kode, lalu tambahkan test untuk perilaku yang berubah.
3. Jalankan pemeriksaan yang sama dengan CI:

   ```bash
   ruff check .
   pytest -q
   ```

4. Kalau tabel berubah, jalankan `python scripts/schema.py`. Kalau perilaku berubah, perbarui contoh di `docs/PRD.md`.
5. Buka pull request ke `main`. Jelaskan masalahnya, perubahannya, dan cara mengujinya.

## Code style

- Batas dan aturan bisnis ditulis di `configs/*.yaml`, bukan di kode.
- Nilai yang belum ada ditampilkan kosong. Jangan mengisi angka perkiraan tanpa keterangan.
- Model hanya boleh menampilkan hasil setelah lolos uji dengan data yang belum pernah dilihatnya.
- Endpoint baru wajib memakai `current_user` atau `need(...)` dari `pbmm.api.auth`.
- Istilah teknis seperti work order, hour meter, dan breakdown tidak diterjemahkan.

## Data

Test memakai nilai karangan. Jangan menyalin kode unit, hour meter, biaya, nomor dokumen, atau foto perusahaan ke test, dokumentasi, maupun issue.
