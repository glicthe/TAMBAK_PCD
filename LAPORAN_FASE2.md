# LAPORAN PENELITIAN FASE 2

# Pengaruh Preprocessing Citra pada Segmentasi Instance Petak Tambak Garam Menggunakan SAM *Zero-Shot* dan ResNet34-U-Net Terlatih

---

## 1. Ringkasan Eksekutif

Fase 2 melanjutkan evaluasi dari metode klasik berbasis operator tepi Kirsch (Fase 1.5) menuju **segmentasi *instance* berbasis pembelajaran mendalam (*deep learning*)** menggunakan dataset resolusi tinggi baru (`8192 × 5117` piksel pada ketinggian pandang seragam `~815 m`) yang dipotong *non-overlapping* `3×` menjadi tile `512 × 512` piksel. Sebanyak **15 tile representatif (351 petak tambak garam)** dianotasi secara poligonal per petak di LabelMe dengan pembagian spasial ketat `0%` tumpang tindih (`9 train`, `3 val`, `3 test`).

Evaluasi membandingkan enam alur preprocessing (`A` s.d. `F` dengan filter ringan *Median 3×3*) pada dua paradigma model modern:
1. **SAM 2.1 Tiny (*Zero-Shot*):** Tanpa pelatihan ulang, preprocessing sangat membantu pada kondisi cerah (`Alur F` meningkatkan `F1@0,5` keseluruhan 15 tile dari `0,2953` menjadi **`0,3560`** dan menurunkan `MAPE` dari `47,24%` ke **`27,16%`**), tetapi tetap gagal total pada citra berkabut (`F1 = 0,0182–0,0856`).
2. **ResNet34-U-Net 2-Channel + *Watershed* (Terlatih per Alur):** Hanya dengan 9 tile latih, model mampu melakukan generalisasi lintas zona dengan **`F1@0,5 = 0,7827`** (`Pixel IoU = 0,6301`, `PQ = 0,6478`, `Recall = 0,9375`) pada set `test` untuk **Alur A (tanpa preprocessing)**. Pada citra cerah, CLAHE (`Alur C`) sedikit meningkatkan batas piksel (`IoU 0,7308`, `F1 0,8233`), namun pada citra berkabut **Alur A unggul mutlak** (`F1 0,6504` vs `0,4729–0,5763` pada `B–F`). Temuan ini mengonfirmasi hipotesis utama Fase 2 bahwa ketika model CNN dilatih langsung pada tiap variasi input, preprocessing konvensional tidak lagi krusial dan berisiko menurunkan ketahanan terhadap kabut.

---

## 2. Akuisisi Data Baru, Tiling Non-Overlapping, & Anotasi (Langkah 5–6)

### 2.1 Akuisisi Citra Seragam dan Tiling `3×`
Untuk mengatasi perbedaan skala spasial (~800 m vs ~2600 m) serta kebocoran spasial pada dataset awal, diambil **6 citra baru** dari Google Earth Pro (`Save Image → Resolution: Maximum`, `8192 × 5117` px) di Galis dan Pademawu dengan *eye altitude* seragam **`~815 m`** pada tiga tanggal (`3 Mei 2020` berkabut, `22 Agustus 2022`, dan `8 Mei 2023` cerah tajam).

Melalui `Fase2/tile_dataset_v2.py`, setiap citra dipotong tanpa tumpang tindih (*non-overlapping*) dengan ukuran potongan `1536 × 1536` px lalu diperkecil `3×` (`cv2.INTER_AREA`) ke `512 × 512` px, menghasilkan **90 tile** (`5 kolom × 3 baris` per citra) yang dicatat dalam `log_dataset_v2.csv`:
- **Split spasial berbasis kolom (`0%` kebocoran antar lokasi):** Kolom `0–2` (`train`), Kolom `3` (`val`), dan Kolom `4` (`test`).

