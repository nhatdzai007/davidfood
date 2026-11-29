#!/usr/bin/env bash
# Daily MySQL backup, keeps the newest 7 files. Reads DB_* from the project's .env.
# Install: sudo cp deploy/backup_mysql.sh /usr/local/bin/davidfood-backup && sudo chmod 750 /usr/local/bin/davidfood-backup
# Cron (root): echo "30 2 * * * root /usr/local/bin/davidfood-backup" | sudo tee /etc/cron.d/davidfood-backup
set -euo pipefail

APP_DIR="${APP_DIR:-/srv/davidfood/app}"
BACKUP_DIR="${BACKUP_DIR:-/srv/davidfood/backups}"
KEEP="${KEEP:-7}"

get() { grep -E "^$1=" "$APP_DIR/.env" | tail -n1 | cut -d= -f2-; }
DB_NAME="$(get DB_NAME)"; DB_USER="$(get DB_USER)"; DB_PASSWORD="$(get DB_PASSWORD)"
DB_HOST="$(get DB_HOST)"; DB_PORT="$(get DB_PORT)"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"
FILE="$BACKUP_DIR/${DB_NAME}_$(date +%F_%H%M).sql.gz"

# Password via a temporary option file, never on the command line (visible in ps).
CNF="$(mktemp)"
trap 'rm -f "$CNF"' EXIT
printf '[client]\nuser=%s\npassword=%s\nhost=%s\nport=%s\n' "$DB_USER" "$DB_PASSWORD" "${DB_HOST:-127.0.0.1}" "${DB_PORT:-3306}" > "$CNF"

mysqldump --defaults-extra-file="$CNF" --single-transaction --routines --triggers --no-tablespaces \
  --default-character-set=utf8mb4 "$DB_NAME" | gzip > "$FILE"
chmod 600 "$FILE"

# Also keep a copy of uploads alongside (small for a student project).
tar -czf "$BACKUP_DIR/media_$(date +%F).tar.gz" -C "$APP_DIR" media 2>/dev/null || true

ls -1t "$BACKUP_DIR"/"${DB_NAME}"_*.sql.gz | tail -n +"$((KEEP + 1))" | xargs -r rm -f
ls -1t "$BACKUP_DIR"/media_*.tar.gz 2>/dev/null | tail -n +"$((KEEP + 1))" | xargs -r rm -f
echo "Backup OK: $FILE"
