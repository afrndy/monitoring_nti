import logging
import sys

from waitress import serve

from app import config, db, jobs, web


def main():
    config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  logging.FileHandler(config.DB_PATH.parent / "pencatatan.log", encoding="utf-8")],
    )
    if config.WEB_HOST not in ("127.0.0.1", "localhost") and not config.DASHBOARD_PASSWORD:
        sys.exit("DASHBOARD_PASSWORD wajib diisi kalau WEB_HOST bukan 127.0.0.1")

    db.init()
    web.set_scheduler(jobs.start_scheduler())
    logging.getLogger("apscheduler").setLevel(logging.WARNING)
    logging.info("Dashboard: http://%s:%s  | jadwal: %s", config.WEB_HOST, config.WEB_PORT, ", ".join(config.SCHEDULE))
    serve(web.app, host=config.WEB_HOST, port=config.WEB_PORT, threads=4)


if __name__ == "__main__":
    main()
