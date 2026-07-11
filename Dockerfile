# Gunakan base image Python yang ringan
FROM python:3.10-slim

# Install dependency sistem yang dibutuhkan oleh OpenCV / Pillow / ReportLab
RUN apt-get update && apt-get install -y \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Tentukan working directory di dalam container
WORKDIR /app

# Salin file requirements terlebih dahulu agar bisa di-cache oleh Docker
COPY requirements.txt .

# Install library Python
RUN pip install --no-cache-dir -r requirements.txt

# Salin seluruh isi direktori proyek ke dalam container
COPY . .

# Buat folder uploads jika belum ada dan beri akses write
RUN mkdir -p static/uploads && chmod -R 777 static/uploads

# Buka port 7860 (Port standar untuk Hugging Face Spaces)
EXPOSE 7860

# Jalankan Flask menggunakan Gunicorn pada port 7860
CMD ["gunicorn", "-b", "0.0.0.0:7860", "app:app"]