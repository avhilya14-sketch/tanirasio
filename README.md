# TaniRasio — Website Pencatatan Keuangan Usaha Tani

Project Flask + MySQL yang disiapkan untuk dijalankan melalui Visual Studio Code.

## Fitur yang tersedia
- Daftar akun dan login menggunakan email/nomor HP; password disimpan dalam bentuk hash.
- Dashboard berisi total modal, pendapatan kotor, laba bersih, transaksi terbaru, dan komposisi biaya.
- Tambah dan hapus catatan pengeluaran.
- Tambah dan hapus hasil panen; pendapatan kotor dihitung dari jumlah panen (kg) × harga per kg.
- Filter laporan berdasarkan bulan dan unduh riwayat sebagai CSV.
- Lihat dan ubah profil petani serta ubah password.
- Validasi nilai positif dan pembatasan data berdasarkan akun petani yang sedang login.

## Struktur database
Menggunakan lima tabel sesuai rancangan TaniRasio:
`USER`, `PETANI`, `PENGELUARAN`, `PANEN`, `RINGKASAN_KEUANGAN`.

## Instalasi Windows 11
1. Install Python 3 dan MySQL Server + MySQL Workbench.
2. Ekstrak ZIP ini, lalu buka folder `TaniRasio_APlus` di VS Code.
3. Di MySQL Workbench, buka dan jalankan `database/tanirasio.sql`.
4. Salin `.env.example`, ubah nama salinannya menjadi `.env`, lalu isi `DB_PASSWORD` dengan password MySQL milikmu.
5. Buka Terminal di VS Code dan jalankan:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   python app.py
   ```
6. Buka `http://127.0.0.1:5000` di browser, lalu buat akun petani.

Jika PowerShell menolak aktivasi environment, jalankan terminal Command Prompt di VS Code lalu gunakan:
`.venv\Scripts\activate.bat`

## Catatan
- Server Flask berjalan lokal untuk pengembangan dan demonstrasi; terminal harus tetap terbuka selama website digunakan.
- File `.env` jangan dibagikan atau diunggah ke repositori publik.
- Laporan CSV dapat dibuka menggunakan Excel.
- Sebelum presentasi, uji semua alur dengan akun contoh dan data contoh yang tidak sensitif.
- Perhitungan laba pada aplikasi merupakan pendapatan panen dikurangi pengeluaran yang tercatat pada bulan yang sama, sesuai konsep ringkasan bulanan pada rancangan.
