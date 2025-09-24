from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory, session
from flask_mysqldb import MySQL
import MySQLdb.cursors
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = "rahasia123"  # wajib untuk session & flash

# ================= KONFIGURASI DATABASE =================
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''   # default XAMPP kosong
app.config['MYSQL_DB'] = 'portal_magang'

mysql = MySQL(app)

# ================= KONFIGURASI UPLOAD =================
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


@app.route('/uploads/<filename>')
def uploaded_file(filename):
    """Route untuk akses file upload (proposal, surat, surat_balasan)."""
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)


# ================= ROUTE UTAMA =================
@app.route('/')
def home():
    return render_template("index.html", title="Portal Magang")


@app.route('/contact')
def contact():
    return render_template("contact.html", title="Kontak Kami")


@app.route('/about')
def about():
    return render_template("about.html", title="Tentang Kami")


# ================= REGISTER =================
@app.route('/register', methods=["GET", "POST"])
def register():
    if request.method == "POST":
        nama = request.form.get("nama")
        email = request.form.get("email")
        password = request.form.get("password")

        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO users (nama,email,password,role) VALUES (%s,%s,%s,'user')",
            (nama, email, password),
        )
        mysql.connection.commit()
        cursor.close()
        flash("✅ Registrasi berhasil, silakan login", "success")
        return redirect(url_for('login'))

    return render_template("register.html", title="Register")


# ================= LOGIN =================
@app.route('/login', methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute("SELECT * FROM users WHERE email=%s AND password=%s", (email, password))
        user = cursor.fetchone()
        cursor.close()

        if user:
            session['loggedin'] = True
            session['id'] = user['id']
            session['nama'] = user['nama']
            session['role'] = user['role']
            flash("✅ Login berhasil!", "success")

            # arahkan berdasarkan role
            if user['role'] == "admin":
                return redirect(url_for('admin'))
            else:
                return redirect(url_for('dashboard'))
        else:
            flash("❌ Email atau password salah", "danger")

    return render_template("login.html", title="Login")


@app.route('/logout')
def logout():
    session.clear()
    flash("Anda sudah logout!", "info")
    return redirect(url_for('login'))


# ================= DASHBOARD USER =================
@app.route('/dashboard')
def dashboard():
    if 'loggedin' not in session or session['role'] != 'user':
        return redirect(url_for('login'))
    return render_template("dashboard.html", title="Dashboard")


# ================= FORMULIR PENDAFTARAN =================
@app.route('/formulir', methods=["GET", "POST"])
def formulir():
    if 'loggedin' not in session or session['role'] != 'user':
        return redirect(url_for('login'))

    if request.method == "POST":
        hp = request.form.get("hp")
        tgl_mulai = request.form.get("tgl_mulai")
        tgl_akhir = request.form.get("tgl_akhir")
        universitas = request.form.get("universitas")
        surat = request.files.get("surat")
        proposal = request.files.get("proposal")

        surat_filename, proposal_filename = None, None

        if surat and surat.filename:
            surat_filename = secure_filename(surat.filename)
            surat.save(os.path.join(app.config['UPLOAD_FOLDER'], surat_filename))

        if proposal and proposal.filename:
            proposal_filename = secure_filename(proposal.filename)
            proposal.save(os.path.join(app.config['UPLOAD_FOLDER'], proposal_filename))

        cursor = mysql.connection.cursor()
        sql = """INSERT INTO pendaftaran 
                 (user_id,hp,tgl_mulai,tgl_akhir,universitas,surat,proposal,status)
                 VALUES (%s,%s,%s,%s,%s,%s,%s,'surat diproses')"""
        cursor.execute(sql, (session['id'], hp, tgl_mulai, tgl_akhir, universitas,
                             surat_filename, proposal_filename))
        mysql.connection.commit()
        cursor.close()

        flash("✅ Pendaftaran berhasil dikirim!", "success")
        return redirect(url_for('profile'))

    return render_template("pendaftaran.html", title="Formulir Pendaftaran")


# ================= PROFILE PESERTA =================
@app.route('/profile')
def profile():
    if 'loggedin' not in session:
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM pendaftaran WHERE user_id=%s ORDER BY id DESC", (session['id'],))
    data = cursor.fetchall()
    cursor.close()

    return render_template("profile.html", data=data, title="Profile")


@app.route('/download/<filename>')
def download_surat(filename):
    """User download surat balasan."""
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    if not os.path.exists(file_path):
        flash("❌ File tidak ditemukan", "danger")
        return redirect(url_for('profile'))
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename, as_attachment=True)


# ================= ADMIN =================
@app.route('/admin')
def admin():
    if 'loggedin' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute("SELECT * FROM pendaftaran ORDER BY id DESC")
    data = cursor.fetchall()
    cursor.close()
    return render_template("admin.html", data=data, title="Data Pendaftaran")


@app.route('/admin/update_status/<int:id>/<string:status>')
def update_status(id, status):
    """Admin mengubah status pendaftaran (surat diproses, disposisi, hasil disposisi, diterima, ditolak)."""
    if 'loggedin' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    allowed_status = ["surat diproses", "sedang didisposisi", "hasil didisposisi", "diterima", "ditolak"]
    if status not in allowed_status:
        flash("❌ Status tidak valid!", "danger")
        return redirect(url_for('admin'))

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE pendaftaran SET status=%s WHERE id=%s", (status, id))
    mysql.connection.commit()
    cursor.close()

    flash(f"✅ Status pendaftaran diubah menjadi: {status}", "success")
    return redirect(url_for('admin'))


@app.route('/admin/accept/<int:id>', methods=["GET", "POST"])
def accept_pendaftaran(id):
    """Admin menerima pendaftaran + upload surat balasan."""
    if 'loggedin' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    surat_balasan_filename = None
    if request.method == "POST":
        surat_balasan = request.files.get("surat_balasan")
        if surat_balasan and surat_balasan.filename:
            surat_balasan_filename = secure_filename(surat_balasan.filename)
            surat_balasan.save(os.path.join(app.config['UPLOAD_FOLDER'], surat_balasan_filename))

        cursor = mysql.connection.cursor()
        cursor.execute(
            "UPDATE pendaftaran SET status='diterima', surat_balasan=%s WHERE id=%s",
            (surat_balasan_filename, id),
        )
        mysql.connection.commit()
        cursor.close()
        flash("✅ Pendaftaran diterima & surat balasan diupload!", "success")
    else:
        cursor = mysql.connection.cursor()
        cursor.execute("UPDATE pendaftaran SET status='diterima' WHERE id=%s", (id,))
        mysql.connection.commit()
        cursor.close()
        flash("✅ Pendaftaran diterima!", "success")

    return redirect(url_for('admin'))


@app.route('/admin/reject/<int:id>')
def reject_pendaftaran(id):
    if 'loggedin' not in session or session['role'] != 'admin':
        return redirect(url_for('login'))

    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE pendaftaran SET status='ditolak' WHERE id=%s", (id,))
    mysql.connection.commit()
    cursor.close()
    flash("❌ Pendaftaran ditolak!", "danger")
    return redirect(url_for('admin'))


# ================= RUN APP =================
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
