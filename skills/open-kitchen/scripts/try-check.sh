#!/usr/bin/env bash
# try-check.sh — run the repo's check command once, where a cook would run it.
#
#   try-check.sh "<check command>"     e.g. try-check.sh "python3 tests/smoke.py"
#   try-check.sh --selftest
#
# A cook and a taster each work in a fresh git worktree, not in the main checkout. A check that
# passes in the main checkout can still fail there: packages installed in a local virtualenv, a
# build folder, a .env file. So this makes a throwaway worktree of the trunk, runs the command in
# it, and removes the worktree again. Nothing in the main checkout or on any branch is touched.
#
# Last line: "check:    pass …", or "STOP      …" with the end of the output above it. A STOP
# means every tasting would fail for the same reason, so no cook should start until it is fixed
# or the head chef says to go ahead anyway. BK_CHECK_TIMEOUT (seconds, default 900) bounds the run.
set -u

run() {
  local cmd="$1" common root trunk tmp out status
  common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || {
    echo "STOP      not inside a git repository"; return 1; }
  root="$(dirname "$common")"
  git -C "$root" fetch --quiet origin 2>/dev/null || true
  trunk="$(git -C "$root" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null)"
  if [ -z "$trunk" ]; then
    for b in main master; do
      if git -C "$root" show-ref --verify --quiet "refs/remotes/origin/$b"; then trunk="origin/$b"; break; fi
    done
  fi
  [ -n "$trunk" ] || { echo "STOP      cannot tell the trunk branch"; return 1; }

  tmp="$(mktemp -d "${TMPDIR:-/tmp}/bk-try-check.XXXXXX")"
  out="$tmp.log"
  # shellcheck disable=SC2064
  trap "git -C '$root' worktree remove --force '$tmp' >/dev/null 2>&1; rm -rf '$tmp' '$out'; git -C '$root' worktree prune >/dev/null 2>&1" RETURN
  git -C "$root" worktree add --quiet --detach "$tmp" "$trunk" 2>/dev/null || {
    echo "STOP      could not make a throwaway worktree of $trunk"; return 1; }

  python3 - "$tmp" "$cmd" "${BK_CHECK_TIMEOUT:-900}" >"$out" 2>&1 <<'PY'
import subprocess, sys
cwd, cmd, limit = sys.argv[1], sys.argv[2], int(sys.argv[3])
try:
    sys.exit(subprocess.run(cmd, shell=True, cwd=cwd, stdin=subprocess.DEVNULL, timeout=limit).returncode)
except subprocess.TimeoutExpired:
    print(f"timed out after {limit}s")
    sys.exit(124)
PY
  status=$?
  if [ "$status" -eq 0 ]; then
    echo "check:    pass in a fresh worktree of $trunk ($cmd)"
    return 0
  fi
  echo "--- last lines of the check's output ---"
  tail -n 20 "$out"
  echo "---"
  echo "STOP      the check fails in a fresh worktree of $trunk, before any cook has changed anything (exit $status): $cmd"
  return 1
}

selftest() {
  local sandbox self g
  sandbox="$(cd "$(mktemp -d "${TMPDIR:-/tmp}/bk-try-check-selftest.XXXXXX")" && pwd -P)"
  trap "rm -rf -- '$sandbox'" RETURN
  self="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/$(basename "${BASH_SOURCE[0]}")"
  g=(-c user.email=t@t -c user.name=t -c commit.gpgsign=false)
  bad() { printf 'try-check selftest: %s\n' "$1" >&2; return 1; }

  git init -q --bare -b main "$sandbox/origin.git"
  git init -q -b main "$sandbox/repo"
  echo "tracked" >"$sandbox/repo/tracked.txt"
  git -C "$sandbox/repo" add -A
  git -C "$sandbox/repo" "${g[@]}" commit -q -m init
  git -C "$sandbox/repo" remote add origin "$sandbox/origin.git"
  git -C "$sandbox/repo" push -q -u origin main
  echo "only here" >"$sandbox/repo/local-only.txt"   # like a .venv: in the main checkout, not in git

  local out
  out="$(cd "$sandbox/repo" && "$self" "test -f tracked.txt")" || { bad "a passing check was reported as failing"; return 1; }
  grep -q '^check:    pass' <<<"$out" || { bad "no pass line"; return 1; }
  if out="$(cd "$sandbox/repo" && "$self" "test -f local-only.txt")"; then
    bad "a check that needs an untracked local file passed; it did not run in a fresh worktree"; return 1
  fi
  grep -q '^STOP' <<<"$out" || { bad "no STOP line on a failing check"; return 1; }
  out="$(cd "$sandbox/repo" && "$self" "echo boom-marker; exit 3")" && { bad "exit 3 was reported as a pass"; return 1; }
  grep -q 'boom-marker' <<<"$out" || { bad "the failing output was not shown"; return 1; }
  [ "$(git -C "$sandbox/repo" worktree list | wc -l | tr -d ' ')" = "1" ] || { bad "a throwaway worktree was left behind"; return 1; }
  [ -z "$(git -C "$sandbox/repo" status --porcelain --untracked-files=no)" ] || { bad "the main checkout was changed"; return 1; }
  echo "try-check selftest: ok"
}

case "${1:-}" in
  --selftest) selftest ;;
  "" | -h | --help) echo 'usage: try-check.sh "<check command>" | --selftest'; exit 2 ;;
  *) run "$1" ;;
esac
