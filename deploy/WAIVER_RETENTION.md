# Waiver retention

Signed waiver submissions are deleted after the conference has been over for 14 full
days. The workflow is:

```text
Conference Start (pinned timeline event) + 14 days
        |
        v
daily host cron -> one-shot API container -> delete waiver_signatures
                                           -> archive every active waiver form
```

The form definitions, their version history, accounts, and the conference timeline are
not deleted. The signatures contain the answers, typed names, amendment history and the
wrapped per-signature data key, so removing each row removes its ciphertext and key as
well.

If you install with `setup.py`, its **WAIVER RETENTION** prompt recommends arming this
job. Answer yes and setup installs the cron entry for you (using sudo if setup is not
running as root). Answer no and you must follow the manual installation below later.
Setup runs before you can sign in and replace the seeded **placeholder** date, so if you
accept its recommendation, set the real Conference Start in the Timeline tab immediately
after setup. The cleanup will otherwise eventually use that placeholder. If you prefer to
verify the saved date first, decline during setup and install the entry afterward using
the manual procedure.

This is intentionally not a FastAPI background task: every API container would run its
own copy. The host cron starts one short-lived container per run, regardless of how many
API replicas are serving traffic. A PostgreSQL transaction advisory lock also makes a
manual run and a cron run safe if they overlap.

## 1. Before enabling it

1. Set `WAIVER_MASTER_KEY` in `.env`. The API and the migration both require it.
2. In the admin **Timeline** tab, save the real "Conference Start" date and time. The
   database is seeded with a placeholder, and this job cannot tell a placeholder from a
   real date.
3. Confirm that no more signatures are expected. The job deletes every signed submission
   once the cutoff is reached, including signatures created after the conference.
4. Leave `WAIVER_RETENTION_ENABLED=false` until those steps are done. The flag is the
   arming step; it does not itself create a schedule.

The cutoff is `starts_at + 14 × 24h`, using the UTC instant stored in the pinned timeline
row. Moving that row changes the cutoff. If it is moved into the past, the next run can
become due immediately; once rows are deleted, changing the date cannot restore them.

## 2. Install the cron entry

If `setup.py` was run and waiver retention was armed, setup already installed this entry;
there is nothing to copy. The manual procedure below is for a deployment where the flag
was set by hand, setup could not obtain root, or the entry needs to be repaired.

The repository ships the cron definition in
[`deploy/cron.d/scvmun-waiver-retention`](cron.d/scvmun-waiver-retention). Its paths
assume the repository is at `/opt/scvmun`; edit them if it is elsewhere.

```bash
sudo install -m 644 deploy/cron.d/scvmun-waiver-retention \
    /etc/cron.d/scvmun-waiver-retention
```

The entry runs daily at 04:15 host time as root. It uses `flock` on the host, then
`docker compose run --rm --no-deps api python -m crud.waiver_retention --apply`. The
`--no-deps` flag means the existing database/service stack must be running; cron does not
start it. Root is needed to read the mode-600 `.env` and use the Docker socket.

Install it on one host. If it is installed on several hosts, the PostgreSQL advisory lock
still permits only one run to apply at a time, but having multiple hosts is unnecessary.
The host also needs the cron package/daemon installed and running; on Ubuntu, check it
with `systemctl is-active cron` and enable it with `sudo systemctl enable --now cron` if
necessary.

The host schedule only chooses when the check happens. Eligibility is always evaluated in
UTC, so the timezone of the Ubuntu host does not change which rows are eligible.

## 3. Verify

The dry run is safe with the flag off and is the best way to check the date and counts:

```bash
cd /opt/scvmun
docker compose run --rm --no-deps api python -m crud.waiver_retention
```

It prints the pinned conference start, cutoff, whether it is due, and the number of
signed rows and active forms. It does not change any row.

When the cutoff has passed and the date is correct, set:

```dotenv
WAIVER_RETENTION_ENABLED=true
```

The next cron run applies the policy. Its output goes to
`/var/log/scvmun-waiver-retention.log`. A successful run with something to remove writes
one business-audit line:

```text
waiver.retention.purged actor=system:waiver-retention cutoff=... deleted=N archived=M
```

It never writes names or answers to that line. With nothing eligible it is a no-op and
does not add an audit entry. It remains scheduled daily: if a form is later reactivated
while the conference date is still past the cutoff, the next run archives it and removes
any new signatures.

## 4. Failure behaviour

- `WAIVER_RETENTION_ENABLED` missing or not `true`: a run with `--apply` exits 0 without
  touching the database.
- The Conference Start row is missing, or more than one row is pinned: the job fails
  closed, deletes nothing, and exits 2. Fix the timeline before re-running.
- Another retention run holds the advisory lock: the second run prints a skip and exits 0.
- The stack/database is unavailable: the run fails nonzero and the next daily run retries.

The scheduled command should not be started from an API process, a uvicorn worker, an API
route, or a cron daemon inside every API container.

## 5. Disable or undo

Set `WAIVER_RETENTION_ENABLED=false` in `.env` (and/or remove the cron entry). Each run
then leaves the database untouched. Forms already archived can be republished from the
admin Waivers screen; signatures already deleted can only be recovered from a backup.

## 6. What this does not delete

This job deletes rows from the live database only:

- **Backups** keep older snapshots (the existing nightly backup defaults to five). They
  are not rewritten by this job; their retention is a separate policy.
- **Audit logs** are append-only. Existing `waiver.signed` lines contain account/form ids
  but no answers, and this job's own line contains only aggregate counts. If those
  historical lines must expire too, that is a separate log-retention change.
- PostgreSQL's ordinary `DELETE` leaves dead tuples for autovacuum and WAL history. This
  is not a secure erase of the physical disk.

The encryption work in `Backend/core/waiver_crypto.py` protects the live at-rest data
and removes each signature's wrapped data key along with its row. Backup-key handling and
the broader erasure policy are still separate work.
