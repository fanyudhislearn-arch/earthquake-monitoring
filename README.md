# Global Earthquake Monitoring

Dashboard ini membantu mahasiswa mempelajari persebaran gempa global, membandingkan magnitudo dan kedalaman, serta menjelaskan perbedaan antara riwayat kejadian dan hasil satu batch. Sumbernya adalah [katalog gempa USGS](https://earthquake.usgs.gov/earthquakes/search/). Lihat juga [dokumentasi layanan data USGS](https://earthquake.usgs.gov/fdsnws/event/1/).

## Arsitektur

```mermaid
flowchart TD
    U[Katalog USGS] --> C[Google Colab • dijalankan sesuai kebutuhan]
    C --> P[PySpark • pembersihan, kategorisasi dan agregasi]
    P --> N[Neon PostgreSQL • satu transaksi]
    N --> E[earthquakes_clean • riwayat UPSERT]
    N --> M[earthquakes_summary • batch terakhir]
    N --> D[earthquakes_depth_summary • batch terakhir]
    E --> S[Streamlit • SELECT]
    M --> S
    D --> S
    S --> F[Filter pandas]
    F --> V[KPI, Plotly, detail dan CSV]
    S --> T[Dua tab ringkasan asli]
```

Pipeline Colab berjalan terpisah. Tombol **Refresh Data** menghapus cache kueri dan membaca ulang Neon tanpa memicu PySpark. Streamlit menyimpan engine SQLAlchemy sebagai resource dan hasil baca per cakupan selama 60 detik. Ketiga kueri berjalan dalam transaksi hanya-baca dengan isolasi REPEATABLE READ agar melihat versi data yang sama. Status koneksi merujuk pada pembacaan terakhir yang berhasil, termasuk ketika hasil berasal dari cache.

## Struktur proyek

| Berkas | Fungsi |
|---|---|
| `app.py` | Titik masuk Streamlit, urutan tampilan dan penanganan kegagalan baca |
| `src/earthquake_monitoring/__init__.py` | Penanda paket Python |
| `src/earthquake_monitoring/database.py` | Streamlit Secrets, SQLAlchemy, psycopg2, SELECT, cache dan normalisasi UTC |
| `src/earthquake_monitoring/filters.py` | Filter pandas, pilihan kategori, warna dan reset |
| `src/earthquake_monitoring/charts.py` | Peta dan tiga grafik Plotly |
| `src/earthquake_monitoring/components.py` | Header, KPI, tabel dan unduhan CSV |
| `.streamlit/config.toml` | Tema terang dan pengaturan tampilan kesalahan |
| `.streamlit/secrets.toml.example` | Contoh konfigurasi tanpa kredensial asli |
| `.gitignore` | Mengecualikan secrets, lingkungan lokal dan cache |
| `.python-version`, `pyproject.toml`, `uv.lock` | Versi Python, metadata paket dan versi dependensi terkunci |
| `tests/test_dashboard.py` | Pengujian terisolasi dengan unittest dan Streamlit AppTest |

## Struktur Neon PostgreSQL

Semua tabel berada di schema `public`. Aplikasi hanya memilih kolom yang diperlukan.

- **earthquakes_clean** memiliki kunci utama `id` (TEXT). Kolom DOUBLE PRECISION mencakup `magnitude`, `longitude`, `latitude`, `depth_km`. Kolom TEXT lainnya meliputi `place`, `magnitude_type`, `alert`, `event_type`, `magnitude_category`, `depth_category`. Kolom `tsunami` dan `significance` bertipe INTEGER. Kolom `event_time` dan `updated_at` bertipe TIMESTAMPTZ.
- **earthquakes_summary** memakai `magnitude_category` (TEXT) sebagai kunci utama, dengan `total_events` (BIGINT), `average_magnitude`, `maximum_magnitude`, `average_depth_km` (DOUBLE PRECISION) dan `generated_at` (TIMESTAMPTZ).
- **earthquakes_depth_summary** memakai `depth_category` (TEXT) sebagai kunci utama, dengan `total_events` (BIGINT), `average_magnitude` (DOUBLE PRECISION) dan `generated_at` (TIMESTAMPTZ).

**Latest Batch** memilih baris dengan `updated_at = (SELECT MAX(generated_at) FROM public.earthquakes_summary)`. Karena pipeline memakai NOW() dalam satu transaksi, waktu tersebut sama untuk seluruh batch. Jika ringkasan magnitudo kosong, cakupan ini juga kosong. **All History** mengambil semua baris riwayat sebelum filter. UPSERT menyimpan versi terbaru tiap ID. Waktu pembaruan batch berbeda dari waktu terjadinya gempa terbaru dalam cakupan. Semua waktu menggunakan UTC.

## Menjalankan secara lokal

Pasang [uv](https://docs.astral.sh/uv/getting-started/installation/) dan jalankan dari direktori utama proyek dengan Python 3.12.

```bash
uv sync --locked
cp -n .streamlit/secrets.toml.example .streamlit/secrets.toml
```

Buka `.streamlit/secrets.toml` secara lokal. Ganti nilai contoh `NEON_DATABASE_URL` dengan URL Neon lengkap dalam tanda kutip. Pertahankan seluruh parameter SSL. Gunakan akun yang hanya memiliki hak baca atas ketiga tabel. Jangan membagikan file atau mencetak isinya. Driver SQLAlchemy diatur otomatis ke `postgresql+psycopg2` dengan batas waktu koneksi 10 detik.

```bash
uv run streamlit run app.py
```

Buka [localhost:8501](http://localhost:8501). Mulai ulang server setelah mengubah secrets. Jika pembacaan gagal, periksa konfigurasi, jaringan, nama tabel dan izin SELECT. Aplikasi tidak mengganti data yang gagal dibaca dengan contoh.

## Alur demonstrasi praktikum

1. Pilih **Latest Batch**. Periksa waktu pembaruan dan waktu kejadian terbaru. Bandingkan dengan **All History**. Kedua tab ringkasan selalu menampilkan agregasi PySpark batch terakhir sebelum filter.
2. Gunakan slider minimum 0–10 dengan langkah 0,5. Kategori PySpark adalah Minor di bawah 3, Light mulai 3 hingga kurang dari 4, Moderate mulai 4 hingga kurang dari 5, serta Strong mulai 5. Nilai negatif atau magnitudo kosong tidak lolos batas awal 0. Pencarian lokasi bersifat literal tanpa membedakan kapital. Pilihan kategori kosong menghasilkan nol baris.
3. Empat KPI mengikuti filter. **Tsunami Flag** menghitung baris dengan `tsunami = 1`. Nilai ini tidak memastikan kejadian tsunami atau peringatan resmi.
4. Geser dan perbesar peta. Ukuran titik mewakili magnitudo dan warnanya mengikuti kategori pada grafik batang. Arahkan kursor untuk membaca detail. Peta dasar CARTO memerlukan internet tanpa kunci API. Koordinat yang tidak valid tidak digambar.
5. **Tugas individu – Depth Distribution.** Diagram donat menghitung frekuensi kategori kedalaman hasil PySpark dari baris terfilter. Shallow di bawah 70 km, Intermediate 70–300 km, Deep di atas 300 km dan Unknown untuk data yang tidak tersedia. Sorot segmen untuk melihat jumlah dan persentase. Bandingkan dengan **Depth Summary** untuk melihat jumlah dan rata-rata magnitudo batch awal. Scatter plot hanya memakai baris dengan pengukuran kedalaman.
6. Buka **Earthquake Records** untuk melihat urutan terbaru dan mengunduh CSV. Klik **Reset Filters** untuk kembali ke cakupan dan pilihan awal.

## Pengujian

```bash
uv lock --check
uv pip check
uv run python -m unittest discover -s tests -v
```

Pengujian menggunakan data sintetis di modul tes tanpa akses Neon. Untuk memeriksa integrasi setelah konfigurasi, segarkan data, periksa kedua cakupan dan cocokkan baris CSV dengan tabel detail. Saat membandingkan total dengan ringkasan batch, perhitungkan batas minimum magnitudo dan kategori yang dipilih.

## Deployment manual ke Streamlit Community Cloud

1. Setelah meninjau perubahan, pastikan Git mengabaikan secrets dengan `git check-ignore .streamlit/secrets.toml`. Siapkan repositori GitHub berisi kode, `pyproject.toml` dan `uv.lock`. Jangan unggah secrets atau lingkungan virtual.
2. Di [Community Cloud](https://share.streamlit.io/), buat aplikasi dari repositori GitHub. Pilih repositori, branch dan `app.py` di direktori utama.
3. Di **Advanced settings**, pilih Python 3.12 dan masukkan konfigurasi TOML asli pada kolom **Secrets**. Sesuaikan akses aplikasi dengan izin distribusi data, termasuk akses unduhan CSV.
4. Pilih **Deploy** setelah konfigurasi diperiksa. Verifikasi status pembacaan, waktu batch, filter, peta dan unduhan.

Rujukan resmi Streamlit mencakup [pengelolaan dependensi](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) dan [langkah deployment](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy).
