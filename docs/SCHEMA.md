# Schema

Dibuat dari kode dengan `python scripts/schema.py`. Jangan diubah manual, karena test menolak file yang berbeda dari kode.
Kolom waktu disimpan dalam UTC. Kolom tanggal mengikuti tanggal di lokasi kerja.

## alerts

Pekerjaan atau tindakan aktif, satu PIC per baris. Waktu disimpan dalam UTC.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `key` | VARCHAR(200) | ya |  |
| `module` | VARCHAR(16) | ya |  |
| `rule` | VARCHAR(32) | ya |  |
| `subject` | VARCHAR(64) | ya |  |
| `message` | VARCHAR | ya |  |
| `pic` | VARCHAR(16) | ya |  |
| `source` | VARCHAR | ya |  |
| `status` | VARCHAR(12) | ya |  |
| `created` | DATETIME | ya |  |
| `updated` | DATETIME | ya |  |
| `handled_by` | VARCHAR(64) | tidak |  |
| `note` | VARCHAR | tidak |  |
| `sent` | BOOLEAN | ya |  |
| `resolved` | BOOLEAN | ya |  |

## breakdowns

Riwayat breakdown untuk MTBF, MTTR, dan prioritas.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `component` | VARCHAR(64) | ya |  |
| `started` | DATETIME | ya |  |
| `ended` | DATETIME | tidak |  |
| `cause` | VARCHAR | tidak |  |

Tidak boleh dobel: `unit`, `started`, `component`.

## budgets

unit = '*' berarti total semua unit.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `unit` | VARCHAR(16) | ya | primary key |
| `month` | DATE | ya | primary key |
| `amount` | DOUBLE | ya |  |
| `note` | VARCHAR | tidak |  |

## costs

Biaya aktual per unit dan bulan.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya |  |
| `month` | DATE | ya |  |
| `amount` | DOUBLE | ya |  |
| `category` | VARCHAR(32) | ya |  |
| `mo_no` | VARCHAR(32) | ya |  |
| `corrosion` | BOOLEAN | ya |  |

Tidak boleh dobel: `unit`, `month`, `category`, `mo_no`.

## daily_report_lines

Hasil baca laporan. Koreksi di hari yang sama memperbarui baris, bukan menambah.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `day` | DATE | ya |  |
| `hm` | DOUBLE | tidak |  |
| `work` | VARCHAR(200) | ya |  |
| `status` | VARCHAR(16) | ya |  |
| `by` | VARCHAR(64) | ya |  |

Tidak boleh dobel: `unit`, `day`, `work`.

## daily_reports

Teks laporan seperti yang dikirim. key mencegah laporan yang sama tersimpan dua kali.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `key` | VARCHAR(80) | ya | unik |
| `day` | DATE | ya |  |
| `by` | VARCHAR(64) | ya |  |
| `received` | DATETIME | ya |  |
| `raw` | VARCHAR | ya |  |
| `rejected` | INTEGER | ya |  |

## hm_forecasts

HM awal tahun dan pemakaian per bulan dari Draft PS.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `unit` | VARCHAR(16) | ya | primary key, ke `units.code` |
| `year` | INTEGER | ya | primary key |
| `hm_start` | DOUBLE | ya |  |
| `hm_per_month` | DOUBLE | ya |  |

## hour_meters

Pembacaan hour meter. Angka yang tidak wajar tetap disimpan dengan valid = false dan alasannya di note.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `day` | DATE | ya |  |
| `hm` | DOUBLE | ya |  |
| `source` | VARCHAR(32) | ya |  |
| `valid` | BOOLEAN | ya |  |
| `note` | VARCHAR | tidak |  |

Tidak boleh dobel: `unit`, `day`, `source`.

## maintenance_orders

Salinan read-only dari SAP. MO tetap dibuat dan ditutup di SAP.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `mo_no` | VARCHAR(32) | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `kind` | VARCHAR(8) | ya |  |
| `component` | VARCHAR(64) | tidak |  |
| `failure_code` | VARCHAR(32) | tidak |  |
| `created` | DATE | ya |  |
| `planned` | DATE | tidak |  |
| `finished` | DATE | tidak |  |

## oil_samples

Hasil lab oil analysis.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `lab_no` | VARCHAR(32) | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `component` | VARCHAR(32) | ya |  |
| `sampled` | DATE | ya |  |
| `received` | DATE | tidak |  |
| `reported` | DATE | tidak |  |
| `hm` | DOUBLE | tidak |  |
| `lab_status` | VARCHAR(16) | ya |  |
| `results` | JSON | ya |  |

## ps_parts

Daftar part untuk tiap tahap PS menurut model unit.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `model` | VARCHAR(32) | ya |  |
| `stage` | VARCHAR(32) | ya |  |
| `part_no` | VARCHAR(64) | ya |  |
| `qty` | DOUBLE | ya |  |

## ps_plans

Rencana PS dari Draft PS, satu baris per unit per bulan.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `id` | INTEGER | ya | primary key |
| `unit` | VARCHAR(16) | ya | ke `units.code` |
| `month` | DATE | ya |  |
| `stage` | INTEGER | ya |  |
| `parts_ready` | BOOLEAN | ya |  |
| `due` | DATE | tidak |  |
| `done` | DATE | tidak |  |
| `mo_no` | VARCHAR(32) | tidak |  |

Tidak boleh dobel: `unit`, `month`.

## purchase_items

Item Annual Purchase Plan.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `year` | INTEGER | ya | primary key |
| `line` | INTEGER | ya | primary key |
| `item_id` | VARCHAR(64) | ya |  |
| `name` | VARCHAR | ya |  |
| `qty` | DOUBLE | ya |  |
| `uom` | VARCHAR(16) | ya |  |
| `price_usd` | DOUBLE | ya |  |

## units

Daftar unit. Kode unit menjadi acuan semua tabel lain.

| Kolom | Tipe | Wajib | Kunci |
|---|---|---|---|
| `code` | VARCHAR(16) | ya | primary key |
| `kind` | VARCHAR(32) | ya |  |
| `model` | VARCHAR(32) | tidak |  |
| `location` | VARCHAR(32) | tidak |  |
| `active` | BOOLEAN | ya |  |
