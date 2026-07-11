import os
import gdown
import uuid
import io
import json
import base64
import csv
import numpy as np
from datetime import datetime

from flask import Flask, render_template, request, send_file, redirect, url_for
from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image

from reportlab.platypus import SimpleDocTemplate, Paragraph, Image as RLImage, Spacer, PageBreak
from reportlab.lib.styles import getSampleStyleSheet

# IMPORT UNTUK MYSQL XAMPP
import mysql.connector

app = Flask(__name__)

# ===============================
# CONFIG
# ===============================
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# CONFIG DATABASE XAMPP
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '', # Bawaan XAMPP biasanya kosong
    'database': 'db_cnn_classifier'
}

# ===============================
# CSV & HISTORY CONFIG
# ===============================
CSV_FILE = 'history.csv'
history_data = [] 

def create_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['filename', 'original_name', 'label', 'confidence', 'time'])

def load_csv_to_history():
    global history_data
    history_data.clear()
    if os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                history_data.append({
                    "image": row['filename'],
                    "original_name": row['original_name'],
                    "label": row['label'],
                    "confidence": float(row['confidence']) if row['confidence'] else 0.0,
                    "time": row['time']
                })

# Jalankan inisialisasi awal CSV
create_csv()
load_csv_to_history()

# ===============================
# 🚀 PENGUNDUHAN & PEMUATAN MODEL CNN
# ===============================
# Pastikan folder 'model' tempat menaruh file .h5 sudah dibuat
os.makedirs('model', exist_ok=True)
model_path = 'model/cnn_model.h5'

# Logika untuk mengunduh model secara otomatis jika belum ada di server cloud
if not os.path.exists(model_path):
    print("Mengunduh file model CNN dari Google Drive...")
    file_id = '1AI1F4VzoJETUwcJc-LYx9vVQYo7dG83d'
    url = f'https://drive.google.com/uc?id={file_id}'
    
    try:
        gdown.download(url, model_path, quiet=False)
    except Exception as e:
        print(f"Gagal mengunduh model dari Google Drive: {e}")

# Memuat model TensorFlow setelah dipastikan terunduh
print("Memuat model TensorFlow...")
model = load_model(model_path, compile=False)
model.compile(optimizer='adam', loss='categorical_crossentropy', metrics=['accuracy'])

# Memuat index label kelas
with open('model/labels.json') as f:
    class_indices = json.load(f)

labels = {v: k for k, v in class_indices.items()}

# ===============================
# VALIDASI
# ===============================
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ===============================
# ROUTES
# ===============================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/settings')
def settings():
    return render_template('settings.html')

@app.route('/upload')
def upload():
    return render_template('upload.html')

@app.route('/history')
def history():
    return render_template('history.html', history=history_data)

@app.route('/clear-history')
def clear_history():
    # 1. Hapus file fisik gambar
    for item in history_data:
        path = os.path.join(app.config['UPLOAD_FOLDER'], item['image'])
        if os.path.exists(path):
            try: os.remove(path)
            except: pass

    # 2. Kosongkan array lokal
    history_data.clear()
    
    # 3. Kosongkan file CSV
    with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['filename', 'original_name', 'label', 'confidence', 'time'])
        
    # 4. KOSONGKAN TABEL DATABASE DI XAMPP
    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        cursor.execute("TRUNCATE TABLE tb_history")
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error Database: {e}")
        
    return redirect(url_for('history'))

@app.route('/delete-item/<int:index>')
def delete_item(index):
    if 0 <= index < len(history_data):
        # Ambil filename item yang mau dihapus untuk query database nanti
        target_filename = history_data[index]['image']

        # 1. Hapus file fisik gambar
        path = os.path.join(app.config['UPLOAD_FOLDER'], target_filename)
        if os.path.exists(path):
            try: os.remove(path)
            except: pass

        # 2. Hapus dari array lokal
        history_data.pop(index)

        # 3. Tulis ulang file CSV
        with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['filename', 'original_name', 'label', 'confidence', 'time'])
            for item in history_data:
                writer.writerow([item['image'], item['original_name'], item['label'], item['confidence'], item['time']])

        # 4. HAPUS DATA DARI DATABASE XAMPP
        try:
            conn = mysql.connector.connect(**db_config)
            cursor = conn.cursor()
            query = "DELETE FROM tb_history WHERE filename = %s"
            cursor.execute(query, (target_filename,))
            conn.commit()
            cursor.close()
            conn.close()
        except Exception as e:
            print(f"Error Database: {e}")

    return redirect(url_for('history'))

