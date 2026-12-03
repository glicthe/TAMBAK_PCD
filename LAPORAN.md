# LAPORAN PENELITIAN (REVISI FASE 1.5)

# Pengaruh Preprocessing (Penghilangan Noise, Peningkatan Kontras, dan Sharpening) terhadap Deteksi dan Penghitungan Petak Tambak Garam pada Citra Satelit (Studi Kasus: Madura)

---

## BAB I: PENDAHULUAN

### 1.1 Latar Belakang

Madura merupakan salah satu sentra produksi garam terbesar di Indonesia. Kabupaten Pamekasan, khususnya Kecamatan Galis dan Kecamatan Pademawu, memiliki hamparan tambak garam yang luas dan menjadi tumpuan ekonomi masyarakat pesisir. Pemantauan kondisi tambak garam—termasuk inventarisasi dan penghitungan jumlah petak—masih banyak bergantung pada survei lapangan yang membutuhkan waktu, tenaga, dan biaya besar.

Pemanfaatan citra penginderaan jauh beresolusi tinggi membuka peluang untuk memantau tambak garam secara lebih efisien. Sejumlah penelitian terdahulu telah mengkaji pemanfaatan citra satelit untuk tambak garam di Madura. Purnama dkk. (2018) menggunakan citra radar ALOS PALSAR untuk menganalisis tambak garam di Sampang yang unggul terhadap tutupan awan, tetapi memiliki keterbatasan resolusi spasial untuk mendeteksi petak individual. Mu'tamar dkk. (2021) memanfaatkan citra Landsat 8 untuk mengestimasi luas tambak kristalisasi dan memprediksi produksi garam di Sampang (mencapai akurasi peta 67,5% dan recall 60,6%), serta mencatat perbedaan struktur spasial antara tambak rakyat yang berpola tidak teratur dan tambak korporasi yang teratur. Sementara itu, Muharram dan Khakhim (2015) menunjukkan bahwa citra optis beresolusi tinggi *WorldView-1* mampu memetakan meja kristal tambak garam di Sampang dengan akurasi pengukuran 96,3% dan akurasi interpretasi 95,6%.

Meskipun citra optis resolusi tinggi mampu menampakkan batas pematang antar petak, citra yang diambil lintas tanggal tetap rentan terhadap variasi kondisi atmosfer (seperti kabut tipis), perbedaan kontras, serta *noise* permukaan air dan kristal garam. Preprocessing citra berupa penghilangan *noise*, peningkatan kontras, dan penajaman (*sharpening*) berpotensi memengaruhi kinerja deteksi tepi pematang. Namun, belum ada kajian yang mengevaluasi secara sistematis pengaruh alur preprocessing serta kecocokan parameter penghitung terhadap akurasi penghitungan petak tambak garam pada berbagai kondisi kontras di Indonesia.

### 1.2 Rumusan Masalah

1. Bagaimana karakteristik lebar pematang aktual pada citra tambak garam dan bagaimana pengaruh variasi filter *denoising* terhadap sinyal tepi pematang?
2. Alur preprocessing dan varian filter mana yang paling meningkatkan akurasi penghitungan petak tambak garam (diukur dengan **MAPE** sebagai metrik utama, didukung MAE dan Bias) pada evaluasi lintas tanggal bebas kebocoran spasial, baik ketika parameter penghitung dikunci pada citra mentah (*Locked-on-A*) maupun ketika disetel ulang per alur (*Per-Flow Tuning*)?

### 1.3 Tujuan Penelitian

1. Mengukur distribusi lebar pematang aktual (FWHM dalam piksel) dan retensi profil intensitas 1D lintas filter *denoising*.
2. Mengevaluasi enam alur preprocessing (`A`: tanpa preprocessing, `B`: filter *denoising*, `C`: filter + CLAHE, `D`: filter + CLAHE + Unsharp Masking, `E`: filter + Histogram Equalization, dan `F`: filter + CLAHE + Laplacian Sharpening) dengan enam varian filter (*Median 5×5*, *Median 3×3*, *Bilateral s75*, *Bilateral s25*, *Gaussian 5×5*, dan *Gaussian 3×3*).
3. Membandingkan pengaruh skema penyetelan parameter penghitung (*Locked-on-A* vs *Per-Flow Tuning*) terhadap akurasi penghitungan petak dengan **MAPE** sebagai patokan peringkat utama serta **MAE** dan **Bias** sebagai metrik pendukung.

### 1.4 Batasan Penelitian

1. Penelitian ini berfokus pada pengaruh preprocessing dan desain evaluasi parameter terhadap penghitung klasik (deteksi tepi Kirsch + komponen terhubung), bukan pengembangan arsitektur segmentasi *deep learning*.
2. Lokasi penelitian terbatas pada dua kecamatan di Kabupaten Pamekasan: Galis dan Pademawu.
3. Citra berasal dari satu penyedia (Google Earth Pro) pada tiga tanggal akuisisi (`3 Mei 2020`, `22 Agustus 2022`, dan `8 Mei 2023`).
4. Dataset terdiri dari 26 tile berukuran `512×512` piksel. Untuk menghilangkan kebocoran spasial (*data leakage*), pembagian data dilakukan berbasis tanggal: `22 Agustus 2022` (8 tile) untuk *tuning* dan dua tanggal lainnya (18 tile) untuk pengujian (*test*).
5. Ketinggian pandang (*eye altitude*) berbeda antar lokasi (~800 m untuk Pademawu dan ~2600 m untuk Galis), sehingga skala spasial dan kerapatan petak berbeda jauh dan penyetelan parameter dilakukan terpisah per lokasi.
6. Definisi "petak" mengacu pada aturan tetap di `DefinisiSatuPetak.md`, namun hitungan manual masih berasal dari satu anotator dan satu kali pencatatan akhir.

---

## BAB II: TINJAUAN PUSTAKA

### 2.1 Tambak Garam

Tambak garam adalah lahan buatan di wilayah pesisir yang dimanfaatkan untuk memproduksi garam melalui penguapan air laut secara bertahap (peminihan hingga meja kristalisasi). Secara fisik, tambak garam tersusun atas petak-petak yang dibatasi oleh pematang (tanggul kecil dari tanah maupun pembatas geomembran). Pada citra optis beresolusi tinggi, pematang umumnya tampak sebagai garis terang sempit yang memisahkan hamparan air atau kristal yang lebih gelap atau bertekstur di dalam setiap petak.

### 2.2 Penginderaan Jauh untuk Tambak Garam

Purnama dkk. (2018) memanfaatkan citra radar ALOS PALSAR untuk menganalisis tambak garam di Sampang, Madura. Meskipun radar bebas dari gangguan awan, resolusi spasialnya belum memadai untuk memisahkan petak-petak berukuran kecil secara individual. Mu'tamar dkk. (2021) menggunakan citra multispektral Landsat 8 untuk mengestimasi luas tambak kristalisasi dan produksi garam di Sampang dengan akurasi peta 67,5% dan *recall* 60,6%. Studi tersebut juga mengungkapkan karakteristik penting struktur tambak di Madura: tambak rakyat cenderung memiliki pola petak yang tidak teratur dan ukuran bervariasi, sedangkan tambak korporasi berpola lebih seragam dan teratur—kondisi yang secara langsung memengaruhi konsistensi deteksi batas petak.

