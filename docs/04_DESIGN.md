# System Design

## 1. Tech Stack & Architecture

Untuk stack, disini kami memakai **Python** untuk mempermudah saat development program dan testing, dan **SQLite** karena lebih stable untuk menyimpan data tipe entries/record, dan instant setup tanpa perlu configure database terpisah.

```mermaid
flowchart TB
    user(["User"]) --> main["app.py<br/>Entrypoint: root app, --db, registrasi command"]
    main --> commands["commands/<br/>courses, components, scores, progress, utils"] & csv["utils.py<br/>Additional CSV & other utils"]
    commands --> db["db.py<br/>Operasi CRUD ke DB"] & calc["calc.py<br/>Seluruh fungsi kalkulasi"] & csv & cli["cli.py<br/>Additional untuk cli styling"]
    db --> store[("grades.db")]
```

**Penjelasan:**
1. `app.py` -> Entrypoint utama ke CLI + loader commands.
2. `commands/` -> Paket berisi logic per kelompok command: `courses.py`, `components.py`, `scores.py`, `progress.py`, dan `utils.py`.
3. `db.py` -> Berisi helper fungsi untuk CRUD ke database.
4. `calc.py` -> Berisi helper fungsi untuk kalkulasi.
5. `utils.py` -> Untuk CSV dan utils lainnya.
6. `cli.py` -> Util tambahan khusus untuk cli styling.
7. `grades.db` -> Database yang menyimpan data course, komponen, dan nilai.

## 2. Data Design (ERD)

```mermaid
erDiagram
    COURSES ||--o{ COMPONENTS : "has"
    COMPONENTS ||--o{ SCORES : "has"

    COURSES {
        TEXT code PK "kode course"
        TEXT name "nama course"
        REAL target "target nilai yg diincar, ex: 80"
    }
    COMPONENTS {
        INTEGER id PK "autoincrement"
        TEXT course_code FK "ON DELETE CASCADE"
        TEXT name "ex: Tugas, Kuis, ETS, EAS"
        INTEGER weight "Persentase penilaian, total course = 100"
        INTEGER count "Jumlah item / pertemuan"
        TEXT kind "Tipe: score / attendance"
    }
    SCORES {
        INTEGER id PK "autoincrement"
        INTEGER component_id FK "ON DELETE CASCADE"
        TEXT title "ex. Tugas 1, Praktikum 4, Pertemuan 8"
        REAL score "0-100 (khusus attendance: 100 atau 0)"
        INTEGER is_estimate "0 atau 1"
    }
```

**Penjelasan:**

### courses

| Kolom | Tipe | Constraint | Deskripsi |
|---|---|---|---|
| code | TEXT | **PK** | Kode unik course, ex: `IF101` |
| name | TEXT | NOT NULL | Nama course yang mudah dibaca |
| target | REAL | NOT NULL | Target nilai akhir, 0–100 |

### components

Berisi bagian-bagian penilaian dari course (Tugas, Kuis, ETS, EAS, Presensi...). **weight** adalah persentase dari nilai akhir dan **count** adalah jumlah itemnya. Khusus komponen presensi (`kind = attendance`) masing masing itemnya adalah pertemuan (umumnya 16) dan setiap entri sifat nya boolean (0 / 100).

| Kolom | Tipe | Constraint | Deskripsi |
|---|---|---|---|
| id | INTEGER | **PK** AUTOINCREMENT | |
| course_code | TEXT | FK → courses.code, **ON DELETE CASCADE** | |
| name | TEXT | NOT NULL | Nama komponen, ex: `Tugas` |
| weight | INTEGER | NOT NULL, > 0 | Bobot dalam persen (bilangan bulat) |
| count | INTEGER | NOT NULL, > 0 | Jumlah perkiraan banyak tugas / pertemuan (khusus attendance) |
| kind | TEXT | NOT NULL, DEFAULT 'score' | `score` = item penilaian biasa, `attendance` = pertemuan hadir/absen |
| | | UNIQUE(course_code, name) | Rule agar tidak ada nama komponen yang duplikat per course |

Dalam satu course, total bobot seluruh komponen harus **100** agar seimbang (FR-07).

### scores

Berisi satu baris per item penilaian yang tercatat, nilai asli maupun perkiraan. Entri presensi juga di sini, berjudul `P1`, `P2`, ... sesuai minggu pertemuan.

