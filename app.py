
from flask import Flask, render_template, request, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import uuid
import os
from datetime import datetime

app = Flask(__name__)

# APPLICATION SETTINGS
app.secret_key = os.environ.get("SECRET_KEY")

# ADMIN PASSWORD
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

if not app.secret_key or not ADMIN_PASSWORD:
    raise RuntimeError("SECRET_KEY and ADMIN_PASSWORD must be set.")


# DATABASE CONNECTION
def get_db_connection():

    os.makedirs("database", exist_ok=True)

    conn = sqlite3.connect("database/civictrack.db")
    conn.row_factory = sqlite3.Row

    return conn


# CREATE DATABASE TABLES
def create_table():

    conn = get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            complaint_id TEXT UNIQUE,
            name TEXT NOT NULL,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT DEFAULT 'Submitted',
            created_at TEXT
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password TEXT NOT NULL,
            created_at TEXT
        )
    """)

    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(complaints)")
    ]

    if "priority" not in columns:
        conn.execute("""
            ALTER TABLE complaints
            ADD COLUMN priority TEXT DEFAULT 'Medium'
        """)

    if "deadline" not in columns:
        conn.execute("""
            ALTER TABLE complaints
            ADD COLUMN deadline TEXT
        """)

    conn.commit()
    conn.close()


# AUTOMATIC CATEGORY DETECTION
def detect_category(title, description):

    text = (title + " " + description).lower()

    categories = {
        "Water": [
            "water", "leakage", "pipe", "pipeline",
            "tap", "water supply", "water shortage"
        ],
        "Roads": [
            "road", "pothole", "street damage",
            "broken road", "footpath", "pavement"
        ],
        "Electricity": [
            "electricity", "power cut", "power failure",
            "electric wire", "electric pole", "voltage"
        ],
        "Garbage": [
            "garbage", "waste", "dustbin",
            "rubbish", "trash", "litter"
        ],
        "Drainage": [
            "drain", "drainage", "sewage",
            "blocked sewer", "sewer", "overflow"
        ],
        "Streetlights": [
            "streetlight", "street light",
            "lamp post", "street lamp",
            "light not working"
        ]
    }

    for category, keywords in categories.items():

        for keyword in keywords:

            if keyword in text:
                return category

    return "Other"


# GET ADMIN DASHBOARD DATA
def get_admin_data():

    conn = get_db_connection()

    complaints = conn.execute("""
        SELECT * FROM complaints
        ORDER BY id DESC
    """).fetchall()

    total = conn.execute("""
        SELECT COUNT(*) FROM complaints
    """).fetchone()[0]

    submitted = conn.execute("""
        SELECT COUNT(*) FROM complaints
        WHERE status = 'Submitted'
    """).fetchone()[0]

    in_progress = conn.execute("""
        SELECT COUNT(*) FROM complaints
        WHERE status = 'In Progress'
    """).fetchone()[0]

    resolved = conn.execute("""
        SELECT COUNT(*) FROM complaints
        WHERE status = 'Resolved'
    """).fetchone()[0]

    conn.close()

    # Find overdue complaints
    now = datetime.now()
    overdue_complaints = []

    for complaint in complaints:

        deadline = complaint["deadline"]

        if deadline and complaint["status"] != "Resolved":

            try:

                deadline_date = datetime.strptime(
                    deadline,
                    "%Y-%m-%dT%H:%M"
                )

                if deadline_date < now:
                    overdue_complaints.append(complaint)

            except ValueError:
                pass

    overdue = len(overdue_complaints)

    return {
        "complaints": complaints,
        "total": total,
        "submitted": submitted,
        "in_progress": in_progress,
        "resolved": resolved,
        "overdue": overdue,
        "overdue_complaints": overdue_complaints
    }


# MAIN HOMEPAGE
@app.route("/")
def home():

    # If admin is logged in, show dashboard on homepage
    if session.get("admin_logged_in"):

        dashboard_data = get_admin_data()

        return render_template(
            "index.html",
            admin_mode=True,
            **dashboard_data
        )

    # Otherwise show normal citizen homepage
    return render_template(
        "index.html",
        admin_mode=False
    )


# SUBMIT COMPLAINT
@app.route("/submit-complaint", methods=["GET", "POST"])
def submit_complaint():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        deadline = request.form.get("deadline", "").strip()

        if not all([name, title, description, location, deadline]):

            return render_template(
                "submit_complaint.html",
                error="Please fill in all fields."
            )

        try:

            deadline_date = datetime.strptime(
                deadline,
                "%Y-%m-%dT%H:%M"
            )

            if deadline_date <= datetime.now():

                return render_template(
                    "submit_complaint.html",
                    error="Please select a future deadline."
                )

        except ValueError:

            return render_template(
                "submit_complaint.html",
                error="Please select a valid deadline."
            )

        category = detect_category(title, description)

        complaint_id = "CT-" + uuid.uuid4().hex[:8].upper()

        created_at = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        conn = get_db_connection()

        conn.execute("""
            INSERT INTO complaints
            (
                complaint_id, name, title, category,
                description, location, status,
                created_at, deadline
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            complaint_id,
            name,
            title,
            category,
            description,
            location,
            "Submitted",
            created_at,
            deadline
        ))

        conn.commit()
        conn.close()

        return render_template(
            "success.html",
            complaint_id=complaint_id
        )

    return render_template("submit_complaint.html")


