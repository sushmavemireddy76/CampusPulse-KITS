from flask import Flask, render_template ,request ,redirect ,session
import sqlite3
import os
import uuid
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
app = Flask(__name__)
@app.route("/healthz")
def health_check():
    return "OK", 200
app.secret_key = os.environ.get("SECRET_KEY")
def get_db_connection():
    database_url = os.environ.get("DATABASE_URL")

    if database_url:
        import psycopg2
        return psycopg2.connect(database_url)

    return sqlite3.connect("campuspulse.db")
def create_admin_table():

    conn = get_db_connection()
    cursor = conn.cursor()

    if os.environ.get("DATABASE_URL"):
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id SERIAL PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)
    else:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS admin_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL
            )
        """)

    conn.commit()
    cursor.close()
    conn.close()

def create_complaints_table():

    conn = get_db_connection()
    cursor = conn.cursor()

    if os.environ.get("DATABASE_URL"):
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id SERIAL PRIMARY KEY,
                student_name TEXT,
                student_id TEXT,
                category TEXT,
                description TEXT,
                photo TEXT,
                status TEXT DEFAULT 'Pending',
                priority TEXT DEFAULT 'Medium'
            )
        """)
    else:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT,
                student_id TEXT,
                category TEXT,
                description TEXT,
                photo TEXT,
                status TEXT DEFAULT 'Pending',
                priority TEXT DEFAULT 'Medium'
            )
        """)

    conn.commit()
    cursor.close()
    conn.close()

create_admin_table()
create_complaints_table()
app.config["UPLOAD_FOLDER"] = "static/uploads"
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

@app.route("/")
def home():
    return render_template("splash.html")

@app.route("/home")
def dashboard():

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM complaints")
    total = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'")
    pending = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='In Progress'")
    in_progress = cursor.fetchone()[0]

    cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'")
    resolved = cursor.fetchone()[0]

    conn.close()

    return render_template(
        "index.html",
        total=total,
        pending=pending,
        in_progress=in_progress,
        resolved=resolved
    )
@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        conn = get_db_connection()
        cursor = conn.cursor()

        placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

        cursor.execute(
            f"SELECT password FROM admin_users WHERE username = {placeholder}",
            (username,)
        )

        admin = cursor.fetchone()
        conn.close()

        if admin and check_password_hash(admin[0], password):
            session["admin_logged_in"] = True
            session["admin_username"] = username
            return redirect("/admin")

        return render_template(
            "admin_login.html",
            error="Invalid username or password"
        )

    return render_template("admin_login.html")

    if request.method == "POST":

        username = request.form.get("username")
        password = request.form.get("password")

        if username == "kitsadmin" and password == "Kits@2026":
            session["admin_logged_in"] = True
            return redirect("/admin")

        return render_template(
            "admin_login.html",
            error="Invalid username or password"
        )

    return render_template("admin_login.html")
@app.route("/admin_setup", methods=["GET", "POST"])
def admin_setup():

    setup_token = os.environ.get("ADMIN_SETUP_TOKEN")

    if not setup_token:
        return "Admin setup is disabled.", 403

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM admin_users")
    admin_count = cursor.fetchone()[0]

    if admin_count > 0:
        cursor.close()
        conn.close()
        return redirect("/admin_login")

    if request.method == "POST":

        entered_token = request.form.get("setup_token")

        if entered_token != setup_token:
            cursor.close()
            conn.close()
            return render_template(
                "admin_setup.html",
                error="Invalid setup token"
            )

        username = request.form.get("username")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        if password != confirm_password:
            cursor.close()
            conn.close()
            return render_template(
                "admin_setup.html",
                error="Passwords do not match"
            )

        hashed_password = generate_password_hash(password)

        placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

        cursor.execute(
            f"INSERT INTO admin_users (username, password) VALUES ({placeholder}, {placeholder})",
            (username, hashed_password)
        )

        conn.commit()
        cursor.close()
        conn.close()

        return redirect("/admin_login")

    cursor.close()
    conn.close()

    return render_template("admin_setup.html")
@app.route("/admin")
def admin():
       if not session.get("admin_logged_in"):
        return redirect("/admin_login") 
       conn = get_db_connection()
       cursor = conn.cursor()

       if os.environ.get("DATABASE_URL"):
            cursor.execute("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'complaints'
            """)
            columns = [column[0] for column in cursor.fetchall()]
       else:
            cursor.execute("PRAGMA table_info(complaints)")
            columns = [column[1] for column in cursor.fetchall()]

       if "photo" not in columns:
            cursor.execute("ALTER TABLE complaints ADD COLUMN photo TEXT")
       if "priority" not in columns:
        cursor.execute("""
        ALTER TABLE complaints
        ADD COLUMN priority TEXT DEFAULT 'Medium'
    """)
       cursor.execute("SELECT COUNT(*) FROM complaints")
       total = cursor.fetchone()[0]
       cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'")
       pending = cursor.fetchone()[0]

       cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='In Progress'")
       in_progress = cursor.fetchone()[0]

       cursor.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'")
       resolved = cursor.fetchone()[0]

       cursor.execute("""
        SELECT id, student_name, student_id,
               category, description,photo, status,priority
        FROM complaints
        ORDER BY id DESC
    """)

       complaints = cursor.fetchall()

       conn.close()

       return render_template(
        "admin.html",
        total=total,
        pending=pending,
        in_progress=in_progress,
        resolved=resolved,
        complaints=complaints
    )
