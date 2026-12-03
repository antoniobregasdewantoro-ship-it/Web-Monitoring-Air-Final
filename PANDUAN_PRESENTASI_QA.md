# Panduan Tanya Jawab (Q&A) Presentasi Sistem Monitoring Tambak

Dokumen ini berisi daftar pertanyaan yang sering ditanyakan dosen penguji/pembimbing beserta kunci jawabannya, disesuaikan langsung dengan kode proyek Anda.

---

## Bagian 1: Logika Fuzzy & Penilaian Kualitas Air

### 1. Bagian mana yang menentukan status kualitas masing-masing parameter dan kualitas air?
* **Status per parameter (Normal / Waspada / Kritis):**  
  Ditentukan di `resources/views/dashboard.blade.php` pada fungsi JavaScript `evalPh()`, `evalSuhu()`, `evalTds()`, dan `evalKekeruhan()` berdasarkan ambang batas budidaya:
  * **pH:** Normal `6.5–8.5` | Waspada `6.0–6.5` atau `8.5–9.0` | Kritis `< 6.0` atau `> 9.0`
  * **Suhu:** Normal `26.0–31.0°C` | Waspada `24.0–26.0°C` atau `31.0–33.0°C` | Kritis `< 24.0°C` atau `> 33.0°C`
  * **TDS:** Normal `≤ 500 ppm` | Waspada `500–1000 ppm` | Kritis `> 1000 ppm`
  * **Kekeruhan:** Normal `≤ 20.0 NTU` | Waspada `20.0–50.0 NTU` | Kritis `> 50.0 NTU`
* **Skor & Status Kualitas Air Keseluruhan (Baik / Sedang / Buruk):**  
  Ditentukan di backend Laravel (`app/Http/Controllers/DashboardController.php`) pada fungsi `calculateFuzzyQuality($ph, $suhu, $tds, $ntu)`, lalu disimpan otomatis ke kolom `kualitas` pada tabel `sensors` di database MySQL.

---

### 2. Kok bisa skor kualitas airnya keluar angka tertentu (misalnya 87.59, 58.5, atau 18.75)? Dapatnya dari mana?
**Jawaban:**  
Angka skor tersebut berasal dari perhitungan **Logika Fuzzy Metode Mamdani** dengan **Defuzzifikasi Centroid** di fungsi `calculateFuzzyQuality()`.

Alur perhitungannya ada 3 tahap:
1. **Fuzzifikasi (`trapezoid()`):** Nilai sensor (pH, Suhu, TDS, Kekeruhan) dipetakan ke kurva trapesium untuk mendapatkan derajat keanggotaan pada kategori *Normal*, *Waspada*, dan *Kritis*.
2. **Inferensi (Rule Base):**
   * Semua parameter Normal $\rightarrow$ mengaktifkan himpunan output **Baik** (`70–100`).
   * Ada parameter Waspada (tanpa Kritis) $\rightarrow$ mengaktifkan himpunan output **Sedang/Cukup** (`40–75`).
   * Ada minimal 1 parameter Kritis $\rightarrow$ mengaktifkan himpunan output **Buruk** (`0–45`).
3. **Defuzzifikasi Centroid:** Sistem menghitung titik tengah luas area grafik output dari `x = 0` sampai `100` dengan rumus:
   $$\text{Skor} = \frac{\sum (x \cdot \mu(x))}{\sum \mu(x)}$$
   Hasilnya: **Baik** ($\ge 75$), **Sedang** (`45–74`), dan **Buruk** (`< 45`).

---

## Bagian 2: Machine Learning (Prediksi 1 Jam ke Depan)

### 3. Metode / Algoritma Machine Learning apa yang digunakan? Kenapa memilih metode itu?
**Jawaban:**  
Kami menggunakan **Random Forest Regressor (Multi-Output Regression)** dari library `scikit-learn` (`ml_service/train.py`).

**Alasan memilih Random Forest:**
1. **Mendukung Multi-Output:** Bisa memprediksi 4 target parameter sekaligus (`ph_next`, `suhu_next`, `tds_next`, `kekeruhan_next`) dalam satu model.
2. **Tahan terhadap Noise / Outlier:** Data sensor IoT di lapangan terkadang memiliki lonjakan sesaat. Karena Random Forest menggabungkan banyak *Decision Tree* (`n_estimators=100`), hasilnya jauh lebih stabil daripada regresi linear biasa.
3. **Mampu Menangkap Pola Non-Linear:** Hubungan antar parameter air tambak (misalnya suhu naik memengaruhi pH dan kekeruhan) bersifat non-linear, dan Random Forest sangat baik memodelkan pola tersebut.

---

