import hashlib
import hmac
import io
import time
from datetime import datetime, timedelta

from flask import Flask, Response, jsonify, redirect, render_template, request, session, url_for
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from . import config, db, jobs

app = Flask(__name__)
_scheduler = None


def set_scheduler(s):
    global _scheduler
    _scheduler = s


# Kunci sesi diturunkan dari password: ganti password = semua sesi lama otomatis keluar.
app.secret_key = hashlib.sha256(f"pencatatan-suhu-dc:{config.DASHBOARD_PASSWORD}".encode()).digest()
app.permanent_session_lifetime = timedelta(minutes=config.SESI_MENIT)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

PUBLIC_PATHS = {"/healthz", "/login"}


def _sesi_aktif() -> bool:
    """Sesi berlaku kalau aktivitas terakhir < SESI_MENIT lalu.
    Permintaan refresh otomatis (header X-Background) tidak memperpanjang sesi."""
    if not session.get("login"):
        return False
    now = time.time()
    if now - session.get("aktif", 0) > config.SESI_MENIT * 60:
        session.clear()
        return False
    if request.headers.get("X-Background") != "1":
        session["aktif"] = now
    return True


@app.before_request
def _auth():
    # Kalau DASHBOARD_PASSWORD diisi (wajib saat dipasang di server), minta login.
    if not config.DASHBOARD_PASSWORD or request.path in PUBLIC_PATHS or _sesi_aktif():
        return None
    if request.path.startswith("/api/"):
        return jsonify(ok=False, error="Login diperlukan"), 401
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    pw = config.DASHBOARD_PASSWORD
    if not pw:
        return redirect(url_for("index"))
    error = None
    if request.method == "POST":
        if hmac.compare_digest(request.form.get("password", "").encode(), pw.encode()):
            session.clear()
            session.permanent = True
            session["login"] = True
            session["aktif"] = time.time()
            return redirect(url_for("index"))
        time.sleep(1)  # perlambat tebak-tebakan password
        error = "Password salah"
    return render_template("login.html", error=error), (401 if error else 200)


@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/")
def index():
    return render_template("index.html", auth=bool(config.DASHBOARD_PASSWORD))


@app.get("/api/status")
def status():
    nxt = None
    if _scheduler:
        times = [j.next_run_time for j in _scheduler.get_jobs() if j.next_run_time]
        nxt = min(times).isoformat() if times else None
    return jsonify(schedule=config.SCHEDULE, next_run=nxt)


@app.get("/api/current")
def current():
    try:
        return jsonify(ok=True, waktu=jobs.now().isoformat(), **jobs.read_current())
    except Exception as e:
        return jsonify(ok=False, error=str(e)), 502


@app.get("/api/history")
def history():
    a = request.args
    per = max(1, min(int(a.get("per", 10)), 200))
    page = max(1, int(a.get("page", 1)))
    total = db.count(a.get("dari"), a.get("sampai"))
    rows = db.query(a.get("dari"), a.get("sampai"), per, (page - 1) * per)
    return jsonify(rows=rows, total=total, page=page, per=per)


@app.post("/api/catat")
def catat():
    id_, baru = jobs.record()
    return jsonify(baru=baru, **db.get(id_))


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return v


@app.get("/export.xlsx")
def export_xlsx():
    a = request.args
    rows = sorted(db.query(a.get("dari"), a.get("sampai")), key=lambda r: r["waktu_catat"])

    wb = Workbook()
    ws = wb.active
    ws.title = "Pencatatan Suhu DC"
    head = ["Tanggal", "Jam",
            "Suhu Ruangan (°C)", "Status", "Kelembaban Ruangan (%)", "Status"]
    for i in range(1, 5):
        head += [f"Rack {i} Suhu (°C)", "Status", f"Rack {i} Lembab (%)", "Status"]
    ws.append(head)

    for r in rows:
        t = datetime.fromisoformat(r["waktu_catat"])
        line = [t.date(), t.strftime("%H:%M"),
                _num(r["suhu"]), r.get("suhu_status"), _num(r["kelembaban"]), r.get("kelembaban_status")]
        racks = r["racks"] or [{}] * 4
        for rk in racks:
            line += [_num(rk.get("suhu")), rk.get("suhu_status"), _num(rk.get("lembab")), rk.get("lembab_status")]
        ws.append(line)

    bold = Font(bold=True)
    for c in ws[1]:
        c.font = bold
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for row in ws.iter_rows(min_row=2, max_col=1):
        row[0].number_format = "DD/MM/YYYY"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 13
    ws.column_dimensions["A"].width = 12
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions

    buf = io.BytesIO()
    wb.save(buf)
    name = f"suhu-dc_{a.get('dari') or 'awal'}_{a.get('sampai') or 'akhir'}.xlsx"
    return Response(buf.getvalue(),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
