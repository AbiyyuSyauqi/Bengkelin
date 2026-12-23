# Bengkelin

Aplikasi desktop untuk mengelola pelanggan, kendaraan, order servis, persediaan, pembayaran dan perawatan bengkel.

## Demo siap dicoba di Windows

1. Klik **Code → Download ZIP** di halaman GitHub, ekstrak folder proyek lalu pastikan Python 3.10 atau lebih baru sudah terpasang.
2. Klik dua kali `demo.bat`. Jika ini pembukaan pertama, launcher menyiapkan lingkungan Python dan memasang dependensi secara otomatis.
3. Bengkelin menggunakan data contoh tersendiri di `data/sample-v2.db`. Database bengkel utama tidak dipakai dalam mode demo.
4. Showroom Avanza terbuka penuh. Klik **Bengkelin** atau **Buka ruang kerja** untuk melihat dashboard dan mencoba fitur aplikasi.

## Kelompok 7

| Anggota | NIM | Jobdesk |
| --- | --- | --- |
| **Abiyyu Syauqi Admaja** | 25032014038 | **Pengembang utama Bengkelin.** Memimpin pengembangan GUI CustomTkinter, navigasi, dashboard dan showroom Avanza 3D. Menangani integrasi AI untuk analisis keluhan serta menghubungkan hasil diagnosis ke formulir order. |
| Fahmi Bima Yudhistira | 25032014011 | Menangani alur order servis, perhitungan biaya, persediaan, pembayaran, struk dan laporan operasional. |
| Ilmanza Nafis Adidarma | 25032014030 | Menangani data master, penyimpanan SQLite, penjadwalan mekanik dan pengujian alur diagnosis manual hingga pembuatan order. |

## Menjalankan

Gunakan Python 3.10 atau lebih baru. Untuk demo berbasis data contoh, buka `demo.bat`. Untuk mulai dengan database utama yang kosong, buka `run.bat`. Kedua launcher menyiapkan lingkungan Python lokal dan memasang dependensi pada pembukaan pertama. Untuk pemasangan manual, jalankan `setup.bat`. Saat membagikan proyek, keluarkan folder `.venv` dari ZIP agar penerima memakai instalasi Python di komputernya sendiri. Dari terminal, jalankan perintah berikut dari folder Bengkelin.

```powershell
python -m pip install -r requirements.txt
python main.py
```

Bengkelin membuka showroom Toyota Avanza 2019 dalam layar penuh. Seret dengan mouse untuk memutar mobil, gulir untuk mengubah zoom, atau klik **Atur ulang** untuk mengembalikan posisi awal. Gunakan **Bengkelin** atau **Buka ruang kerja** untuk masuk ke dashboard. Dari dashboard, **Lihat mobil 3D** membuka layar showroom yang sama.

Showroom menggunakan model OBJ dan material MTL di `assets/avanza/`. Render menggunakan OpenGL 3.3. Jika OpenGL tidak tersedia, showroom menampilkan gambar Avanza dan tombol navigasi tetap tersedia.

## Data bengkel

Database utama dibuat di `data/bengkelin.db` saat pertama kali dibuka. Untuk melihat dashboard yang sudah berisi data, buka `demo.bat`. Perintah tersebut memakai `data/sample-v2.db` dengan riwayat servis, pembayaran dan stok yang bervariasi. Data bengkel utama dan file demo lama `data/sample.db` disimpan terpisah. Untuk membuka database tertentu, gunakan `python main.py --db "lokasi/database.db"`.

## Order dan pengaturan

Di Order servis, gunakan **Status** untuk menyaring daftar dan **Urutkan** untuk memilih waktu, ID order, keanggotaan atau prioritas servis. Pada tingkat Normal atau Tinggi yang sama, order VIP mendapat giliran lebih dulu jika ada mekanik yang sesuai. Order Darurat selalu didahulukan sesuai waktu masuk. Diskon dan jenis keanggotaan dicatat pada order.

Petugas menentukan prioritas secara manual berdasarkan kondisi kendaraan. **Normal** untuk servis rutin atau keluhan ringan, **Tinggi** untuk gangguan fungsi yang perlu diperiksa segera dan **Darurat** untuk bahaya langsung atau kendaraan yang tidak aman. Mengurutkan tabel hanya mengubah tampilan.

Selama statusnya **Antrean**, pilih **Ubah order** untuk memperbaiki prioritas, komponen, jumlah atau catatan. Saat **Mulai**, Bengkelin memeriksa jam kerja, ketersediaan kendaraan, giliran dan mekanik aktif dengan keahlian yang dibutuhkan. Jika mekanik sibuk, gunakan tombol **Lihat** pada pesan untuk membuka order terkait. Klik **Selesaikan** setelah pekerjaan tersebut benar-benar selesai. Kembali ke order yang menunggu dan klik **Mulai**. Pembayaran order sebelumnya dapat menyusul.

Gunakan **Pengaturan** di bagian bawah sidebar untuk memilih tema, mengatur urutan awal daftar order dan mencadangkan database. Preferensi tersimpan pada database yang sedang dibuka.

