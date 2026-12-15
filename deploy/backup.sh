#!/usr/bin/env bash
#
# SCVMUN backup: the database, the uploaded papers, and the deployment's .env.
#
# One snapshot per run, in its own directory:
#
#   /var/backups/scvmun/scvmun-20261203-033000/
#     db.dump            pg_dump -Fc of the conference database
#     app-data.tar.gz    the app-data volume: papers, audit logs, availability logs
#     env                a copy of .env (mode 600 - it holds secrets)
#     manifest.txt       what, when, sizes
#     SHA256SUMS         integrity check for the two archives
#
# Then it prunes: the newest --keep snapshots are kept and the total is capped at
# --max-gb. The snapshot just written is never deleted, even if it alone is over the cap;
# the cap removes older ones first and only warns if that is not enough.
#
# Usage:
#   deploy/backup.sh                          # defaults: /var/backups/scvmun, keep 5, 10 GB
#   deploy/backup.sh --dir ./backups --keep 3 --max-gb 2
#
# Exit codes: 0 done (or nothing to back up), 1 failed, 2 bad arguments.
#
# Run it as root, or as a user in the docker group that can read the compose file - see
# deploy/BACKUP.md for the systemd timer and the restore procedure.

set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
PROJECT_DIR=${SCVMUN_PROJECT_DIR:-$(cd "$SCRIPT_DIR/.." && pwd -P)}
COMPOSE_FILE=${SCVMUN_COMPOSE_FILE:-$PROJECT_DIR/compose.yaml}

BACKUP_DIR=${SCVMUN_BACKUP_DIR:-/var/backups/scvmun}
KEEP=${SCVMUN_KEEP:-5}
MAX_GB=${SCVMUN_MAX_GB:-10}
PROJECT=${SCVMUN_PROJECT:-scvmun}
TAR_IMAGE=${SCVMUN_TAR_IMAGE:-alpine:3}
DOCKER=${SCVMUN_DOCKER:-docker}

log() { printf '[%s] %s\n' "$(date '+%Y-%m-%d %H:%M:%S')" "$*"; }
die() { log "ERROR: $*"; exit 1; }

usage() { sed -n '2,28p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; }

while [ $# -gt 0 ]; do
  case "$1" in
    --dir)        BACKUP_DIR=$2; shift 2 ;;
    --keep)       KEEP=$2; shift 2 ;;
    --max-gb)     MAX_GB=$2; shift 2 ;;
    --project-dir) PROJECT_DIR=$2; COMPOSE_FILE=$2/compose.yaml; shift 2 ;;
    -h|--help)    usage; exit 0 ;;
    *)            echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

case "$KEEP" in ''|*[!0-9]*) echo "--keep must be a whole number" >&2; exit 2 ;; esac
case "$MAX_GB" in ''|*[!0-9]*) echo "--max-gb must be a whole number" >&2; exit 2 ;; esac
[ "$KEEP" -ge 1 ] || { echo "--keep must be at least 1" >&2; exit 2; }

compose() { ( cd "$PROJECT_DIR" && "$DOCKER" compose -f "$COMPOSE_FILE" "$@" ); }

volume_name() {
  # Resolved by compose labels rather than by name, so a renamed project directory or a
  # custom COMPOSE_PROJECT_NAME cannot make the backup silently empty.
  local name
  name=$("$DOCKER" volume ls -q \
    --filter "label=com.docker.compose.project=$PROJECT" \
    --filter "label=com.docker.compose.volume=$1" | head -n 1)
  if [ -z "$name" ] && "$DOCKER" volume inspect "${PROJECT}_$1" >/dev/null 2>&1; then
    name="${PROJECT}_$1"
  fi
  printf '%s' "$name"
}

dir_size() { du -sk "$1" | awk '{print $1 * 1024}'; }

[ -f "$COMPOSE_FILE" ] || die "compose file not found: $COMPOSE_FILE"
command -v "$DOCKER" >/dev/null 2>&1 || die "docker is not available"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

# One run at a time. `flock` is Linux's; on a host without it the timer's single-run
# schedule is the only protection, which is what macOS development looks like.
if command -v flock >/dev/null 2>&1; then
  exec 9>"$BACKUP_DIR/.lock"
  flock -n 9 || { log "another backup is already running; nothing to do"; exit 0; }
fi

# If the stack is down there is nothing being written, and a nightly failure would be noise.
if ! compose ps --services --status running 2>/dev/null | grep -qx 'db'; then
  log "the db container is not running; skipping (nothing to back up)"
  exit 0
