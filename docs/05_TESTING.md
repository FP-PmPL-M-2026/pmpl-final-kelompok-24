# Testing Documentation

## Testing Environment

| Component | Description |
|---|---|
| Programming Language | Python (>= 3.11) |
| Application Type | Command Line Interface (CLI) |
| Framework | Typer, Rich, prompt-toolkit |
| Storage | SQLite |
| Operating System | Windows |

Seluruh test case dijalankan secara berurutan:

> daftar course -> atur komponen -> catat skor dan presensi -> pantau progress -> impor/ekspor data

Setiap command dihitung sebagai satu test case.

## Test Cases

| ID | Req | Input | Expected | Actual | Result |
|---|---|---|---|---|---|
| T1 | FR-01 | `courses add --code SE --name "Software Engineering" --target 85` | Course SE berhasil ditambahkan; tawaran setup komponen dijawab tidak | ✓ Added course (SE) Software Engineering | ✅ PASS |
| T2 | FR-01 | `courses add --code SE --name Duplikat --target 70  (kode duplikat)` | Ditolak: course sudah terdaftar, disarankan memakai courses update | Error: Course ini sudah terdaftar. Gunakan kode lain atau courses update SE jika ingin mengupdate data course ini. | ✅ PASS |
| T3 | FR-01, NFR-03 | `courses add --code XX --name X --target 150  (target di luar 0-100)` | Ditolak: target harus di rentang 0-100 (usage error, exit code 2) | Invalid value for '--target': Input should be less than or equal to 100 | ✅ PASS |
| T4 | FR-06 | `components add SE --name Presensi --weight 5 --count 16 --kind attendance` | Komponen Presensi berhasil ditambahkan ke SE (5%, 16 item, attendance); muncul catatan total bobot belum 100% | ✓ Added component Presensi di SE - 5% x16 (attendance)<br>Note: total bobot SE sekarang 5%, bukan 100%. | ✅ PASS |
| T5 | FR-06 | `components add SE --name Tugas --weight 10 --count 5 --kind score` | Komponen Tugas berhasil ditambahkan ke SE (10%, 5 item, score); muncul catatan total bobot belum 100% | ✓ Added component Tugas di SE - 10% x5 (score)<br>Note: total bobot SE sekarang 15%, bukan 100%. | ✅ PASS |
| T6 | FR-06 | `components add SE --name Quiz --weight 25 --count 5 --kind score` | Komponen Quiz berhasil ditambahkan ke SE (25%, 5 item, score); muncul catatan total bobot belum 100% | ✓ Added component Quiz di SE - 25% x5 (score)<br>Note: total bobot SE sekarang 40%, bukan 100%. | ✅ PASS |
| T7 | FR-06 | `components add SE --name ETS --weight 30 --count 1 --kind score` | Komponen ETS berhasil ditambahkan ke SE (30%, 1 item, score); muncul catatan total bobot belum 100% | ✓ Added component ETS di SE - 30% x1 (score)<br>Note: total bobot SE sekarang 70%, bukan 100%. | ✅ PASS |
| T8 | FR-06 | `components add SE --name Final Project --weight 30 --count 1 --kind score` | Komponen Final Project berhasil ditambahkan ke SE (30%, 1 item, score); total bobot genap 100%, tanpa catatan | ✓ Added component Final Project di SE - 30% x1 (score) | ✅ PASS |
| T9 | FR-07 | `components add SE --name Extra --weight 10 --count 1 --kind score  (total > 100)` | Ditolak: total bobot SE menjadi 110%, melebihi batas 100% | ✘ Total bobot SE akan jadi 110%, tidak boleh melebihi 100. <br>Kecilkan bobot komponen lain dulu pakai components update SE.<br>Error: Total bobot SE akan jadi 110%, tidak boleh melebihi 100. Kecilkan bobot komponen lain dulu pakai components update SE. | ✅ PASS |
| T10 | FR-06 | `components list SE` | Tabel 5 komponen (Nama/Bobot/Item/Terisi/Tipe) dengan Terisi 0% pada semuanya | ● Komponen SE (Nama, Bobot, Item, Terisi, Tipe):<br>Presensi 5%, 16 item, 0%, attendance<br>Tugas 10%, 5 item, 0%, score<br>Quiz 25%, 5 item, 0%, score<br>ETS 30%, 1 item, 0%, score<br>Final Project 30%, 1 item, 0%, score | ✅ PASS |
| T11 | FR-09 | `add SE Tugas T1 89` | Skor T1 (89) berhasil dicatat di Tugas (SE) | ✓ Added score T1 - 89 di Tugas (SE) | ✅ PASS |
| T12 | FR-09 | `add SE Tugas T2 86, lalu T3 70, T4 71, T5 94  (4 command)` | 4 skor (T2-T5) berhasil dicatat; komponen Tugas terisi 5/5 | ✓ Added score T2 - 86 di Tugas (SE) <br>... (+3 baris serupa) | ✅ PASS |
| T13 | FR-09 | `add SE Tugas T1 90  (judul duplikat)` | Ditolak: skor T1 sudah tercatat, disarankan update <ID> | ✘ Nilai T1 sudah tercatat di Tugas. Gunakan <br>update 1 untuk mengubahnya.<br>Error: Nilai T1 sudah tercatat di Tugas. Gunakan update 1 untuk mengubahnya. | ✅ PASS |
| T14 | FR-09, NFR-03 | `add SE Tugas T6 150  (di luar 0-100)` | Ditolak: nilai harus antara 0 dan 100 | ✘ Nilai T6: nilai harus antara 0 dan 100.<br>Error: Nilai T6: nilai harus antara 0 dan 100. | ✅ PASS |
| T15 | FR-11 | `add SE Tugas T6 90  (komponen penuh)` | Ditolak: komponen Tugas sudah penuh (5/5), disarankan components update --count | ✘ Komponen Tugas penuh (5/5 nilai). Gunakan components <br>update SE --name Tugas --count <n> untuk menambah slot item nya.<br>Error: Komponen Tugas penuh (5/5 nilai). Gunakan components update SE --name Tugas --count <n> untuk menambah slot item nya. | ✅ PASS |
| T16 | FR-09 | `add SE Quiz Q1 65` | Skor Q1 (65) berhasil dicatat di Quiz (SE) | ✓ Added score Q1 - 65 di Quiz (SE) | ✅ PASS |
| T17 | FR-09 | `add SE Quiz Q2 82` | Skor Q2 (82) berhasil dicatat di Quiz (SE) | ✓ Added score Q2 - 82 di Quiz (SE) | ✅ PASS |
| T18 | FR-09 | `add SE ETS ETS 79` | Skor ETS (79) berhasil dicatat di ETS (SE) | ✓ Added score ETS - 79 di ETS (SE) | ✅ PASS |
| T19 | FR-09 | `add SE "Final Project" FP 87` | Skor FP (87) berhasil dicatat di Final Project (SE) | ✓ Added score FP - 87 di Final Project (SE) | ✅ PASS |
| T20 | FR-09 | `add SE Presensi PX 50  (presensi harus 0/100)` | Ditolak: nilai presensi harus 100 (hadir) atau 0 (absen) | ✘ Komponen presensi Presensi: nilai harus 100 (hadir) atau 0 <br>(absen).<br>Error: Komponen presensi Presensi: nilai harus 100 (hadir) atau 0 (absen). | ✅ PASS |
| T21 | FR-25 | `attend SE 1  (pilih Hadir)` | Presensi P1 berhasil dicatat: Hadir | ✓ Added presensi P1: Hadir | ✅ PASS |
| T22 | FR-25 | `attend SE 2 ... attend SE 15  (Hadir, 14 command)` | 14 presensi (P2-P15) berhasil dicatat: Hadir | ✓ Added presensi P2: Hadir <br>... (+13 baris serupa) | ✅ PASS |
| T23 | FR-25 | `attend SE 17  (melebihi 16 pertemuan)` | Ditolak: pertemuan maksimal untuk Presensi adalah 16 | Error: Pertemuan maksimal untuk Presensi adalah 16. | ✅ PASS |
| T24 | FR-06 | `components list SE` | Kolom Terisi: Presensi 93.75%, Tugas 100%, Quiz 40%, ETS 100%, Final Project 100% | ● Komponen SE (Nama, Bobot, Item, Terisi, Tipe):<br>Presensi 5%, 16 item, 93.75%, attendance<br>Tugas 10%, 5 item, 100%, score<br>Quiz 25%, 5 item, 40%, score<br>ETS 30%, 1 item, 100%, score<br>Final Project 30%, 1 item, 100%, score | ✅ PASS |
| T25 | FR-12 | `scores` | Tabel 24 nilai SE (ID/Course/Komponen/Judul/Nilai/Est.) | ● Daftar nilai (ID, Course, Komponen, Judul, Nilai, Est.):<br>10, SE, Presensi, P1, 100<br>11, SE, Presensi, P2, 100<br>... (+22 baris: seluruh 24 nilai SE tercatat) | ✅ PASS |
| T26 | FR-01 | `courses add --code BD --name "Basis Data" --target 85` | Course BD berhasil ditambahkan | ✓ Added course (BD) Basis Data | ✅ PASS |
| T27 | FR-06 | `components add BD --name Presensi --weight 10 --count 16 --kind attendance` | Komponen Presensi berhasil ditambahkan ke BD (10%, 16 item, attendance); muncul catatan total bobot belum 100% | ✓ Added component Presensi di BD - 10% x16 (attendance)<br>Note: total bobot BD sekarang 10%, bukan 100%. | ✅ PASS |
| T28 | FR-06 | `components add BD --name Tugas --weight 15 --count 4 --kind score` | Komponen Tugas berhasil ditambahkan ke BD (15%, 4 item, score); muncul catatan total bobot belum 100% | ✓ Added component Tugas di BD - 15% x4 (score)<br>Note: total bobot BD sekarang 25%, bukan 100%. | ✅ PASS |
| T29 | FR-06 | `components add BD --name Quiz --weight 25 --count 2 --kind score` | Komponen Quiz berhasil ditambahkan ke BD (25%, 2 item, score); muncul catatan total bobot belum 100% | ✓ Added component Quiz di BD - 25% x2 (score)<br>Note: total bobot BD sekarang 50%, bukan 100%. | ✅ PASS |
| T30 | FR-06 | `components add BD --name Praktikum --weight 25 --count 2 --kind score` | Komponen Praktikum berhasil ditambahkan ke BD (25%, 2 item, score); muncul catatan total bobot belum 100% | ✓ Added component Praktikum di BD - 25% x2 (score)<br>Note: total bobot BD sekarang 75%, bukan 100%. | ✅ PASS |
| T31 | FR-06 | `components add BD --name Final Project --weight 25 --count 1 --kind score` | Komponen Final Project berhasil ditambahkan ke BD (25%, 1 item, score); total bobot genap 100%, tanpa catatan | ✓ Added component Final Project di BD - 25% x1 (score) | ✅ PASS |
| T32 | FR-09 | `add BD Tugas T1 94` | Skor T1 (94) berhasil dicatat di Tugas (BD) | ✓ Added score T1 - 94 di Tugas (BD) | ✅ PASS |
| T33 | FR-09 | `add BD Tugas T2 92, T3 87, T4 90  (3 command)` | 3 skor (T2-T4) berhasil dicatat; komponen Tugas BD terisi 4/4 | ✓ Added score T2 - 92 di Tugas (BD) <br>... (+2 baris serupa) | ✅ PASS |
| T34 | FR-09 | `add BD Quiz Q1 86` | Skor Q1 (86) berhasil dicatat di Quiz (BD) | ✓ Added score Q1 - 86 di Quiz (BD) | ✅ PASS |
| T35 | FR-09 | `add BD Quiz Q2 72` | Skor Q2 (72) berhasil dicatat di Quiz (BD) | ✓ Added score Q2 - 72 di Quiz (BD) | ✅ PASS |
| T36 | FR-09 | `add BD ETS ETS 57  (BD tidak punya komponen ETS)` | Ditolak: komponen ETS tidak ada di BD, disarankan components list BD | Error: Komponen ETS tidak ada di BD. Gunakan components list BD untuk melihat daftarnya. | ✅ PASS |
| T37 | FR-25 | `attend BD 1  (pilih Hadir)` | Presensi P1 berhasil dicatat: Hadir | ✓ Added presensi P1: Hadir | ✅ PASS |
| T38 | FR-25 | `attend BD 2 ... attend BD 10  (Hadir, 9 command; minggu 11-16 belum)` | 9 presensi (P2-P10) berhasil dicatat: Hadir | ✓ Added presensi P2: Hadir <br>... (+8 baris serupa) | ✅ PASS |
| T39 | FR-01 | `courses add --code DP --name "Dasar Pemrograman" --target 80` | Course DP berhasil ditambahkan | ✓ Added course (DP) Dasar Pemrograman | ✅ PASS |
| T40 | FR-01 | `courses add --code AL --name "Aljabar Linear" --target 75` | Course AL berhasil ditambahkan | ✓ Added course (AL) Aljabar Linear | ✅ PASS |
| T41 | FR-01 | `courses add --code CL --name "Kalkulus" --target 60` | Course CL berhasil ditambahkan | ✓ Added course (CL) Kalkulus | ✅ PASS |
| T42 | FR-14 | `progress` | Overview 5 course: SE 70/85% 🏃, BD 39/85% 🔥, DP/AL/CL belum ada data ⚪ | ● Progress mu sejauh ini:<br>Aljabar Linear ⚪ (belum ada data)<br>Basis Data 🔥 39/85%<br>Kalkulus ⚪ (belum ada data)<br>Dasar Pemrograman ⚪ (belum ada data)<br>Software Engineering 🏃 70/85% | ✅ PASS |
| T43 | FR-14 | `progress SE` | Detail SE: Terkumpul 70/85% (24/28 item), Sisa Target ± 97.71 rata-rata penilaian, Perkiraan ~84.22, Presensi 15/16 hadir, breakdown 5 komponen | ● Progress (SE) Software Engineering:<br>🏃 70/85%, 24/28<br>Terkumpul 70% (24/28 item)<br>Sisa Target ± 97.71 rata-rata penilaian<br>Perkiraan nilai akhir ~84.22<br>Presensi 15/16 hadir<br>Breakdown: Presensi (15/16) 93.75, Tugas (5/5) 82, Quiz (2/5) 29.4, ETS (1/1) 79, Final Project (1/1) 87 | ✅ PASS |
| T44 | FR-14 | `progress BD` | Detail BD: Terkumpul 39/85% (16/25 item), Sisa Target ± 84.44 rata-rata penilaian, Perkiraan ~90.71, Presensi 10/16 hadir | ● Progress (BD) Basis Data:<br>🔥 39/85%, 16/25<br>Terkumpul 39% (16/25 item)<br>Sisa Target ± 84.44 rata-rata penilaian<br>Perkiraan nilai akhir ~90.71<br>Presensi 10/16 hadir<br>Breakdown: Presensi (10/16) 62.5, Tugas (4/4) 90.75, Quiz (2/2) 79, Praktikum (0/2) —, Final Project (0/1) — | ✅ PASS |
| T45 | FR-14, FR-17 | `progress DP` | Status belum ada data, tanpa prediksi | ● Progress (DP) Dasar Pemrograman:<br>⚪ (belum ada data), 0/0<br>Terkumpul 0% (0/0 item)<br>Sisa Target —<br>Breakdown: (belum ada komponen) | ✅ PASS |
| T46 | FR-18 | `export nilai.csv --scores` | Berhasil mengekspor 5 course, 10 komponen, dan 40 skor ke nilai.csv | ✓ Exported 5 course, 10 komponen, 40 skor | ✅ PASS |
| T47 | FR-19, FR-20 | `import nilai.csv  (pada database kosong)` | Berhasil mengimpor 5 course, 10 komponen, dan 40 skor | ✓ Imported 5 course, 10 komponen, 40 skor | ✅ PASS |
| T48 | FR-19, NFR-04 | `import nilai.csv  (diimpor ulang)` | Ditolak: course AL sudah terdaftar di database; seluruh import dibatalkan sehingga tidak ada data ganda | ✘ Baris 2: course AL sudah terdaftar di database. | ✅ PASS |

## Testing Summary

- Total Test Cases: 48
- Passed: 48
- Failed: 0

Seluruh test case PASS. Alur lengkap dari pendaftaran course, komponen penilaian, pencatatan skor dan presensi, progress hingga prediksi target, impor/ekspor CSV, beserta kasus-kasus input tidak valid, semuanya run sesuai requirement.

## Conclusion

Aplikasi lulus seluruh 48 test case yang dijalankan langsung melalui command CLI secara berurutan. App menolak input yang tidak valid dengan pesan yang jelas tanpa merusak data, menghitung progress dan prediksi
target sesuai definisi di dokumen desain, dan mampu memindahkan seluruh data
antar database melalui export/import CSV secara utuh.