@app.route("/report", methods=["GET", "POST"])
def report():

    if request.method == "POST":

        student_name = request.form.get("student_name")
        student_id = request.form.get("student_id", "").upper()
        category = request.form.get("category")
        description = request.form.get("description")

        import re

        if not re.fullmatch(r"[0-9]{2}QU[A-Z0-9]{6}", student_id):
            return "Invalid KITS Student ID. Please check your ID."

        conn = get_db_connection()
        cursor = conn.cursor()

        # Create complaints table
        if os.environ.get("DATABASE_URL"):
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS complaints (
                    id SERIAL PRIMARY KEY,
                    student_name TEXT,
                    student_id TEXT,
                    category TEXT,
                    description TEXT,
                    photo TEXT,
                    status TEXT DEFAULT 'Pending',
                    priority TEXT DEFAULT 'Medium'
                )
            """)

            cursor.execute("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'complaints'
            """)
            columns = [column[0] for column in cursor.fetchall()]

        else:
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS complaints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_name TEXT,
                    student_id TEXT,
                    category TEXT,
                    description TEXT,
                    photo TEXT,
                    status TEXT DEFAULT 'Pending',
                    priority TEXT DEFAULT 'Medium'
                )
            """)

            cursor.execute("PRAGMA table_info(complaints)")
            columns = [column[1] for column in cursor.fetchall()]

        if "photo" not in columns:
            cursor.execute("ALTER TABLE complaints ADD COLUMN photo TEXT")

        if "priority" not in columns:
            cursor.execute("""
                ALTER TABLE complaints
                ADD COLUMN priority TEXT DEFAULT 'Medium'
            """)

        # Photo upload
        photo = request.files.get("issue_photo")
        photo_filename = None

        if photo and photo.filename:
            extension = photo.filename.rsplit(".", 1)[-1].lower()

            if extension not in ALLOWED_EXTENSIONS:
                conn.close()
                return "Only PNG, JPG, JPEG and WEBP images are allowed."

            photo_filename = str(uuid.uuid4()) + "." + extension

            photo.save(
                os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    photo_filename
                )
            )

        # Insert complaint
        if os.environ.get("DATABASE_URL"):
            cursor.execute("""
                INSERT INTO complaints
                (student_name, student_id, category, description, photo)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """, (
                student_name,
                student_id,
                category,
                description,
                photo_filename
            ))

            complaint_id = cursor.fetchone()[0]

        else:
            cursor.execute("""
                INSERT INTO complaints
                (student_name, student_id, category, description, photo)
                VALUES (?, ?, ?, ?, ?)
            """, (
                student_name,
                student_id,
                category,
                description,
                photo_filename
            ))

            complaint_id = cursor.lastrowid

        conn.commit()
        conn.close()

        return render_template(
            "success.html",
            complaint_id=complaint_id
        )

    return render_template(
        "report.html",
        selected_category=request.args.get("category", "")
    )
@app.route("/complaints/<status>")
def complaints_by_status(status):

    allowed_statuses = {
        "all": None,
        "pending": "Pending",
        "in_progress": "In Progress",
        "resolved": "Resolved"
    }

    if status not in allowed_statuses:
        return "Invalid complaint category", 404

    conn = get_db_connection()
    cursor = conn.cursor()

    if status == "all":
        cursor.execute("""
            SELECT id, category, status
            FROM complaints
            ORDER BY id DESC
        """)
    else:
        placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

        cursor.execute(f"""
    SELECT id, category, status
    FROM complaints
    WHERE status = {placeholder}
    ORDER BY id DESC
