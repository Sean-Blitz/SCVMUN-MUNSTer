#!/usr/bin/env bash
#
# SCVMUN continuous deployment.
#
# Runs from deploy/systemd/scvmun-deploy.timer every 2 minutes:
#
#   fetch origin/main -> compare with the last deployed commit -> fast-forward
#   -> run the test suite -> only if it passes, docker compose up -d --build
#
# Manual run (same code path as the timer):
#
#   sudo /bin/bash /opt/scvmun/deploy/ci-deploy.sh
#
# Only two things are remembered between runs, both in $DEPLOY_STATE_DIR
# (default /var/lib/scvmun-deploy):
#
#   deployed  the last commit that was tested AND deployed successfully
#   failed    the commit whose test/deployment failed, so it is not retried every
#             2 minutes forever; a newer commit on origin/main clears it
#
# The checkout is a deployment checkout, not a development checkout. It must stay on
# $DEPLOY_BRANCH with no tracked edits, and it is only ever fast-forwarded. Anything
# else stops the run with an error instead of being force-reset or merged.
#
# This script needs only bash, git, the Docker Compose plugin, util-linux's flock and
# coreutils. It deliberately has no Python or jq dependency of its own; the application's
# tests run inside the "test" service from compose.yaml.
#
# See deploy/DEPLOY.md for installation, configuration and failure recovery.

set -Eeuo pipefail

# Non-interactive by design: a timer has no terminal, so missing credentials must fail
# the run instead of hanging on a username/password prompt.
export GIT_TERMINAL_PROMPT=0

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
REPO_DIR="${DEPLOY_REPO_DIR:-$(cd -- "$SCRIPT_DIR/.." && pwd -P)}"
STATE_DIR="${DEPLOY_STATE_DIR:-${STATE_DIRECTORY:-/var/lib/scvmun-deploy}}"
REMOTE="${DEPLOY_REMOTE:-origin}"
BRANCH="${DEPLOY_BRANCH:-main}"
TARGET_REF="$REMOTE/$BRANCH"

log() {
    printf '%s scvmun-deploy: %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*"
}

die() {
    log "ERROR: $*"
    exit 1
}

read_state() {
    local file="$STATE_DIR/$1"
    if [[ -f "$file" ]]; then
        tr -d '[:space:]' < "$file"
    fi
}

write_state() {
    local file="$STATE_DIR/$1"
    local tmp="$STATE_DIR/.$1.$$"
    printf '%s\n' "$2" > "$tmp"
    mv -f -- "$tmp" "$file"
}

run_tests() {
    # The "test" service lives in compose.yaml under the test profile, so a plain
    # `docker compose up` never starts it. It mounts Backend/ read-only and uses the
    # dedicated test image (Backend/Dockerfile.test) with pytest installed.
    log "running the test suite"
    docker compose --profile test run --rm --build test
}

deploy() {
    log "test suite passed; rebuilding and restarting the stack"
    docker compose up -d --build
}

main() {
    command -v git >/dev/null 2>&1 || die "git is not installed"
    command -v docker >/dev/null 2>&1 || die "docker is not installed"
    command -v flock >/dev/null 2>&1 || die "flock (util-linux) is not installed"

    mkdir -p -- "$STATE_DIR"

    # The timer should never overlap itself, but an operator running the script by hand
    # can collide with it. A non-blocking lock makes the second run skip instead of
    # pulling/deploying twice. flock releases the lock automatically on exit.
    exec 9>"$STATE_DIR/lock"
    if ! flock -n 9; then
        log "another run is already in progress; skipping this tick"
        return 0
    fi

    cd -- "$REPO_DIR"
    # Keep Git's own diagnostic visible: "not a usable git checkout" most often means
    # Git refused the directory because the service user does not own it (dubious
    # ownership), not that the directory is not a repository.
    if ! git rev-parse --verify HEAD >/dev/null; then
        die "$REPO_DIR is not a usable git checkout (see the git error above)"
    fi

    local branch
    branch=$(git branch --show-current)
    [[ $branch == "$BRANCH" ]] || die "checkout is on '${branch:-detached HEAD}', expected '$BRANCH'"

    if ! git fetch --prune "$REMOTE" "$BRANCH"; then
        die "git fetch $REMOTE $BRANCH failed"
    fi

    local target
    target=$(git rev-parse --verify "$TARGET_REF^{commit}") || die "cannot resolve $TARGET_REF"

    local deployed
    deployed=$(read_state deployed)
    if [[ -z $deployed ]]; then
        # First run against an existing installation: the checked-out commit is what
        # setup.py deployed, so adopt it rather than rebuilding on the first tick.
        deployed=$(git rev-parse HEAD)
        write_state deployed "$deployed"
        log "no deployment state yet; recording current HEAD ${deployed:0:12} as deployed"
    fi

    if ! git cat-file -e "$deployed^{commit}" 2>/dev/null; then
        die "state file $STATE_DIR/deployed names $deployed, which is not a commit in this repository"
    fi

    if [[ $target == "$deployed" ]]; then
        rm -f -- "$STATE_DIR/failed"
        log "up to date at ${target:0:12}"
        return 0
    fi

    local failed
    failed=$(read_state failed)
    if [[ -n $failed && $failed == "$target" ]]; then
        log "$BRANCH ${target:0:12} already failed here; waiting for a new commit"
        log "to retry it: sudo rm -f $STATE_DIR/failed && sudo systemctl start scvmun-deploy.service"
        return 0
    fi

    # Never clobber local work or rewrite history. If this fires, fix the checkout by hand;
    # the running deployment is untouched until a fast-forward is possible.
    if ! git diff --quiet || ! git diff --cached --quiet; then
        die "tracked files have uncommitted changes; refusing to deploy"
    fi
    if ! git merge-base --is-ancestor HEAD "$target"; then
        die "HEAD is not an ancestor of $TARGET_REF; the checkout has diverged, refusing to deploy"
    fi

    if ! git pull --ff-only "$REMOTE" "$BRANCH"; then
        die "git pull --ff-only failed"
    fi

    # Re-read HEAD: if main moved while the fetch and pull were happening, the commit
    # actually tested and deployed is the one now checked out, not the earlier snapshot.
    target=$(git rev-parse HEAD)
    log "testing ${target:0:12}: $(git log -1 --format=%s "$target")"

    if ! run_tests; then
        log "tests FAILED for ${target:0:12}; the running deployment is unchanged"
        write_state failed "$target"
        # Put the checkout back at the version that is still running. The next tick will
        # skip this commit via the failed marker, but a newer commit can proceed normally.
        git reset --hard --quiet "$deployed"
        return 1
    fi

    if ! deploy; then
        log "docker compose up FAILED for ${target:0:12}"
        write_state failed "$target"
        git reset --hard --quiet "$deployed"
        return 1
    fi

    write_state deployed "$target"
    rm -f -- "$STATE_DIR/failed"
    log "deployed ${target:0:12}"
}

main "$@"
