from flask import Flask, render_template, request
import uuid
from werkzeug.utils import secure_filename
import os

UPLOAD_FOLDER = 'user-uploads'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
ALLOWED_AUDIO = {'mp3', 'wav', 'm4a'}

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs('static/reels', exist_ok=True)

# Ensure done.txt exists
if not os.path.exists("done.txt"):
    open("done.txt", "w").close()


def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def allowed_audio(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_AUDIO


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/create", methods=["GET", "POST"])
def create():
    my_id = str(uuid.uuid4())
    input_files = []

    if request.method == "POST":
        rec_id = request.form.get("uuid")
        desc = request.form.get("text")

        upload_path = os.path.join(app.config['UPLOAD_FOLDER'], rec_id)
        os.makedirs(upload_path, exist_ok=True)

        # Upload image files
        for key in request.files:
            if key == "music":
                continue  # handle separately below
            file = request.files[key]
            if file and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                file.save(os.path.join(upload_path, filename))
                input_files.append(filename)

        # ── Feature 3: Music Integration ──
        # Save uploaded background music (optional)
        if "music" in request.files:
            music_file = request.files["music"]
            if music_file and music_file.filename and allowed_audio(music_file.filename):
                music_filename = secure_filename(music_file.filename)
                music_save_path = os.path.join(upload_path, "music.mp3")
                music_file.save(music_save_path)
                print(f"🎵 Music saved: {music_save_path}")

        # Save description for TTS
        with open(os.path.join(upload_path, "desc.txt"), "w", encoding="utf-8") as f:
            f.write(desc if desc else "")

        # Generate initial input.txt (will be rewritten by ai_enhance_images)
        with open(os.path.join(upload_path, "input.txt"), "w", encoding="utf-8") as f:
            for fl in input_files:
                f.write(f"file '{fl}'\n")
                f.write("duration 2\n")

    return render_template("create.html", id=my_id)


@app.route("/gallery")
def gallery():
    reels = [f for f in os.listdir("static/reels") if f.endswith(".mp4")]
    return render_template("gallery.html", reels=reels)


if __name__ == "__main__":
    app.run(port=5001, debug=True)