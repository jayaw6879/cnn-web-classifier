// ===============================
// FILE NAME PREVIEW
// ===============================
document.addEventListener("DOMContentLoaded", function () {

    const fileInput = document.getElementById("fileInput");
    const fileNameText = document.getElementById("fileName");

    if (fileInput) {
        fileInput.addEventListener("change", function(){
            const fileName = this.files[0]?.name || "Belum ada file dipilih";
            fileNameText.innerText = fileName;
        });
    }

});


// ===============================
// LOADING AI
// ===============================
function showLoading() {
    const loading = document.getElementById("loadingAI");
    if (loading) {
        loading.classList.remove("d-none");
    }
}


// ===============================
// CAMERA CONTROL
// ===============================
let cameraStream = null;

function openCamera() {
    const section = document.getElementById("cameraSection");

    if (section) {
        section.style.display = "block";
    }

    if (cameraStream) return;

    navigator.mediaDevices.getUserMedia({ video: true })
    .then(stream => {
        cameraStream = stream;
        const video = document.getElementById('video');
        if (video) {
            video.srcObject = stream;
        }
    })
    .catch(() => {
        alert("Kamera tidak bisa diakses!");
    });
}

function closeCamera() {
    const section = document.getElementById("cameraSection");

    if (section) {
        section.style.display = "none";
    }

    if (cameraStream) {
        cameraStream.getTracks().forEach(track => track.stop());
        cameraStream = null;
    }
}


// ===============================
// CAPTURE IMAGE
// ===============================
function captureImage() {
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');

    if (!video || !canvas) return;

    const context = canvas.getContext('2d');

    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;

    context.drawImage(video, 0, 0);

    const dataURL = canvas.toDataURL('image/jpeg');

    const input = document.getElementById('image_data');
    if (input) {
        input.value = dataURL;
    }

    showLoading(); // 🔥 tampilkan loading

    document.getElementById('cameraForm').submit();
}