Untuk pemetaan tingkat petak, citra beresolusi spasial tinggi jauh lebih memadai. Muharram dan Khakhim (2015) memanfaatkan citra *WorldView-1* (pankromatik resolusi tinggi) untuk memetakan meja kristal garam di Sampang dan memperoleh akurasi pengukuran 96,3% serta akurasi interpretasi 95,6%. Hal ini menegaskan bahwa pada citra resolusi tinggi, batas pematang individual dapat diamati, sehingga kualitas visual dan keterpisahan tepi pada citra menjadi faktor kunci keberhasilan penghitungan petak otomatis.

### 2.3 Preprocessing Citra Digital

#### 2.3.1 Penghilangan Noise (Denoising)

- **Filter Median** mengganti nilai setiap piksel dengan median dari piksel dalam jendela ketetanggaan. Filter ini sangat efektif meredam *noise salt-and-pepper* tanpa mengaburkan tepi tajam sekuat filter linier (Gonzalez & Woods, 2018), namun ukuran kernel yang terlalu besar (misalnya `5×5`) berisiko menghapus struktur garis tipis selebar 1–3 piksel.
- **Filter Gaussian** melakukan konvolusi dengan bobot distribusi Gaussian simetris. Filter ini meredam *noise* Gaussian secara halus dan seragam, tetapi cenderung melemahkan puncak intensitas tepi tipis jika ukuran kernel terlalu besar.
- **Filter Bilateral** menggabungkan kedekatan spasial (`sigmaSpace`) dan kemiripan intensitas (`sigmaColor`) secara non-linier sehingga menjaga tepi berkontras tinggi sembari menghaluskan area datar. Namun, apabila `sigmaColor` terlalu besar (misalnya `75`), pematang tipis yang selisih intensitasnya moderat terhadap permukaan air diperlakukan sebagai area homogen dan ikut terhapus.

#### 2.3.2 Peningkatan Kontras

- **Histogram Equalization (HE)** meratakan distribusi intensitas secara global pada seluruh rentang dinamik. Meskipun efektif meningkatkan kontras pada citra redup, HE global dapat memangkas detail pada wilayah sangat terang atau sangat gelap serta memperbesar perbedaan pencahayaan lokal.
- **CLAHE (Contrast Limited Adaptive Histogram Equalization)** membagi citra ke dalam blok-blok kecil (*tile grid*) lalu menerapkan pemerataan histogram lokal dengan batas pemotongan (*clip limit*) untuk mencegah amplifikasi *noise* berlebihan (Gonzalez & Woods, 2018). Pada penelitian ini, HE dan CLAHE diterapkan hanya pada kanal *lightness* ($L$) di ruang warna CIELAB agar informasi warna asli tidak terdistorsi.

#### 2.3.3 Sharpening

- **Unsharp Masking** mempertajam tepi dengan menambahkan komponen frekuensi tinggi yang diperoleh dari selisih citra asli dan citra yang dikaburkan (`hasil = citra + amount * (citra - blur(citra))`).
- **Laplacian Sharpening** menggunakan operator turunan kedua (Laplacian) untuk menonjolkan perubahan intensitas cepat (`hasil = citra - amount * Laplacian(citra)`). Laplacian sangat responsif terhadap batas pematang sempit, namun sensitif terhadap *noise* dan dapat memunculkan artefak cincin (*halo*) pada transisi intensitas atau citra berkabut.

### 2.4 Deteksi Tepi (Canny vs. Kirsch)

**Operator Canny** mendeteksi tepi melalui gradien intensitas dengan dua ambang batas (*hysteresis thresholding*). Apabila ambang ditetapkan tetap secara global, Canny sangat rentan gagal mendeteksi tepi pada citra berkabut dengan varians gradien rendah.

**Operator Kirsch** menghitung respons maksimum dari delapan kernel konvolusi arah `3×3` (0° hingga 315° dengan selang 45°), sehingga sensitif terhadap pematang pada berbagai orientasi. Dengan normalisasi persentil ke-99,5 per tile dan pengambangan adaptif berbasis Otsu yang diskalakan (`thr_scale`), operator Kirsch lebih adaptif terhadap perubahan kontras antar tanggal akuisisi.

### 2.5 Metrik Evaluasi

Penelitian ini menetapkan **Mean Absolute Percentage Error (MAPE)** sebagai **patokan peringkat utama** karena jumlah petak per tile antara Pademawu (rata-rata ~115 petak) dan Galis (rata-rata ~325 petak) berbeda sekitar tiga kali lipat akibat perbedaan ketinggian pandang. **Mean Absolute Error (MAE)** dan **Bias** tetap dilaporkan pada setiap evaluasi untuk melihat skala kesalahan absolut serta arah kesalahan (positif = *overcounting*, negatif = *undercounting*).

$$\text{MAPE} = \frac{1}{n} \sum_{i=1}^{n} \frac{|pred_i - truth_i|}{truth_i} \times 100\%$$

$$\text{MAE} = \frac{1}{n} \sum_{i=1}^{n} |pred_i - truth_i|, \qquad \text{Bias} = \frac{1}{n} \sum_{i=1}^{n} (pred_i - truth_i)$$

Untuk eksperimen kualitas *denoising* terhadap *noise* buatan, digunakan **PSNR (Peak Signal-to-Noise Ratio)** dan **SSIM (Structural Similarity Index)** pada 6 tile acuan terbersih.

---

## BAB III: METODE PENELITIAN

### 3.1 Data Penelitian dan Pembersihan Metadata

Data berasal dari tangkapan Google Earth Pro pada dua lokasi tambak garam di Kabupaten Pamekasan, Madura:

| Parameter | Pademawu | Galis |
|---|---|---|
| Koordinat pusat | 7°12'41.57"S 113°33'10.96"E | 7°11'52.12"S 113°33'01.75"E |
| Ketinggian pandang | ~800 m | ~2600 m |
| Jumlah tile (`512×512` px) | 12 | 14 |
| Tanggal akuisisi | 3 Mei 2020, 22 Ags 2022, 8 Mei 2023 | 3 Mei 2020, 22 Ags 2022, 8 Mei 2023 |

Audit tahap awal menemukan bahwa `log_tile_tambak_fixed.csv` memiliki residu ekspor spreadsheet serta pembagian `tuning`/`test` acak di dalam tanggal yang sama. Karena citra penuh di kedua lokasi hanya berukuran ~800–1064 piksel, pemotongan beberapa tile `512×512` dari citra tanggal yang sama menimbulkan tumpang tindih spasial (*data leakage*). Pada Fase 1.5, file dibersihkan menjadi `log_tile_tambak_clean.csv` (tepat 27 baris termasuk header, 7 kolom) dengan skema **split berbasis tanggal (0% kebocoran spasial)**:

