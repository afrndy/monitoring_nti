# Pencatatan Suhu Data Center

Aplikasi web kecil yang mencatat suhu dan kelembaban ruang Data Center secara otomatis
dari monitoring **NTI ENVIROMUX E-16D** (`192.168.6.4`). Hasilnya disimpan di database
lokal dan bisa dilihat atau diunduh sebagai Excel dari dashboard.

## Fitur

- Pencatatan otomatis sesuai jadwal. Default: **06:00, 09:00, 12:00, 15:00, 18:00, 21:00, 23:59 WIB**.
- Tombol **Catat Sekarang** untuk mencatat manual. Satu menit maksimal satu catatan.
- Dashboard berisi kondisi terkini (diperbarui tiap menit), riwayat dengan filter tanggal dan pagination,
  serta tombol **Unduh Excel** (.xlsx).
- Kalau E-16D tidak bisa dibaca saat jadwal, catatan tetap dibuat dengan keterangan gagal,
  supaya kelihatan ada jam yang terlewat.

## Data yang dicatat

| Kolom | Sensor di E-16D |
|---|---|
| Suhu Ruangan | Internal Temperature |
| Kelembaban Ruangan | Internal Humidity |
| Rack 1–4 Suhu | Temperature Rack #1 … #4 |
| Rack 1–4 Lembab | Humidity Rack #1 … #4 |
| Status tiap angka | Status sensor di E-16D (Normal / Alert / dll.) |

Nilai disimpan persis seperti yang tampil di E-16D.

---

## Instalasi yang sedang berjalan

| | |
|---|---|
| Server | `zabbix` (192.168.70.10) |
| Folder | `/home/monitoring_nti` |
| Dashboard | http://192.168.70.10:8081 |
| Port | 8081, karena 8080 sudah dipakai di server ini. Diatur lewat `WEB_PORT=8081` di `.env` |
| Login | Password saja, isinya `DASHBOARD_PASSWORD` di `.env` server |
| Data | `/home/monitoring_nti/data/` (database + log) |

### Update aplikasi di server

```bash
cd /home/monitoring_nti
git pull
docker compose up -d --build
sleep 10 && curl http://127.0.0.1:8081/healthz   # harus: ok
```

**Jangan mengedit file yang ada di repo langsung di server** (misalnya `docker-compose.yml`).
Semua pengaturan server cukup di `.env`, yang tidak ikut repo. Kalau sudah terlanjur diedit dan
`git pull` menolak dengan pesan *"Your local changes … would be overwritten"*, buang editannya dulu:

```bash
git checkout <nama-file>
git pull
```

---

## Deploy di server dengan Docker (direkomendasikan)

### Syarat

- Docker dan Docker Compose v2 (`docker compose version`).
- Server **bisa mengakses `http://192.168.6.4`**. Cek dengan `curl -I http://192.168.6.4/login.asp`.

### Langkah

```bash
# 1. Salin folder project ke server, lalu masuk ke foldernya
cd pencatatan-suhu-dc

# 2. Buat file konfigurasi
cp .env.example .env
nano .env
```

Isi minimal di `.env`:

```env
ENVIROMUX_USER=<username E-16D>
ENVIROMUX_PASS=<password E-16D>
DASHBOARD_PASSWORD=<password untuk membuka dashboard>
```

`DASHBOARD_PASSWORD` **wajib diisi**. Tanpa itu container sengaja menolak jalan, supaya
dashboard tidak terbuka untuk semua orang di jaringan.

```bash
# 3. Build dan jalankan
docker compose up -d --build

# 4. Cek status dan log
docker compose ps
docker compose logs -f
```

Buka `http://<ip-server>:8080` (atau port di `WEB_PORT`). Halaman login hanya meminta password,
yaitu isi `DASHBOARD_PASSWORD`. Tombol **Keluar** ada di kanan atas.

**Keluar otomatis setelah 5 menit tanpa aktivitas** (diatur lewat `SESI_MENIT` di `.env`).
Yang dihitung aktivitas: membuka/refresh halaman, Catat Sekarang, filter tanggal, pindah halaman,
dan Unduh Excel. Refresh data otomatis di dashboard tidak dihitung, jadi tab yang dibiarkan terbuka
tetap akan keluar dan kembali ke halaman login.
Mengganti `DASHBOARD_PASSWORD` juga mengeluarkan semua yang sedang login.

### Perintah sehari-hari

| Keperluan | Perintah |
|---|---|
| Lihat log | `docker compose logs -f` |
| Restart | `docker compose restart` |
| Stop | `docker compose down` |
| Update setelah kode diganti | `docker compose up -d --build` |
| Setelah mengubah `.env` | `docker compose up -d` (container dibuat ulang) |

Container otomatis hidup lagi setelah server reboot (`restart: unless-stopped`).

### Lokasi data

Semua data ada di folder `./data` di host:

- `data/pencatatan.db`: database riwayat (SQLite)
- `data/pencatatan.log`: log aplikasi

Untuk **backup**, cukup salin `data/pencatatan.db`. Sebaiknya salin saat container berhenti,
atau pakai `sqlite3 data/pencatatan.db ".backup backup.db"`.

Untuk **memindahkan riwayat dari PC ke server**, salin `data/pencatatan.db` dari PC ke folder `data/`
di server sebelum `docker compose up`.

### Mengganti port

Isi `WEB_PORT` di `.env`, misalnya `WEB_PORT=8081`, lalu jalankan `docker compose up -d`.
Dashboard jadi `http://<ip-server>:8081`. `docker-compose.yml` tidak perlu diubah.

