import os, csv, io, calendar
from datetime import date, datetime
from functools import wraps
from decimal import Decimal, InvalidOperation

import mysql.connector
from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "ubah-secret-key-untuk-lokal")

def db():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "4000")),
        user=os.getenv("DB_USER", "root"),
        password=os.getenv("DB_PASSWORD", ""),
        database=os.getenv("DB_NAME", "tanirasio"),
        autocommit=False,
         ssl_disabled=False,
        ssl_verify_cert=False
    )

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "id_petani" not in session:
            flash("Silakan masuk terlebih dahulu.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def money(value):
    try:
        return "Rp " + f"{float(value or 0):,.0f}".replace(",", ".")
    except (ValueError, TypeError):
        return "Rp 0"

app.jinja_env.filters["rupiah"] = money

def selected_period(raw=None):
    raw = raw or date.today().strftime("%Y-%m")
    try:
        datetime.strptime(raw, "%Y-%m")
        return raw
    except (ValueError, TypeError):
        return date.today().strftime("%Y-%m")

def refresh_summary(cur, farmer_id, period):
    cur.execute("""SELECT COALESCE(SUM(jumlah_biaya),0) total
                   FROM PENGELUARAN
                   WHERE id_petani=%s AND DATE_FORMAT(tanggal,'%%Y-%%m')=%s""",
                (farmer_id, period))
    modal = Decimal(str(cur.fetchone()["total"] or 0))
    cur.execute("""SELECT COALESCE(SUM(jumlah_panen_kg*harga_per_kg),0) total
                   FROM PANEN
                   WHERE id_petani=%s AND DATE_FORMAT(tanggal_panen,'%%Y-%%m')=%s""",
                (farmer_id, period))
    income = Decimal(str(cur.fetchone()["total"] or 0))
    profit = income - modal
    cur.execute("""INSERT INTO RINGKASAN_KEUANGAN
                   (id_petani,periode_bulan,total_modal,total_pendapatan,laba_bersih)
                   VALUES (%s,%s,%s,%s,%s)
                   ON DUPLICATE KEY UPDATE total_modal=VALUES(total_modal),
                   total_pendapatan=VALUES(total_pendapatan),laba_bersih=VALUES(laba_bersih)""",
                (farmer_id, period + "-01", modal, income, profit))
    return modal, income, profit

def update_months(cur, farmer_id, periods):
    for p in set(periods):
        if p:
            refresh_summary(cur, farmer_id, p)

@app.route("/")
def index():
    return redirect(url_for("dashboard" if "id_petani" in session else "login"))

@app.route("/daftar", methods=["GET","POST"])
def register():
    if request.method == "POST":
        nama = request.form.get("nama","").strip()
        kontak = request.form.get("kontak","").strip()
        password = request.form.get("password","")
        lokasi = request.form.get("lokasi","").strip()
        luas_raw = request.form.get("luas_lahan","").strip()
        try:
            luas = Decimal(luas_raw) if luas_raw else None
            if not nama or not kontak or len(password) < 8:
                raise ValueError("Isi nama, kontak, dan password minimal 8 karakter.")
            if luas is not None and luas <= 0:
                raise ValueError("Luas lahan harus lebih besar dari 0.")
            email = kontak if "@" in kontak else None
            hp = None if email else kontak
            conn = db(); cur = conn.cursor()
            cur.execute("SELECT id_user FROM `USER` WHERE email=%s OR no_hp=%s", (email or "", hp or ""))
            if cur.fetchone():
                raise ValueError("Email atau nomor HP sudah terdaftar.")
            cur.execute("INSERT INTO `USER` (nama,email,no_hp,password) VALUES (%s,%s,%s,%s)",
                        (nama,email,hp,generate_password_hash(password)))
            uid = cur.lastrowid
            cur.execute("INSERT INTO PETANI (id_user,nama_lengkap,lokasi,luas_lahan) VALUES (%s,%s,%s,%s)",
                        (uid,nama,lokasi or None,luas))
            conn.commit(); cur.close(); conn.close()
            flash("Akun berhasil dibuat. Silakan masuk.", "success")
            return redirect(url_for("login"))
        except (ValueError, InvalidOperation) as e:
            flash(str(e), "danger")
        except mysql.connector.Error:
            try: conn.rollback(); cur.close(); conn.close()
            except Exception: pass
            flash("Pendaftaran gagal. Periksa koneksi database atau kontak yang digunakan.", "danger")
    return render_template("register.html")

@app.route("/masuk", methods=["GET","POST"])
def login():
    if request.method == "POST":
        kontak = request.form.get("kontak","").strip()
        password = request.form.get("password","")
        conn = db(); cur = conn.cursor(dictionary=True)
        cur.execute("""SELECT u.id_user,u.password,p.id_petani,p.nama_lengkap
                       FROM `USER` u JOIN PETANI p ON p.id_user=u.id_user
                       WHERE u.email=%s OR u.no_hp=%s""", (kontak,kontak))
        user = cur.fetchone(); cur.close(); conn.close()
        if user and check_password_hash(user["password"], password):
            session.clear()
            session["id_user"] = user["id_user"]
            session["id_petani"] = user["id_petani"]
            session["nama"] = user["nama_lengkap"]
            return redirect(url_for("dashboard"))
        flash("Email/nomor HP atau password tidak sesuai.", "danger")
    return render_template("login.html")

@app.route("/keluar")
def logout():
    session.clear()
    flash("Kamu sudah keluar dari akun.", "success")
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    period = selected_period(request.args.get("bulan"))
    conn = db(); cur = conn.cursor(dictionary=True)
    modal, income, profit = refresh_summary(cur, session["id_petani"], period)
    conn.commit()
    cur.execute("SELECT nama_lengkap,lokasi,luas_lahan FROM PETANI WHERE id_petani=%s",
                (session["id_petani"],))
    farmer = cur.fetchone()
    cur.execute("""(SELECT tanggal AS tanggal,'Keluar' AS arah,kategori AS judul,
                   nama_keterangan AS detail,jumlah_biaya AS nominal
                   FROM PENGELUARAN WHERE id_petani=%s AND DATE_FORMAT(tanggal,'%%Y-%%m')=%s)
                   UNION ALL
                   (SELECT tanggal_panen AS tanggal,'Masuk' AS arah,'Hasil panen' AS judul,
                   varietas_padi AS detail,jumlah_panen_kg*harga_per_kg AS nominal
                   FROM PANEN WHERE id_petani=%s AND DATE_FORMAT(tanggal_panen,'%%Y-%%m')=%s)
                   ORDER BY tanggal DESC LIMIT 6""",
                (session["id_petani"],period,session["id_petani"],period))
    recent = cur.fetchall()
    cur.execute("""SELECT kategori,SUM(jumlah_biaya) total FROM PENGELUARAN
                   WHERE id_petani=%s AND DATE_FORMAT(tanggal,'%%Y-%%m')=%s
                   GROUP BY kategori ORDER BY total DESC LIMIT 5""",
                (session["id_petani"],period))
    categories = cur.fetchall()
    cur.close(); conn.close()
    return render_template("dashboard.html", farmer=farmer, period=period, modal=modal,
                           income=income, profit=profit, recent=recent, categories=categories)

@app.route("/pengeluaran", methods=["GET","POST"])
@login_required
def expenses():
    conn = db(); cur = conn.cursor(dictionary=True)
    if request.method == "POST":
        action = request.form.get("action","create")
        try:
            tanggal = request.form.get("tanggal","")
            kategori = request.form.get("kategori","").strip()
            ket = request.form.get("keterangan","").strip()
            jumlah = Decimal(request.form.get("jumlah_biaya","0"))
            metode = request.form.get("metode_pembayaran","").strip()
            if not tanggal or not kategori or not ket or jumlah <= 0:
                raise ValueError()
            datetime.strptime(tanggal,"%Y-%m-%d")
            if action == "update":
                rid = int(request.form.get("id","0"))
                cur.execute("""UPDATE PENGELUARAN SET tanggal=%s,kategori=%s,nama_keterangan=%s,
                               jumlah_biaya=%s,metode_pembayaran=%s
                               WHERE id_pengeluaran=%s AND id_petani=%s""",
                            (tanggal,kategori,ket,jumlah,metode or None,rid,session["id_petani"]))
                flash("Pengeluaran berhasil diperbarui.", "success")
            else:
                cur.execute("""INSERT INTO PENGELUARAN
                               (id_petani,tanggal,kategori,nama_keterangan,jumlah_biaya,metode_pembayaran)
                               VALUES (%s,%s,%s,%s,%s,%s)""",
                            (session["id_petani"],tanggal,kategori,ket,jumlah,metode or None))
                flash("Pengeluaran berhasil ditambahkan.", "success")
            update_months(cur,session["id_petani"],[tanggal[:7]])
            conn.commit()
            return redirect(url_for("expenses"))
        except (ValueError,InvalidOperation):
            conn.rollback(); flash("Periksa kembali data. Nominal harus lebih dari nol dan semua kolom wajib diisi.", "danger")
        except mysql.connector.Error:
            conn.rollback(); flash("Data gagal disimpan. Periksa kembali input.", "danger")
    cur.execute("SELECT * FROM PENGELUARAN WHERE id_petani=%s ORDER BY tanggal DESC,id_pengeluaran DESC",
                (session["id_petani"],))
    rows = cur.fetchall(); cur.close(); conn.close()
    return render_template("expenses.html", rows=rows, today=date.today().isoformat())

@app.post("/pengeluaran/<int:rid>/hapus")
@login_required
def delete_expense(rid):
    conn=db(); cur=conn.cursor(dictionary=True)
    cur.execute("SELECT tanggal FROM PENGELUARAN WHERE id_pengeluaran=%s AND id_petani=%s",
                (rid,session["id_petani"]))
    row=cur.fetchone()
    if row:
        cur.execute("DELETE FROM PENGELUARAN WHERE id_pengeluaran=%s AND id_petani=%s",
                    (rid,session["id_petani"]))
        update_months(cur,session["id_petani"],[row["tanggal"].strftime("%Y-%m")])
        conn.commit(); flash("Pengeluaran berhasil dihapus.","success")
    else: flash("Data tidak ditemukan.","warning")
    cur.close(); conn.close()
    return redirect(url_for("expenses"))

@app.route("/panen", methods=["GET","POST"])
@login_required
def harvest():
    conn=db(); cur=conn.cursor(dictionary=True)
    if request.method=="POST":
        try:
            action=request.form.get("action","create")
            tanggal=request.form.get("tanggal_panen","")
            varietas=request.form.get("varietas_padi","").strip()
            kg=Decimal(request.form.get("jumlah_panen_kg","0"))
            harga=Decimal(request.form.get("harga_per_kg","0"))
            if not tanggal or not varietas or kg<=0 or harga<=0: raise ValueError()
            datetime.strptime(tanggal,"%Y-%m-%d")
            if action=="update":
                rid=int(request.form.get("id","0"))
                cur.execute("SELECT tanggal_panen FROM PANEN WHERE id_panen=%s AND id_petani=%s",
                            (rid,session["id_petani"]))
                old=cur.fetchone()
                cur.execute("""UPDATE PANEN SET tanggal_panen=%s,varietas_padi=%s,
                               jumlah_panen_kg=%s,harga_per_kg=%s
                               WHERE id_panen=%s AND id_petani=%s""",
                            (tanggal,varietas,kg,harga,rid,session["id_petani"]))
                months=[tanggal[:7],old["tanggal_panen"].strftime("%Y-%m")] if old else [tanggal[:7]]
                update_months(cur,session["id_petani"],months)
                flash("Data panen berhasil diperbarui.","success")
            else:
                cur.execute("""INSERT INTO PANEN
                               (id_petani,tanggal_panen,varietas_padi,jumlah_panen_kg,harga_per_kg)
                               VALUES (%s,%s,%s,%s,%s)""",
                            (session["id_petani"],tanggal,varietas,kg,harga))
                update_months(cur,session["id_petani"],[tanggal[:7]])
                flash("Data panen berhasil ditambahkan.","success")
            conn.commit(); return redirect(url_for("harvest"))
        except (ValueError,InvalidOperation):
            conn.rollback(); flash("Tanggal, varietas, jumlah kg, dan harga harus diisi dengan benar.", "danger")
        except mysql.connector.Error:
            conn.rollback(); flash("Data panen gagal disimpan.","danger")
    cur.execute("""SELECT *,jumlah_panen_kg*harga_per_kg AS pendapatan_kotor
                   FROM PANEN WHERE id_petani=%s ORDER BY tanggal_panen DESC,id_panen DESC""",
                (session["id_petani"],))
    rows=cur.fetchall(); cur.close(); conn.close()
    return render_template("harvest.html",rows=rows,today=date.today().isoformat())

@app.post("/panen/<int:rid>/hapus")
@login_required
def delete_harvest(rid):
    conn=db(); cur=conn.cursor(dictionary=True)
    cur.execute("SELECT tanggal_panen FROM PANEN WHERE id_panen=%s AND id_petani=%s",
                (rid,session["id_petani"]))
    row=cur.fetchone()
    if row:
        cur.execute("DELETE FROM PANEN WHERE id_panen=%s AND id_petani=%s",(rid,session["id_petani"]))
        update_months(cur,session["id_petani"],[row["tanggal_panen"].strftime("%Y-%m")])
        conn.commit(); flash("Data panen berhasil dihapus.","success")
    else: flash("Data tidak ditemukan.","warning")
    cur.close(); conn.close()
    return redirect(url_for("harvest"))

@app.route("/laporan")
@login_required
def report():
    period=selected_period(request.args.get("bulan"))
    conn=db(); cur=conn.cursor(dictionary=True)
    modal,income,profit=refresh_summary(cur,session["id_petani"],period); conn.commit()
    cur.execute("""SELECT tanggal AS tanggal,'Pengeluaran' AS jenis,kategori AS kategori,
                   nama_keterangan AS keterangan,jumlah_biaya AS nominal,'Keluar' AS arah
                   FROM PENGELUARAN WHERE id_petani=%s AND DATE_FORMAT(tanggal,'%%Y-%%m')=%s
                   UNION ALL
                   SELECT tanggal_panen AS tanggal,'Panen' AS jenis,'Penjualan panen' AS kategori,
                   varietas_padi AS keterangan,jumlah_panen_kg*harga_per_kg AS nominal,'Masuk' AS arah
                   FROM PANEN WHERE id_petani=%s AND DATE_FORMAT(tanggal_panen,'%%Y-%%m')=%s
                   ORDER BY tanggal DESC""",
                (session["id_petani"],period,session["id_petani"],period))
    rows=cur.fetchall(); cur.close(); conn.close()
    return render_template("report.html",period=period,modal=modal,income=income,profit=profit,rows=rows)

@app.route("/laporan/csv")
@login_required
def export_csv():
    period=selected_period(request.args.get("bulan"))
    conn=db(); cur=conn.cursor(dictionary=True)
    cur.execute("""SELECT tanggal AS tanggal,'Pengeluaran' AS jenis,kategori AS kategori,
                   nama_keterangan AS keterangan,jumlah_biaya AS nominal
                   FROM PENGELUARAN WHERE id_petani=%s AND DATE_FORMAT(tanggal,'%%Y-%%m')=%s
                   UNION ALL
                   SELECT tanggal_panen AS tanggal,'Panen' AS jenis,'Penjualan panen' AS kategori,
                   varietas_padi AS keterangan,jumlah_panen_kg*harga_per_kg AS nominal
                   FROM PANEN WHERE id_petani=%s AND DATE_FORMAT(tanggal_panen,'%%Y-%%m')=%s
                   ORDER BY tanggal""",
                (session["id_petani"],period,session["id_petani"],period))
    rows=cur.fetchall(); cur.close(); conn.close()
    out=io.StringIO(); writer=csv.writer(out)
    writer.writerow(["Tanggal","Jenis","Kategori","Keterangan","Nominal (Rp)"])
    for r in rows: writer.writerow([r["tanggal"],r["jenis"],r["kategori"],r["keterangan"],r["nominal"]])
    return Response("\ufeff"+out.getvalue(),mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition":f"attachment; filename=laporan-tanirasio-{period}.csv"})

@app.route("/profil", methods=["GET","POST"])
@login_required
def profile():
    conn=db(); cur=conn.cursor(dictionary=True)
    if request.method=="POST":
        nama=request.form.get("nama_lengkap","").strip()
        lokasi=request.form.get("lokasi","").strip()
        luas_raw=request.form.get("luas_lahan","").strip()
        try:
            luas=Decimal(luas_raw) if luas_raw else None
            if not nama or (luas is not None and luas<=0): raise ValueError()
            cur.execute("UPDATE PETANI SET nama_lengkap=%s,lokasi=%s,luas_lahan=%s WHERE id_petani=%s",
                        (nama,lokasi or None,luas,session["id_petani"]))
            cur.execute("UPDATE `USER` SET nama=%s WHERE id_user=%s",(nama,session["id_user"]))
            conn.commit(); session["nama"]=nama
            flash("Profil berhasil diperbarui.","success")
        except (ValueError,InvalidOperation):
            conn.rollback(); flash("Periksa nama dan luas lahan.","danger")
    cur.execute("""SELECT p.*,u.email,u.no_hp FROM PETANI p JOIN `USER` u ON u.id_user=p.id_user
                   WHERE p.id_petani=%s""",(session["id_petani"],))
    farmer=cur.fetchone(); cur.close(); conn.close()
    return render_template("profile.html",farmer=farmer)

@app.post("/profil/password")
@login_required
def change_password():
    old=request.form.get("password_lama","")
    new=request.form.get("password_baru","")
    conn=db(); cur=conn.cursor(dictionary=True)
    cur.execute("SELECT password FROM `USER` WHERE id_user=%s",(session["id_user"],))
    row=cur.fetchone()
    if row and check_password_hash(row["password"],old) and len(new)>=8:
        cur2=conn.cursor()
        cur2.execute("UPDATE `USER` SET password=%s WHERE id_user=%s",
                     (generate_password_hash(new),session["id_user"]))
        conn.commit(); cur2.close(); flash("Password berhasil diubah.","success")
    else: flash("Password lama salah atau password baru kurang dari 8 karakter.","danger")
    cur.close(); conn.close()
    return redirect(url_for("profile"))

if __name__ == "__main__":
    app.run(debug=True)