| Tanggal Citra | Peran Split | Pademawu | Galis | Total | Karakteristik Kontras (Std Grayscale Rata-rata) |
|---|---|---|---|---|---|
| **22 Agustus 2022** | **`tuning`** | 4 tile | 4 tile | **8 tile (30,8%)** | Normal–tinggi (45,4 di Pademawu; 53,1 di Galis) |
| **3 Mei 2020** | **`test`** | 4 tile | 6 tile | **10 tile (38,5%)** | Rendah / berkabut (12,5 di Pademawu; 11,5 di Galis) |
| **8 Mei 2023** | **`test`** | 4 tile | 4 tile | **8 tile (30,8%)** | Tinggi / tajam (48,9 di Pademawu; 48,1 di Galis) |

Pemilihan `22 Agustus 2022` sebagai *tuning* memberikan jumlah tile seimbang di kedua lokasi sekaligus menguji generalisasi temporal secara ketat terhadap dua kondisi ekstrem sekaligus: citra berkabut (`3 Mei 2020`) dan citra sangat tajam (`8 Mei 2023`).

### 3.2 Definisi Petak dan Ground Truth

Satu petak didefinisikan sebagai satu hamparan tertutup (berisi air, kristal garam, atau kosong) yang seluruh sisinya dibatasi pematang yang terlihat jelas pada citra (`DefinisiSatuPetak.md`). Kasus tepi tile, petak tertutup vegetasi, sekat kecil, bayangan, serta ambang luas minimum diatur seragam untuk seluruh penghitungan manual.

### 3.3 Pengukuran Kuantitatif Lebar Pematang (FWHM)

Untuk menguji klaim tentang ketipisan pematang secara objektif (tidak lagi berupa asumsi visual), dibangun skrip `Preprocessing/measure_pematang.py`. Pada setiap tile (`26` tile), dilakukan pemindaian baris dan kolom setiap `20` piksel untuk mendeteksi puncak intensitas pematang (`scipy.signal.find_peaks` dengan *prominence* minimal $\max(8.0,\ 0.35 \times \sigma_{\text{gray}})$ dan jarak antar puncak minimal `5` px), lalu diukur lebar penuh pada setengah maksimum (*Full Width at Half Maximum*, FWHM, pada rentang `1.0–15.0` px) menggunakan `peak_widths(..., rel_height=0.5)`. Selain tabel statistik per tile (`analisis_pematang/pematang_widths_summary.csv`), dibuat pula grafik profil intensitas 1D dan *zoom* 3× untuk membandingkan retensi sinyal pematang di antara filter berat dan filter ringan.

### 3.4 Alur Preprocessing dan Varian Filter

Enam alur preprocessing yang dibandingkan adalah:

| Alur | Tahapan |
|---|---|
| **A** | Tanpa preprocessing (*baseline* citra mentah) |
| **B** | Filter *denoising* saja |
| **C** | Filter *denoising* + CLAHE (`clipLimit=2.0`, `tileGridSize=8×8` pada kanal $L$) |
| **D** | Filter *denoising* + CLAHE + Unsharp Masking (`sigma=1.0`, `amount=1.0`) |
| **E** | Filter *denoising* + Histogram Equalization (pada kanal $L$) |
| **F** | Filter *denoising* + CLAHE + Laplacian Sharpening (`amount=0.5`) |

Pada Fase 1.5, `Preprocessing/config.py` dan `Preprocessing/run_preprocessing.py` diperluas dengan argumen CLI override parameter sehingga seluruh eksperimen mencakup **enam varian filter** (menggabungkan filter awal yang agresif, filter ringan yang menjaga pematang tipis, dan filter Gaussian yang belum teruji sebelumnya):

1. **Median 5×5** (`median_k=5`, folder `out/`)
2. **Median 3×3** (`median_k=3`, filter ringan, folder `out_v3_median3/`)
3. **Bilateral s75** (`d=9, sigmaColor=75, sigmaSpace=75`, folder `out_bilateral/`)
4. **Bilateral s25** (`d=9, sigmaColor=25, sigmaSpace=25`, filter ringan, folder `out_v3_bilateral25/`)
5. **Gaussian 5×5** (`gauss_k=5, sigma=0`, folder `out_v3_gaussian5/`)
6. **Gaussian 3×3** (`gauss_k=3, sigma=0`, filter ringan, folder `out_v3_gaussian3/`)

### 3.5 Metode Penghitungan dan Desain Dua Skenario Evaluasi

Penghitungan petak menggunakan operator **Kirsch** (versi 2; setelah penghitung versi 1 Canny diarsipkan karena menghasilkan prediksi `0` pada citra berkabut `3 Mei 2020`). Tahapannya pada `Preprocessing/count_petak.py`: konversi ke grayscale $\rightarrow$ magnitudo maksimum 8 kernel Kirsch $\rightarrow$ normalisasi persentil ke-99,5 $\rightarrow$ pengambangan `Otsu × thr_scale` $\rightarrow$ penghapusan bintik tepi `< speck_area` $\rightarrow$ dilasi opsional (`dilate_k`) $\rightarrow$ inversi mask $\rightarrow$ *morphological opening* (`3×3`) $\rightarrow$ *connected components* (konektivitas 4) yang disaring pada rentang `[min_area, 100000]`.

Pada Fase 1.5, ruang pencarian parameter `GRID_KIRSCH` diperluas dari `90` kombinasi menjadi **`252` kombinasi** agar parameter optimal tidak langsung terjepit di batas sempit grid lama:
- `thr_scale`: `[0.5, 0.65, 0.8, 1.0, 1.2, 1.35, 1.5]` (sebelumnya hanya `0.8–1.2`)
- `speck_area`: `[0, 10, 30]`
- `dilate_k`: `[1, 3]`
- `min_area`: `[5, 10, 20, 50, 100, 200]` (sebelumnya `20–500`)

Selanjutnya dijalankan **dua skenario eksperimen paralel** pada set `test` (`18` tile) di setiap lokasi:
1. **Skenario 1 — *Locked-on-A*:** Parameter Kirsch disetel hanya pada Alur `A` (set `tuning`), lalu dikunci untuk mengevaluasi Alur `A–F` di semua enam varian filter.
2. **Skenario 2 — *Per-Flow Tuning*:** Parameter Kirsch disetel ulang secara independen untuk setiap alur (`B–F`) pada masing-masing varian filter di set `tuning` (menggunakan opsi `--flow` dan `--params-pattern`), lalu diuji pada set `test`. Pendekatan ini memisahkan apakah penurunan akurasi pada alur preprocessing berasal dari hilangnya informasi pematang secara intrinsik atau sekadar ketidakcocokan parameter penghitung yang disetel untuk citra mentah.

### 3.6 Eksperimen Kualitas Denoising (PSNR dan SSIM)

Uji kualitas *denoising* terkontrol dijalankan ulang pada `6` tile terbersih di `clean_tiles/` dengan menambahkan *noise* Gaussian ($\sigma = 15$) dan *salt-and-pepper* (`2%` piksel), lalu mengevaluasi ketujuh kondisi (`none`, `median3`, `median5`, `gaussian3`, `gaussian5`, `bilateral25`, `bilateral75`) menggunakan PSNR dan SSIM (`noise_experiment_v3/results_summary.csv`).

---

## BAB IV: HASIL

### 4.1 Pengukuran Lebar Pematang (FWHM) dan Profil Intensitas 1D

