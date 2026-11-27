"""Klien untuk NTI ENVIROMUX E-16D (web server GoAhead)."""
import html
import random
import re
from dataclasses import dataclass

import requests

from . import config


@dataclass
class Sensor:
    name: str
    value: str        # nilai apa adanya, mis. "23.5"
    unit: str         # mis. "C", "%"
    status: str       # mis. "Normal", "Alert"

    @property
    def normal(self) -> bool:
        return self.status.strip().lower() in ("normal", "ok", "closed")


class EnviromuxError(Exception):
    pass


class Enviromux:
    def __init__(self, host=None, user=None, password=None):
        self.base = f"http://{host or config.ENVIROMUX_HOST}"
        self.user = user if user is not None else config.ENVIROMUX_USER
        self.password = password if password is not None else config.ENVIROMUX_PASS
        self.s = requests.Session()

    def login(self):
        if not self.user:
            raise EnviromuxError("ENVIROMUX_USER belum diisi di .env")
        r = self.s.post(
            f"{self.base}/goform/login",
            data={"username": self.user, "password": self.password, "rand": random.random()},
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        if str(data.get("success")) != "true":
            raise EnviromuxError(f"Login E-16D gagal (kode {data.get('success')})")
        # halaman login menyetel document.cookie = data.cookie
        for part in str(data.get("cookie", "")).split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                if k.lower() not in ("path", "expires", "domain", "max-age"):
                    self.s.cookies.set(k, v)

    # Fragmen tabel yang sama dengan yang di-refresh halaman monitoring_summary.asp
    TABLES = ("goform/showIntSensorSummaryTable", "goform/showSensorSummaryTable",
              "goform/showInputsSummaryTable")

    def _fetch_tables(self) -> list[str]:
        pages = []
        for path in self.TABLES:
            r = self.s.get(f"{self.base}/{path}", timeout=15)
            r.raise_for_status()
            pages.append(r.text)
        return pages

    def read_sensors(self) -> dict[str, Sensor]:
        """Kembalikan {nama_sensor: Sensor}. Login otomatis (ulang) kalau sesi habis."""
        if "sessionId" not in self.s.cookies:
            self.login()
        pages = self._fetch_tables()
        if not any("status_row" in p for p in pages):  # sesi kedaluwarsa -> diarahkan ke login
            self.login()
            pages = self._fetch_tables()
        sensors = {}
        for p in pages:
            sensors.update(parse_table(p))
        if not sensors:
            raise EnviromuxError("Tidak ada sensor terbaca dari E-16D")
        return sensors


_ROW = re.compile(r'<tr class="status_row[^"]*">(.*?)</tr>', re.S)
_TD = re.compile(r"<td[^>]*>(.*?)</td>", re.S)
_TAG = re.compile(r"<[^>]+>")
_NUM = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(.*)$")


def parse_table(html_text: str) -> dict[str, Sensor]:
    """Baris tabel: No | Description | Type | Value | Status | Action."""
    out = {}
    for row in _ROW.findall(html_text):
        cells = [html.unescape(_TAG.sub("", c)).strip() for c in _TD.findall(row)]
        if len(cells) < 5 or not cells[1]:
            continue
        raw = cells[3]
        m = _NUM.match(raw)
        value, unit = (m.group(1), m.group(2).replace("°", "").strip()) if m else (raw, "")
        out[cells[1]] = Sensor(name=cells[1], value=value, unit=unit, status=cells[4])
    return out


_shared = None


def shared() -> Enviromux:
    """Satu sesi dipakai bersama (hindari login berulang ke E-16D)."""
    global _shared
    if _shared is None:
        _shared = Enviromux()
    return _shared