## Diagnosis

Cari kendaraan berdasarkan plat (boleh tanpa spasi), nama pemilik atau ID pelanggan. Klik baris yang sesuai atau tekan Enter jika hanya ada satu hasil. Pilih kategori dan gejala atau gunakan AI. **Ganti kendaraan** membuka kembali pencarian.

Dari hasil pemeriksaan, klik **Buat order** di kategori yang sesuai. Kendaraan, paket, catatan dan satu unit komponen usulan yang tersedia masuk ke formulir. Untuk keluhan rem misalnya, kampas rem sudah masuk estimasi. Pastikan jenis dan jumlah sesuai pemeriksaan mekanik. Pilih **Perbarui jumlah** untuk mengubah banyaknya unit, **Hapus** untuk menghilangkan usulan atau **+ Tambahkan komponen** untuk menambahkan komponen lain. Jika hanya pemeriksaan, hapus komponen yang tidak dipakai. Stok berkurang saat **Mulai**.

Untuk analisis AI, tulis keluhan di **Ceritakan keluhan** dan klik **Analisis dengan AI**. Bengkelin mengirim teks keluhan dan jenis kendaraan ke layanan AI. Hindari menulis identitas pelanggan di kolom ini. **Hasil pemeriksaan** menjelaskan kaitan gejala, kemungkinan penyebab dan pemeriksaan yang disarankan. Mekanik tetap perlu memastikan penyebabnya. Jika gejala belum sesuai dengan katalog, tanggapan tetap muncul tanpa menawarkan paket servis. Catatan order menggunakan keluhan asli.

### Menyiapkan AI di komputer lain

Di Windows, jalankan `setup.bat` lalu buka PowerShell di folder Bengkelin. Jalankan perintah berikut satu kali untuk menyimpan atau mengganti [kunci AI](https://aistudio.google.com/apikey) milik pengguna.

```powershell
.\.venv\Scripts\python.exe -m services.gemini_classifier
```

Tempel kunci di terminal lalu tekan Enter. Teks kunci disembunyikan. Buka ulang Bengkelin. Aplikasi membaca entri `Bengkelin/Diagnosis` di Windows Credential Manager milik akun Windows tersebut. Kunci tidak ikut disalin bersama folder atau database. Jika variabel lingkungan `GEMINI_API_KEY` terisi, nilainya didahulukan. Pilihan gejala manual tetap tersedia tanpa kunci atau internet.

Jika layanan utama sedang sibuk (HTTP 503), Bengkelin mencoba sekali lagi dengan model ringan lain dari penyedia yang sama. Jika `GEMINI_MODEL` ditentukan secara manual, aplikasi hanya menggunakan model pilihan tersebut.

## Perawatan

Setiap baris menunjukkan satu kategori komponen pada satu kendaraan. Bengkelin menghitung target dari servis terakhir berstatus **Selesai** atau **Lunas** yang mencatat pemakaian komponen tersebut. Ikuti batas yang tercapai lebih dahulu antara kilometer dan tanggal.

Formulir order memperlihatkan perkiraan target. Target baru berlaku ketika petugas menekan **Selesaikan** pada order yang mencatat pemakaian komponen kategori OLI, FILTER atau REM. Nama paket saja tidak mengubah jadwal. **Perbarui kilometer** mengubah odometer, sisa jarak dan status sesuai kondisi terbaru. Pembayaran tidak menggeser jadwal. Klik satu baris di **Perawatan** untuk melihat order acuan, kilometer awal dan perhitungan targetnya.

Untuk mobil yang memakai kampas rem pada 30.000 km, target berikutnya 50.000 km atau 365 hari setelah servis selesai. Jika kilometer terkini diperbarui menjadi 42.000 km, target tetap 50.000 km dan sisa jaraknya 8.000 km.

Contohnya, oli mobil diganti pada 20.000 km dengan interval 10.000 km atau 180 hari. **Target km** menjadi 30.000 km. **Target tanggal** jatuh 180 hari setelah penggantian. Jika odometer menunjukkan 29.500 km, **Sisa km** adalah 500 km. Jika sudah 30.380 km, nilai −380 berarti target terlewati 380 km.

| Status | Arti |
| --- | --- |
| Jatuh tempo | Kilometer atau tanggal sudah mencapai atau melewati target. |
| Mendekati | Kedua target belum tercapai dan tersisa paling banyak 14 hari atau 10% dari interval kilometer. |
| Belum jatuh tempo | Sisa waktu lebih dari 14 hari dan sisa jarak lebih dari 10% dari interval kilometer. |
| Data belum cukup | Belum ada riwayat servis yang memenuhi syarat untuk komponen tersebut. |

Kolom **Alasan** menunjukkan pemicu status. Gunakan **Perbarui kilometer** setelah memilih kendaraan agar perhitungan mengikuti odometer terbaru. Interval aplikasi merupakan perkiraan. Sesuaikan jadwal dengan buku perawatan kendaraan.

## Pengujian

```powershell
python -m unittest discover -v
$env:BENGKELIN_GUI_TEST = "1"
python -m unittest discover -v
```