### 2.2 Audit Anotasi LabelMe dan Pembuatan Mask
Sebanyak **15 tile** (`8` Pademawu, `7` Galis; mencakup citra cerah dan berkabut `03052020`) dianotasi poligonal pada LabelMe dengan satu kelas `petak` dan dikonversi oleh `Fase2/prepare_masks_v2.py`:

| Split Spasial | Jumlah Tile (Pademawu / Galis) | Tanggal Terwakili | Jumlah Petak (GT) |
|---|---|---|---:|
| **`train`** | **9** (5 / 4) | 03052020 (3), 22082022 (3), 08052023 (3) | 210 |
| **`val`** | **3** (2 / 1) | 03052020 (1), 22082022 (1), 08052023 (1) | 66 |
| **`test`** | **3** (1 / 2) | 03052020 (1 berkabut), 08052023 (2 cerah) | 65 |
| **Total** | **15** (8 / 7) | 3 tanggal | **351** |

- **Audit kualitas anotasi (`dataset_v2_masks/annotation_audit.csv`):** `0` poligon cacat, **tumpang tindih antar poligon = `0,0%`**, luas petak berkisar **`1.592–14.734` piksel** (median **`6.339` piksel**), dan cakupan latar depan `40,3%–63,3%`.
- Untuk pelatihan U-Net, tiap poligon instance dikonversi terpisah menjadi dua target: **mask penuh (`semantic`)** dan **mask inti tererosi (`eroded`, kernel elips `5×5`)** agar batas pematang tipis tetap terpisah.

![QC Anotasi LabelMe 15 Tile](figures_v2/qc_all_15_tiles.png)
*Gambar 1. Hasil pemeriksaan visual (QC) seluruh 15 tile beranotasi LabelMe (351 petak, 0,0% tumpang tindih) beserta pembagian split spasial `train`, `val`, dan `test`.*

### 2.3 Variasi Preprocessing dan Metrik Evaluasi Spasial
Keenam alur (`A`: Raw, `B`: Median `3×3`, `C`: Median `3×3` + CLAHE, `D`: + Unsharp, `E`: Median `3×3` + HE, `F`: + CLAHE + Laplacian) dibangkitkan lewat `Fase2/run_prepro_v2.py` menggunakan filter ringan `Median 3×3` (pilihan paling stabil dari Fase 1.5).

Metrik evaluasi (`Fase2/metrics_spatial.py`) menggunakan pencocokan optimal 1-ke-1 (*Hungarian algorithm* pada IoU pasangan, ambang `IoU >= 0,5`): **Pixel IoU**, **Pixel Dice**, **Instance Precision**, **Recall**, **F1-Score**, **Panoptic Quality (PQ)**, serta **MAE**, **MAPE**, dan **Bias**.

---

## 3. Hasil Eksperimen Langkah 7 — SAM 2.1 *Zero-Shot* (`sam2.1_t.pt`)

Evaluasi dijalankan pada GPU RTX 4060 (`imgsz=1024, half=True, points_stride=24, points_batch_size=8`, puncak VRAM `548,6 MB`) menggunakan penyaringan luas kandidat seragam `[600, 25.000]` piksel dan deduplikasi tumpang tindih `< 0,45` (`Fase2/run_sam_zeroshot.py`).

**Tabel 1. Hasil SAM 2.1 Tiny *Zero-Shot* lintas alur preprocessing (`n = 15` tile dan `n = 3` tile `test`)**

