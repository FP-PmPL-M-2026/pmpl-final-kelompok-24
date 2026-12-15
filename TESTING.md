# Testing – Attendance Feature

## 1. Tujuan Pengujian

Pengujian dilakukan untuk memastikan fitur Attendance pada aplikasi PerfectGrade dapat mencatat kehadiran, mencatat ketidakhadiran, memperbarui data presensi, dan menampilkan rekap presensi pada menu Progress.

## 2. Lingkungan Pengujian

- Aplikasi: PerfectGrade
- Branch: `attendance-feature`
- Database pengujian: `attendance-test.db`
- Kode mata kuliah: `TEST`
- Nama mata kuliah: Mata Kuliah Uji
- Jumlah pertemuan: 16
- Bobot presensi: 5%

## 3. Hasil Pengujian

| No. | Skenario Pengujian | Hasil Aktual | Status |
|---|---|---|---|
| 1 | Mencatat presensi Hadir pada pertemuan 1 | Added presensi P1: Hadir | Berhasil |
| 2 | Mencatat presensi Absen pada pertemuan 2 | Added presensi P2: Absen | Berhasil |
| 3 | Mengubah presensi pertemuan 1 dari Hadir menjadi Absen | Updated presensi P1: Absen | Berhasil |
| 4 | Mencatat presensi pada pertemuan ke-17 | Sistem menolak karena batas maksimal adalah 16 | Berhasil |
| 5 | Melihat rekap presensi melalui Progress | Menampilkan 0/16 hadir (2 absen) | Berhasil |

## 4. Kesimpulan

Berdasarkan pengujian yang telah dilakukan, fitur Attendance berhasil menjalankan seluruh skenario pengujian manual. Sistem dapat menyimpan status kehadiran, memperbarui presensi yang sudah tercatat, membatasi nomor pertemuan, serta menampilkan rekap presensi pada menu Progress.
