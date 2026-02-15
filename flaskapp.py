from flask import Flask, render_template, request, redirect, url_for, send_from_directory, flash
import sqlite3
import os
from werkzeug.utils import secure_filename

APP_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(APP_DIR, "users.db")

UPLOAD_FOLDER = os.path.join(APP_DIR, "uploads")
ALLOWED_EXTENSIONS = {"txt"}

app = Flask(__name__)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Needed for flash messages (optional, but helpful)
app.secret_key = "change-this-secret-key"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    # Adjust columns if your DB already exists with different schema
    conn = get_db()
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            firstname TEXT NOT NULL,
            lastname TEXT NOT NULL,
            email TEXT NOT NULL,
            address TEXT NOT NULL,
            uploaded_filename TEXT,
            uploaded_wordcount INTEGER
        )
    """)
    conn.commit()
    conn.close()

def allowed_file(filename: str) -> bool:
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def word_count_file(path: str) -> int:
    # Count words by splitting on whitespace
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()
    words = text.split()
    return len(words)

@app.route("/")
def index():
    return render_template("register.html")

# 4a + 4b: registration + store details
@app.route("/register", methods=["POST"])
def register():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    firstname = request.form.get("firstname", "").strip()
    lastname = request.form.get("lastname", "").strip()
    email = request.form.get("email", "").strip()
    address = request.form.get("address", "").strip()

    if not all([username, password, firstname, lastname, email, address]):
        flash("All fields are required.")
        return redirect(url_for("index"))

    conn = get_db()
    c = conn.cursor()
    try:
        c.execute("""
            INSERT INTO users (username, password, firstname, lastname, email, address)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (username, password, firstname, lastname, email, address))
        conn.commit()
    except sqlite3.IntegrityError:
        flash("Username already exists. Please choose a different one.")
        conn.close()
        return redirect(url_for("index"))

    conn.close()
    # 4c: redirect to display page
    return redirect(url_for("profile", username=username))

# 4c: display accepted details + upload area + word count + download button
@app.route("/profile/<username>")
def profile(username):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username = ?", (username,))
    user = c.fetchone()
    conn.close()

    if not user:
        return "User not found", 404

    return render_template("profile.html", user=user)

# 4d: re-login page form
@app.route("/relogin", methods=["GET"])
def relogin_form():
    return render_template("relogin.html")

# 4d: re-login submit -> retrieve info
@app.route("/relogin", methods=["POST"])
def relogin_submit():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE username = ? AND password = ?", (username, password))
    user = c.fetchone()
    conn.close()

    if not user:
        flash("Invalid username or password.")
        return redirect(url_for("relogin_form"))

    return redirect(url_for("profile", username=username))

# 4e: upload Limerick.txt, store it, compute word count, show on profile page
@app.route("/upload/<username>", methods=["POST"])
def upload(username):
    # basic user existence check
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT id FROM users WHERE username = ?", (username,))
    row = c.fetchone()
    if not row:
        conn.close()
        return "User not found", 404

    if "file" not in request.files:
        conn.close()
        flash("No file part in request.")
        return redirect(url_for("profile", username=username))

    file = request.files["file"]
    if file.filename == "":
        conn.close()
        flash("No file selected.")
        return redirect(url_for("profile", username=username))

    if not allowed_file(file.filename):
        conn.close()
        flash("Only .txt files are allowed.")
        return redirect(url_for("profile", username=username))

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Store as: <username>_Limerick.txt to avoid collisions
    safe_name = secure_filename(file.filename)
    stored_name = f"{username}_{safe_name}"
    save_path = os.path.join(app.config["UPLOAD_FOLDER"], stored_name)
    file.save(save_path)

    wc = word_count_file(save_path)

    # update DB with uploaded file info
    c.execute("""
        UPDATE users
        SET filename = ?, wordcount = ?
        WHERE username = ?
    """, (stored_name, wc, username))
    conn.commit()
    conn.close()

    flash(f"Uploaded '{safe_name}' successfully. Word count: {wc}")
    return redirect(url_for("profile", username=username))

# download stored file
@app.route("/download/<username>")
def download(username):
    conn = get_db()
    c = conn.cursor()
    c.execute("SELECT filename FROM users WHERE username = ?", (username,))
    user = c.fetchone()
    conn.close()

    if not user or not user["filename"]:
        return "No uploaded file found for this user.", 404

    filename = user["filename"]
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename, as_attachment=True)

# Initialize DB when app loads
init_db()

# If you test via python3 flaskapp.py (not under Apache), enable below:
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