| Split | Alur | Pixel IoU | Pixel Dice | Precision | Recall | F1@0,5 | PQ | MAE | MAPE | Bias |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Semua (`n=15`)** | A (Raw) | 0,2455 | 0,3474 | 0,3524 | 0,2816 | 0,2953 | 0,2426 | 10,93 | 47,24% | -9,20 |
| Semua (`n=15`) | B (Med3) | 0,2924 | 0,4001 | 0,3311 | 0,3318 | 0,3226 | 0,2641 | 9,40 | 42,59% | -6,20 |
| Semua (`n=15`) | C (Med3+CLAHE) | 0,2574 | 0,3658 | 0,3130 | 0,3035 | 0,3047 | 0,2491 | 7,93 | 35,21% | -6,20 |
| Semua (`n=15`) | D (Med3+CLAHE+US) | 0,2680 | 0,3823 | 0,3354 | 0,3129 | 0,3177 | 0,2625 | 6,87 | 30,57% | -5,53 |
| Semua (`n=15`) | E (Med3+HE) | 0,2572 | 0,3746 | 0,3381 | 0,2995 | 0,3090 | 0,2537 | 7,73 | 34,85% | -6,13 |
| **Semua (`n=15`)** | **F (Med3+CLAHE+Lap)** | **0,2962** | **0,4181** | **0,3867** | **0,3453** | **0,3560** | **0,2953** | **5,87** | **27,16%** | **-4,80** |
| **Test (`n=3`)** | A (Raw) | 0,3065 | 0,4113 | 0,3644 | 0,4310 | 0,3946 | 0,3252 | 7,67 | 42,38% | -1,67 |
| **Test (`n=3`)** | **B (Med3)** | **0,3509** | **0,4556** | 0,3862 | **0,5058** | **0,4369** | **0,3569** | 9,67 | 51,62% | +0,33 |
| Test (`n=3`) | F (Med3+CLAHE+Lap) | 0,3073 | 0,4081 | **0,3917** | 0,4246 | 0,4062 | 0,3399 | 6,00 | 35,86% | -2,67 |

**Tabel 2. Kinerja SAM *Zero-Shot* berdasarkan kondisi cuaca/kontras (`n = 15` tile)**

| Kondisi | Alur A (F1 / IoU / MAPE) | Alur B (F1 / IoU / MAPE) | Alur F (F1 / IoU / MAPE) |
|---|---|---|---|
| **Cerah (`n=10`)** | 0,4339 / 0,3628 / 26,86% | 0,4752 / **0,4336** / 20,42% | **0,4912** / 0,4154 / **11,13%** |
| **Berkabut 03052020 (`n=5`)** | 0,0182 / 0,0110 / 87,99% | 0,0174 / 0,0101 / 86,94% | **0,0856** / **0,0577** / **59,22%** |

Pada mode *zero-shot*, SAM sangat terbantu oleh **Alur F** (*CLAHE + Laplacian*), terutama di kondisi cerah di mana *F1* mencapai `0,4912` dan *MAPE* turun drastis ke `11,13%`. Namun pada citra berkabut `3 Mei 2020`, SAM kehilangan hampir seluruh petak karena gradien pematang samar di bawah ambang stabilitas *zero-shot*.

---

## 4. Hasil Eksperimen Langkah 8 — ResNet34-U-Net Terlatih + *Watershed*

Model **ResNet34-U-Net 2-channel** (*encoder* ResNet-34 *pretrained* ImageNet + *decoder* U-Net, memprediksi peta *interior* dan *full mask*, lalu dipisahkan menjadi instance dengan *marker-controlled watershed*) dilatih independen untuk masing-masing alur `A–F` selama `60` *epoch* pada 9 tile `train` dengan augmentasi geometris murni (tanpa mengubah kontras/warna agar efek preprocessing murni terukur), dipilih berdasarkan `val F1@0,5`, lalu diuji pada 3 tile `test` yang terpisah penuh secara spasial (`Fase2/train_unet_v2.py`).

**Tabel 3. Hasil ResNet34-U-Net pada Set `test` (`n = 3`) dan Gabungan Non-Train `eval6` (`val + test`, `n = 6`)**

