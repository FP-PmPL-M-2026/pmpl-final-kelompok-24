# Requirements

## Summary

Aplikasi harus bisa menyimpan data dan tracking courses, grades, dan target user, menampilkan list yang terdata saat ini, progress, serta estimasi kemungkinan target nya tercapai.

## Project Priorities (v1)

- **Must have:** Courses, component, scores CRUD, auto init database
- **Should have:** Attendance/presensi, Impor/ekspor CSV
- **Could have:** Breakdown detail progress, filter/sort, deployment build ke executable
- **Won't have:** GUI dalam bentuk terminal (TUI), Progress berupa pacing

## Functional Requirements

| No | Requirement | Status |
|---|---|---|
| FR-01 | User bisa menambahkan mata kuliah dengan kode yang unik, nama, dan target nilai 0–100. | ✅ |
| FR-02 | Jika `courses add` dijalankan tanpa opsi, app harus menanyakan setiap nilai satu per satu. (interaktif) | ✅ |
| FR-03 | User bisa melihat daftar semua mata kuliah beserta target dan ringkasan komponennya. | ✅ |
| FR-04 | User dapat mengubah nama dan/atau target mata kuliah. | ✅ |
| FR-05 | User dapat menghapus mata kuliah beserta seluruh komponen dan skornya. | ✅ |
| FR-06 | User dapat menambah komponen penilaian mata kuliah: nama, bobot (persen), dan jumlah item-nya. | ✅ |
| FR-07 | Total porsi komponen suatu mata kuliah harus 100% (tidak boleh tidak seimbang). | ✅ |
| FR-08 | User dapat mengubah bobot, jumlah item, atau kind satu komponen tanpa mengulang setup. | ✅ |
| FR-09 | User bisa mencatat skor untuk item komponen tertentu beserta judulnya. | ✅ |
| FR-10 | Skor dapat ditandai sebagai perkiraan. | |
| FR-11 | Pencatatan skor pada komponen yang slot itemnya penuh ditolak. | ✅ |
| FR-12 | User dapat mengubah atau menghapus skor tercatat berdasarkan ID, atau melihat daftarnya. | ✅ |
| FR-13 | Nama komponen skor tidak bisa satu sama lain dalam course yang sama (no duplicate) | ✅ |
| FR-14 | `progress [CODE]` menampilkan poin terkumpul, bobot tersisa, rata-rata yang dibutuhkan, dan perkiraan peluang sampai target. | ✅ |
| FR-15 | Jika poin yang terkumpul sudah tercapai/melampaui target (rata-rata sisa penilaian ≤ 0), target -> "safe". | |
| FR-16 | Jika rata-rata sisa penilaian > 100 (nilai maks tiap penilaian 100, target menjadi mustahil dicapai walau seluruh sisa penilaian nya sempurna), target -> "impossible". | |
| FR-17 | Mata kuliah tanpa skor → "not enough data". | ✅ |
| FR-18 | `export FILE [--course CODE] [--scores]` mengekspor courses (dan score) ke file CSV. | ✅ |
| FR-19 | `import FILE` mengimpor data courses (dan score) ke db. | ✅ |
| FR-20 | Impor mencetak ringkasan. | ✅ |
| FR-21 | Menjalankan app tanpa argumen menampilkan help. | |
| FR-22 | Setiap perintah dapat diakses melalui --help dengan contoh usage. | |
| FR-23 | Setelah `courses add` membuat mata kuliah, app menawarkan langsung mengisi komponen penilaian. | ✅ |
| FR-24 | Komponen dapat ditandai berbasis presensi (kind = attendance). | ✅ |
| FR-25 | `attend CODE WEEK [--absent]` menandai satu pertemuan hadir/absen. | ✅ |
| FR-26 | Aplikasi otomatis membuat file database beserta schema-nya saat pertama kali dijalankan, tanpa setup manual. | |
| FR-27 | `import FILE` menampilkan preview isi file dan menanyakan konfirmasi | ✅ |
| FR-28 | Menolak impor file saat jawaban prompt: No | ✅ |

## Non-Functional Requirements

| No | Requirement | Status |
|---|---|---|
| NFR-01 | Menjalankan perintah apa pun harus kurang dari 1 detik untuk database berisi 1000 entries. (Performance) | ✅ |
| NFR-02 | User baru dapat menyelesaikan setup min 1 mata kuliah serta komponen & targetnya dalam <5 menit. (Usability) | ✅ |
| NFR-03 | Aplikasi dapat meng-handle dan menolak data dan input yang tidak sesuai. (Security) | ✅ |
| NFR-04 | Kegagalan operasi tidak boleh merusak atau menyimpan data user setengah jadi. (Reliability) | ✅ |
| NFR-05 | Aplikasi dapat dijalankan di windows,mac,linux dengan executable atau Python-supported. (Portability) | |
