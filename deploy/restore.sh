#!/bin/sh
# Restore a backup into a NEW database: restore.sh <file> <new database name>
# It never touches an existing database. Point the app at the new one afterwards.
set -eu

file="${1:?Usage: restore.sh <file> <new database name>}"
target="${2:?Usage: restore.sh <file> <new database name>}"

pg_restore --list "$file" > /dev/null
# Fails if the database already exists.
createdb "$target"
pg_restore --exit-on-error --single-transaction --no-owner --dbname="$target" "$file"
echo "Restored $file into $target"