| Evaluasi | Alur | Pixel IoU | Pixel Dice | Precision | Recall | F1@0,5 | PQ | MAE | MAPE | Bias |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Test (`n=3`)** | **A (Raw)** | 0,6301 | 0,7702 | **0,6733** | **0,9375** | **0,7827** | **0,6478** | 8,33 | 41,03% | +8,33 |
| Test (`n=3`) | B (Med3) | 0,6473 | 0,7846 | 0,6338 | 0,9167 | 0,7471 | 0,6295 | 9,67 | 49,04% | +9,67 |
| Test (`n=3`) | **C (Med3+CLAHE)** | **0,6515** | **0,7871** | 0,6534 | 0,8958 | 0,7530 | 0,6326 | 8,00 | 41,54% | +8,00 |
| Test (`n=3`) | D (Med3+CLAHE+US) | 0,6236 | 0,7656 | 0,6207 | 0,8366 | 0,7119 | 0,5910 | **7,33** | **34,12%** | **+7,33** |
| Test (`n=3`) | E (Med3+HE) | 0,6440 | 0,7807 | 0,5702 | 0,7778 | 0,6544 | 0,5361 | 7,67 | 40,74% | +7,67 |
| Test (`n=3`) | F (Med3+CLAHE+Lap) | 0,6345 | 0,7727 | 0,6044 | 0,8333 | 0,6996 | 0,5883 | 8,33 | 41,68% | +8,33 |
| **Eval6 (`n=6`)** | **A (Raw)** | 0,6705 | 0,8002 | **0,6472** | 0,8956 | **0,7491** | 0,6170 | **8,17** | **40,01%** | **+8,17** |
| Eval6 (`n=6`) | B (Med3) | 0,6787 | 0,8067 | 0,6219 | **0,9016** | 0,7315 | 0,6137 | 10,33 | 50,43% | +10,33 |
| **Eval6 (`n=6`)** | **C (Med3+CLAHE)** | **0,6894** | **0,8139** | 0,6324 | 0,8933 | 0,7356 | **0,6183** | 9,33 | 46,76% | +9,33 |
| Eval6 (`n=6`) | D (Med3+CLAHE+US) | 0,6667 | 0,7972 | 0,6230 | 0,8673 | 0,7227 | 0,6039 | 8,83 | 41,18% | +8,83 |
| Eval6 (`n=6`) | E (Med3+HE) | 0,6689 | 0,7997 | 0,5783 | 0,8084 | 0,6704 | 0,5458 | 8,83 | 44,34% | +8,83 |
| Eval6 (`n=6`) | F (Med3+CLAHE+Lap) | 0,6709 | 0,8001 | 0,6019 | 0,8744 | 0,7091 | 0,5926 | 10,33 | 50,39% | +10,33 |

**Tabel 4. Performa ResNet34-U-Net (`eval6`, `n = 6`) pada citra cerah vs berkabut**

| Kondisi | Terbaik `F1@0,5` | Terbaik `Pixel IoU` | Alur A (`F1` / `IoU`) | Alur C (`F1` / `IoU`) | Alur E (`F1` / `IoU`) | Alur F (`F1` / `IoU`) |
|---|---|---|---|---|---|---|
| **Cerah (`n=4`)** | **C (0,8233)** | **C (0,7308)** | 0,7985 / 0,7045 | **0,8233 / 0,7308** | 0,7691 / 0,7091 | 0,8196 / 0,7175 |
| **Berkabut (`n=2`)** | **A (0,6504)** | **C (0,6066)** | **0,6504** / 0,6027 | 0,5602 / **0,6066** | 0,4729 / 0,5887 | 0,4882 / 0,5777 |

![Perbandingan GT vs SAM vs U-Net pada 3 Tile Test](figures_v2/comparison_gt_sam_unet_test.png)
*Gambar 2. Perbandingan visual pada ketiga tile `test` (baris 1: Galis cerah, baris 2: Pademawu cerah, baris 3: Galis berkabut `03052020`). ResNet34-U-Net mendeteksi seluruh petak GT pada tile cerah (`Recall = 1,00`, `F1 = 0,83–0,91`) dan tetap mengenali petak pada kabut (`F1 = 0,63`), jauh mengungguli SAM *zero-shot* (`F1 = 0,00` pada kabut).*

---

## 5. Pembahasan & Jawaban Hipotesis Fase 2