### 4. Dari mana data latih (training) Machine Learning diambil? Apakah masih pakai file CSV?
**Jawaban:**  
Tidak pakai CSV lagi. Script `ml_service/train.py` terhubung **langsung ke database MySQL (`db_water`)** pada tabel `sensors` menggunakan `SQLAlchemy` dan `PyMySQL`.  
Keuntungannya, model bisa dilatih ulang (*retrain*) kapan saja menggunakan data sensor riil terbaru yang masuk ke database tanpa perlu ekspor-impor file CSV secara manual.

---

### 5. Fitur (input) apa saja yang dipakai model ML untuk memprediksi?
**Jawaban:**  
Model menggunakan **8 fitur input berbasis tren delta** (*lag/delta features*):
1. Nilai parameter saat ini ($t$): `ph`, `suhu`, `tds`, `kekeruhan`.
2. Laju perubahan / selisih dari waktu sebelumnya ($t - (t-1)$): `ph_delta`, `suhu_delta`, `tds_delta`, `kekeruhan_delta`.

Dengan memasukkan nilai **delta**, model tidak hanya melihat angka saat ini, tetapi juga tahu apakah air sedang **naik tajam, turun drastis, atau stabil**.

---

### 6. Bagaimana cara mengukur performa / akurasi model ML-nya?
**Jawaban:**  
Pada `ml_service/train.py`, data dibagi menjadi **80% data latih (training)** dan **20% data uji (testing)** menggunakan `train_test_split`, lalu dievaluasi dengan dua metrik regresi:
1. **MAE (*Mean Absolute Error*):** Mengukur rata-rata selisih absolut antara nilai prediksi dan nilai aktual (semakin kecil semakin akurat).
2. **$R^2$ Score (*Coefficient of Determination*):** Mengukur seberapa baik model menjelaskan variasi data.

---

### 7. Kenapa memilih prediksi 1 jam ke depan? Kenapa tidak 5 menit atau 24 jam?
**Jawaban:**  
Rentang **1 jam** adalah *sweet spot* (waktu paling ideal):
* **Terlalu cepat (5–10 menit):** Petambak tidak punya cukup waktu untuk menyiapkan tindakan darurat di lapangan (menyalakan kincir, menebar kapur, atau menyiapkan sipon).
* **Terlalu jauh (12–24 jam):** Akurasi prediksi menurun karena faktor cuaca mendadak (misalnya hujan deras tiba-tiba).
* **1 Jam ke depan:** Cukup waktu bagi petambak untuk melakukan tindakan pencegahan (*preventif*), dan inersia tren sensor masih cukup akurat untuk diprediksi oleh Random Forest.

---

### 8. Bagaimana alur komunikasi antara Website Laravel dan Machine Learning Python?
**Jawaban:**  
Sistem menggunakan arsitektur **Microservice / REST API**:
1. **Laravel (PHP)** berperan sebagai aplikasi web utama, dashboard, penyimpan data sensor (MQTT), dan penghitung Fuzzy Logic.
2. **Flask (`ml_service/app.py`)** berperan sebagai server API ML yang berjalan di port `5000` dan memuat model `model_prediksi_tren.pkl`.
3. Saat tombol **"Cek Tindakan"** ditekan, `DashboardController.php` mengirim HTTP POST berisi 8 fitur sensor ke `http://127.0.0.1:5000/predict` (dikonfigurasi lewat `.env` `ML_SERVICE_URL`).
4. Python mengembalikan prediksi angka 1 jam ke depan beserta statusnya (`Baik` / `Sedang` / `Buruk`), lalu Laravel menggabungkannya dengan aturan **SOP Budidaya**.

---

## Bagian 3: Arsitektur Sistem & Hosting (VPS)

### 9. Apa bedanya Fuzzy Logic dan Machine Learning di sistem ini? Kenapa dipakai dua-duanya?
**Jawaban:**  
Keduanya saling melengkapi (**Hybrid AI**):
* **Fuzzy Logic** fokus menilai kondisi kualitas air **SAAT INI** secara presisi berdasarkan aturan baku budidaya, lalu menentukan **SOP Korektif**.
* **Machine Learning (Random Forest)** fokus meramal (*forecasting*) kondisi kualitas air **1 JAM KE DEPAN** berdasarkan pola tren data historis, lalu memberikan **Tindakan Preventif (Pencegahan)**.

---

### 10. Kalau website ini di-hosting, apakah Machine Learning-nya langsung aktif?
**Jawaban:**  
Karena sistem ini menggunakan 2 proses latar belakang (**MQTT Listener** untuk sensor IoT dan **Python Flask** untuk ML), hosting yang tepat adalah **VPS (Virtual Private Server)** berbasis Linux Ubuntu.  
Di dalam folder `ml_service/` sudah disiapkan file `requirements.txt` dan `tambak-ml.service` (konfigurasi *Systemd Linux*) agar server ML berjalan **otomatis 24/7**, langsung aktif saat VPS menyala, dan otomatis *restart* jika terjadi gangguan.
