# Deployment notes

## Bare-metal nginx (optional): rate limits and body-size caps

The Compose deployment uses Caddy, configured in `Frontend/Caddyfile`. This section is for
the optional nginx install without containers.

Four files here:

| file | goes to | why there |
| --- | --- | --- |
| `nginx/scvmun-zones.conf` | `/etc/nginx/scvmun-zones.conf`, included from `http{}` | `limit_req_zone` is only valid in the `http` context |
| `nginx/scvmun-site.conf` | `/etc/nginx/sites-available/scvmun` (+ symlink into `sites-enabled`) | the `server{}` blocks |
| `nginx/scvmun-proxy.conf` | `/etc/nginx/snippets/scvmun-proxy.conf` | the proxy headers, defined once for three locations |
| `nginx/scvmun-security-headers.conf` | `/etc/nginx/snippets/scvmun-security-headers.conf` | CSP, HSTS and the other browser security headers |

```bash
sudo cp deploy/nginx/scvmun-zones.conf /etc/nginx/scvmun-zones.conf
sudo cp deploy/nginx/scvmun-site.conf  /etc/nginx/sites-available/scvmun
sudo cp deploy/nginx/scvmun-proxy.conf /etc/nginx/snippets/scvmun-proxy.conf
sudo cp deploy/nginx/scvmun-security-headers.conf /etc/nginx/snippets/scvmun-security-headers.conf
sudo ln -s /etc/nginx/sites-available/scvmun /etc/nginx/sites-enabled/scvmun
# add to /etc/nginx/nginx.conf, inside http{}:
#   include /etc/nginx/scvmun-zones.conf;
sudo nginx -t && sudo systemctl reload nginx
```

Replace `<DOMAIN>`, and check that `root` in the site file matches where the frontend was
built (`npm run build` in `Frontend/`, then copy `dist/`).

### Run the API on loopback, trusting the proxy

```bash
uvicorn main:app --host 127.0.0.1 --port 8000 \
    --proxy-headers --forwarded-allow-ips=127.0.0.1
```

The two proxy flags matter: without them `request.client.host` is `127.0.0.1` for every
request, so anything that reasons about client IPs — including these limits — treats the
whole world as one client.

### What the limits are

| zone | applies to | rate | burst |
| --- | --- | --- | --- |
| `scvmun_auth` | `/api/auth/` (login, register) | 10/min per IP | 5 |
| `scvmun_upload` | `POST /api/delegate/upload-paper` | 6/min per IP | 2 |
| `scvmun_general` | everything else under `/api/` | 60/min per IP | 30 |

`burst` allows short spikes; `nodelay` serves them immediately instead of queueing. A
client that exceeds the rate gets **429** with `{"message": "..."}`, not nginx's HTML.

These are per **IP**, so a whole school behind one NAT shares a bucket — the burst values
are generous for that reason, and the per-account upload cap lives in the API instead
(`MAX_UPLOADS_PER_HOUR` in `core/controls.py`).

### Verifying without blocking anyone

Add `limit_req_dry_run on;` to the `http{}` block (or a `server{}` block) to have nginx log
what it *would* reject without rejecting it, then watch the error log:

```bash
sudo nginx -t && sudo systemctl reload nginx
tail -f /var/log/nginx/error.log | grep limiting
```

To see it actually block, send a burst and expect 429s after the burst is used up:

```bash
for i in $(seq 1 15); do
  curl -s -o /dev/null -w '%{http_code}\n' https://<DOMAIN>/api/health-check
done
```

### Body sizes

`client_max_body_size` is **1m** for everything, so a huge body cannot be posted at any
route. Two upload locations are larger: **12m** for the delegate paper upload, double the
app's own 10 MB paper limit (`PAPER_MAX_MB` in `core/storage.py`), and **6m** for the admin
Event Program image upload, against the app's own 5 MB limit (`PROGRAM_IMAGE_MAX_MB`). Both
are deliberately above the app limit so the app still gets to answer with its own 413
message rather than nginx's.

## Cloudflare Turnstile keys

The human check on login/register needs **both** keys, or it is off:

| where | variable | notes |
| --- | --- | --- |
| server env | `TURNSTILE_SECRET` | the widget's secret; never in the repo, and it also turns the check on |
| server env | `TURNSTILE_HOSTNAMES` | **required when the secret is set**; comma-separated frontend hostnames |
| server env | `ADMIN_API_KEY` | optional; lets an admin CLI/application log in without Turnstile |
| frontend build | `VITE_TURNSTILE_SITE_KEY` | public; **baked in at build time** |