| Kolom | Tipe | Constraint | Deskripsi |
|---|---|---|---|
| id | INTEGER | **PK** AUTOINCREMENT | |
| component_id | INTEGER | FK → components.id, ON DELETE CASCADE | |
| title | TEXT | NOT NULL | Judul item, ex: `HW1`, `ETS`, `P5` |
| score | REAL | NOT NULL, 0–100 | Nilai yang tercatat (atau perkiraan) |
| is_estimate | INTEGER | NOT NULL, 0/1 | 1 = ditandai perkiraan oleh user |
| | | UNIQUE(component_id, title) | Satu judul hanya muncul sekali per komponen |

Untuk sifat delete, menghapus course juga akan menghapus **seluruh data penilaiannya** (`components` dan `scores`).

### Schema Create SQL

Apabila saat launch belum ada database, app akan otomatis initialize file db dengan schema ini (FR-26):

```sql
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS courses (
    code   TEXT PRIMARY KEY,
    name   TEXT NOT NULL,
    target REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS components (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL REFERENCES courses(code) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    weight      INTEGER NOT NULL,
    count       INTEGER NOT NULL,
    kind        TEXT NOT NULL DEFAULT 'score',
    UNIQUE (course_code, name)
);

CREATE TABLE IF NOT EXISTS scores (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    component_id INTEGER NOT NULL REFERENCES components (id) ON DELETE CASCADE,
    title        TEXT NOT NULL,
    score        REAL NOT NULL,
    is_estimate  INTEGER NOT NULL DEFAULT 0,
    UNIQUE (component_id, title)
);
```

## 3. Command Tree (CLI)

```
grades                        tanpa argumen -> help (FR-21)
  --db PATH                   pakai file database lain (defaultnya dari ./grades.db)

  [CODE]/[NAME] kosong        -> dipilih interaktif dari daftar yang terdaftar

  courses add    [--code C --name N --target T]     nilai yang kurang -> prompt interaktif;
                                                 setelah itu menawarkan setup komponen (FR-23)
  courses list
  courses update [CODE] [--name N --target T]
  courses remove [CODE] [--force]                    tanpa --force: konfirmasi y/N
  components setup [CODE]                            editor komponen interaktif; mengganti
                                                     seluruh komponen (skor lama ikut terhapus)
  components list [CODE]                             daftar komponen course
  components add [CODE] [--name N --weight W --count C
                     --kind K]                       tambah satu komponen; nilai yang kurang
                                                     -> prompt interaktif; total bobot course
                                                     tidak boleh melebihi 100
  components update [CODE] [--name N] [--weight W --count N
                     --kind K]                       ubah satu komponen, skor tercatat tetap
                                                     aman (count tidak boleh dikecilkan di
                                                     bawah jumlah skor tercatat)
  components remove [CODE] [--name N] [--force]      hapus satu komponen beserta skor nya;
                                                     tanpa --force: konfirmasi y/N

  add [CODE] [COMPONENT] [TITLE] [SCORE] [--estimate]
                                                     catat nilai; nilai yang kurang ->
                                                     prompt interaktif; duplikat judul dan
                                                     slot komponen penuh ditolak
  update SCORE_ID [--score X] [--title T] [--estimate 0|1]
                                                     ubah nilai tercatat berdasarkan ID
  remove SCORE_ID [--force]                          hapus nilai tercatat; tanpa --force:
                                                     konfirmasi y/N
  scores [CODE]                                      daftar seluruh nilai tercatat
                                                     (opsional filter per course)

  attend [CODE] [WEEK]                               tandai pertemuan hadir (100) / absen (0)
                                                     lewat pilihan; CODE/WEEK kosong -> interaktif
  progress [CODE]

  export FILE [--course CODE] [--scores]
  import FILE
```

## 4. Calculation and Algorithm

Semua kalkulasi ada di `calc.py`. Definisi, dengan bobot dalam persen:

- **bobot item** komponen *c* = `c.weight / c.count` (persen nilai akhir yang worth satu item).
- **earned** (poin terkumpul, dari 100) = jumlah semua skor tercatat × `score * bobot_item / 100`.
- **remaining** (bobot tersisa) = jumlah bobot item yang *belum tercatat* (`(count - tercatat) * bobot_item`), sebagai fraksi dari 100.
- **needed** (rata-rata yang dibutuhkan) = `(target - earned) / remaining` — rata-rata (dalam %) yang harus diraih user di seluruh penilaian sisa agar tepat mencapai target. Mengembalikan None bila tidak ada penilaian tersisa.