Pengukuran pada seluruh 26 tile menghasilkan **6.077 puncak pematang di Pademawu** dan **13.434 puncak pematang di Galis** (`analisis_pematang/pematang_widths_summary.csv`). Ringkasan per lokasi dan tanggal disajikan pada Tabel 1.

**Tabel 1. Ringkasan lebar pematang aktual (FWHM piksel) per lokasi dan tanggal akuisisi**

| Lokasi | Tanggal | n | Gray Std Rata-rata | Median FWHM (Min–Maks Tile) | Rata-rata $\le 3$ px | Rata-rata $\le 5$ px |
|---|---|---:|---:|---:|---:|---:|
| **Pademawu** | Semua | 12 | 35,6 | **4,26 px** (3,13–4,77) | 30,7% | 63,8% |
| Pademawu | 3 Mei 2020 (berkabut) | 4 | 12,5 | 4,61 px (4,25–4,77) | 22,4% | 56,3% |
| Pademawu | 22 Ags 2022 (*tuning*) | 4 | 45,4 | 4,31 px (3,94–4,56) | 26,1% | 59,2% |
| Pademawu | 8 Mei 2023 (tajam) | 4 | 48,9 | 3,25 px (3,13–3,43) | 43,7% | 76,0% |
| **Galis** | Semua | 14 | 33,8 | **3,98 px** (2,59–5,81) | 32,7% | 58,6% |
| Galis | 3 Mei 2020 (berkabut) | 6 | 11,5 | 5,42 px (5,25–5,81) | 15,4% | 43,6% |
| Galis | 22 Ags 2022 (*tuning*) | 4 | 53,1 | 3,85 px (3,70–4,02) | 37,0% | 64,2% |
| Galis | 8 Mei 2023 (tajam) | 4 | 48,1 | **2,70 px** (2,59–2,95) | **54,5%** | **75,7%** |

Hasil pengukuran membuktikan secara kuantitatif bahwa proporsi pematang tipis sangat bergantung pada ketajaman citra: pada citra tajam `8 Mei 2023` di Galis, median lebar pematang hanya **2,59–2,95 px** dan **54,5% puncak berukuran $\le 3$ px** (di Pademawu `43,7%` $\le 3$ px). Sebaliknya, pada citra berkabut `3 Mei 2020`, transisi kabut melebar sehingga median FWHM tampak lebih lebar (`4,61–5,42 px`).

Profil intensitas 1D pada Gambar 1–3 memperlihatkan efek langsung berbagai filter terhadap puncak pematang: pada `pademawu_22082022_03.png` (Gambar 1), `Median 3x3` dan `Bilateral s25` mempertahankan **95%–97%** simpangan baku sinyal asli (*std retention*), sedangkan `Median 5x5` turun ke **84%** dan meratakan puncak pematang sempit. Pola serupa tampak pada `galis_08052023_02.png` (Gambar 2: `Bilateral s25` 98%, `Median 3x3` 93%, `Median 5x5` 88%) serta citra berkabut `pademawu_03052020_01.png` (Gambar 3).

![Profil intensitas 1D Pademawu 22 Ags 2022](figures_v3/profile_pademawu_22082022_03.png)
*Gambar 1. Panel zoom 3× dan profil intensitas 1D lintas filter pada `pademawu_22082022_03.png` (set tuning).*

![Profil intensitas 1D Galis 8 Mei 2023](figures_v3/profile_galis_08052023_02.png)
*Gambar 2. Panel zoom 3× dan profil intensitas 1D pada `galis_08052023_02.png` (citra tajam dengan mayoritas pematang $\le 3$ px).*

![Profil intensitas 1D Pademawu 3 Mei 2020](figures_v3/profile_pademawu_03052020_01.png)
*Gambar 3. Panel zoom 3× dan profil intensitas 1D pada `pademawu_03052020_01.png` (citra berkabut berkontras rendah).*

### 4.2 Hasil Eksperimen Kualitas Denoising (PSNR dan SSIM)

**Tabel 2. Rata-rata PSNR dan SSIM tujuh kondisi filter pada noise buatan (6 tile acuan)**

| Jenis Noise | Filter | PSNR (dB) | SSIM |
|---|---|---:|---:|
| Gaussian ($\sigma=15$) | Tanpa filter (`none`) | 24,663 | 0,6756 |
| Gaussian ($\sigma=15$) | Median 3×3 (`median3`) | 28,322 | 0,8211 |
| Gaussian ($\sigma=15$) | Median 5×5 (`median5`) | 26,347 | 0,7493 |
| Gaussian ($\sigma=15$) | Gaussian 3×3 (`gaussian3`) | 29,764 | 0,8674 |
| Gaussian ($\sigma=15$) | Gaussian 5×5 (`gaussian5`) | 28,802 | 0,8540 |
| Gaussian ($\sigma=15$) | Bilateral s25 (`bilateral25`) | 28,195 | 0,8063 |
| Gaussian ($\sigma=15$) | **Bilateral s75 (`bilateral75`)** | **30,221** | **0,8727** |
| Salt-and-pepper (2%) | Tanpa filter (`none`) | 22,112 | 0,7264 |
| Salt-and-pepper (2%) | **Median 3×3 (`median3`)** | **32,265** | **0,9301** |
| Salt-and-pepper (2%) | Median 5×5 (`median5`) | 27,365 | 0,8057 |
| Salt-and-pepper (2%) | Gaussian 3×3 (`gaussian3`) | 28,195 | 0,8387 |
| Salt-and-pepper (2%) | Gaussian 5×5 (`gaussian5`) | 27,914 | 0,8283 |
| Salt-and-pepper (2%) | Bilateral s25 (`bilateral25`) | 22,034 | 0,7056 |
| Salt-and-pepper (2%) | Bilateral s75 (`bilateral75`) | 21,895 | 0,6604 |

Penambahan filter ringan mengubah peringkat kualitas citra: pada *noise salt-and-pepper*, **Median 3×3** unggul jauh (PSNR **32,265 dB**, SSIM **0,9301**), melampaui Median 5×5 (`27,365 dB`) maupun Gaussian 3×3 (`28,195 dB`). Pada *noise* Gaussian, `Bilateral s75` tertinggi (`30,221 dB`, SSIM `0,8727`) diikuti sangat dekat oleh `Gaussian 3×3` (`29,764 dB`, SSIM `0,8674`).

### 4.3 Arsip Ringkas Versi 1 (Canny)

Pada pengujian awal versi 1 (`results_pademawu_v1_canny/` dan `results_galis_v1_canny/`), detektor Canny gagal total pada citra berkabut `3 Mei 2020` (prediksi `0` pada Alur A dan B) sehingga menghasilkan MAPE `44,2%–48,3%` di Pademawu dan `55,8%–70,9%` di Galis. Oleh karena itu, seluruh eksperimen utama menggunakan penghitung Kirsch (versi 2).

### 4.4 Hasil Evaluasi Utama Fase 1.5 (*Locked-on-A* vs. *Per-Flow Tuning*)

#### Parameter Terpilih pada Set Tuning (22 Agustus 2022)