Store the secret in the ignored `Backend/crud/.env`, without ever putting it in a shell
history or a chat message:

```bash
cd Backend/crud
read -rsp 'Turnstile secret: ' s; echo
printf '\nTURNSTILE_SECRET=%s\n' "$s" >> .env
unset s
```

`TURNSTILE_HOSTNAMES` must list the frontend's hostname exactly as Siteverify reports it:

| deployment | value |
| --- | --- |
| production | `scvmun.esuhsd.org` |
| local development | `localhost,127.0.0.1` |

**Production must not include `localhost` or `127.0.0.1`.** Anyone can serve a page from
`localhost`, so a shared allow-list would let a token minted on someone else's machine pass
on the real site — which is the whole reason the flow keeps the two lists apart. An empty
list is treated as a misconfiguration and *rejects every login*, deliberately: with nothing
to compare against, accepting any hostname Cloudflare reports would make the check theatre.

The widget's own domain list (Cloudflare dashboard → Turnstile → the widget → Settings) has
to contain **both** `scvmun.esuhsd.org` and `localhost`, or the widget refuses to render on
the origin it is served from. Registering both is safe precisely because each deployment
validates its own hostname above.

The widget is rendered with `action: "auth"`, which Siteverify echoes back; the server
rejects a token minted for any other action, so the value in
`Frontend/src/views/auth/LoginRegisterView.vue` and `core/captcha.py` must stay in step.

### Admin CLI key

A CLI cannot solve the widget, so an optional server-side key exists for it. With
`ADMIN_API_KEY` set, `POST /api/auth/login` carrying it as
`Authorization: Bearer <key>` and no body returns a normal admin session without a
Turnstile token. It is optional and off when empty; treat it like `TURNSTILE_SECRET`.
`setup.py` asks for it in the `.env` step (leave the prompt blank to disable it).
Generate it on the server and append it to the same `.env`:

```bash
printf 'ADMIN_API_KEY=%s\n' "$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')" >> .env
```

### Waiver encryption key

Signed waiver answers, names and amendment history are encrypted at rest. Each signature
has its own random 256-bit data key, itself wrapped by the deployment's
`WAIVER_MASTER_KEY`. The key is required: compose refuses to start the API or migration
without it.

Generate it once on the server and put it in `.env` (setup.py does this automatically for
a new installation, and preserves an existing value):

```bash
python3 -c "import base64,secrets; print('WAIVER_MASTER_KEY=' + base64.b64encode(secrets.token_bytes(32)).decode())" >> .env
```

Keep it secret and **never change it once signatures exist**: a new key cannot unwrap the
old per-signature data keys, so every stored signature becomes unreadable. Keep it with
the copy of `.env` that belongs with your database backup.

```bash
# Frontend/.env (or .env.production) before building:
VITE_TURNSTILE_SITE_KEY=0x4AAAAAAFfdf-btRVoOqr55
cd Frontend && npm run build
```

Because Vite inlines the key, a production bundle built without it has the widget compiled
out while the API (with the secret set) still demands a token — every login would fail. Set
both, or neither.

