# Use Case

```mermaid
flowchart LR
    Mahasiswa(["Mahasiswa"])

    subgraph Sistem ["CLI Grade Tracker (grades)"]
        UC1(["1. Menambahkan mata kuliah & target"])
        UC2(["2. Melihat daftar mata kuliah"])
        UC3(["3. Mengubah mata kuliah"])
        UC4(["4. Menghapus mata kuliah"])
        UC5(["5. Mengatur komponen penilaian & presensi"])
        UC6(["6. Mencatat skor / presensi"])
        UC7(["7. Mengelola skor tercatat"])
        UC8(["8. Melihat progres & peluang target"])
        UC9(["9. Mengekspor data ke CSV"])
        UC10(["10. Mengimpor data dari CSV"])
        UC11(["11. Melihat bantuan"])
    end

    Mahasiswa --> UC1
    Mahasiswa --> UC2
    Mahasiswa --> UC3
    Mahasiswa --> UC4
    Mahasiswa --> UC5
    Mahasiswa --> UC6
    Mahasiswa --> UC7
    Mahasiswa --> UC8
    Mahasiswa --> UC9
    Mahasiswa --> UC10
    Mahasiswa --> UC11

    UC1 -.->|extend| UC5
    UC6 -.->|include| UC5
```

## Daftar Use Case

| ID | Use Case | Actor | Related FR |
|---|---|---|---|
| UC-01 | Menambahkan mata kuliah dengan kode unik, nama, dan target nilai 0–100; tanpa opsi berarti interaktif | Mahasiswa | FR-01, FR-02 |
| UC-02 | Melihat daftar semua mata kuliah beserta target dan ringkasan komponennya | Mahasiswa | FR-03 |
| UC-03 | Mengubah nama dan/atau target mata kuliah | Mahasiswa | FR-04 |
| UC-04 | Menghapus mata kuliah beserta seluruh komponen dan skornya (dengan konfirmasi) | Mahasiswa | FR-05 |
| UC-05 | Mengatur komponen penilaian mata kuliah: nama, bobot (persen), jumlah item; total bobot harus 100% | Mahasiswa | FR-06, FR-07, FR-08 |
| UC-06 | Mencatat skor untuk item komponen tertentu beserta judulnya (nilai asli atau perkiraan); slot penuh dan duplikat ditolak | Mahasiswa | FR-09, FR-10, FR-11, FR-13 |
| UC-07 | Mengubah, menghapus, atau melihat skor tercatat berdasarkan ID | Mahasiswa | FR-12 |
| UC-08 | Melihat progres mata kuliah: poin terkumpul, bobot tersisa, rata-rata yang dibutuhkan, dan status target (safe / impossible / not enough data) | Mahasiswa | FR-14, FR-15, FR-16, FR-17 |
| UC-09 | Mengekspor mata kuliah (dan skor) ke file CSV, bisa difilter per mata kuliah | Mahasiswa | FR-18 |
| UC-10 | Mengimpor data courses dan scores dari CSV beserta ringkasan hasil impor | Mahasiswa | FR-19, FR-20 |
| UC-11 | Melihat bantuan: app tanpa argumen menampilkan help, setiap perintah punya --help | Mahasiswa | FR-21, FR-22 |
| UC-12 | Mengisi komponen penilaian langsung setelah menambahkan mata kuliah (ditawarkan oleh app) | Mahasiswa | FR-23 |
| UC-13 | Menandai komponen sebagai berbasis presensi dan mencatat kehadiran per pertemuan (hadir/absen) | Mahasiswa | FR-24, FR-25 |