Pada Alur `A` (baseline mentah), parameter optimal yang terpilih pada set `tuning` adalah:
- **Pademawu (`lockedA_pademawu.json`):** `thr_scale=1.2`, `speck_area=10`, `dilate_k=1`, `min_area=5` (MAE tuning = `10,50`, MAPE tuning = `9,29%`).
- **Galis (`lockedA_galis.json`):** `thr_scale=0.65`, `speck_area=10`, `dilate_k=1`, `min_area=10` (MAE tuning = `33,25`, MAPE tuning = `9,70%`).

Pada skenario *Per-Flow Tuning*, mayoritas konfigurasi optimal alur `B–F` bergeser ke `thr_scale` lebih rendah (`0,5–0,8`) dan `dilate_k=3` (atau `min_area=50–200` di Pademawu serta `min_area=5–20` di Galis) untuk mengompensasi penghalusan tepi oleh filter.

#### 4.4.1 Ringkasan Pademawu (`n = 8` tile uji: `3 Mei 2020` + `8 Mei 2023`)

**Tabel 3. Pademawu — Skenario 1 (*Locked-on-A*): MAPE% (MAE) [Bias] pada 8 tile uji**

| Alur | Median 5×5 | Median 3×3 | Bilateral s75 | Bilateral s25 | Gaussian 5×5 | Gaussian 3×3 |
|---|---|---|---|---|---|---|
| **A** | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] |
| **B** | 24,01% (27,63) [-23,62] | **22,10%** (25,50) [-24,25] | 49,41% (59,13) [-59,12] | 47,11% (50,88) [-42,38] | 25,82% (30,38) [-25,12] | 28,42% (32,88) [-28,62] |
| **C** | **23,50%** (27,88) [-26,62] | 28,43% (34,38) [-34,38] | 54,55% (64,63) [-64,62] | 53,42% (59,63) [-53,38] | **25,58%** (31,00) [-30,00] | 35,02% (41,50) [-40,50] |
| **D** | 35,09% (41,75) [-41,75] | 35,28% (41,13) [-41,12] | 44,43% (54,00) [-54,00] | 58,12% (65,00) [-58,50] | 28,42% (33,63) [-30,38] | 35,86% (41,75) [-41,75] |
| **E** | 39,54% (46,50) [-40,50] | 37,07% (44,63) [-42,38] | 61,95% (73,00) [-73,00] | 64,28% (74,25) [-74,25] | 30,94% (36,63) [-34,62] | 37,50% (44,38) [-44,38] |
| **F** | 30,86% (34,38) [-34,38] | 36,12% (39,75) [-31,25] | **22,56%** (27,63) [-22,62] | 83,03% (93,00) [-5,00] | 32,23% (37,00) [-35,00] | 42,18% (47,38) [-44,38] |

**Tabel 4. Pademawu — Skenario 2 (*Per-Flow Tuning*): MAPE% (MAE) [Bias] pada 8 tile uji**

| Alur | Median 5×5 | Median 3×3 | Bilateral s75 | Bilateral s25 | Gaussian 5×5 | Gaussian 3×3 |
|---|---|---|---|---|---|---|
| **A** | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] | 29,49% (33,63) [-33,62] |
| **B** | 11,13% (12,00) [+6,75] | 13,14% (13,88) [+7,88] | 145,04% (152,38) [+152,38] | 47,11% (50,88) [-42,38] | 16,67% (18,63) [+14,62] | 12,17% (12,88) [+12,12] |
| **C** | 19,62% (23,13) [-20,88] | **10,87%** (11,00) [+5,75] | **25,11%** (27,13) [+0,12] | 40,27% (42,75) [-29,50] | 11,61% (13,63) [-4,38] | **10,39%** (11,50) [0,00] |
| **D** | 18,35% (22,38) [-5,38] | 13,89% (14,88) [+5,12] | 75,76% (76,38) [+76,38] | **36,83%** (38,63) [-21,62] | **10,99%** (14,00) [-11,00] | 19,00% (20,00) [+12,75] |
| **E** | 20,62% (23,63) [-5,38] | 18,48% (19,63) [+4,12] | 25,20% (28,88) [-23,88] | 64,28% (74,25) [-74,25] | 15,35% (17,00) [-4,75] | 17,57% (18,75) [+0,75] |
| **F** | **9,13%** (9,88) [+3,88] | 14,18% (14,63) [+12,62] | 57,90% (62,00) [-42,75] | 40,14% (42,13) [-30,38] | 20,58% (22,13) [+10,38] | 34,32% (38,50) [-32,25] |

#### 4.4.2 Ringkasan Galis (`n = 10` tile uji: `3 Mei 2020` + `8 Mei 2023`)

**Tabel 5. Galis — Skenario 1 (*Locked-on-A*): MAPE% (MAE) [Bias] pada 10 tile uji**

| Alur | Median 5×5 | Median 3×3 | Bilateral s75 | Bilateral s25 | Gaussian 5×5 | Gaussian 3×3 |
|---|---|---|---|---|---|---|
| **A** | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] |
| **B** | 22,90% (76,60) [-54,00] | **25,83%** (70,30) [+64,50] | **23,02%** (73,10) [-31,70] | 56,42% (176,70) [-15,10] | **24,37%** (73,50) [+64,70] | **42,37%** (131,20) [+131,20] |
| **C** | **20,81%** (58,80) [+29,60] | 50,73% (154,80) [+154,80] | 44,57% (118,90) [+73,90] | **53,39%** (181,60) [+35,60] | 56,21% (170,40) [+170,40] | 68,56% (215,40) [+215,40] |
| **D** | 26,34% (74,60) [+15,00] | 59,33% (175,10) [+175,10] | 97,15% (253,40) [+192,40] | 55,00% (175,90) [+1,30] | 78,91% (232,50) [+232,50] | 85,60% (254,80) [+254,80] |
| **E** | 33,16% (96,50) [+1,30] | 48,26% (136,80) [+136,80] | 48,72% (133,50) [+48,10] | 60,44% (174,10) [+27,10] | 53,52% (146,70) [+146,70] | 66,12% (196,70) [+196,70] |
| **F** | 22,63% (68,50) [+0,90] | 63,37% (196,20) [+196,20] | 200,55% (490,20) [+490,20] | 67,81% (215,60) [+1,60] | 126,21% (348,90) [+348,90] | 105,20% (303,20) [+303,20] |

**Tabel 6. Galis — Skenario 2 (*Per-Flow Tuning*): MAPE% (MAE) [Bias] pada 10 tile uji**