1. **Lompatan Kualitas Model Terlatih vs *Zero-Shot*:** Meskipun hanya dilatih pada 9 tile (`210` instance petak), **ResNet34-U-Net** mencapai **`F1@0,5 = 0,7827`** dan **`Pixel IoU = 0,6301`** di set `test` — lebih dari **dua kali lipat** skor `F1` **SAM 2.1 *Zero-Shot*** (`0,3946–0,4369`). Pada dua tile `test` cerah, U-Net meraih **`Recall = 1,00`** (`19/19` di Galis, `30/30` di Pademawu) hingga `F1 = 0,9091` (`Alur C` di Pademawu).
2. **Mengapa `MAPE` Hitungan U-Net Masih ~34%–49% (`Bias = +7,33..+9,67`)?** Inspeksi visual Gambar 2 membuktikan bahwa **overcounting U-Net bukan karena gagal mendeteksi petak**, melainkan karena dua hal yang baru terungkap berkat evaluasi mask spasial:
   - Pada tepi tile (`r1c4`, `r2c4`), model ikut menandai potongan petak sempit `< 50%` yang menurut aturan `DefinisiSatuPetak.md` sengaja tidak dimasukkan ke *ground truth*.
   - Pada `pademawu_blok1_08052023_r2c4.png`, tambak/kolam air di luar blok utama juga ikut tersegmentasi karena kemiripan tekstur visual lokal dalam potongan `256 × 256`.
3. **Apakah Preprocessing Masih Berpengaruh pada Model Modern?**
   - **Pada model *Zero-Shot* (SAM):** **Ya, berpengaruh besar.** Tanpa adaptasi bobot, SAM bergantung pada kontras tepi input; `Alur F` menaikkan `F1` dari `0,2953` menjadi `0,3560` (`MAPE` turun dari `47,24%` ke `27,16%`).
   - **Pada CNN Terlatih (ResNet34-U-Net):** **Hipotesis terbukti — preprocessing tidak meningkatkan akurasi keseluruhan dan justru merugikan pada kondisi berkabut.** Pada kondisi cerah, `CLAHE (C)` memberi sedikit peningkatan batas (`F1 = 0,8233` vs `0,7985`), namun pada kondisi berkabut `03052020`, `HE (E)` dan `Laplacian (F)` memperkuat artefak kabut menjadi *false positives* (`F1` turun dari `0,6504` pada `Alur A` menjadi `0,4729–0,4882`). Secara keseluruhan, **citra mentah (`Alur A`) memberikan generalisasi terbaik (`F1 = 0,7827` pada `test`, `0,7491` pada `eval6`)** karena *encoder* ResNet-34 mampu mempelajari representasi fitur yang tahan kabut secara langsung dari data mentah.

---

## 6. Kesimpulan Fase 2

1. Infrastruktur anotasi dan evaluasi spasial (`IoU`, `Precision`, `Recall`, `F1`, `PQ`) berhasil mengeliminasi masalah *error cancellation* yang tersembunyi pada evaluasi berbasis jumlah semata.
2. Pada **SAM 2.1 Tiny *Zero-Shot***, preprocessing (`Alur F`) memperbaiki akurasi secara nyata pada citra cerah (`F1 = 0,4912`, `MAPE = 11,13%`), tetapi tidak mampu mengatasi citra berkabut tebal (`F1 = 0,0856`).
3. Pada **ResNet34-U-Net + *Watershed*** yang dilatih per alur, **Alur A (tanpa preprocessing)** menjadi alur terbaik secara keseluruhan (`test F1 = 0,7827`, `PQ = 0,6478`), mengonfirmasi bahwa jaringan konvolusional modern belajar mengekstrak batas petak secara end-to-end dan lebih tangguh terhadap kabut tanpa manipulasi kontras/penajaman buatan.
4. Untuk pengembangan selanjutnya, penambahan anotasi kelas khusus `kolam_luar` / `non_tambak` serta *post-processing* penyaringan rasio tepi tile dapat langsung menekan *false positive* di tepi gambar dan meningkatkan *Precision* dari ~0,67 menuju `> 0,85`.
