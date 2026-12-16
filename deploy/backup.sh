#!/bin/sh
# Back up one database to BACKUP_DIR, then delete backups older than
# BACKUP_KEEP_DAYS. The connection comes from the standard PG* variables.
set -eu

: "${BACKUP_DIR:?}" "${PGDATABASE:?}"
keep_days="${BACKUP_KEEP_DAYS:-14}"
file="$BACKUP_DIR/growwise-$(date -u +%Y%m%dT%H%M%SZ).dump"

# The final name appears only once the file is complete and readable.
trap 'rm -f "$file.partial"' EXIT
pg_dump --format=custom --no-owner --file="$file.partial"
pg_restore --list "$file.partial" > /dev/null
mv "$file.partial" "$file"
echo "Backup saved: $file"

# Reached only after a success, so failures never use up the old backups.
find "$BACKUP_DIR" -name 'growwise-*.dump' -mtime "+$keep_days" -delete