| Alur | Median 5×5 | Median 3×3 | Bilateral s75 | Bilateral s25 | Gaussian 5×5 | Gaussian 3×3 |
|---|---|---|---|---|---|---|
| **A** | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] | 60,59% (186,80) [+186,80] |
| **B** | 64,79% (163,70) [+154,10] | 53,17% (131,70) [+121,30] | 64,12% (162,20) [+153,80] | **25,67%** (73,40) [-28,80] | 63,00% (167,70) [+110,30] | 45,78% (122,60) [+60,40] |
| **C** | 51,14% (134,80) [+134,80] | 35,97% (93,10) [+68,50] | 236,57% (621,40) [+621,40] | 50,95% (153,90) [-37,50] | 44,65% (118,30) [+85,10] | 44,07% (114,60) [+75,40] |
| **D** | 30,69% (80,10) [+64,10] | 36,38% (105,10) [+105,10] | 311,41% (783,90) [+783,90] | 53,25% (150,30) [-76,30] | 60,06% (152,00) [+131,60] | 36,03% (93,70) [+46,30] |
| **E** | 42,67% (111,10) [+77,50] | **31,83%** (78,20) [+70,20] | 178,80% (459,00) [+459,00] | 57,03% (160,10) [-24,10] | 43,59% (119,10) [+43,70] | 29,11% (89,30) [-17,30] |
| **F** | **16,87%** (43,90) [+19,50] | 41,75% (109,50) [+68,50] | **29,84%** (77,10) [+74,70] | 31,46% (86,80) [-86,80] | **32,90%** (79,00) [+55,20] | **27,05%** (65,30) [+50,70] |

#### 4.4.3 Perbandingan Lintas Tanggal (`3 Mei 2020` vs `8 Mei 2023`) pada Varian Kunci

**Tabel 7. Rincian MAPE% (MAE) per tanggal pada varian terbaik (*Per-Flow Tuning* vs *Locked-on-A*)**

| Lokasi & Skenario | Varian Filter & Alur | Keseluruhan (MAPE / MAE) | 3 Mei 2020 — Berkabut | 8 Mei 2023 — Tajam |
|---|---|---:|---:|---:|
| Pademawu (Baseline A) | Tanpa Preprocessing `A` | 29,49% (33,63) | 44,41% (47,50) | 14,57% (19,75) |
| Pademawu (*Locked-on-A*) | Median 3×3 `B` | 22,10% (25,50) | 34,20% (37,75) | 10,00% (13,25) |
| Pademawu (*Per-Flow*) | **Median 5×5 `F`** | **9,13% (9,88)** | **5,57% (5,25)** | 12,70% (14,50) |
| Pademawu (*Per-Flow*) | Gaussian 3×3 `C` | 10,39% (11,50) | 7,77% (7,50) | 13,02% (15,50) |
| Pademawu (*Per-Flow*) | Median 3×3 `C` | 10,87% (11,00) | 10,80% (9,75) | **10,94% (12,25)** |
| Pademawu (*Per-Flow*) | Median 3×3 `B` | 13,14% (13,88) | 20,10% (21,00) | **6,17% (6,75)** |
| Galis (Baseline A) | Tanpa Preprocessing `A` | 60,59% (186,80) | 66,05% (162,17) | 52,40% (223,75) |
| Galis (*Locked-on-A*) | Median 5×5 `C` | 20,81% (58,80) | 24,89% (61,50) | 14,69% (54,75) |
| Galis (*Per-Flow*) | **Median 5×5 `F`** | **16,87% (43,90)** | **23,57% (57,00)** | **6,81% (24,25)** |
| Galis (*Per-Flow*) | Bilateral s25 `B` | 25,67% (73,40) | 33,92% (84,83) | 13,29% (56,25) |
| Galis (*Per-Flow*) | Gaussian 3×3 `F` | 27,05% (65,30) | 40,75% (91,00) | **6,48% (26,75)** |
| Galis (*Per-Flow*) | Bilateral s75 `D` (gagal) | 311,41% (783,90) | 491,17% (1190,17) | 41,77% (174,50) |

#### 4.4.4 Bukti Visual Sebelum–Sesudah, Overlay Deteksi, dan Kasus Gagal

![Perbandingan preprocessing Pademawu 2020](figures_v3/preprocessing_pademawu_2020_AF.png)
*Gambar 4. Perbandingan visual alur `A–F` pada tile berkabut `pademawu_03052020_02.png` untuk `Median 5×5`, `Median 3×3`, dan `Gaussian 3×3`.*

![Perbandingan preprocessing Galis 2023](figures_v3/preprocessing_galis_2023_AF.png)
*Gambar 5. Perbandingan visual alur `A–F` pada tile tajam `galis_08052023_02.png` untuk `Median 5×5`, `Median 3×3`, dan `Gaussian 3×3`.*

![Overlay Pademawu Locked-A vs Per-Flow](figures_v3/overlay_comparison_pademawu.png)
*Gambar 6. Overlay deteksi petak pada `pademawu_03052020_02.png` (GT = 111). Di bawah `Locked-on-A`, Alur A hanya mendeteksi 44 petak akibat kabut. Setelah `Per-Flow Tuning`, `Gaussian 3×3 C` (Pred = 111), `Median 5×5 F` (107), dan `Median 3×3 C` (113) memulihkan hampir seluruh batas petak.*

![Overlay Galis Locked-A vs Per-Flow](figures_v3/overlay_comparison_galis.png)
*Gambar 7. Overlay deteksi petak pada `galis_08052023_02.png` (GT = 501). Alur A mengalami overcounting parah (777) karena memecah tekstur riak/garam, sementara `Per-Flow Median 5×5 F` mencapai Pred = 501.*

![Kasus gagal eksperimen Fase 1.5](figures_v3/failure_cases_v3.png)
*Gambar 8. Empat pola kasus gagal utama: (1) tepi palsu masif pada citra berkabut (`Bilateral s75 D`, 1477 vs 260), (2) overcounting pada Alur A citra tajam (777 vs 501), (3) hilangnya pematang tipis pada `Bilateral s75 C` Locked-on-A (41 vs 135), dan (4) penyatuan petak pada citra berkabut Alur A (44 vs 111).*

---

## BAB V: PEMBAHASAN

### 5.1 Dampak Penghapusan Kebocoran Spasial terhadap Peringkat Alur A

Temuan terpenting Fase 1.5 adalah **berbaliknya kesimpulan awal mengenai Alur A** setelah kebocoran spasial dihapus melalui split berbasis tanggal. Pada audit awal (split acak dalam tanggal yang sama), Alur `A` tampak tak terkalahkan (MAPE `16,62%` di Pademawu dan `7,91%` di Galis) karena tile *tuning* dan *test* berasal dari tangkapan citra yang tumpang tindih hingga 87,5% dengan kondisi pencahayaan dan kontras identik.

Ketika parameter yang disetel pada `22 Agustus 2022` diuji pada tanggal berbeda (`3 Mei 2020` yang berkabut dan `8 Mei 2023` yang tajam), performa Alur `A` merosot tajam menjadi **MAPE 29,49% (Bias -33,62)** di Pademawu dan **MAPE 60,59% (MAE 186,80; Bias +186,80)** di Galis. Di Pademawu yang berambang ketat (`thr_scale=1,2`), citra berkabut `3 Mei 2020` kehilangan banyak tepi sehingga petak menyatu (`MAPE 44,41%`). Sebaliknya, di Galis yang berambang longgar (`thr_scale=0,65, min_area=10`), noise tekstur permukaan air dan kristal pada citra mentah terpecah menjadi ratusan komponen kecil palsu (`overcounting` konsisten di seluruh 10 tile uji). Ini membuktikan bahwa **citra mentah tanpa preprocessing sangat rapuh terhadap pergeseran domain temporal (*temporal shift*)**.