Contoh hitung (kriteria penerimaan 3): earned 48, remaining 40%, target 75 → `(75 - 48) / 0.40 = 67.5`.

### Probability model

Penilaian sisa berdasarkan persebaran normal di sekitar rekor nilai user, dengan sebaran:

- `mean` = rata-rata skor tercatat, `spread` = max(stdev sampel, **8**) — spread minimum mencegah tiga nilai tugas yang identik menghasilkan keyakinan palsu 100%.
- `chance = 1 - NormalDist(mean, spread).cdf(needed)` (di-clamp ke 0..1).
- Prediksi hanya dianggap layak bila jumlah skor tercatat >= `MIN_SAMPLES` (3); di bawah itu status **thin** — kasus yang sudah pasti (secured / mustahil) tetap diputuskan walau datanya tipis.

Dengan mean 72, spread 10, needed 67,5: `1 - Φ((67.5-72)/10) = Φ(0.45) ≈ 0.67` → **67%**.

### Status

| Case | Shown as |
|---|---|
| Belum ada skor tercatat | "not enough data" (belum ada data target) |
| needed ≤ 0 | "already secured" (chance 100%) — target sudah tercapai/melebihi |
| needed > 100 | "not reachable" (chance 0%) — nilai maks tiap penilaian 100, mustahil walau seluruh sisa sempurna |
| Jumlah skor tercatat < MIN_SAMPLES (3), di luar kasus sudah-pasti di atas | "thin" — prediksi (needed/chance) ditahan, fakta tetap tampil |
| lainnya | "in progress" + persentase chance (estimasi) |

Dilaporkan juga **projected final** = `earned + remaining * mean` — nilai akhir jika penilaian sisa diraih sesuai rata-rata saat ini.

### Attendance

Komponen presensi (`kind = attendance`) menyimpan satu item per pertemuan course (umumnya 16). Perintah `attend [CODE] [WEEK]` menulis skor 100 (hadir) atau 0 (absen) berjudul `P{week}`; menandai minggu yang sama lagi berarti update, bukan duplikat. Karena presensi disimpan sebagai skor biasa, semua perhitungan, laporan, dan pertukaran CSV bekerja tanpa perubahan: satu item worth `weight / count`, jadi hadir 14 dari 16 pertemuan dengan komponen 5% menghasilkan `14 x (5 / 16) = 4.375` poin. Detail progress menampilkan komponen presensi sebagai "14/16 hadir (2 absen)" alih-alih deretan angka 100 dan 0.

## 5. CSV Format (Import/Export)

Untuk format CSV, mengikuti bentuk seperti di sql, dengan key nya di `type` dan value yang sesuai dengan type. Untuk value unrelated dengan type nya, akan otomatis kosong (tidak ada isi nya). Impor mengharuskan urutan course -> component -> score dan menjalankan seluruh baris dalam satu transaksi: satu baris gagal berarti seluruhnya dibatalkan (NFR-04), lalu dicetak ringkasan jumlah course/komponen/skor yang masuk (FR-20).

```csv
type,code,name,target,component,weight,count,kind,title,score,is_estimate
course,IF101,Intro to Programming,85,,,,,,,
component,IF101,,,"Tugas",20,5,score,,,
score,IF101,,,"Tugas",,,,HW1,85,0
```

## 6. Error Handling

| Kasus | Perilaku |
|---|---|
| Course/komponen tidak dikenal pada `add` | error satu baris, exit 1 |
| Skor duplikat | error menyarankan `update` |
| Komponen penuh (tercatat == count) | error menjelaskan batas + menyarankan `components update CODE NAME --count <n>` |
| Mengubah count di bawah skor tercatat | ditolak dengan pesan yang menyebut jumlah yang sudah tercatat |
| Total bobot ≠ 100 saat setup | tampilkan total saat ini, tawarkan isi ulang atau abort; tidak menyimpan apa pun saat abort |
| Format angka salah | mode interaktif: tanya ulang; mode flag: error biasa |
| `import`: file hilang / header salah | error yang mencantumkan header yang diharapkan |
| Perintah/argumen tidak valid (argparse) | pesan usage + error, exit 2 |
| Semua error tertangani | exit code 1; sukses = 0 |
