# HoaxLens ID — Sistem Deteksi Hoaks Berita Indonesia

**HoaxLens ID** adalah platform verifikasi fakta dan deteksi hoaks berita Indonesia yang tersedia dalam bentuk **Web Dashboard** dan **Chrome Extension (Manifest V3)**. Sistem ini menggabungkan model Machine Learning (**TF-IDF + Calibrated Linear SVM**), ekstraksi artikel otomatis dari URL berita, analisis tingkat kalimat (*sentence-level highlighting*), serta penalaran investigatif berbasis **Google Gemini AI**.

---

## 1. Fitur Website (`frontend/`)

Web dashboard dibangun menggunakan **Vue 3 + Vite** dan terhubung ke REST API Laravel.

1. **Verifikasi Berita via Tautan (URL Reader & Scraper)**
   - Menempelkan URL artikel berita online untuk mengekstrak judul, nama situs, penulis, tanggal terbit, gambar utama, dan isi berita secara otomatis menggunakan `BeautifulSoup`.
2. **Verifikasi Naskah Berita Manual & Preset Uji Cepat**
   - Memeriksa teks berita, kutipan artikel, atau pesan berantai WhatsApp secara langsung.
   - Dilengkapi contoh preset siap uji (`hoax_bansos`, `hoax_kesehatan`, `valid_ekonomi`, `valid_bmkg`).
3. **Sorotan Kalimat Berisiko (*Sentence-Level Highlighting*)**
   - Setiap kalimat dalam artikel diberi skor probabilitas hoaks dan dikelompokkan ke dalam 3 tingkat risiko:
     - **Tinggi (Merah)**: Indikasi kuat hoaks / klaim manipulatif.
     - **Sedang (Kuning)**: Mencurigakan / perlu verifikasi lanjutan.
     - **Rendah (Hijau)**: Aman / bernada faktual resmi.
   - Setiap kalimat menampilkan kata/frasa pemicu (*trigger words*) yang paling memengaruhi prediksi model.
4. **Penalaran Investigatif AI (*Explainable AI* — Google Gemini)**
   - Menghasilkan ringkasan inti klaim, kesesuaian dengan fakta resmi, analisis indikator bahasa, dan saran verifikasi.
   - Mendukung deteksi bahasa otomatis: teks berbahasa Inggris/asing akan diarahkan ke verifier multibahasa Gemini.
5. **Riwayat & Statistik Database**
   - **Tab Riwayat**: Menampilkan hingga 50 riwayat analisis terbaru beserta detail skor per kalimat dan opsi hapus riwayat.
   - **Tab Statistik**: Menampilkan total pemindaian, jumlah berita hoaks vs valid, rata-rata tingkat keyakinan (*confidence*), dan daftar domain media yang paling sering diperiksa.
6. **Ekspor & Berbagi**
   - Menyalin ringkasan hasil verifikasi yang siap dibagikan ke WhatsApp.
   - Mencetak atau menyimpan laporan analisis dalam format PDF.

---

## 2. Fitur Chrome Extension (`chrome-extensions/`)

Ekstensi browser berbasis **Chrome Manifest V3** untuk memeriksa berita langsung saat menjelajah internet:

1. **Pemindaian Halaman Aktif (Tab URL Scanner)**
   - Membaca URL tab browser yang sedang dibuka dan langsung mengirimkannya ke backend untuk dianalisis tanpa perlu menyalin tautan secara manual.
2. **Pemindaian Teks Manual di Popup**
   - Input judul dan isi teks berita langsung dari popup ekstensi dengan animasi progres pemindaian dan tampilan gauge skor keyakinan.
3. **Cek Cepat via Klik Kanan (*Context Menu*)**
   - Blok teks di halaman web mana pun $\rightarrow$ klik kanan $\rightarrow$ pilih **"Periksa Hoaks dengan HoaxLens ID"** $\rightarrow$ hasil deteksi (HOAX/VALID beserta persentase) muncul melalui notifikasi Chrome dan tersimpan ke popup.
4. **Pengaturan Tema & Status Layanan**
   - Mendukung mode terang/gelap (*dark mode*), pengecekan status koneksi backend secara real-time, serta tautan langsung menuju Web Dashboard.

---

## 3. Arsitektur Sistem

Projek ini dipisahkan menjadi 4 folder layanan independen agar mudah dikembangkan dan di-deploy secara terpisah:

```text
+-----------------------+        REST API (/api/*)        +------------------------+
|   Web Dashboard       | ------------------------------> |   Backend API          |
|   frontend/ (Vue 3)   |                                 |   backend/ (Laravel)   |
+-----------------------+                                 +------------------------+
                                                               |              |
+-----------------------+        REST API (/api/*)             |              | Eloquent ORM
|   Chrome Extension    | -------------------------------------+              v
|   chrome-extensions/  |                                      |     +-------------------+
+-----------------------+                                      |     | Database          |
                                                               |     | (PostgreSQL/MySQL |
                                                               |     |  /SQLite)         |
                                                               |     +-------------------+
                                                               |
                                           HTTP POST /analyze  |
                                                               v
                                                  +------------------------+
                                                  |   ML Microservice      |
                                                  |   ml-service/          |
                                                  |   (FastAPI + SVM +     |
                                                  |    Gemini API)         |
                                                  +------------------------+
```