### 5.2 Bukti Kuantitatif Lebar Pematang dan Pengaruh Filter Ringan

Pengukuran FWHM menjawab kritik laporan awal bahwa lebar pematang "sering 1–3 piksel" belum terukur. Data menunjukkan median lebar pematang keseluruhan memang berkisar `3,98–4,26 px`, tetapi **pada citra tajam `8 Mei 2023`, 54,5% pematang di Galis (median `2,70 px`) dan 43,7% di Pademawu (median `3,25 px`) benar-benar berukuran $\le 3$ piksel**.

Akibatnya, filter agresif (`Median 5×5` dan `Bilateral s75`) dengan parameter `Locked-on-A` memang mengorbankan pematang tipis: di Pademawu `Locked-on-A`, `Bilateral s75` Alur B–E menghasilkan bias negatif `-54,00` hingga `-73,00` (`MAPE 44,43%–61,95%`). Mengganti filter berat ke **filter ringan** memperbaiki hasil di bawah kondisi parameter terkunci Pademawu: `Median 3×3 B` menurunkan MAPE menjadi **22,10%** (terbaik *Locked-on-A* Pademawu) dan `Gaussian 5×5 C` menjadi `25,58%`, sejalan dengan temuan retensi sinyal profil 1D (`Median 3×3` mempertahankan `93%–95%` variasi intensitas vs `84%–88%` pada `Median 5×5`) serta kemenangan `Median 3×3` pada metrik PSNR (`32,265 dB`) dan SSIM (`0,9301`) untuk *noise salt-and-pepper*.

### 5.3 Perbandingan *Locked-on-A* vs. *Per-Flow Tuning*

Evaluasi dua skenario membuktikan bahwa kesimpulan lama ("semua alur preprocessing memperburuk akurasi") sebagian besar merupakan artefak ketidakcocokan parameter (*parameter mismatch*):

1. **Pada Pademawu:** Penyetelan ulang per alur menurunkan MAPE terbaik dari **22,10%** (*Locked-on-A*, `Median 3×3 B`) menjadi **9,13%** (*Per-Flow*, `Median 5×5 F`), **10,39%** (`Gaussian 3×3 C`, Bias `0,00`), dan **10,87%** (`Median 3×3 C`). Alur `B`, `C`, `D`, `E`, dan `F` pada `Median 5×5`, `Median 3×3`, `Gaussian 3×3`, dan `Gaussian 5×5` seluruhnya mengalahkan baseline `A` (`29,49%`).
2. **Pada Galis:** Pada *Locked-on-A*, `Median 5×5 C` (`20,81%`) sudah jauh mengalahkan Alur `A` (`60,59%`) karena *median filtering* menekan *overcounting* riak air pada `thr_scale=0,65`. Dengan *Per-Flow Tuning*, **Median 5×5 Alur F** mencapai **MAPE 16,87%** (MAE `43,90`; bahkan hanya `6,81%` pada `8 Mei 2023`), dan **Bilateral s25 B** mencapai **25,67%**.
3. **Paradoks dan Risiko *Overfitting* Lintas Tanggal:** Meskipun *Per-Flow Tuning* umumnya meningkatkan akurasi, kombinasi filter yang terlalu agresif meratakan citra (`Bilateral s75`) dan penajaman/kontras tinggi (`Alur C, D, E`) pada set `tuning` berukuran kecil (4 tile kontras tinggi) mendorong optimizer memilih batas ekstrem (`thr_scale=0,5, min_area=5`). Ketika diterapkan pada citra berkabut `3 Mei 2020`, kombinasi itu menghasilkan ledakan tepi palsu hingga **MAPE 311,41%** (`Pred=1477` vs `GT=260` pada `galis_03052020_03.png`, Gambar 8 panel 1). Hal ini menegaskan bahwa `Median 3×3` dan `Gaussian 3×3` jauh lebih stabil lintas skenario karena tidak memaksa optimizer ke ambang batas ekstrem.

### 5.4 Perbedaan Antar Lokasi dan Faktor *Confounding*

Pada hampir seluruh skenario yang terkalibrasi baik, Galis memiliki MAPE lebih tinggi daripada Pademawu (misalnya *Per-Flow* terbaik: `16,87%` vs `9,13%`). Namun, perbedaan ini **tidak dapat disimpulkan semata-mata sebagai akibat ukuran petak yang lebih kecil**. Ketinggian pandang (~2600 m vs ~800 m), jumlah dan kerapatan petak (~325 vs ~115 per tile), lebar pematang relatif dalam piksel (`2,70 px` vs `3,25 px` pada tanggal tajam), serta parameter Kirsch yang terpilih berubah secara bersamaan (*confounded*). Untuk memisahkan pengaruh ukuran petak secara murni, akuisisi data dengan ketinggian pandang seragam atau kalibrasi skala piksel-ke-meter mutlak diperlukan pada penelitian lanjutan.

### 5.5 Kasus Gagal dan Fenomena *Cancellation*

Analisis visual `figures_v3/failure_cases_v3.png` (Gambar 8) dan overlay deteksi menunjukkan lima sumber galat dominan:
1. **Tepi palsu akibat kabut + penajaman pada ambang rendah:** Terjadi pada `Bilateral s75` (`C/D/E`) dengan *per-flow tuning* pada `3 Mei 2020`, di mana variasi kabut yang diperkuat CLAHE/Unsharp memicu ribuan komponen kecil di dalam petak.
2. **Riak air dan bintik kristal pada citra mentah (`Alur A`):** Terlihat jelas pada `galis_08052023_02.png` (`Pred=777` vs `GT=501`), di mana tekstur permukaan di dalam petak terdeteksi sebagai sekat palsu.
3. **Hilangnya pematang tipis pada filter agresif (*Locked-on-A*):** Terlihat pada `pademawu_08052023_01.png` (`Bilateral s75 C`: `Pred=41` vs `GT=135`), di mana pematang horizontal sempit terhapus sehingga puluhan petak bergabung.
4. **Kontras sangat rendah pada citra berkabut (`Alur A` & parameter ketat):** Pada `pademawu_03052020_02.png` (`Pred=44` vs `GT=111`), sebagian besar wilayah kabut gagal membentuk batas tertutup.
5. **Ketidakteraturan pola tambak rakyat dan objek non-tambak:** Sebagaimana dicatat Mu'tamar dkk. (2021), tambak rakyat di Madura sering memiliki bentuk tidak seragam serta berbatasan langsung dengan vegetasi pesisir, saluran air, dan atap bangunan—yang ikut terdeteksi dalam *connected components* tanpa pemetaan mask spasial.

Selain itu, fenomena saling menutupi kesalahan (*error cancellation*) tetap ada ketika evaluasi hanya berbasis jumlah total. Pada `galis_08052023_02.png` (`Per-Flow Median 5×5 F`), angka prediksi tepat sama dengan ground truth (`Pred=501`, `GT=501`), tetapi inspeksi visual Gambar 7 memperlihatkan adanya sebagian petak yang masih menyatu dan sebagian lain terpecah oleh pantulan terang sehingga selisihnya kebetulan saling meniadakan. Hal ini menegaskan perlunya evaluasi berbasis *instance mask* (IoU dan F1) pada tahap penelitian berikutnya.

