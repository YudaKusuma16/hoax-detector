# HoaxLens ID — Deteksi Hoaks Berita Indonesia

Aplikasi & Chrome Extension pendeteksi hoaks berita Indonesia dengan arsitektur terpisah:

```text
web-deteksi-hoax-dep/
├── frontend/           # Web Dashboard (Vue 3 + Vite) -> Deploy ke Vercel
├── backend/            # REST API & Database (Laravel) -> Deploy ke Render
├── ml-service/         # Inference Microservice (FastAPI + SVM TF-IDF + Gemini) -> Deploy ke Render
└── chrome-extensions/  # Chrome Extension (Manifest V3)
```

---

## Panduan Deployment

### 1. ML Service (`ml-service/`) -> Render (Docker)
- **Root Directory**: `ml-service`
- **Environment**: Docker (menggunakan `ml-service/Dockerfile`)
- **Environment Variables**:
  - `GEMINI_API_KEY`: API key Google Gemini (opsional, untuk penalaran AI & verifikasi multibahasa)
- **Health Check Path**: `/health`

### 2. Backend (`backend/`) -> Render (Docker)
- **Root Directory**: `backend`
- **Environment**: Docker (menggunakan `backend/Dockerfile`)
- **Environment Variables**:
  - `APP_KEY`: Hasil dari `php artisan key:generate --show`
  - `APP_ENV`: `production`
  - `APP_DEBUG`: `false`
  - `DB_CONNECTION`: `pgsql` / `mysql` / `sqlite` (sesuai database yang dipakai)
  - `ML_SERVICE_URL`: URL publik `ml-service` dari Render (contoh: `https://hoaxlens-ml.onrender.com`)
  - `GEMINI_API_KEY`: API key Google Gemini (opsional)
- **Health Check Path**: `/up`

### 3. Frontend (`frontend/`) -> Vercel
- **Root Directory**: `frontend`
- **Framework Preset**: Vite
- **Build Command**: `npm run build`
- **Output Directory**: `dist`
- **Environment Variables**:
  - `VITE_API_BASE_URL`: `https://<url-backend-render>.onrender.com/api`

### 4. Chrome Extension (`chrome-extensions/`)
1. Buka `chrome://extensions/` dan aktifkan **Developer mode**.
2. Klik **Load unpacked** lalu pilih folder `chrome-extensions/`.
3. Untuk mengarahkan extension ke backend produksi di Render, atur `apiBaseUrl` pada `chrome.storage.local` (atau ubah `DEFAULT_API_BASE` di `popup.js` & `background.js`).

---

## Menjalankan Secara Lokal

1. **ML Service** (Port 5000):
   ```bash
   cd ml-service
   pip install -r requirements.txt
   uvicorn ml_server:app --host 127.0.0.1 --port 5000
   ```
2. **Backend Laravel** (Port 8000):
   ```bash
   cd backend
   php artisan migrate
   php artisan serve
   ```
3. **Frontend Vue 3** (Port 5173):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
