from flask import Flask, render_template, request, send_file, redirect, url_for
import os
import uuid
import io
import json
import base64
import numpy as np
from datetime import datetime
import csv

from tensorflow.keras.models import load_model
from tensorflow.keras.preprocessing import image

from reportlab.platypus import SimpleDocTemplate, Paragraph, Image as RLImage, Spacer
from reportlab.lib.styles import getSampleStyleSheet

app = Flask(__name__)

# ===============================
# FOLDER UPLOAD
# ===============================
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ===============================
# CSV AUTO
# ===============================
CSV_FILE = 'history.csv'

def create_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                'filename',
                'original_name',
                'label',
                'confidence',
                'time'
            ])

create_csv()

# ===============================
# MODEL
# ===============================
model = load_model('model/cnn_model.h5', compile=False)
model.compile(
    optimizer='adam',
    loss='categorical_crossentropy',
    metrics=['accuracy']
)

# ===============================
# LABEL
# ===============================
with open('model/labels.json') as f:
    class_indices = json.load(f)

labels = {v: k for k, v in class_indices.items()}

# ===============================
# HISTORY
# ===============================
history_data = []

# ===============================
# VALIDASI FILE
# ===============================
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ===============================
# ROUTE
# ===============================
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/history')
def history():
    return render_template('history.html', history=history_data)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/settings')
def settings():
    return render_template('settings.html')

# ===============================
# HAPUS SEMUA HISTORY
# ===============================
@app.route('/clear-history')
def clear_history():
    for item in history_data:
        if os.path.exists(item['image']):
            try:
                os.remove(item['image'])
            except:
                pass

    history_data.clear()
    return redirect(url_for('history'))

# ===============================
# HAPUS 1 ITEM
# ===============================
@app.route('/delete-item/<int:index>')
def delete_item(index):
    if 0 <= index < len(history_data):

        image_path = history_data[index]['image']

        if os.path.exists(image_path):
            try:
                os.remove(image_path)
            except:
                pass

        history_data.pop(index)

    return redirect(url_for('history'))

# ===============================
# PREDICT
# ===============================
@app.route('/predict', methods=['POST'])
def predict():

    filepath = None
    original_filename = None

    # CAMERA
    if 'image_data' in request.form and request.form['image_data'] != "":
        image_data = request.form['image_data']
        header, encoded = image_data.split(",", 1)
        img_bytes = base64.b64decode(encoded)

        filename = str(uuid.uuid4()) + ".jpg"
        original_filename = "camera_capture.jpg"

        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)

        with open(filepath, "wb") as f:
            f.write(img_bytes)

    # UPLOAD
    elif 'image' in request.files:
        file = request.files['image']

        if file.filename == '':
            return "File kosong!"

        if not allowed_file(file.filename):
            return "File harus berupa gambar!"

        original_filename = file.filename

        ext = file.filename.rsplit('.', 1)[1].lower()
        filename = str(uuid.uuid4()) + '.' + ext

        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)

    else:
        return "Tidak ada input!"

    # PREPROCESS
    img = image.load_img(filepath, target_size=(150, 150))
    img_array = image.img_to_array(img)
    img_array = np.expand_dims(img_array, axis=0) / 255.0

    # PREDIKSI
    prediction = model.predict(img_array)
    predicted_index = int(np.argmax(prediction))

    predicted_class = labels.get(predicted_index, "Tidak diketahui")
    confidence = round(float(np.max(prediction)) * 100, 2)

    time_now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # HISTORY
    history_data.append({
        "image": filepath,
        "original_name": original_filename,
        "label": predicted_class,
        "confidence": confidence,
        "time": time_now
    })

    # SIMPAN CSV OTOMATIS
    with open(CSV_FILE, mode='a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            filename,
            original_filename,
            predicted_class,
            confidence,
            time_now
        ])

    return render_template(
        'result.html',
        label=predicted_class,
        confidence=confidence,
        image_path=filepath
    )

# ===============================
# DOWNLOAD TXT
# ===============================
@app.route('/download-result')
def download_result():
    label = request.args.get('label', 'Tidak diketahui')
    confidence = request.args.get('confidence', '0')

    content = f"""
HASIL PREDIKSI CNN
========================
Label      : {label}
Confidence : {confidence}%
========================
"""

    buffer = io.BytesIO()
    buffer.write(content.encode())
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name='hasil.txt',
        mimetype='text/plain'
    )

# ===============================
# DOWNLOAD PDF (1 DATA)
# ===============================
@app.route('/download-pdf')
def download_pdf():
    label = request.args.get('label', 'Tidak diketahui')
    confidence = request.args.get('confidence', '0')
    image_path = request.args.get('image')

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()

    elements = [
        Paragraph("HASIL PREDIKSI CNN", styles['Title']),
        Spacer(1, 15),
        Paragraph(f"<b>Label:</b> {label}", styles['Normal']),
        Paragraph(f"<b>Confidence:</b> {confidence}%", styles['Normal']),
        Spacer(1, 20)
    ]

    if image_path and os.path.exists(image_path):
        try:
            elements.append(RLImage(image_path, width=250, height=250))
        except:
            elements.append(
                Paragraph("Gambar tidak dapat ditampilkan", styles['Normal'])
            )

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="hasil_prediksi.pdf",
        mimetype='application/pdf'
    )

# ===============================
# DOWNLOAD PDF (SEMUA DATA)
# ===============================
@app.route('/download-all-pdf')
def download_all_pdf():
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer)
    styles = getSampleStyleSheet()

    elements = [
        Paragraph("RIWAYAT PREDIKSI CNN", styles['Title']),
        Spacer(1, 20)
    ]

    for item in history_data:
        elements.append(
            Paragraph(
                f"<b>Nama File:</b> {item.get('original_name','-')}",
                styles['Normal']
            )
        )
        elements.append(
            Paragraph(f"<b>Label:</b> {item['label']}", styles['Normal'])
        )
        elements.append(
            Paragraph(
                f"<b>Confidence:</b> {item['confidence']}%",
                styles['Normal']
            )
        )
        elements.append(
            Paragraph(f"<b>Waktu:</b> {item['time']}", styles['Normal'])
        )
        elements.append(Spacer(1, 10))

        if os.path.exists(item['image']):
            try:
                elements.append(
                    RLImage(item['image'], width=200, height=200)
                )
            except:
                elements.append(
                    Paragraph("Gambar error", styles['Normal'])
                )

        elements.append(Spacer(1, 20))

    doc.build(elements)
    buffer.seek(0)

    return send_file(
        buffer,
        as_attachment=True,
        download_name="riwayat_prediksi.pdf",
        mimetype='application/pdf'
    )

# ===============================
# DOWNLOAD CSV
# ===============================
@app.route('/download-csv')
def download_csv():
    return send_file(
        CSV_FILE,
        as_attachment=True,
        download_name='history_prediksi.csv',
        mimetype='text/csv'
    )

# ===============================
# RUN
# ===============================
if __name__ == '__main__':
    app.run(debug=True)