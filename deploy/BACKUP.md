# Backups

`deploy/backup.sh` takes one snapshot of everything that must be restored together, prunes
old ones, and caps the total size. A systemd timer runs it nightly.

**A backup on the same disk is not a backup.** The script writes to `/var/backups/scvmun`;
copy that directory off the host (§5) or a dead disk takes the snapshots with it.

---

## 1. What a snapshot contains

```
/var/backups/scvmun/scvmun-20261203-033000/
  db.dump            pg_dump -Fc of the conference database
  app-data.tar.gz    the app-data volume: papers, Event Program images, audit logs, availability logs
  env                a copy of .env (mode 600 — it holds the database password)
  manifest.txt       when, where, sizes
  SHA256SUMS         integrity check for the two archives
```

`latest` is a symlink to the newest snapshot, so scripts can use
`/var/backups/scvmun/latest/db.dump` without knowing the timestamp.

**Why both halves:** `position_papers` and `program_images` store *relative paths* into
`/data`. Restoring the database alone gives rows pointing at files that no longer exist;
restoring `/data` alone gives files nothing references. Restore them together.

Not included: the TLS certificate and key (reissue them), and the Docker images (rebuild or
pull). The `.env` copy is included because it is the only place the Turnstile keys live —
treat the snapshot as containing secrets, and keep the directory at mode `700`.

---

## 2. Install the timer

The units assume the repository is at `/opt/scvmun`; edit `ExecStart` if yours is elsewhere.

```bash
sudo install -m 644 deploy/systemd/scvmun-backup.service /etc/systemd/system/
sudo install -m 644 deploy/systemd/scvmun-backup.timer   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now scvmun-backup.timer
```

The service needs Docker and `.env` (mode 600), so it runs as `root` by default. To run it
as a deploy user instead, add `User=deploy` to the unit and make sure that user is in the
`docker` group and can read `/opt/scvmun/.env`.

The script also works from cron if you would rather not use systemd:

```cron
30 3 * * * /bin/bash /opt/scvmun/deploy/backup.sh --dir /var/backups/scvmun >> /var/log/scvmun-backup.log 2>&1
```

---

## 3. Configure

Flags (also settable as `SCVMUN_*` environment variables in the unit):

| Flag | Default | Meaning |
| --- | --- | --- |
| `--dir` | `/var/backups/scvmun` | where snapshots go; created with mode 700 |
| `--keep` | `5` | how many snapshots the count limit keeps |
| `--max-gb` | `10` | total size cap for **all** backups |
| `--project-dir` | the repo root | where `compose.yaml` lives |
| `SCVMUN_SKIP_ENV=1` | unset | do not copy `.env` into the snapshot |

**How the two limits interact:** the snapshot just written is never deleted. Older snapshots
are removed until the count fits `--keep` and the total fits `--max-gb`; if the newest
snapshot alone is over the cap, it is kept and the run logs a warning. With the defaults that
means: five nightly snapshots, and once they exceed 10 GiB the oldest go early.

Papers and Event Program images dominate the size — a compressed dump of the conference
database is tens of KB, while `app-data` grows by the PDFs and images. 10 GiB is roughly
1 000–2 000 position papers; check `manifest.txt` after the first week if your delegates or
admins upload large files.

The script skips the run and exits `0` when the `db` container is not running, so a stack
that is down overnight does not produce a nightly failure alert.

---

## 4. Verify it ran

```bash
systemctl list-timers scvmun-backup.timer
sudo journalctl -u scvmun-backup.service -n 30 --no-pager
sudo ls -l /var/backups/scvmun/latest/
sudo cat /var/backups/scvmun/latest/manifest.txt
cd /var/backups/scvmun/latest && sudo sha256sum -c SHA256SUMS
```

A healthy run ends with `done: scvmun-… (N MiB across K snapshot(s))`.

**Watch the absence, not just the failures.** The dangerous case is a timer that stops
running; uncomment the `ExecStartPost` curl line in the unit and point it at a dead-man
switch (healthchecks.io or similar) so silence becomes an alert.

---

## 5. Copy it off the host

Once a snapshot exists, push the directory with any tool you already trust. `restic` is the
best fit over SSH-only access: incremental, encrypted, deduplicated, retention built in.

```bash
# One-time: create an encrypted repository on another machine you can SSH to.
restic -r sftp:backup-host:/srv/scvmun-restic init

# Nightly, after the local snapshot (add to the same timer unit as a second ExecStart, or
# to the end of backup.sh):
restic -r sftp:backup-host:/srv/scvmun-restic backup /var/backups/scvmun/latest \
  --tag scvmun
restic -r sftp:backup-host:/srv/scvmun-restic forget \
  --keep-daily 14 --keep-weekly 8 --keep-monthly 6 --prune
```

An S3/B2 bucket works the same way (`-r s3:…`). The local `--keep 5` stays small, and the
offsite copy holds the longer history.

---

## 6. Restore

Stop the API and the availability monitor first so nothing writes while the database and
volume are being replaced, and keep the same deployment (same `.env`, same volume names).

```bash
cd /opt/scvmun
SNAP=/var/backups/scvmun/latest

# 0. If .env was lost, put it back (it is the only copy of the Turnstile keys).
sudo install -m 600 "$SNAP/env" .env

# 1. Stop the writers (the monitor also writes the availability files in the volume).
docker compose stop api monitor

# 2. Database. --clean drops the existing objects first; --no-owner avoids role mismatches.
docker compose exec -T db sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --exit-on-error' \
  < "$SNAP/db.dump"

# 3. Papers and logs. This replaces the volume's contents.
docker run --rm -v scvmun_app-data:/data -v "$SNAP":/backup alpine:3 \
  sh -c 'rm -rf /data/* /data/.[!.]*; tar xzf /backup/app-data.tar.gz -C /data'

# 4. Back online, and check the API can reach the database.
docker compose start api monitor
curl -k https://localhost/healthz
```

The `pg_restore` line reads the archive from stdin, so the dump never has to be copied into
the container. If the volume name differs (a custom `COMPOSE_PROJECT_NAME`), check it with
`docker volume ls`.

**Run the drill.** Once a quarter — or at least before the conference — restore into a
scratch database and confirm the row counts, so the first restore you attempt is not the one
that matters:

```bash
docker compose exec -T db sh -c \
  'dropdb -U "$POSTGRES_USER" --if-exists scvmun_restore && createdb -U "$POSTGRES_USER" scvmun_restore'
docker compose exec -T db sh -c \
  'pg_restore -U "$POSTGRES_USER" -d scvmun_restore --no-owner --exit-on-error' < "$SNAP/db.dump"
docker compose exec -T db sh -c \
  'psql -U "$POSTGRES_USER" -d scvmun_restore -c "select count(*) from delegates;"'
docker compose exec -T db sh -c 'dropdb -U "$POSTGRES_USER" scvmun_restore'
```