fi

available_kb=$(df -k "$BACKUP_DIR" | awk 'NR==2 {print $4}')
if [ "${available_kb:-0}" -lt 1048576 ]; then
  die "less than 1 GiB free on $(df -k "$BACKUP_DIR" | awk 'NR==2 {print $6}')"
fi

stamp=${SCVMUN_STAMP:-$(date '+%Y%m%d-%H%M%S')}
snapshot="$BACKUP_DIR/scvmun-$stamp"
[ -e "$snapshot" ] && die "snapshot already exists: $snapshot"

cleanup() { rm -rf "$snapshot"; log "removed the partial snapshot"; }
trap 'cleanup; die "backup failed"' ERR

mkdir -p "$snapshot"
chmod 700 "$snapshot"
log "writing $snapshot"

# 1. The database. Inside the container, so the credentials never appear on a command line.
log "dumping the database"
compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$snapshot/db.dump"
if [ "$(head -c 5 "$snapshot/db.dump")" != "PGDMP" ]; then
  die "pg_dump produced something that is not a custom-format archive"
fi

# 2. The papers and logs. A read-only mount, so a bad tar cannot damage the volume.
app_volume=$(volume_name app-data)
[ -n "$app_volume" ] || die "could not find the app-data volume for project '$PROJECT'"
log "archiving the app-data volume ($app_volume)"
"$DOCKER" run --rm \
  -v "$app_volume":/data:ro \
  -v "$snapshot":/backup \
  "$TAR_IMAGE" tar czf /backup/app-data.tar.gz -C /data .

# 3. The deployment's settings. Small, and the only copy of the Turnstile keys; mode 600
#    because it holds the database password.
if [ -f "$PROJECT_DIR/.env" ] && [ "${SCVMUN_SKIP_ENV:-0}" != "1" ]; then
  install -m 600 "$PROJECT_DIR/.env" "$snapshot/env"
  log "copied .env (it contains secrets)"
fi

if command -v sha256sum >/dev/null 2>&1; then
  ( cd "$snapshot" && sha256sum db.dump app-data.tar.gz > SHA256SUMS )
else
  ( cd "$snapshot" && shasum -a 256 db.dump app-data.tar.gz > SHA256SUMS )
fi

{
  echo "created: $(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "host: $(hostname)"
  echo "project: $PROJECT"
  echo "compose: $COMPOSE_FILE"
  echo "db: $(wc -c < "$snapshot/db.dump" | tr -d ' ') bytes"
  echo "app-data: $(wc -c < "$snapshot/app-data.tar.gz" | tr -d ' ') bytes"
  echo "keep: $KEEP snapshots, max $MAX_GB GiB total"
} > "$snapshot/manifest.txt"
chmod 600 "$snapshot/db.dump" "$snapshot/app-data.tar.gz" "$snapshot/manifest.txt" "$snapshot/SHA256SUMS"
[ -f "$snapshot/env" ] && chmod 600 "$snapshot/env"

trap - ERR

# Point at the newest snapshot without scanning directories by eye.
ln -sfn "$(basename "$snapshot")" "$BACKUP_DIR/latest"

# --- retention ------------------------------------------------------------------------
snapshots=()
while IFS= read -r line; do snapshots+=("$line"); done \
  < <(find "$BACKUP_DIR" -maxdepth 1 -type d -name 'scvmun-*' | sort)

while [ "${#snapshots[@]}" -gt "$KEEP" ]; do
  oldest=${snapshots[0]}
  rm -rf "$oldest"
  log "pruned $oldest (keeping the newest $KEEP)"
  snapshots=("${snapshots[@]:1}")
done

max_bytes=$((MAX_GB * 1024 * 1024 * 1024))
while [ "${#snapshots[@]}" -gt 1 ] && [ "$(dir_size "$BACKUP_DIR")" -gt "$max_bytes" ]; do
  oldest=${snapshots[0]}
  rm -rf "$oldest"
  log "pruned $oldest (over the ${MAX_GB} GiB cap)"
  snapshots=("${snapshots[@]:1}")
done

total=$(dir_size "$BACKUP_DIR")
if [ "$total" -gt "$max_bytes" ]; then
  log "WARNING: the newest snapshot alone is $((total / 1024 / 1024)) MiB, over the ${MAX_GB} GiB cap"
fi

log "done: $(basename "$snapshot") ($((total / 1024 / 1024)) MiB across ${#snapshots[@]} snapshot(s))"
