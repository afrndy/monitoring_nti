"""Logika pencatatan: baca sensor E-16D -> simpan ke database lokal."""
import logging
import threading
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from . import config, db, enviromux

log = logging.getLogger("pencatatan")
_lock = threading.Lock()  # cegah dua pencatatan berjalan bersamaan


def now():
    return datetime.now(config.TZ).replace(second=0, microsecond=0)


def pagi_sore(t: datetime) -> str:
    return "Pagi" if t.hour < config.SORE_MULAI_JAM else "Sore"


def read_current() -> dict:
    """Baca sensor sekarang. Nilai disimpan persis seperti tampil di E-16D."""
    sensors = enviromux.shared().read_sensors()

    def need(name):
        if name not in sensors:
            raise RuntimeError(f"Sensor '{name}' tidak ditemukan di E-16D")
        return sensors[name]

    suhu, lembab = need(config.SENSOR_SUHU), need(config.SENSOR_KELEMBABAN)
    catatan = [f"{s.name}: {s.status}" for s in (suhu, lembab) if not s.normal]
    racks = []
    for nama_suhu, nama_lembab in config.RACKS:
        rs, rl = need(nama_suhu), need(nama_lembab)
        racks.append({"suhu": rs.value, "suhu_status": rs.status,
                      "lembab": rl.value, "lembab_status": rl.status,
                      "normal": rs.normal and rl.normal})
        catatan += [f"{s.name}: {s.status}" for s in (rs, rl) if not s.normal]

    return {"suhu": suhu.value, "suhu_status": suhu.status,
            "kelembaban": lembab.value, "kelembaban_status": lembab.status,
            "racks": racks, "keterangan": "; ".join(catatan)}


def record() -> tuple[int, bool]:
    """Satu kali pencatatan -> (id, baru). Satu menit maksimal satu catatan sukses.
    Kalau sensor gagal dibaca, tetap dicatat sebagai gagal."""
    with _lock:
        t = now()
        existing = db.find_ok_at(t.isoformat())
        if existing:
            return existing, False
        base = {"waktu_catat": t.isoformat(), "waktu": pagi_sore(t)}
        try:
            data = read_current()
        except Exception as e:
            log.exception("Gagal membaca sensor")
            return db.insert(**base, status="gagal-baca", error=str(e)), True
        id_ = db.insert(**base, status="tercatat", **data)
        log.info("Catatan #%s: suhu %s, lembab %s", id_, data["suhu"], data["kelembaban"])
        return id_, True


def start_scheduler() -> BackgroundScheduler:
    sched = BackgroundScheduler(timezone=config.TZ)
    for hhmm in config.SCHEDULE:
        h, m = hhmm.split(":")
        sched.add_job(record, CronTrigger(hour=int(h), minute=int(m), timezone=config.TZ),
                      id=f"catat-{hhmm}", misfire_grace_time=600, coalesce=True)
    sched.start()
    return sched
