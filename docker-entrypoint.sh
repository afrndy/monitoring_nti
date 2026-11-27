#!/bin/sh
# Folder data di-mount dari host dan sering dimiliki root.
# Bereskan izinnya, lalu jalankan app sebagai user biasa (uid 1000).
set -e
if [ "$(id -u)" = "0" ]; then
    mkdir -p /app/data
    chown -R 1000:1000 /app/data
    exec setpriv --reuid=1000 --regid=1000 --clear-groups "$@"
fi
exec "$@"