### Rincian Tiap Layanan
- **`frontend/`**: Single Page Application (Vue 3 + Vite + Axios + Marked) yang membaca variabel `VITE_API_BASE_URL`. Siap deploy ke **Vercel**.
- **`backend/`**: REST API Laravel (PHP 8.4) dengan endpoint `/api/analyze-url`, `/api/analyze-text`, `/api/gemini-reasoning`, `/api/history`, `/api/history/{id}`, `/api/stats`, dan `/api/examples`. Menyimpan hasil analisis ke tabel `articles` dan `article_sentences`, lalu meneruskan permintaan inferensi ke `ml-service` melalui `ML_SERVICE_URL`. Siap deploy ke **Render (Docker)**.
- **`ml-service/`**: Layanan inferensi persisten berbasis **FastAPI + Uvicorn** yang memuat model ke memori saat startup (`lifespan`) agar tidak terjadi *cold-start* berulang. Menyediakan endpoint `GET /health`, `POST /reload`, dan `POST /analyze`. Siap deploy ke **Render (Docker)**.
- **`chrome-extensions/`**: Ekstensi Chrome Manifest V3 (`manifest.json`, `popup.html`, `popup.js`, `popup.css`, `background.js`).

---

## 4. Arsitektur Model Machine Learning & AI

Mesin deteksi pada `ml-service/` menggunakan pendekatan *hybrid* antara model klasifikasi diskriminatif yang cepat dan LLM generatif untuk penalaran:

1. **Preprocessing Teks (`ml-service/src/text_preprocessing.py`)**
   - Pembersihan teks bahasa Indonesia (normalisasi huruf, pembersihan karakter/URL/tanda baca berlebih, serta tokenisasi).
2. **Ekstraksi Fitur & Klasifikasi (`saved_models/svm_tfidf_pipeline.joblib`)**
   - **TF-IDF Vectorizer**: Mengubah teks dan n-gram menjadi representasi vektor bobot kata.
   - **Calibrated Linear SVM (`LinearSVC` + `CalibratedClassifierCV`)**: Memprediksi kelas `HOAX` atau `VALID` beserta skor probabilitas terkalibrasi (`prob_hoax`, `prob_valid`, `confidence`).
3. **Interpretabilitas (*Feature Attribution*)**
   - Mengambil koefisien bobot dari `LinearSVC` untuk mengidentifikasi kata/n-gram pemicu teratas (*top hoax words* dan *top valid words*) baik di level dokumen maupun di tiap kalimat.
4. **Analisis Tingkat Kalimat (*Sentence-Level Risk Scoring*)**
   - Teks artikel dipecah per kalimat menggunakan `split_into_sentences()`, lalu setiap kalimat dinilai probabilitas hoaksnya secara individual untuk menghasilkan *risk tier* (`high`, `medium`, `low`).
5. **Penalaran Generatif & Multibahasa (`ml-service/src/models/generative_reasoner.py`)**
   - Menggunakan **Google Gemini API** (`google-genai`) untuk menghasilkan penjelasan cek fakta terstruktur dan menangani artikel berbahasa Inggris/asing.

---

## 5. Struktur Folder

```text
web-deteksi-hoax-dep/
├── frontend/                   # Web Dashboard (Vue 3 + Vite) -> Vercel
│   ├── src/App.vue
│   ├── vercel.json
│   └── package.json
├── backend/                    # REST API & Database (Laravel) -> Render
│   ├── app/Http/Controllers/ArticleController.php
│   ├── app/Models/
│   ├── database/migrations/
│   ├── routes/api.php
│   └── Dockerfile
├── ml-service/                 # ML Inference Service (FastAPI) -> Render
│   ├── ml_server.py
│   ├── requirements.txt
│   ├── Dockerfile
│   ├── saved_models/svm_tfidf_pipeline.joblib
│   └── src/
│       ├── detector_service.py
│       ├── news_extractor.py
│       ├── text_preprocessing.py
│       └── models/generative_reasoner.py
└── chrome-extensions/          # Chrome Extension (Manifest V3)
    ├── manifest.json
    ├── background.js
    ├── popup.html
    ├── popup.js
    └── popup.css
```

---

## 6. Menjalankan Secara Lokal

1. **ML Service** (Port `5000`):
   ```bash
   cd ml-service
   pip install -r requirements.txt
   uvicorn ml_server:app --host 127.0.0.1 --port 5000
   ```
2. **Backend Laravel** (Port `8000`):
   ```bash
   cd backend
   php artisan migrate
   php artisan serve
   ```
3. **Frontend Vue 3** (Port `5173`):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
4. **Chrome Extension**:
   - Buka `chrome://extensions/` $\rightarrow$ aktifkan **Developer mode** $\rightarrow$ klik **Load unpacked** $\rightarrow$ pilih folder `chrome-extensions/`.

---

## 7. Ringkasan Deployment (Vercel & Render)

1. **`ml-service/` $\rightarrow$ Render (Docker)**: Root Directory `ml-service`, Health Check `/health`, env `GEMINI_API_KEY`.
2. **`backend/` $\rightarrow$ Render (Docker)**: Root Directory `backend`, Health Check `/up`, env `APP_KEY`, `APP_ENV=production`, `APP_DEBUG=false`, `DB_CONNECTION=pgsql`, `DB_URL`, `ML_SERVICE_URL`, `GEMINI_API_KEY`.
3. **`frontend/` $\rightarrow$ Vercel (Vite)**: Root Directory `frontend`, env `VITE_API_BASE_URL=https://<url-backend>.onrender.com/api`.
4. **`chrome-extensions/`**: Arahkan `DEFAULT_API_BASE` di `popup.js` & `background.js` ke URL Render backend dan tautan dashboard di `popup.html` ke URL Vercel.
