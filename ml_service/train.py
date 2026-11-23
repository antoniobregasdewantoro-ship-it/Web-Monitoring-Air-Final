import os
from urllib.parse import quote_plus
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split
from sqlalchemy import create_engine

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
ENV_PATH = os.path.join(PROJECT_ROOT, '.env')
MODEL_PATH = os.path.join(BASE_DIR, 'model_prediksi_tren.pkl')


def get_db_config():
    """Baca konfigurasi database dari file .env Laravel jika tersedia."""
    config = {
        'DB_HOST': '127.0.0.1',
        'DB_PORT': '3306',
        'DB_DATABASE': 'db_water',
        'DB_USERNAME': 'root',
        'DB_PASSWORD': '',
    }
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, val = line.split('=', 1)
                    key = key.strip()
                    val = val.strip().strip('"').strip("'")
                    if key in config:
                        config[key] = val
    return config


def load_data_from_db():
    """Tarik data sensor langsung dari database MySQL."""
    cfg = get_db_config()
    host = cfg['DB_HOST']
    port = cfg['DB_PORT']
    user = cfg['DB_USERNAME']
    password = quote_plus(cfg['DB_PASSWORD'])
    dbname = cfg['DB_DATABASE']

    connection_uri = f"mysql+pymysql://{user}:{password}@{host}:{port}/{dbname}"
    print(f"🔌 Menghubungkan ke database '{dbname}' di {host}:{port}...")

    engine = create_engine(connection_uri)
    query = """
        SELECT ph, suhu, tds, kekeruhan, created_at 
        FROM sensors 
        ORDER BY created_at ASC
    """
    df = pd.read_sql(query, con=engine)
    return df


# 1. Load Data
try:
    df = load_data_from_db()
    print(f"✅ Berhasil mengambil {len(df)} baris data langsung dari database!")
except Exception as e:
    print(f"❌ Gagal mengambil data dari database: {e}")
    print("Pastikan database MySQL aktif dan tabel 'sensors' tersedia.")
    exit(1)

if len(df) < 10:
    print(f"❌ Error: Jumlah data di database terlalu sedikit ({len(df)} baris). Minimal butuh 10 baris untuk training.")
    exit(1)

# Sortir berdasarkan waktu agar perhitungan delta akurat
if 'created_at' in df.columns:
    df['created_at'] = pd.to_datetime(df['created_at'])
    df = df.sort_values('created_at').reset_index(drop=True)

# 2. Hitung Fitur Selisih Tren Delta (t - (t-1))
df['ph_delta'] = df['ph'].diff()
df['suhu_delta'] = df['suhu'].diff()
df['tds_delta'] = df['tds'].diff()
df['kekeruhan_delta'] = df['kekeruhan'].diff()

# 3. Buat Kolom Target Masa Depan (t -> t+1)
df['ph_next'] = df['ph'].shift(-1)
df['suhu_next'] = df['suhu'].shift(-1)
df['tds_next'] = df['tds'].shift(-1)
df['kekeruhan_next'] = df['kekeruhan'].shift(-1)

# Hapus baris NaN (baris pertama karena diff() dan baris terakhir karena shift(-1))
feature_cols = ['ph', 'suhu', 'tds', 'kekeruhan', 'ph_delta', 'suhu_delta', 'tds_delta', 'kekeruhan_delta']
target_cols = ['ph_next', 'suhu_next', 'tds_next', 'kekeruhan_next']

df_clean = df.dropna(subset=feature_cols + target_cols).copy()

if len(df_clean) < 5:
    print("❌ Error: Data bersih setelah kalkulasi tren tidak mencukupi.")
    exit(1)

# 4. Pisahkan Fitur Input dan Target Prediksi
X = df_clean[feature_cols]
y = df_clean[target_cols]

# 5. Bagi Data Training dan Testing
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 6. Latih Model ML Regresi Multi-Output
model = RandomForestRegressor(n_estimators=100, random_state=42)
model.fit(X_train, y_train)

# 7. Evaluasi Performa Model
y_pred = model.predict(X_test)
mae_per_param = mean_absolute_error(y_test, y_pred, multioutput='raw_values')
r2_per_param = r2_score(y_test, y_pred, multioutput='raw_values')

print("\n--- Laporan Evaluasi Model ML Berbasis Tren Delta (Sumber: Database) ---")
for col_name, mae_val, r2_val in zip(y.columns, mae_per_param, r2_per_param):
    print(f"Target: {col_name:<15} | MAE: {mae_val:.4f} | R2 Score: {r2_val:.4f}")

# 8. Simpan Model ML
joblib.dump(model, MODEL_PATH)
print(f"\n✅ Model ML Berbasis Tren Delta berhasil diperbarui dan disimpan di '{MODEL_PATH}'!")
