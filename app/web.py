import hmac
import io
from datetime import datetime

from flask import Flask, Response, jsonify, render_template, request
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font

from . import config, db, jobs

app = Flask(__name__)
_scheduler = None


def set_scheduler(s):
    global _scheduler
    _scheduler = s


@app.before_request
def _auth():
    # Kalau DASHBOARD_PASSWORD diisi (wajib saat dipasang di server), minta Basic Auth.
    pw = config.DASHBOARD_PASSWORD
    if not pw or request.path == "/healthz":
        return None
    a = request.authorization
    if a and hmac.compare_digest(a.password or "", pw):
        return None
    return Response("Login diperlukan", 401, {"WWW-Authenticate": 'Basic realm="Pencatatan Suhu DC"'})


@app.get("/healthz")
def healthz():
    return "ok"


@app.get("/")
def index():
    return render_template("index.html")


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
    head = ["Tanggal", "Jam", "Waktu",
            "Suhu Ruangan (°C)", "Status", "Kelembaban Ruangan (%)", "Status"]
    for i in range(1, 5):
        head += [f"Rack {i} Suhu (°C)", "Status", f"Rack {i} Lembab (%)", "Status"]
    ws.append(head)

    for r in rows:
        t = datetime.fromisoformat(r["waktu_catat"])
        line = [t.date(), t.strftime("%H:%M"), r["waktu"],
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
    ws.freeze_panes = "D2"
    ws.auto_filter.ref = ws.dimensions

    buf = io.BytesIO()
    wb.save(buf)
    name = f"suhu-dc_{a.get('dari') or 'awal'}_{a.get('sampai') or 'akhir'}.xlsx"
    return Response(buf.getvalue(),
                    mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