# ===============================
# PREDICT
# ===============================
@app.route('/predict', methods=['POST'])
def predict():
    filepath = None
    original_filename = None

    if 'image_data' in request.form and request.form['image_data'] != "":
        image_data = request.form['image_data']
        header, encoded = image_data.split(",", 1)
        img_bytes = base64.b64decode(encoded)

        filename = str(uuid.uuid4()) + ".jpg"
        original_filename = "camera_capture.jpg"
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        with open(filepath, "wb") as f:
            f.write(img_bytes)

    elif 'image' in request.files:
        file = request.files['image']
        if file.filename == '':
            return "File kosong!"
        if not allowed_file(file.filename):
            return "File harus gambar!"

        original_filename = file.filename
        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = str(uuid.uuid4()) + '.' + ext

        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
    else:
        return "Tidak ada input!"

    img = image.load_img(filepath, target_size=(150, 150))
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0) / 255.0

    prediction = model.predict(img_array)
    predicted_index = int(np.argmax(prediction))

    predicted_class = labels.get(predicted_index, "Tidak diketahui")
    confidence = round(float(np.max(prediction)) * 100, 2)

    filename_only = os.path.basename(filepath)
    time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Simpan ke array lokal
    history_data.append({
        "image": filename_only,
        "original_name": original_filename,
        "label": predicted_class,
        "confidence": confidence,
        "time": time_now
    })

    # 2. Simpan ke file CSV
    with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([filename_only, original_filename, predicted_class, confidence, time_now])

    # 3. SIMPAN KE DATABASE XAMPP (MYSQL)
    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        query = """INSERT INTO tb_history (filename, original_name, label, confidence, time) 
                   VALUES (%s, %s, %s, %s, %s)"""
        values = (filename_only, original_filename, predicted_class, confidence, time_now)
        cursor.execute(query, values)
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error Database: {e}")

    return render_template(
        'result.html',
        label=predicted_class,
        confidence=confidence,
        image_path=filename_only,
        original_name=original_filename
    )

# ===============================
# DOWNLOAD SATU PDF
# ===============================
@app.route('/download-pdf')
def download_pdf():
    label = request.args.get('label', '-')
    confidence = request.args.get('confidence', '0')
    image_name = request.args.get('image')
    original_name = request.args.get('original_name', '-')

    image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_name)

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()

    elements = [
        Paragraph("HASIL PREDIKSI CNN", styles['Title']),
        Spacer(1, 15),
        Paragraph(f"<b>Nama File:</b> {original_name}", styles['Normal']),
        Paragraph(f"<b>Label:</b> {label}", styles['Normal']),
        Paragraph(f"<b>Confidence:</b> {confidence}%", styles['Normal']),
        Spacer(1, 20)
    ]

    if image_name and os.path.exists(image_path):
        try: elements.append(RLImage(image_path, width=250, height=250))
        except: pass

    doc.build(elements)
    buffer.seek(0)

    filename_download = f"{original_name}_{label}.pdf".replace(" ", "_")
    return send_file(buffer, as_attachment=True, download_name=filename_download, mimetype='application/pdf')

# ===============================
# DOWNLOAD SEMUA PDF
# ===============================
@app.route('/download-all-pdf')
def download_all_pdf():
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()
    elements = []

    for i, item in enumerate(history_data):
        elements.append(Paragraph("HASIL PREDIKSI CNN", styles['Title']))
        elements.append(Spacer(1, 15))
        elements.append(Paragraph(f"<b>Nama File:</b> {item['original_name']}", styles['Normal']))
        elements.append(Paragraph(f"<b>Label:</b> {item['label']}", styles['Normal']))
        elements.append(Paragraph(f"<b>Confidence:</b> {item['confidence']}%", styles['Normal']))
        elements.append(Spacer(1, 15))

        image_path = os.path.join(app.config['UPLOAD_FOLDER'], item['image'])
        if os.path.exists(image_path):
            try: elements.append(RLImage(image_path, width=250, height=250))
            except: pass

        elements.append(Spacer(1, 30))
        if i < len(history_data) - 1:
            elements.append(PageBreak())

    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name="Semua_History_Prediksi.pdf", mimetype="application/pdf")

# ===============================
# DOWNLOAD CSV
# ===============================
@app.route('/download-csv')
def download_csv():
    return send_file(CSV_FILE, as_attachment=True, download_name="History_Prediksi.csv", mimetype="text/csv")

if __name__ == '__main__':
    app.run(debug=True)