For local development, leave both unset. To exercise the widget without a Cloudflare
account, use the published test key that always passes:
`VITE_TURNSTILE_SITE_KEY=1x00000000000000000000AA` with
`TURNSTILE_SECRET=1x0000000000000000000000000000000AA` (the test secret still calls
Cloudflare's API, so it needs network access).

Startup tells you which state you are in, in the technical log:

| log line | meaning |
| --- | --- |
| `captcha.disabled` | no `TURNSTILE_SECRET`: logins are open (development) |
| `captcha.misconfigured` | secret set but `TURNSTILE_HOSTNAMES` empty: every login is rejected |
| (neither) | the check is on |

## Self-hosting with Docker Compose

The supported deployment is four long-running services plus a one-shot migration job,
defined in [`compose.yaml`](../compose.yaml) at the repository root. The API service can
run more than one container:

| Container | What it runs | Published |
| --- | --- | --- |
| `web` | Caddy, the Vite build, TLS termination, the `/api` proxy | 80 and 443 |
| `api` | FastAPI + uvicorn, one or more replicas | nothing |
| `db` | PostgreSQL 18.6 | nothing |
| `monitor` | probes the published HTTP/HTTPS entrypoints | nothing |
| `migrate` | `alembic upgrade head`, then exits | nothing |

Only `web` is reachable from outside. Because the SPA and the API share an origin through
Caddy, CORS is not exercised in this topology.

`api` waits for `migrate` to exit successfully, so every `docker compose up` applies the
pending migrations before the new code can serve a request. A migration that fails stops
the API from starting and leaves the reason in `docker compose logs migrate`, rather than
letting the API answer 500s against a half-updated schema.

The `monitor` service is separate from the API on purpose: an API restart must not be
reported as site downtime, and proxy/TLS outages must still be observed while the API is
healthy. Every 30 seconds it requests `/healthz` over both published ports (the host ports
from `WEB_PORT` and `WEB_TLS_PORT`); Caddy proxies that to the API, which checks the
database. A successful cycle means Caddy + API + database all answered publicly. A gap of
more than 60 seconds between successful cycles is recorded in the downtime log, which the
Admin Diagnostics tab reads.

### API replicas and database connections

`API_REPLICAS` (default `2`) sets how many API containers Compose runs. Each keeps one
uvicorn worker, so each has its own Python process and GIL. Caddy looks up the Docker
service name every five seconds, discovers all replica addresses, and spreads requests
with least-connections load balancing. There is no sticky-session policy. A new replica
joins the rotation without a Caddy restart, and a removed one disappears after the DNS
refresh.

The API authenticates sessions through PostgreSQL, stores uploads and audit logs on the
shared `app-data` volume, and leaves per-IP rate limiting at Caddy. It therefore does not
need one request path to keep reaching the same replica.

Scale with `API_REPLICAS` in `.env` and run `docker compose up -d`, or use
`docker compose up -d --scale api=4` for a one-off change. When running an administrative
command in a scaled service, select a container explicitly with `--index`, for example
`docker compose exec --index 1 api ...`.

The public `/healthz` probe is load-balanced too. Its Caddy handler retries another replica
when one fails, times out, or answers anything other than `200`, so the probe reflects
whether at least one API and the database are working, not whether one fixed container is.
If every replica is failing, the probe fails. Individual containers also retain their own
Docker health checks for `docker compose ps`; those checks do not control Caddy's routing.

Each process owns a separate SQLAlchemy connection pool: it keeps up to
`API_DB_POOL_SIZE` connections open and may open `API_DB_MAX_OVERFLOW` more during a burst.
The defaults are five plus five per replica, so eight fully saturated replicas use at most
80 of PostgreSQL's 100 default connections, leaving room for migrations and administration.
Before raising the replica count past that, raise `POSTGRES_MAX_CONNECTIONS` or lower the
per-replica pools so that:

```text
API_REPLICAS * (API_DB_POOL_SIZE + API_DB_MAX_OVERFLOW) + spare <= POSTGRES_MAX_CONNECTIONS
```

The 80/100 example uses 20 connections as spare. More replicas also mean more Python
processes and memory; a pool is not shared memory, it is each process's set of reusable
PostgreSQL connections.

### 1. Configure

```bash
cp .env.example .env
chmod 600 .env
```

`POSTGRES_PASSWORD` and `WAIVER_MASTER_KEY` are required — compose refuses to start without
them, by design. The encryption key is generated in the `.env` step of `setup.py`, or with
the command in [Waiver encryption key](#waiver-encryption-key). Every key is documented in
`.env.example`; the ones most deployments change are `TURNSTILE_SECRET` /
`TURNSTILE_HOSTNAMES` (set both or neither), `API_REPLICAS` (the number of API containers),
and `SCVMUN_TAG` (the image version).

### 2. TLS

The certificate is neither in this repository nor in the image — the images are public. Put
two files in `tls/` next to `compose.yaml`:

- `fullchain.pem` — your certificate **followed by** its intermediate(s)
- `privkey.pem` — the matching private key

[`TLS.md`](TLS.md) is the full procedure: telling which delivered file is which, building
the chain, the three pre-flight checks, permissions, renewal, and troubleshooting. Read it
before the first `up`, because Caddy will not start without those two files.

### 3. Start

```bash
docker compose up -d --build
docker compose ps
```

`up` runs the `migrate` service first. `web` failing immediately is almost always the TLS
mount — `docker compose logs web` says which file it could not load. If `api` never starts,
read `docker compose logs migrate`; the dependencies of `api` are only started after every
migration succeeds.

### 4. First-run data

```bash
docker compose run --rm api python crud/seed.py
docker compose run --rm api python -m crud.bootstrap --admin-name "Your Name"
```

Both are one-shot jobs on purpose, never entrypoint steps: bootstrap mints access codes and
must not run again on every restart. The schema is already at the latest migration by the
time `up` finishes; `seed.py` inserts the seed rows (the pinned "Conference Start" timeline
event and the starting documents) and `bootstrap.py` prints the admin code **once**. See
[First-run bootstrap](#first-run-bootstrap) below.

### 5. Verify

```bash
curl -sI https://your.hostname/ | grep -Ei 'content-security-policy|strict-transport-security'  # CSP + HSTS
curl -s  https://your.hostname/api/conference      # JSON from the API
curl -s  https://your.hostname/healthz              # {"status":"ok"} through Caddy + API + DB
curl -sI http://your.hostname/ | grep -i location  # 301 -> https
docker compose logs -f web
docker compose logs -f monitor
```

### Upgrading

```bash
git pull

# Build the new image and restart. The one-shot migrate service runs `alembic upgrade head`
# before the api container is started. Volumes, data and .env are untouched.
docker compose up -d --build
```

**Upgrading an existing deployment to a release with waiver encryption:** add
`WAIVER_MASTER_KEY` to `.env` before running the upgrade. Compose requires it, and the
migration needs it to encrypt any signatures that are still stored in the old plaintext
columns. Generate it once as shown in [Waiver encryption key](#waiver-encryption-key);
do not replace it on later upgrades.

### Automatic deployment

[`deploy/ci-deploy.sh`](ci-deploy.sh) with
[`scvmun-deploy.timer`](systemd/scvmun-deploy.timer) does this loop automatically: every
two minutes it fetches `origin/main`, runs the test suite, and only if the tests pass does
it run `docker compose up -d --build`. It is fast-forward only, never deploys a commit
whose tests failed, and leaves the running stack alone on failure. Installation,
configuration, state files and recovery are in [`DEPLOY.md`](DEPLOY.md).

The timer does not take a backup before deploying; enable the backup timer described in
[`BACKUP.md`](BACKUP.md), and stop the deploy timer for a release whose migration needs a
fresh backup first.

### Waiver retention

Signed waivers are deleted 14 full days after the pinned conference start, and active
forms are archived at the same time. This is a host-level cron job rather than an API
background task, so it is unaffected by running several API containers. It is disarmed by
default. Answer the setup wizard's waiver-retention prompt to arm it and have setup
install the cron entry, or follow [`WAIVER_RETENTION.md`](WAIVER_RETENTION.md) manually.
That runbook also covers the arming flag, verification and failure behaviour.

To see or apply the migrations before stopping the running API:

```bash
docker compose build api
docker compose run --rm migrate                 # applies pending migrations, then exits
docker compose run --rm migrate alembic current # which revision the database is on
docker compose run --rm migrate alembic history # the whole chain
```

`docker compose run --rm migrate` uses the service's default command, so the first form is
the one you usually want. Take a backup first
(`sudo systemctl start scvmun-backup.service`) whenever a release includes a migration; the
SQL is small but the database is not reproducible.

### Schema changes

Alembic in [`Backend/alembic/`](../Backend/alembic/) is the only thing that changes the
schema. `crud/seed.py` and `crud/bootstrap.py` no longer call `Base.metadata.create_all()`;
they verify the tables exist and otherwise tell you to run a migration. This is deliberate:
`create_all()` creates missing *tables* but silently ignores missing *columns*, so it could
make a deployment look healthy until the first query.

To change the schema:

```bash
cd Backend

# 1. Edit crud/database_schema.py, then write a revision by comparing the models with the
#    database. The revision file is created under alembic/versions/ - read it before
#    committing; autogenerate cannot infer data backfills or renames.
.venv/bin/alembic revision --autogenerate -m "describe the change"

# 2. Apply it locally and prove the models and the migration agree.
.venv/bin/alembic upgrade head
.venv/bin/alembic check

# 3. Run the test suite, then commit the revision with the model change.
.venv/bin/python -m pytest
```

On the server the next `docker compose up -d --build` runs the pending revision through the
`migrate` service. To apply it without restarting the API, see
[Upgrading](#upgrading). The test suite builds its own database with the same
`alembic upgrade head` and also runs `alembic check`, so a model change without a revision
fails in CI-like local runs instead of in production.

Never edit a revision that has already run on a deployment; add another one. A release that
only changes code or a JSONB document needs no migration at all. The files in
[`migrations/`](migrations/) are the historical SQL this baseline replaces — do not run
them on a database that is already at revision `0001`.

The database and `/data` (papers, Event Program images, audit logs, availability logs) must
be backed up together: `position_papers` and `program_images` store relative paths, so
restoring the database without `/data` gives rows pointing at files that no longer exist.

### Locked out of an account

Reissuing a login hash is the recovery operation: it replaces the code, clears the password,
deletes every session and signs the account out. The dashboard's **Reissue** buttons do this
for delegates and chairs. For an advisor, admin or any other account, use the CLI:

```bash
sudo docker compose exec -T --index 1 api python -m crud.reissue_hash --role admin   # list + ids
sudo docker compose exec -T --index 1 api python -m crud.reissue_hash --id 3
sudo docker compose exec -T --index 1 api python -m crud.reissue_hash --code AB12CD34
```

Listing is the default and changes nothing. The reissue prints the new access code; the
holder then uses **First-Time Register** on the login page with that code and chooses a new
password. The old code and old password no longer work.

`deploy/backup.sh` does exactly that, with a systemd timer, a 10 GiB cap and the last five
snapshots kept. **[Backups — install, configure and restore](BACKUP.md)** has the commands,
including the restore drill that is worth running before you need it.

### Notes that matter

These live in the Dockerfiles and `compose.yaml` as comments; repeated here because each one
produces a confusing symptom when ignored.

- **The driver must be spelled out** in `DATABASE_URL`: `postgresql+psycopg2://…`. A bare
  `postgresql://` makes SQLAlchemy load psycopg 3, which is not installed, and the API
  container dies at import.
- **One worker per API container.** Scale with `API_REPLICAS`, not uvicorn's `--workers`:
  each container is one process with its own GIL and database pool, and Caddy balances
  requests across the containers. Sessions and rubrics live in PostgreSQL, and uploads
  and the append-only audit logs use the shared app-data volume, so replicas need no
  sticky sessions.
- **`/data` is where the state lives** — papers, Event Program images, both audit logs, the
  availability files (`heartbeat.log`, `downtime.log`, `monitor.liveness`). It is the
  `app-data` volume. Delete
  it and the audit trail is gone even though the database survives.
- **The healthchecks mean something.** `api`'s runs `SELECT 1`, so it reports unhealthy when
  the API is up but the database is not. `web`'s checks the SPA *and* the certificate's
  remaining lifetime — it goes unhealthy about 30 days before expiry. `monitor`'s checks that
  the probe loop is still cycling, not that the site is up: a site outage is the downtime log's
  job, not a reason to restart the observing container.
- **PostgreSQL 18 moved `PGDATA`.** The volume mounts `/var/lib/postgresql`, not the pre-18
  `/var/lib/postgresql/data`. Mounting the old path silently puts the cluster in the
  container's writable layer.

## First-run bootstrap

The schema comes from `alembic upgrade head` (run by the `migrate` service). `crud/seed.py`
inserts the starting rows and nothing else. The first admin and the schools come from
`crud/bootstrap.py`, which requires the migrated schema and then fills in rows:

```bash
# native
python -m crud.bootstrap --admin-name "Ethan Santiago" --schools ../deploy/schools.example.json

# in the container
docker compose run --rm api python -m crud.bootstrap --admin-name "Ethan" --schools /schools.json
```

- Refuses to run until the migrations have created the tables, then creates one **admin**
  account with no password, and one **advisor** account plus `School` row per entry in the
  `--schools` file
  (`deploy/schools.example.json` shows the shape).
- **Schools have to exist before anything else works**: `POST /admin/hashes` requires one
  and no endpoint creates it. Committees are *not* needed — minting a hash creates them —
  and the checklist and timeline are editable from the admin UI afterwards.
- Prints each access code **once**. Both the admin and every advisor claim theirs with
  "First-Time Register" on the login screen, so no password is ever invented by the script.
  A lost advisor code can be read back with
  `SELECT name, identifier FROM accounts WHERE role = 'advisor';`.
- **Idempotent**: an existing admin is left alone (never reset), an existing school is
  skipped, so re-running after adding a school only adds that school.
- Records `bootstrap.completed` in the technical log.