Di dalam container app selalu di port 8080. `WEB_PORT` hanya mengatur port di server.
Jangan mengubah `ports` di `docker-compose.yml` menjadi `"8081:8081"`, karena tidak akan tersambung.

Kalau dashboard bisa dibuka dari server (`curl http://127.0.0.1:8081/healthz` → `ok`) tapi tidak
dari komputer lain, buka port di firewall server: `ufw allow 8081/tcp`.

---

## Menjalankan di PC Windows (tanpa Docker)

Butuh Python 3.12.

1. Salin `.env.example` menjadi `.env`, lalu isi `ENVIROMUX_USER` dan `ENVIROMUX_PASS`.
2. Klik dua kali `start.bat`. Saat pertama dijalankan, dependency akan diinstal otomatis.
3. Buka http://127.0.0.1:8080. Jendela konsol `start.bat` jangan ditutup.

Supaya otomatis jalan setiap login Windows (sekali saja):

```powershell
powershell -ExecutionPolicy Bypass -File install_autostart.ps1
```

Komputer harus menyala pada jam-jam jadwal. Jadwal yang terlewat saat komputer mati tidak disusulkan.

---

## Konfigurasi (`.env`)

| Variabel | Default | Keterangan |
|---|---|---|
| `ENVIROMUX_HOST` | `192.168.6.4` | Alamat E-16D |
| `ENVIROMUX_USER` / `ENVIROMUX_PASS` | – | Login E-16D (wajib) |
| `SCHEDULE` | `06:00,09:00,12:00,15:00,18:00,21:00,23:59` | Jam pencatatan, dipisah koma |
| `TIMEZONE` | `Asia/Jakarta` | Zona waktu jadwal |
| `WEB_HOST` | `127.0.0.1` | Di Docker otomatis `0.0.0.0` |
| `WEB_PORT` | `8080` | Port dashboard |
| `DASHBOARD_PASSWORD` | – | Wajib kalau `WEB_HOST` bukan `127.0.0.1` |
| `SESI_MENIT` | `5` | Keluar otomatis setelah sekian menit tanpa aktivitas |
| `SENSOR_SUHU` / `SENSOR_KELEMBABAN` | `Internal Temperature` / `Internal Humidity` | Nama sensor ruangan |
| `SENSOR_RACKn_SUHU` / `SENSOR_RACKn_LEMBAB` | `Temperature Rack #n` / `Humidity Rack #n` | Nama sensor rack (n = 1–4) |

Nama sensor harus sama persis dengan kolom *Description* di halaman Summary E-16D.
Kalau nama mengandung `#`, beri tanda kutip, misalnya `SENSOR_RACK1_SUHU="Temperature Rack #1"`.

**Jangan pernah meng-commit atau membagikan file `.env`**, karena berisi password.

---

## Penting: jalankan satu instance saja

Kalau aplikasi jalan di PC **dan** di server sekaligus, pencatatan terjadi dua kali di dua database terpisah.
Setelah pindah ke server, matikan versi PC:

```powershell
Unregister-ScheduledTask -TaskName "Pencatatan Suhu DC" -Confirm:$false   # kalau autostart dipasang
```

Lalu tutup jendela `start.bat`.

## Troubleshooting

| Gejala | Penyebab / solusi |
|---|---|
| Dashboard: "Tidak bisa membaca sensor: … timed out" | Server/PC tidak bisa menjangkau 192.168.6.4. Cek jaringan atau firewall. |
| "Login E-16D gagal" | Username/password di `.env` salah, atau user diblokir di E-16D. |
| "Sensor '…' tidak ditemukan" | Nama sensor di E-16D diganti. Samakan `SENSOR_*` di `.env`. |
| Browser: "Unable to connect" | Jalankan `docker compose ps` dan `docker compose logs --tail 30`. Container harus `Up`, dan log harus berisi `Dashboard: http://0.0.0.0:8080`. |
| Log berulang: "DASHBOARD_PASSWORD wajib diisi …" | Isi `DASHBOARD_PASSWORD` di `.env`, lalu `docker compose up -d`. |
| `curl … Connection refused` tepat setelah `up` | App butuh beberapa detik untuk menyala. Tunggu ±10 detik lalu coba lagi. |
| `curl` di server `ok`, tapi dari komputer lain gagal | Firewall server. Jalankan `ufw allow <port>/tcp`. |
| Port tidak tersambung setelah diganti | Port harus diatur lewat `WEB_PORT` di `.env`, bukan dengan mengedit `ports` di `docker-compose.yml`. |
| `git pull`: "Your local changes … would be overwritten" | Ada file repo yang diedit di server. Jalankan `git checkout <file>` lalu `git pull` lagi. |
| Browser masih memunculkan kotak username/password | Tampilan versi lama tersimpan di browser. Tekan Ctrl+F5 atau tutup lalu buka lagi tab-nya. |
| `PermissionError: … /app/data/pencatatan.log` | Folder `data/` dimiliki root. Versi sekarang membereskan ini otomatis. Kalau masih muncul, jalankan `git pull` lalu `docker compose up -d --build`, atau sementara `chown -R 1000:1000 data`. |
| Jam di riwayat meleset | Pastikan `TIMEZONE=Asia/Jakarta` dan jam server benar. |

## Struktur project

```
app/
  enviromux.py        login dan baca sensor E-16D
  jobs.py             proses pencatatan dan jadwal
  db.py               database SQLite
  web.py              API, dashboard, export Excel
  templates/index.html
run.py                titik masuk aplikasi
Dockerfile, docker-compose.yml
start.bat, install_autostart.ps1   untuk Windows
```
