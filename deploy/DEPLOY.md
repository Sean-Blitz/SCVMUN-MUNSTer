# Automatic deployment

`deploy/ci-deploy.sh` is a small CI/CD loop. A systemd timer runs it every two minutes;
it fetches `origin/main`, runs the test suite against the new commit, and rebuilds the
Docker Compose stack only if every test passes.

It is deliberately modest: one checkout, one branch, fast-forward only, no build matrix
and no third-party CI account. The manual procedure in [`README.md`](README.md#upgrading)
still works and is still the way to deploy when the timer is stopped.

---

## 1. What one tick does

1. `git fetch --prune origin main`.
2. Resolve `origin/main` and compare it with the last successfully deployed commit, stored
   in `/var/lib/scvmun-deploy/deployed`. If they match, the tick ends.
3. If that exact commit previously failed here, do nothing until a **new** commit appears.
4. Check the checkout is on `main`, has no uncommitted changes to tracked files, and is an
   ancestor of `origin/main`. Anything else stops the run with an error; the script never
   force-resets or merges.
5. `git pull --ff-only origin main`.
6. Run the test suite through the opt-in `test` service in `compose.yaml`.
7. If a test fails: record the commit as failed, put the checkout back at the version
   that is still running, and exit non-zero. **Nothing is rebuilt and the running stack
   is not replaced.**
8. If the tests pass: `docker compose up -d --build`. A failed build/start is recorded the
   same way as a failed test.
9. On success, record the new commit as deployed.

The state directory holds two one-line state files and the lock:

| file | meaning |
| --- | --- |
| `/var/lib/scvmun-deploy/deployed` | last commit tested **and** deployed successfully |
| `/var/lib/scvmun-deploy/failed` | a commit whose test or deployment failed; skipped until a newer commit appears or the marker is removed |
| `/var/lib/scvmun-deploy/lock` | `flock` lock, so the timer and a manual run cannot overlap |

The state files are what stop a broken commit from being tested every two minutes forever,
and what stop a failed test from leaving the checkout ahead of the running deployment.

---

## 2. Before you enable it

- The repository is at `/opt/scvmun`, checked out on `main`, and the initial
  `docker compose up -d --build` from the setup guide has already run. Install the timer
  **after** that first deployment, because the first tick adopts the current `HEAD` as the
  deployed version rather than rebuilding.
- The host can fetch without a prompt. The unit runs as `root`, so its SSH deploy key or
  credential helper must be available to root. The script sets
  `GIT_TERMINAL_PROMPT=0` so missing credentials fail instead of hanging.
- `git`, Docker with the Compose plugin, `flock` (util-linux) and systemd are installed.
  The host does **not** need Python: the tests run in a container.
- The checkout is treated as a deployment checkout. Do not edit files or commit on it;
  the script refuses to deploy while tracked files are modified.
- If the repository is not at `/opt/scvmun`, edit `ExecStart` and `Documentation` in the
  service unit to the real path. If it is owned by a non-root user, either run the service
  as that user (a `[Service]` drop-in with `User=…`; the user must be able to run Docker
  without `sudo`) or let root use it with
  `git config --system --add safe.directory <path>` and make sure root can fetch from the
  remote. The service user runs Git, so it must already be able to fetch without a prompt.
- **Enable the backup timer too.** An automatic deployment does not take a backup first.
  Migrations are applied by the `migrate` service before the new API starts, exactly as in
  the manual procedure, but a nightly backup can be up to a day old. If a migration needs a
  backup taken immediately before the deploy, stop this timer for that release and use the
  manual procedure.

---

## 3. Install

The units assume the repository is at `/opt/scvmun`; if it is elsewhere, edit `ExecStart`
and `Documentation` in the service unit.

```bash
sudo install -m 644 deploy/systemd/scvmun-deploy.service /etc/systemd/system/
sudo install -m 644 deploy/systemd/scvmun-deploy.timer   /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now scvmun-deploy.timer
```

The first tick runs at the next even minute. To run one immediately, without waiting:

```bash
sudo systemctl start scvmun-deploy.service
sudo journalctl -u scvmun-deploy.service -n 50 --no-pager
```

or run the script directly, which uses the same code path:

```bash
sudo /bin/bash /opt/scvmun/deploy/ci-deploy.sh
```

---

## 4. Configure

All settings have defaults and can be overridden in the optional
`/etc/scvmun/deploy.env` (mode `600`), which the service reads on every run:

```bash
sudo install -d -m 700 /etc/scvmun
sudoedit /etc/scvmun/deploy.env
```

```ini
DEPLOY_REMOTE=origin
DEPLOY_BRANCH=main
# DEPLOY_STATE_DIR=/var/lib/scvmun-deploy
# DEPLOY_REPO_DIR=/opt/scvmun
```

| variable | default | meaning |
| --- | --- | --- |
| `DEPLOY_REMOTE` | `origin` | remote to fetch and pull from |
| `DEPLOY_BRANCH` | `main` | branch to deploy; the checkout must be on it |
| `DEPLOY_STATE_DIR` | `/var/lib/scvmun-deploy` | where `deployed`, `failed` and `lock` live |
| `DEPLOY_REPO_DIR` | the repository containing this script | checkout to operate on |

Changing a unit file needs `systemctl daemon-reload`; changing `deploy.env` does not.
Review the change in the log on the next tick.

---

## 5. Watch it

```bash
systemctl list-timers scvmun-deploy.timer
sudo journalctl -u scvmun-deploy.service -f
sudo journalctl -u scvmun-deploy.service -n 100 --no-pager
sudo systemctl status scvmun-deploy.service
sudo cat /var/lib/scvmun-deploy/deployed
```

A quiet tick ends with `up to date at <short sha>` and exit status `0`. A deployment ends
with `deployed <short sha>`. The journal has the full output of the tests and of
`docker compose up`, including the reason a build or migration failed.

`systemctl status` reports the last run; a failed run stays visible there even after a
later successful tick. The timer itself keeps firing.

---

## 6. Failures and recovery

**Fetch/network failure.** Nothing is marked failed; the next tick tries again. Check the
journal for the git message and the host's network/DNS.

**Dirty checkout or diverged history.** When an update is pending, the script refuses to
proceed and logs the reason. This is intentional: it will not discard uncommitted work or
rewrite commits. (An up-to-date checkout with local edits is left alone until a new commit
arrives, at which point the next tick stops on the dirty tree.) Inspect
`git status` / `git log --oneline --decorate -5`, then either commit or discard the local
work, or move the checkout back to a commit that can fast-forward. If your only goal is to
return a dedicated deployment checkout to the remote, `git reset --hard origin/main` is the
manual escape hatch — the script itself never runs that against work it did not create.

**Tests failed for a commit.** The running deployment is unchanged, the checkout is back at
the deployed commit, and the commit is recorded in `failed`. A new commit on `origin/main`
is tested normally. To retry the same commit after fixing the environment:

```bash
sudo rm -f /var/lib/scvmun-deploy/failed
sudo systemctl start scvmun-deploy.service
```

**Build/start failed after tests passed.** The same failed marker applies. Inspect
`sudo journalctl -u scvmun-deploy.service` and `docker compose ps` / `docker compose logs`.
Some containers may already have been recreated with the new images even though the whole
`up` failed; this script does not attempt an automatic rollback of a partial deployment.
Fix the cause, then retry as above. To go back to the previous version, stop the timer,
deploy the known-good commit manually, and restart the timer only once `main` contains the
fix.

**A manual deployment bypassed the timer.** If you ran `git pull` and
`docker compose up -d --build` by hand and want the timer to stop re-testing it, record the
commit:

```bash
echo "$(git -C /opt/scvmun rev-parse HEAD)" | sudo tee /var/lib/scvmun-deploy/deployed
sudo rm -f /var/lib/scvmun-deploy/failed
```

**Pause or stop.** `sudo systemctl stop scvmun-deploy.timer` stops future ticks and leaves
the running stack alone. `sudo systemctl disable --now scvmun-deploy.timer` also prevents it
from starting at boot. The manual `deploy/README.md` procedure remains available.

---

## 7. What the "test suite" is

`docker compose --profile test run --rm --build test` builds
[`Backend/Dockerfile.test`](../Backend/Dockerfile.test) and runs `python -m pytest` in
`Backend/`. The image contains the pinned `requirements-dev.txt` (pytest and its HTTP test
client) but **no application code**; `compose.yaml` mounts `Backend/` read-only, so the
tests run against the exact checkout the script just pulled.

`TEST_DATABASE_URL` points at `<POSTGRES_DB>_test` on the deployment's PostgreSQL container.
The suite creates that database when it is missing and truncates only that database between
tests; the guard in `Backend/tests/conftest.py` refuses any database whose name does not
contain `test`. The production database is not touched.

The `test` service is behind the compose profile `test`, so ordinary
`docker compose up -d --build` never starts it. You can run it yourself:

```bash
cd /opt/scvmun
docker compose --profile test run --rm --build test
```

There is no frontend test suite in this repository. A frontend change is still checked: the
`web` image runs the Vite build during `docker compose up --build`, and a build error stops
the deployment before the new containers replace the old. If frontend tests are added,
add them to the `test` service or to a second service and call it from `run_tests()` in
`deploy/ci-deploy.sh`.

The test image's build context is controlled by
[`Backend/Dockerfile.test.dockerignore`](../Backend/Dockerfile.test.dockerignore) (a
BuildKit per-Dockerfile ignore file). Keep the Python version in `Backend/Dockerfile.test`
in step with `Backend/Dockerfile` when either is upgraded.

---

## 8. Why it is shaped this way

- **Only fast-forwarding.** A deployment host should never manufacture a merge commit.
  `git pull --ff-only` makes a diverged checkout a visible failure rather than an ambiguous
  auto-merge.
- **Tests before the stack is replaced.** The tests use their own image and test database,
  so a failed commit does not leave a half-deployed stack and does not touch production
  data.
- **State outside the repository.** `/var/lib/scvmun-deploy` survives `git clean`, branch
  switches and reboots, so the timer knows what is actually running.
- **No extra runtime on the host.** bash, git, docker, flock and journald are all parts of a
  modern Linux server. There is no Python package, webhook relay or agent to keep patched.
- **systemd over a self-restarting loop.** The timer's status and journal are the
  monitoring surface, and `Persistent=true` catches up after the host was off.
- **Compose profiles over a second compose file.** The test service shares `compose.yaml`
  and its database definition but is invisible to a deployment.

The usual upgrade path is editing `compose.yaml`, `Backend/Dockerfile` or
`requirements-dev.txt`; none of those require changing the timer. The only script-level
variables are the four in §4, and the only fixed commands are the test command and
`docker compose up -d --build`, both in `deploy/ci-deploy.sh`.
