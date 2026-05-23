from dotenv import load_dotenv
load_dotenv()

import os
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
import mysql.connector
from mysql.connector import Error
from datetime import date

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "pg_hostel_super_secret_2024")

# ---------------------------------------------------------------------------
# Flask-Login setup
# ---------------------------------------------------------------------------
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"
login_manager.login_message = "Please log in to access this page."
login_manager.login_message_category = "warning"

class Admin(UserMixin):
    def __init__(self, id, name, email):
        self.id = id
        self.name = name
        self.email = email

@login_manager.user_loader
def load_user(user_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM admins WHERE id = %s", (int(user_id),))
    row = cursor.fetchone()
    cursor.close()
    conn.close()
    if row:
        return Admin(row["id"], row["name"], row["email"])
    return None

# ---------------------------------------------------------------------------
# Database connection
# ---------------------------------------------------------------------------

def get_db():
    return mysql.connector.connect(
        host=os.environ.get("DB_HOST", "localhost"),
        user=os.environ.get("DB_USER", "root"),
        password=os.environ.get("DB_PASSWORD", ""),
        database=os.environ.get("DB_NAME", "pg_hostel"),
        port=int(os.environ.get("DB_PORT", 3306)),
    )

def get_setting(key, default=""):
    try:
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT value FROM settings WHERE `key` = %s", (key,))
        row = cursor.fetchone()
        cursor.close()
        conn.close()
        return row["value"] if row else default
    except:
        return default

def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            id INT AUTO_INCREMENT PRIMARY KEY,
            `key` VARCHAR(100) UNIQUE NOT NULL,
            value TEXT NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(100) UNIQUE NOT NULL,
            phone VARCHAR(20),
            address TEXT,
            joining_date DATE NOT NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS rooms (
            id INT AUTO_INCREMENT PRIMARY KEY,
            room_number VARCHAR(20) UNIQUE NOT NULL,
            floor INT NOT NULL,
            capacity INT NOT NULL DEFAULT 1,
            current_occupancy INT NOT NULL DEFAULT 0,
            monthly_rent DECIMAL(10,2) NOT NULL,
            status ENUM('available','full') NOT NULL DEFAULT 'available'
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS allocations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            student_id INT NOT NULL,
            room_id INT NOT NULL,
            start_date DATE NOT NULL,
            end_date DATE,
            status ENUM('active','ended') NOT NULL DEFAULT 'active',
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (room_id) REFERENCES rooms(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            student_id INT NOT NULL,
            amount DECIMAL(10,2) NOT NULL,
            payment_date DATE,
            month VARCHAR(20) NOT NULL,
            status ENUM('paid','pending') NOT NULL DEFAULT 'pending',
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notices (
            id INT AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            message TEXT NOT NULL,
            posted_date DATE NOT NULL,
            admin_id INT,
            FOREIGN KEY (admin_id) REFERENCES admins(id) ON DELETE SET NULL
        )
    """)

    conn.commit()

    # Seed default admin
    cursor.execute("SELECT id FROM admins WHERE email = 'admin@pghostel.com'")
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO admins (name, email, password_hash) VALUES (%s, %s, %s)",
            ("Admin", "admin@pghostel.com", generate_password_hash("admin123"))
        )

    # Seed default settings
    cursor.execute("SELECT id FROM settings WHERE `key` = 'hostel_name'")
    if not cursor.fetchone():
        cursor.execute("INSERT INTO settings (`key`, value) VALUES ('hostel_name', 'PG Hostel')")

    conn.commit()
    cursor.close()
    conn.close()

# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM admins WHERE email = %s", (email,))
        admin = cursor.fetchone()
        cursor.close()
        conn.close()
        if admin and check_password_hash(admin["password_hash"], password):
            user = Admin(admin["id"], admin["name"], admin["email"])
            login_user(user, remember=True)
            next_page = request.args.get("next")
            return redirect(next_page or url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("login"))

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if request.method == "POST":
        action = request.form.get("action")
        conn = get_db()
        cursor = conn.cursor(dictionary=True)

        if action == "change_password":
            current_pw = request.form["current_password"]
            new_pw = request.form["new_password"]
            confirm_pw = request.form["confirm_password"]
            cursor.execute("SELECT password_hash FROM admins WHERE id = %s", (current_user.id,))
            row = cursor.fetchone()
            if not check_password_hash(row["password_hash"], current_pw):
                flash("Current password is incorrect.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            elif len(new_pw) < 6:
                flash("Password must be at least 6 characters.", "danger")
            else:
                cursor.execute(
                    "UPDATE admins SET password_hash = %s WHERE id = %s",
                    (generate_password_hash(new_pw), current_user.id)
                )
                conn.commit()
                flash("Password changed successfully.", "success")

        elif action == "update_hostel_name":
            name = request.form["hostel_name"].strip()
            if name:
                cursor.execute(
                    "INSERT INTO settings (`key`, value) VALUES ('hostel_name', %s) ON DUPLICATE KEY UPDATE value = %s",
                    (name, name)
                )
                conn.commit()
                flash("Hostel name updated.", "success")

        cursor.close()
        conn.close()
        return redirect(url_for("settings"))

    hostel_name = get_setting("hostel_name", "PG Hostel")
    return render_template("settings.html", hostel_name=hostel_name)

# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
@login_required
def dashboard():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT COUNT(*) AS total FROM students")
    total_students = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM rooms WHERE status = 'available'")
    available_rooms = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM rooms")
    total_rooms = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM allocations WHERE status = 'active'")
    active_allocations = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM rooms WHERE current_occupancy > 0")
    occupied_rooms = cursor.fetchone()["total"]

    current_month = date.today().strftime("%B %Y")

    cursor.execute("SELECT COUNT(*) AS total FROM payments WHERE status = 'pending'")
    pending_payments = cursor.fetchone()["total"]

    cursor.execute(
        "SELECT COUNT(*) AS total FROM payments WHERE status = 'pending' AND month = %s",
        (current_month,)
    )
    pending_this_month = cursor.fetchone()["total"]

    cursor.execute(
        "SELECT COALESCE(SUM(amount),0) AS total FROM payments WHERE status='paid' AND month=%s",
        (current_month,)
    )
    monthly_revenue = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT a.id, s.name AS student_name, r.room_number, a.start_date, a.status
        FROM allocations a
        JOIN students s ON a.student_id = s.id
        JOIN rooms r ON a.room_id = r.id
        ORDER BY a.id DESC LIMIT 6
    """)
    recent_allocations = cursor.fetchall()

    cursor.execute("SELECT * FROM notices ORDER BY posted_date DESC, id DESC LIMIT 3")
    latest_notices = cursor.fetchall()

    hostel_name = get_setting("hostel_name", "PG Hostel")
    cursor.close()
    conn.close()

    return render_template("dashboard.html",
        total_students=total_students, available_rooms=available_rooms,
        pending_payments=pending_payments, pending_this_month=pending_this_month,
        total_rooms=total_rooms, active_allocations=active_allocations,
        occupied_rooms=occupied_rooms, recent_allocations=recent_allocations,
        latest_notices=latest_notices, current_month=current_month,
        monthly_revenue=monthly_revenue, hostel_name=hostel_name,
    )

# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------

@app.route("/students")
@login_required
def students():
    search = request.args.get("search", "").strip()
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    if search:
        cursor.execute("""
            SELECT s.*, r.room_number AS allocated_room
            FROM students s
            LEFT JOIN allocations a ON s.id = a.student_id AND a.status = 'active'
            LEFT JOIN rooms r ON a.room_id = r.id
            WHERE s.name LIKE %s OR s.phone LIKE %s
            ORDER BY s.id DESC
        """, (f"%{search}%", f"%{search}%"))
    else:
        cursor.execute("""
            SELECT s.*, r.room_number AS allocated_room
            FROM students s
            LEFT JOIN allocations a ON s.id = a.student_id AND a.status = 'active'
            LEFT JOIN rooms r ON a.room_id = r.id
            ORDER BY s.id DESC
        """)
    all_students = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("students.html", students=all_students, search=search)

@app.route("/students/<int:student_id>")
@login_required
def student_detail(student_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM students WHERE id = %s", (student_id,))
    student = cursor.fetchone()
    if not student:
        flash("Student not found.", "danger")
        cursor.close(); conn.close()
        return redirect(url_for("students"))

    cursor.execute("""
        SELECT a.*, r.room_number, r.floor, r.monthly_rent, r.capacity, r.current_occupancy
        FROM allocations a JOIN rooms r ON a.room_id = r.id
        WHERE a.student_id = %s AND a.status = 'active' LIMIT 1
    """, (student_id,))
    current_allocation = cursor.fetchone()

    cursor.execute("""
        SELECT a.*, r.room_number, r.floor, r.monthly_rent
        FROM allocations a JOIN rooms r ON a.room_id = r.id
        WHERE a.student_id = %s ORDER BY a.id DESC
    """, (student_id,))
    allocation_history = cursor.fetchall()

    cursor.execute("SELECT * FROM payments WHERE student_id = %s ORDER BY id DESC", (student_id,))
    payment_history = cursor.fetchall()

    cursor.execute("""
        SELECT COALESCE(SUM(CASE WHEN status='paid' THEN amount ELSE 0 END),0) AS total_paid,
               COALESCE(SUM(CASE WHEN status='pending' THEN amount ELSE 0 END),0) AS total_pending
        FROM payments WHERE student_id = %s
    """, (student_id,))
    payment_summary = cursor.fetchone()
    cursor.close(); conn.close()

    return render_template("student_detail.html",
        student=student, current_allocation=current_allocation,
        allocation_history=allocation_history, payment_history=payment_history,
        payment_summary=payment_summary,
    )

@app.route("/students/add", methods=["GET", "POST"])
@login_required
def add_student():
    if request.method == "POST":
        name = request.form["name"].strip()
        email = request.form["email"].strip()
        phone = request.form["phone"].strip()
        address = request.form["address"].strip()
        joining_date = request.form["joining_date"]
        if not name or not email or not joining_date:
            flash("Name, email, and joining date are required.", "danger")
            return redirect(url_for("add_student"))
        try:
            conn = get_db(); cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO students (name, email, phone, address, joining_date) VALUES (%s,%s,%s,%s,%s)",
                (name, email, phone, address, joining_date)
            )
            conn.commit(); cursor.close(); conn.close()
            flash("Student added successfully.", "success")
            return redirect(url_for("students"))
        except Error as e:
            flash(f"Error: {e}", "danger")
    return render_template("add_student.html", today=date.today().isoformat())

@app.route("/students/edit/<int:student_id>", methods=["POST"])
@login_required
def edit_student(student_id):
    name = request.form["name"].strip()
    phone = request.form["phone"].strip()
    address = request.form["address"].strip()
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute(
            "UPDATE students SET name=%s, phone=%s, address=%s WHERE id=%s",
            (name, phone, address, student_id)
        )
        conn.commit(); cursor.close(); conn.close()
        flash("Student info updated.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("student_detail", student_id=student_id))

@app.route("/students/delete/<int:student_id>", methods=["POST"])
@login_required
def delete_student(student_id):
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute("DELETE FROM students WHERE id = %s", (student_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Student deleted.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("students"))

# ---------------------------------------------------------------------------
# Rooms
# ---------------------------------------------------------------------------

@app.route("/rooms")
@login_required
def rooms():
    conn = get_db(); cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM rooms ORDER BY floor, room_number")
    all_rooms = cursor.fetchall()
    cursor.close(); conn.close()
    return render_template("rooms.html", rooms=all_rooms)

@app.route("/rooms/add", methods=["GET", "POST"])
@login_required
def add_room():
    if request.method == "POST":
        room_number = request.form["room_number"].strip()
        floor = request.form["floor"]
        capacity = request.form["capacity"]
        monthly_rent = request.form["monthly_rent"]
        if not room_number or not floor or not capacity or not monthly_rent:
            flash("All fields are required.", "danger")
            return redirect(url_for("add_room"))
        try:
            conn = get_db(); cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO rooms (room_number, floor, capacity, monthly_rent) VALUES (%s,%s,%s,%s)",
                (room_number, int(floor), int(capacity), float(monthly_rent))
            )
            conn.commit(); cursor.close(); conn.close()
            flash("Room added successfully.", "success")
            return redirect(url_for("rooms"))
        except Error as e:
            flash(f"Error: {e}", "danger")
    return render_template("add_room.html")

@app.route("/rooms/edit/<int:room_id>", methods=["POST"])
@login_required
def edit_room(room_id):
    monthly_rent = request.form["monthly_rent"]
    capacity = request.form["capacity"]
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute(
            "UPDATE rooms SET monthly_rent=%s, capacity=%s WHERE id=%s",
            (float(monthly_rent), int(capacity), room_id)
        )
        # Recalculate status
        cursor.execute("""
            UPDATE rooms SET status = CASE
                WHEN current_occupancy >= capacity THEN 'full' ELSE 'available'
            END WHERE id = %s
        """, (room_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Room updated.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("rooms"))

@app.route("/rooms/delete/<int:room_id>", methods=["POST"])
@login_required
def delete_room(room_id):
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute("DELETE FROM rooms WHERE id = %s", (room_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Room deleted.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("rooms"))

# ---------------------------------------------------------------------------
# Allocations
# ---------------------------------------------------------------------------

@app.route("/allocations")
@login_required
def allocations():
    tab = request.args.get("tab", "active")
    conn = get_db(); cursor = conn.cursor(dictionary=True)

    if tab == "all":
        cursor.execute("""
            SELECT a.id, s.name AS student_name, s.email, r.room_number, r.floor,
                   r.monthly_rent, a.start_date, a.end_date, a.status
            FROM allocations a
            JOIN students s ON a.student_id = s.id
            JOIN rooms r ON a.room_id = r.id
            ORDER BY a.id DESC
        """)
    else:
        cursor.execute("""
            SELECT a.id, s.name AS student_name, s.email, r.room_number, r.floor,
                   r.monthly_rent, a.start_date, a.end_date, a.status
            FROM allocations a
            JOIN students s ON a.student_id = s.id
            JOIN rooms r ON a.room_id = r.id
            WHERE a.status = %s ORDER BY a.id DESC
        """, (tab,))
    all_allocations = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS c FROM allocations WHERE status='active'")
    active_count = cursor.fetchone()["c"]
    cursor.execute("SELECT COUNT(*) AS c FROM allocations WHERE status='ended'")
    ended_count = cursor.fetchone()["c"]
    cursor.execute("SELECT COUNT(*) AS c FROM allocations")
    all_count = cursor.fetchone()["c"]

    cursor.close(); conn.close()
    return render_template("allocations.html",
        allocations=all_allocations, tab=tab,
        active_count=active_count, ended_count=ended_count, all_count=all_count,
        today=date.today().isoformat(),
    )

@app.route("/allocations/add", methods=["GET", "POST"])
@login_required
def add_allocation():
    conn = get_db(); cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT * FROM students WHERE id NOT IN (
            SELECT student_id FROM allocations WHERE status = 'active'
        ) ORDER BY name
    """)
    unallocated_students = cursor.fetchall()
    cursor.execute("SELECT * FROM rooms WHERE status = 'available' ORDER BY floor, room_number")
    available_rooms = cursor.fetchall()
    cursor.close(); conn.close()

    if request.method == "POST":
        student_id = request.form["student_id"]
        room_id = request.form["room_id"]
        start_date = request.form["start_date"]
        if not student_id or not room_id or not start_date:
            flash("All fields are required.", "danger")
            return redirect(url_for("add_allocation"))
        try:
            conn = get_db(); cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO allocations (student_id, room_id, start_date) VALUES (%s,%s,%s)",
                (int(student_id), int(room_id), start_date)
            )
            cursor.execute(
                "UPDATE rooms SET current_occupancy = current_occupancy + 1 WHERE id = %s", (int(room_id),)
            )
            cursor.execute("""
                UPDATE rooms SET status = CASE
                    WHEN current_occupancy >= capacity THEN 'full' ELSE 'available'
                END WHERE id = %s
            """, (int(room_id),))
            conn.commit(); cursor.close(); conn.close()
            flash("Room allocated successfully.", "success")
            return redirect(url_for("allocations"))
        except Error as e:
            flash(f"Error: {e}", "danger")

    return render_template("add_allocation.html",
        students=unallocated_students, rooms=available_rooms,
        today=date.today().isoformat(),
    )

@app.route("/allocations/end/<int:allocation_id>", methods=["POST"])
@login_required
def end_allocation(allocation_id):
    try:
        conn = get_db(); cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT room_id FROM allocations WHERE id = %s", (allocation_id,))
        row = cursor.fetchone()
        if not row:
            flash("Allocation not found.", "danger")
            cursor.close(); conn.close()
            return redirect(url_for("allocations"))
        room_id = row["room_id"]
        cursor.execute(
            "UPDATE allocations SET status='ended', end_date=%s WHERE id=%s",
            (date.today().isoformat(), allocation_id)
        )
        cursor.execute(
            "UPDATE rooms SET current_occupancy = GREATEST(current_occupancy-1,0) WHERE id=%s", (room_id,)
        )
        cursor.execute("""
            UPDATE rooms SET status = CASE
                WHEN current_occupancy >= capacity THEN 'full' ELSE 'available'
            END WHERE id = %s
        """, (room_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Allocation ended successfully.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("allocations"))

# ---------------------------------------------------------------------------
# Payments
# ---------------------------------------------------------------------------

@app.route("/payments")
@login_required
def payments():
    month_filter = request.args.get("month", "").strip()
    conn = get_db(); cursor = conn.cursor(dictionary=True)

    if month_filter:
        cursor.execute("""
            SELECT p.id, s.name AS student_name, r.room_number,
                   p.amount, p.payment_date, p.month, p.status
            FROM payments p
            JOIN students s ON p.student_id = s.id
            LEFT JOIN allocations a ON s.id = a.student_id AND a.status = 'active'
            LEFT JOIN rooms r ON a.room_id = r.id
            WHERE p.month = %s ORDER BY p.id DESC
        """, (month_filter,))
    else:
        cursor.execute("""
            SELECT p.id, s.name AS student_name, r.room_number,
                   p.amount, p.payment_date, p.month, p.status
            FROM payments p
            JOIN students s ON p.student_id = s.id
            LEFT JOIN allocations a ON s.id = a.student_id AND a.status = 'active'
            LEFT JOIN rooms r ON a.room_id = r.id
            ORDER BY p.id DESC
        """)
    all_payments = cursor.fetchall()

    current_month = date.today().strftime("%B %Y")
    cursor.execute(
        "SELECT COALESCE(SUM(amount),0) AS total FROM payments WHERE status='paid' AND month=%s",
        (current_month,)
    )
    collected_this_month = cursor.fetchone()["total"]

    cursor.execute(
        "SELECT COUNT(*) AS total FROM payments WHERE status='pending' AND month=%s",
        (current_month,)
    )
    pending_this_month = cursor.fetchone()["total"]

    # Distinct months for filter dropdown
    cursor.execute("SELECT DISTINCT month FROM payments ORDER BY id DESC")
    months = [r["month"] for r in cursor.fetchall()]

    cursor.close(); conn.close()
    return render_template("payments.html",
        payments=all_payments, collected_this_month=collected_this_month,
        pending_this_month=pending_this_month, current_month=current_month,
        months=months, month_filter=month_filter,
        today=date.today().isoformat(),
    )

@app.route("/payments/add", methods=["GET", "POST"])
@login_required
def add_payment():
    conn = get_db(); cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, name FROM students ORDER BY name")
    all_students = cursor.fetchall()
    cursor.close(); conn.close()

    if request.method == "POST":
        student_id = request.form["student_id"]
        amount = request.form["amount"]
        month = request.form["month"].strip()
        status = request.form["status"]
        payment_date = request.form.get("payment_date") or None
        if not student_id or not amount or not month:
            flash("Student, amount, and month are required.", "danger")
            return redirect(url_for("add_payment"))
        try:
            conn = get_db(); cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO payments (student_id, amount, payment_date, month, status) VALUES (%s,%s,%s,%s,%s)",
                (int(student_id), float(amount), payment_date, month, status)
            )
            conn.commit(); cursor.close(); conn.close()
            flash("Payment record added.", "success")
            return redirect(url_for("payments"))
        except Error as e:
            flash(f"Error: {e}", "danger")

    return render_template("add_payment.html",
        students=all_students, today=date.today().isoformat(),
        current_month=date.today().strftime("%B %Y"),
    )

@app.route("/payments/mark_paid/<int:payment_id>", methods=["POST"])
@login_required
def mark_paid(payment_id):
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute(
            "UPDATE payments SET status='paid', payment_date=%s WHERE id=%s",
            (date.today().isoformat(), payment_id)
        )
        conn.commit(); cursor.close(); conn.close()
        flash("Payment marked as paid.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("payments"))

@app.route("/payments/update/<int:payment_id>", methods=["POST"])
@login_required
def update_payment_status(payment_id):
    new_status = request.form["status"]
    payment_date = request.form.get("payment_date") or date.today().isoformat()
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute(
            "UPDATE payments SET status=%s, payment_date=%s WHERE id=%s",
            (new_status, payment_date, payment_id)
        )
        conn.commit(); cursor.close(); conn.close()
        flash("Payment status updated.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("payments"))

@app.route("/payments/delete/<int:payment_id>", methods=["POST"])
@login_required
def delete_payment(payment_id):
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute("DELETE FROM payments WHERE id = %s", (payment_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Payment deleted.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("payments"))

# ---------------------------------------------------------------------------
# Notices
# ---------------------------------------------------------------------------

@app.route("/notices")
@login_required
def notices():
    conn = get_db(); cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM notices ORDER BY posted_date DESC, id DESC")
    all_notices = cursor.fetchall()
    cursor.close(); conn.close()
    return render_template("notices.html", notices=all_notices)

@app.route("/notices/add", methods=["GET", "POST"])
@login_required
def add_notice():
    if request.method == "POST":
        title = request.form["title"].strip()
        message = request.form["message"].strip()
        posted_date = request.form.get("posted_date") or date.today().isoformat()
        if not title or not message:
            flash("Title and message are required.", "danger")
            return redirect(url_for("add_notice"))
        try:
            conn = get_db(); cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO notices (title, message, posted_date, admin_id) VALUES (%s,%s,%s,%s)",
                (title, message, posted_date, current_user.id)
            )
            conn.commit(); cursor.close(); conn.close()
            flash("Notice posted.", "success")
            return redirect(url_for("notices"))
        except Error as e:
            flash(f"Error: {e}", "danger")
    return render_template("add_notice.html", today=date.today().isoformat())

@app.route("/notices/delete/<int:notice_id>", methods=["POST"])
@login_required
def delete_notice(notice_id):
    try:
        conn = get_db(); cursor = conn.cursor()
        cursor.execute("DELETE FROM notices WHERE id = %s", (notice_id,))
        conn.commit(); cursor.close(); conn.close()
        flash("Notice deleted.", "success")
    except Error as e:
        flash(f"Error: {e}", "danger")
    return redirect(url_for("notices"))

# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

# Run init_db when the app starts (works for both gunicorn and direct run)
with app.app_context():
    try:
        init_db()
    except Exception as e:
        print(f"[WARNING] init_db failed: {e}")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
