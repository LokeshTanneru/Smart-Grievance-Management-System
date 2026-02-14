from flask import Flask, render_template, request, redirect, session
import sqlite3, os, uuid, hashlib
from werkzeug.utils import secure_filename
import cv2

app = Flask(__name__)
app.secret_key = "secret123"

DB = "grievance.db"
UPLOAD_FOLDER = "static/uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# ---------------- DATABASE INIT ----------------
def init_db():
    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE,
        password TEXT,
        role TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tracking_id TEXT,
        user_email TEXT,
        title TEXT,
        description TEXT,
        image TEXT,
        image_hash TEXT,
        department TEXT,
        latitude TEXT,
        longitude TEXT,
        status TEXT
    )
    """)

    # Default Admin
    c.execute("SELECT * FROM users WHERE email='admin@system.com'")
    if not c.fetchone():
        c.execute(
            "INSERT INTO users VALUES (NULL, ?, ?, ?)",
            ("admin@system.com", "admin123", "admin")
        )

    conn.commit()
    conn.close()

init_db()

# ---------------- AI UTILITIES ----------------
def get_image_hash(image_path):
    with open(image_path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()

def classify_department(image_path):
    name = os.path.basename(image_path).lower()

    if "road" in name or "pothole" in name:
        return "Roads Department"
    if "water" in name or "pipe" in name:
        return "Water Supply Department"
    if "garbage" in name or "waste" in name:
        return "Sanitation Department"
    if "electric" in name or "pole" in name:
        return "Electricity Department"

    try:
        img = cv2.imread(image_path, 0)
        edges = cv2.Canny(img, 100, 200)
        if edges.mean() > 60:
            return "Public Works Department"
    except:
        pass

    return "General Department"

# ---------------- HOME ----------------
@app.route("/")
def home():
    return redirect("/login")

# ---------------- USER REGISTER ----------------
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        try:
            conn = sqlite3.connect(DB)
            c = conn.cursor()
            c.execute(
                "INSERT INTO users VALUES (NULL, ?, ?, 'user')",
                (request.form["email"], request.form["password"])
            )
            conn.commit()
            conn.close()
            return redirect("/login")
        except:
            return "User already exists"
    return render_template("register.html")

# ---------------- USER LOGIN ----------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        conn = sqlite3.connect(DB)
        c = conn.cursor()
        c.execute(
            "SELECT role FROM users WHERE email=? AND password=? AND role='user'",
            (request.form["email"], request.form["password"])
        )
        if c.fetchone():
            session["email"] = request.form["email"]
            session["role"] = "user"
            return redirect("/dashboard")
        return "Invalid user credentials"
    return render_template("login.html")

# ---------------- USER DASHBOARD ----------------
@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if session.get("role") != "user":
        return redirect("/login")

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    if request.method == "POST":
        img = request.files.get("image")
        if not img or img.filename == "":
            return "Please upload an image"

        filename = secure_filename(img.filename)
        path = os.path.join(UPLOAD_FOLDER, filename)
        img.save(path)

        img_hash = get_image_hash(path)

        # Duplicate Detection
        c.execute("SELECT id FROM complaints WHERE image_hash=?", (img_hash,))
        if c.fetchone():
            return "Duplicate complaint detected!"

        department = classify_department(path)
        tracking_id = str(uuid.uuid4())[:8].upper()

        c.execute("""
        INSERT INTO complaints VALUES (
            NULL,?,?,?,?,?,?,?,?,?, 'Pending'
        )
        """, (
            tracking_id,
            session["email"],
            request.form["title"],
            request.form["description"],
            path,
            img_hash,
            department,
            request.form.get("latitude"),
            request.form.get("longitude")
        ))

        conn.commit()

    c.execute("""
    SELECT tracking_id, title, department, status
    FROM complaints WHERE user_email=?
    """, (session["email"],))
    complaints = c.fetchall()
    conn.close()

    return render_template("dashboard.html", complaints=complaints)

# ---------------- ADMIN LOGIN ----------------
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        if request.form["email"] == "admin@system.com" and request.form["password"] == "admin123":
            session["role"] = "admin"
            return redirect("/admin/dashboard")
        return "Invalid admin credentials"
    return render_template("admin_login.html")

# ---------------- ADMIN DASHBOARD ----------------
@app.route("/admin/dashboard")
def admin_dashboard():
    if session.get("role") != "admin":
        return redirect("/admin/login")

    conn = sqlite3.connect(DB)
    c = conn.cursor()

    c.execute("SELECT department, COUNT(*) FROM complaints GROUP BY department")
    dept_stats = c.fetchall()

    c.execute("""
    SELECT id, tracking_id, title, department, status
    FROM complaints
    """)
    complaints = c.fetchall()

    conn.close()

    return render_template(
        "admin_dashboard.html",
        complaints=complaints,
        dept_stats=dept_stats
    )

# ---------------- UPDATE STATUS (SOLVED / ESCALATED) ----------------
@app.route("/admin/update_status/<int:cid>/<status>")
def update_status(cid, status):
    if session.get("role") != "admin":
        return redirect("/admin/login")

    if status not in ["Solved", "Escalated"]:
        return "Invalid status"

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("UPDATE complaints SET status=? WHERE id=?", (status, cid))
    conn.commit()
    conn.close()

    return redirect("/admin/dashboard")

# ---------------- ADMIN MAP ----------------
@app.route("/admin/map")
def admin_map():
    if session.get("role") != "admin":
        return redirect("/admin/login")

    conn = sqlite3.connect(DB)
    c = conn.cursor()
    c.execute("""
    SELECT title, latitude, longitude
    FROM complaints WHERE latitude IS NOT NULL
    """)
    points = c.fetchall()
    conn.close()

    return render_template("map.html", points=points)

# ---------------- LOGOUT ----------------
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

# ---------------- RUN ----------------
if __name__ == "__main__":
    app.run(debug=True)