""", (allowed_statuses[status],))

    complaints = cursor.fetchall()
    conn.close()

    return render_template(
        "complaints.html",
        complaints=complaints,
        title=status.replace("_", " ").title()
    )
@app.route("/services/<service_name>")
def service_details(service_name):

    services = {
        "classroom": "Classroom Maintenance",
        "water": "Drinking Water",
        "laboratory": "Laboratory Issues",
        "hostel": "Hostel & Mess",
        "wifi": "Wi-Fi Issues",
        "library": "Library & Furniture"
    }

    if service_name not in services:
        return "Service not found", 404

    return render_template(
        "services.html",
        service=services[service_name]
    )
@app.route("/updates")
def updates():

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, category, status
        FROM complaints
        WHERE status = 'Resolved'
        ORDER BY id DESC
        LIMIT 10
    """)

    recent_updates = cursor.fetchall()
    conn.close()

    return render_template(
        "updates.html",
        updates=recent_updates
    )
@app.route("/track", methods=["GET", "POST"])
def track_complaint():

    if request.method == "POST":

        complaint_id = request.form.get("complaint_id")
        student_id = request.form.get("student_id", "").upper()

        conn = get_db_connection()
        cursor = conn.cursor()

        placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

        cursor.execute(f"""
            SELECT id, category, description, status
            FROM complaints
            WHERE id = {placeholder} AND student_id = {placeholder}
        """, (complaint_id, student_id))

        complaint = cursor.fetchone()
        conn.close()

        if complaint is None:
            return render_template(
                "track.html",
                error="Invalid Complaint ID or Student ID."
            )

        return render_template(
            "track.html",
            complaint=complaint
        )

    return render_template("track.html")
@app.route("/logout")
def logout():

    session.clear()

    return redirect("/admin_login")
@app.route("/update_status/<int:complaint_id>", methods=["POST"])
def update_status(complaint_id):
    if not session.get("admin_logged_in"):
        return redirect("/admin_login")

    new_status = request.form.get("status")

    if new_status not in ["Pending", "In Progress", "Resolved"]:
        return "Invalid Status", 400

    conn = get_db_connection()
    cursor = conn.cursor()

    placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

    cursor.execute(
        f"UPDATE complaints SET status = {placeholder} WHERE id = {placeholder}",
        (new_status, complaint_id)
    )

    conn.commit()
    cursor.close()
    conn.close()

    return redirect("/admin")
@app.route("/update_priority/<int:complaint_id>", methods=["POST"])
def update_priority(complaint_id):

    if not session.get("admin_logged_in"):
        return redirect("/admin_login")

    new_priority = request.form.get("priority")

    if new_priority not in ["High", "Medium", "Low"]:
        return "Invalid Priority", 400

    conn = get_db_connection()
    cursor = conn.cursor()

    placeholder = "%s" if os.environ.get("DATABASE_URL") else "?"

    cursor.execute(
        f"UPDATE complaints SET priority = {placeholder} WHERE id = {placeholder}",
        (new_priority, complaint_id)
    )

    conn.commit()
    conn.close()

    return redirect("/admin")

    return redirect("/admin")
if __name__ == "__main__":
    print("CampusPulse is starting!")
    app.run(debug=True)