---

## BAB VI: KESIMPULAN, BATASAN, DAN SARAN

### 6.1 Kesimpulan

Dengan menggunakan pembagian data berbasis tanggal yang bebas kebocoran spasial (`22 Agustus 2022` untuk *tuning*; `3 Mei 2020` dan `8 Mei 2023` untuk *test*), penghitung berbasis operator Kirsch, serta **MAPE** sebagai patokan utama:

1. **Alur A (tanpa preprocessing) tidak lagi menjadi alur terbaik ketika diuji lintas tanggal berbeda.** Citra mentah rentan terhadap pergeseran kondisi atmosfer dan tekstur (`MAPE 29,49%` di Pademawu dan `60,59%` di Galis), sehingga seluruh varian terbaik pada kedua skenario selalu melibatkan preprocessing.
2. **Pernyataan bahwa preprocessing selalu memperburuk akurasi tidak berlaku umum dan sangat bergantung pada skema penyetelan parameter.** Pada skenario *Locked-on-A*, filter agresif memang sering menurunkan akurasi pada beberapa alur akibat hilangnya pematang tipis; namun ketika parameter disesuaikan per alur (*Per-Flow Tuning*), akurasi meningkat drastis hingga **MAPE 9,13%** di Pademawu (`Median 5×5 F`, MAE `9,88`) dan **16,87%** di Galis (`Median 5×5 F`, MAE `43,90`).
3. **Filter ringan (`Median 3×3` dan `Gaussian 3×3`) memberikan keseimbangan terbaik antara pelestarian pematang dan stabilitas parameter.** Pengukuran FWHM membuktikan `43,7%` (Pademawu) hingga `54,5%` (Galis) pematang pada citra tajam berukuran $\le 3$ piksel. `Median 3×3` mencatat PSNR/SSIM tertinggi pada *salt-and-pepper* (`32,265 dB / 0,9301`), memenangkan skenario *Locked-on-A* Pademawu (`Alur B`, `22,10%`), serta mencapai `10,87%` (`Alur C`) pada *Per-Flow Tuning* Pademawu bersama `Gaussian 3×3 C` (`10,39%`, Bias `0,00`) tanpa mengalami lonjakan *overfitting* ekstrem pada citra berkabut.
4. **Filter Bilateral berparameter besar (`sigmaColor=75`) paling berisiko merusak struktur pematang dan memicu *overfitting*.** Meskipun meraih PSNR/SSIM tertinggi untuk *noise* Gaussian (`30,221 dB / 0,8727`), filter ini meratakan pematang tipis dan pada *Per-Flow Tuning* Galis memicu tepi palsu masif hingga `MAPE 311,41%` (`Alur D`).
5. **Kombinasi *denoising* + CLAHE + *sharpening* Laplacian (`Alur F`) dengan filter Median 5×5** meraih MAPE keseluruhan terbaik di kedua lokasi pada *Per-Flow Tuning* (`9,13%` di Pademawu; `16,87%` di Galis) karena kompensasi penajaman memulihkan tepi pematang setelah penghalusan, meskipun performanya tetap sensitif terhadap parameter ambang pada citra berkabut.

### 6.2 Batasan

1. **Ukuran sampel dan *tuning* kecil:** Hanya terdapat 26 tile total (8 *tuning*, 18 *test*), sehingga masing-masing lokasi hanya disetel pada 4 tile `22 Agustus 2022`. Jumlah tile *tuning* yang sedikit ini berkontribusi pada *overfitting* parameter ketika diuji pada tanggal berkabut `3 Mei 2020`.
2. **Parameter optimal masih menyentuh tepi grid di kedua lokasi:** Meskipun `GRID_KIRSCH` telah diperluas (`thr_scale` `0,5–1,5`; `min_area` `5–200`), beberapa konfigurasi terbaik pada *Per-Flow Tuning* baik di **Pademawu** maupun **Galis** masih berada di tepi grid (`thr_scale=0,5` dan `min_area=5` atau `200`).
3. **Perbedaan ketinggian pandang (*confounding*):** Pademawu (~800 m) dan Galis (~2600 m) memiliki skala piksel-ke-meter yang berbeda sehingga perbedaan performa antar lokasi belum dapat dipisahkan dari faktor skala dan kerapatan objek.
4. **Evaluasi berbasis jumlah (*count-only*):** Tanpa anotasi poligon/mask per petak, galat penggabungan dan pemecahan masih dapat saling meniadakan (*cancellation*), seperti terlihat pada prediksi `501/501` di Galis.
5. **Keterbatasan citra dan *ground truth*:** Citra berasal dari satu penyedia (Google Earth Pro) tanpa informasi kalibrasi radiometrik dan skala spasial eksak, serta hitungan manual berasal dari satu anotator.

### 6.3 Saran dan Arah Pengembangan (Fase 2)

1. **Pengambilan data resolusi maksimum dan *non-overlapping tiling*:** Ambil ulang citra penuh dari Google Earth Pro (`Save Image → Resolution: Maximum`) dengan ketinggian pandang seragam (misalnya ~800 m) di Galis dan Pademawu serta catat skala piksel-ke-meter. Potong dengan *stride* `512` tanpa tumpang tindih dan pisahkan berdasarkan blok geografis untuk `train`, `val`, dan `test`.
2. **Anotasi *instance mask* (LabelMe):** Anotasi poligon per petak pada 10–15 tile representatif agar evaluasi beralih ke metrik spasial **IoU, Precision, Recall, dan F1-Score**, sekaligus menghilangkan masalah *cancellation*.
3. **Baseline *Segment Anything Model* (SAM) *zero-shot*:** Evaluasi `AutomaticMaskGenerator` pada alur `A–F` (menggunakan GPU lokal) untuk menguji apakah preprocessing klasik masih relevan bagi model segmentasi modern tanpa pelatihan ulang.
4. **Pelatihan model segmentasi (*StarDist* / *U-Net*):** Latih *StarDist* (unggul untuk objek konveks rapat seperti petak persegi panjang pada dataset berukuran kecil) atau *U-Net* (prediksi peta pematang + *connected components*) dengan membandingkan variasi input alur `A–F`.

---

## DAFTAR PUSTAKA

Gonzalez, R. C., & Woods, R. E. (2018). *Digital Image Processing* (4th ed.). Pearson.

Muharram, F. W., & Khakhim, N. (2015). *Pemanfaatan Citra WorldView-1 untuk Estimasi Produksi Garam di Kabupaten Sampang, Provinsi Jawa Timur*. Skripsi, Fakultas Geografi, Universitas Gadjah Mada.

Mu'tamar, M. F. F., Firmansyah, R. A., & Ulya, M. (2021). Landsat 8 untuk estimasi luas tambak kristalisasi dan produksi garam di Sampang. *(Catatan: rujukan laporan awal; verifikasi detail terbitan jurnal asli sebelum publikasi akhir).*

Purnama, S. M., Cahyawati, A., & Hutapea, D. Y. (2018). Salt pond analysis using ALOS PALSAR case study Sampang, Madura-Indonesia. *IOP Conference Series: Earth and Environmental Science*, 162, 012041.