# TRACK COMPLAINT
@app.route("/track-complaint", methods=["GET", "POST"])
def track_complaint():

    complaint = None
    error = None

    if request.method == "POST":

        complaint_id = request.form.get(
            "complaint_id", ""
        ).strip().upper()

        conn = get_db_connection()

        complaint = conn.execute("""
            SELECT * FROM complaints
            WHERE complaint_id = ?
        """, (complaint_id,)).fetchone()

        conn.close()

        if complaint is None:
            error = "Complaint ID not found. Please check your ID."

    return render_template(
        "track_complaint.html",
        complaint=complaint,
        error=error
    )


# CITIZEN REGISTRATION
@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([name, email, phone, password, confirm_password]):

            return render_template(
                "register.html",
                error="Please fill in all fields."
            )

        if len(password) < 8:

            return render_template(
                "register.html",
                error="Password must contain at least 8 characters."
            )

        if password != confirm_password:

            return render_template(
                "register.html",
                error="Passwords do not match."
            )

        if not phone.isdigit() or len(phone) != 10:

            return render_template(
                "register.html",
                error="Enter a valid 10-digit phone number."
            )

        password_hash = generate_password_hash(password)

        conn = get_db_connection()

        try:

            conn.execute("""
                INSERT INTO users
                (name, email, phone, password, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (
                name,
                email,
                phone,
                password_hash,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

            conn.commit()

            return redirect(url_for("login"))

        except sqlite3.IntegrityError:

            return render_template(
                "register.html",
                error="This email is already registered."
            )

        finally:
            conn.close()

    return render_template("register.html")


# CITIZEN LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()

        user = conn.execute("""
            SELECT * FROM users
            WHERE email = ?
        """, (email,)).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):

            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect(url_for("home"))

        return render_template(
            "login.html",
            error="Invalid email or password."
        )

    return render_template("login.html")




# SETTINGS PAGE
@app.route("/settings", methods=["GET", "POST"])
def settings():

    # Identify the type of user currently using CivicTrack
    is_admin = session.get("admin_logged_in", False)
    is_guest = session.get("guest_mode", False)
    user = None
    error = None
    success = None

    # Citizen settings
    if session.get("user_id"):

        conn = get_db_connection()

        user = conn.execute("""
            SELECT id, name, email, phone, created_at
            FROM users
            WHERE id = ?
        """, (session["user_id"],)).fetchone()

        conn.close()

        if user is None:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "POST":

            action = request.form.get("action", "")

            # Update profile details
            if action == "update_profile":

                name = request.form.get("name", "").strip()
                phone = request.form.get("phone", "").strip()

                if not name or not phone:
                    error = "Please fill in your name and phone number."

                elif not phone.isdigit() or len(phone) != 10:
                    error = "Enter a valid 10-digit phone number."

                else:
                    conn = get_db_connection()

                    conn.execute("""
                        UPDATE users
                        SET name = ?, phone = ?
                        WHERE id = ?
                    """, (name, phone, session["user_id"]))

                    conn.commit()
                    conn.close()

                    session["user_name"] = name
                    success = "Your profile has been updated."

            # Change account password
            elif action == "change_password":

                current_password = request.form.get(
                    "current_password", ""
                )
                new_password = request.form.get("new_password", "")
                confirm_password = request.form.get(
                    "confirm_password", ""
                )

                conn = get_db_connection()

                password_row = conn.execute("""
                    SELECT password FROM users
                    WHERE id = ?
                """, (session["user_id"],)).fetchone()

                if not password_row or not check_password_hash(
                    password_row["password"], current_password
                ):
                    error = "Your current password is incorrect."

                elif len(new_password) < 8:
                    error = "New password must contain at least 8 characters."

                elif new_password != confirm_password:
                    error = "New passwords do not match."

                else:
                    new_password_hash = generate_password_hash(
                        new_password
                    )

                    conn.execute("""
                        UPDATE users
                        SET password = ?
                        WHERE id = ?
                    """, (new_password_hash, session["user_id"]))

                    conn.commit()
                    success = "Your password has been changed."

                conn.close()

            else:
                error = "Invalid settings action."

            # Reload the latest profile information
            conn = get_db_connection()

            user = conn.execute("""
                SELECT id, name, email, phone, created_at
                FROM users
                WHERE id = ?
            """, (session["user_id"],)).fetchone()

            conn.close()

        return render_template(
            "settings.html",
            user=user,
            is_admin=False,
            is_guest=False,
            error=error,
            success=success
        )

    # Admin and guest users can use appearance settings
    if is_admin or is_guest:
        return render_template(
            "settings.html",
            user=None,
            is_admin=is_admin,
            is_guest=is_guest,
            error=error,
            success=success
        )

    # Visitors who are not logged in must sign in first
    return redirect(url_for("login"))


# CITIZEN LOGOUT
@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))


# GUEST LOGIN
@app.route("/guest")
def guest():

    session.clear()

    session["guest_mode"] = True

    return render_template("guest.html")


# ADMIN LOGIN
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        password = request.form.get("password", "")

        if password == ADMIN_PASSWORD:

            session.clear()
            session["admin_logged_in"] = True

            # Redirect to main homepage, now showing admin dashboard
            return redirect(url_for("home"))

        return render_template(
            "admin_login.html",
            error="Incorrect admin password."
        )

    return render_template("admin_login.html")


# OLD ADMIN DASHBOARD ADDRESS
# Redirects to homepage so the dashboard is not separate
@app.route("/admin")
def admin_dashboard():

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    return redirect(url_for("home"))


# VIEW AND UPDATE COMPLAINT DETAILS
@app.route("/admin/complaint/<int:complaint_id>", methods=["GET", "POST"])
def admin_complaint(complaint_id):

    if not session.get("admin_logged_in"):
        return redirect(url_for("admin_login"))

    conn = get_db_connection()

    complaint = conn.execute("""
        SELECT * FROM complaints
        WHERE id = ?
    """, (complaint_id,)).fetchone()

    if complaint is None:

        conn.close()
        return "Complaint not found", 404

    if request.method == "POST":

        status = request.form.get("status", "")
        priority = request.form.get("priority", "")
        deadline = request.form.get("deadline", "").strip()

        allowed_statuses = [
            "Submitted",
            "In Progress",
            "Resolved"
        ]

        allowed_priorities = [
            "Low",
            "Medium",
            "High"
        ]

        if status not in allowed_statuses:

            error = "Invalid complaint status."

        elif priority not in allowed_priorities:

            error = "Invalid complaint priority."

        else:

            conn.execute("""
                UPDATE complaints
                SET status = ?, priority = ?, deadline = ?
                WHERE id = ?
            """, (
                status,
                priority,
                deadline or None,
                complaint_id
            ))

            conn.commit()
            conn.close()

            return redirect(url_for("home"))

        conn.close()

        return render_template(
            "admin_complaint.html",
            complaint=complaint,
            error=error
        )

    conn.close()

    return render_template(
        "admin_complaint.html",
        complaint=complaint
    )


# ADMIN LOGOUT
@app.route("/admin/logout")
def admin_logout():

    session.clear()

    return redirect(url_for("home"))


if __name__ == "__main__":

    create_table()

    app.run(debug=False)
