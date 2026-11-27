import json
import sqlite3
from contextlib import contextmanager

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS catatan (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    waktu_catat TEXT NOT NULL,      -- ISO datetime (WIB)
    waktu TEXT NOT NULL,            -- 'Pagi' / 'Sore'
    suhu TEXT,                      -- suhu ruangan
    suhu_status TEXT,               -- status sensor dari E-16D, mis. 'Normal'
    kelembaban TEXT,                -- kelembaban ruangan
    kelembaban_status TEXT,
    racks TEXT,                     -- JSON: [{"suhu","suhu_status","lembab","lembab_status","normal"}, x4]
    keterangan TEXT,
    status TEXT NOT NULL,           -- 'tercatat' / 'gagal-baca'
    error TEXT
);
"""


@contextmanager
def connect():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init():
    with connect() as c:
        c.executescript(SCHEMA)
        # migrasi database lama yang belum punya kolom status
        cols = {r["name"] for r in c.execute("PRAGMA table_info(catatan)")}
        for col in ("suhu_status", "kelembaban_status"):
            if col not in cols:
                c.execute(f"ALTER TABLE catatan ADD COLUMN {col} TEXT")


def insert(**row) -> int:
    if row.get("racks") is not None:
        row["racks"] = json.dumps(row["racks"])
    cols = ",".join(row)
    qs = ",".join("?" for _ in row)
    with connect() as c:
        return c.execute(f"INSERT INTO catatan ({cols}) VALUES ({qs})", list(row.values())).lastrowid


def _to_dict(r):
    d = dict(r)
    d["racks"] = json.loads(d["racks"]) if d.get("racks") else []
    # catatan lama (sebelum status per angka disimpan): turunkan dari data yang ada
    if d["status"] == "tercatat":
        ket = d.get("keterangan") or ""
        d["suhu_status"] = d.get("suhu_status") or ("Normal" if not ket else "Tidak Normal")
        d["kelembaban_status"] = d.get("kelembaban_status") or ("Normal" if not ket else "Tidak Normal")
        for rk in d["racks"]:
            fallback = "Normal" if rk.get("normal") else "Tidak Normal"
            rk.setdefault("suhu_status", fallback)
            rk.setdefault("lembab_status", fallback)
    return d


def get(id_):
    with connect() as c:
        r = c.execute("SELECT * FROM catatan WHERE id=?", (id_,)).fetchone()
    return _to_dict(r) if r else None


def _where(dari, sampai):
    sql, args = " WHERE 1=1", []
    if dari:
        sql += " AND substr(waktu_catat,1,10) >= ?"; args.append(dari)
    if sampai:
        sql += " AND substr(waktu_catat,1,10) <= ?"; args.append(sampai)
    return sql, args


def query(dari=None, sampai=None, limit=None, offset=0):
    """dari/sampai: 'YYYY-MM-DD' (inklusif). Urut terbaru dulu."""
    where, args = _where(dari, sampai)
    sql = "SELECT * FROM catatan" + where + " ORDER BY waktu_catat DESC, id DESC"
    if limit:
        sql += " LIMIT ? OFFSET ?"; args += [int(limit), int(offset)]
    with connect() as c:
        return [_to_dict(r) for r in c.execute(sql, args).fetchall()]


def find_ok_at(waktu_catat: str):
    """Id catatan sukses pada menit yang sama (waktu_catat sudah dibulatkan ke menit)."""
    with connect() as c:
        r = c.execute("SELECT id FROM catatan WHERE waktu_catat=? AND status='tercatat' LIMIT 1",
                      (waktu_catat,)).fetchone()
    return r["id"] if r else None


def count(dari=None, sampai=None) -> int:
    where, args = _where(dari, sampai)
    with connect() as c:
        return c.execute("SELECT COUNT(*) FROM catatan" + where, args).fetchone()[0]
