#!/usr/bin/env bash
# preflight.sh — say whether this repo is ready for the Brigade Kitchen. Reads only.
#
# Run from anywhere inside the repo. A line that starts with STOP means the
# kitchen cannot open; everything else is information for the sous chef.
set -u

stop=0
say()  { printf '%-9s %s\n' "$1" "$2"; }
halt() { printf 'STOP      %s\n' "$1"; stop=1; }

common="$(git rev-parse --path-format=absolute --git-common-dir 2>/dev/null)" || {
  halt "not inside a git repository"; exit 1; }
root="$(dirname "$common")"
say "repo:" "$root"

remote_url="$(git -C "$root" remote get-url origin 2>/dev/null || true)"
if [ -z "$remote_url" ]; then
  halt "no 'origin' remote; cooks open pull requests, so the repo needs one"
else
  say "remote:" "$remote_url"
  git -C "$root" fetch --quiet origin 2>/dev/null || say "note:" "could not fetch origin; working from what is on disk"
fi

trunk="$(git -C "$root" symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')"
if [ -z "$trunk" ]; then
  for b in main master; do
    if git -C "$root" show-ref --verify --quiet "refs/remotes/origin/$b"; then trunk="$b"; break; fi
  done
fi
if [ -z "$trunk" ]; then halt "cannot tell the trunk branch (no origin/HEAD, origin/main or origin/master)"
else say "trunk:" "$trunk"; fi

if ! command -v gh >/dev/null 2>&1; then
  halt "the GitHub CLI (gh) is not installed"
elif ! gh auth status >/dev/null 2>&1; then
  halt "gh is not signed in; run: gh auth login"
else
  say "gh:" "signed in"
fi

# The check command: the one command that says the tree is good.
check=""
if [ -f "$root/Makefile" ]; then
  for t in check test; do
    if grep -Eq "^${t}:" "$root/Makefile"; then check="make $t"; break; fi
  done
fi
if [ -z "$check" ] && [ -x "$root/scripts/check.sh" ]; then check="bash scripts/check.sh"; fi
if [ -z "$check" ] && [ -f "$root/package.json" ] && grep -q '"test"' "$root/package.json"; then check="npm test"; fi
if [ -z "$check" ] && [ -f "$root/pubspec.yaml" ]; then check="flutter analyze && flutter test"; fi
if [ -n "$check" ]; then say "check:" "$check (a guess from the repo; AGENTS.md wins if it names another)"
else say "check:" "not found"; fi

stations="$(git -C "$root" worktree list --porcelain | grep -c '^worktree ' || true)"
if [ "${stations:-1}" -gt 1 ]; then
  say "stations:" "$((stations - 1)) worktree(s) besides the main checkout; run the close-kitchen skill to see which have merged"
else
  say "stations:" "none"
fi

if [ "$stop" -eq 0 ]; then
  echo "issues:"
  gh issue list --state open --limit 30 2>/dev/null |
    awk -F'\t' '{printf "  #%s  %s  [%s]\n", $1, $3, $4}' || true
  count="$(gh issue list --state open --limit 30 --json number --jq length 2>/dev/null || echo '?')"
  [ "$count" = "0" ] && echo "  none open; file an issue first"
fi

# A handoff from an earlier session, and the board as it is now.
handoff="$(dirname "$0")/../../kitchen-handoff/scripts/handoff.py"
if [ "$stop" -eq 0 ] && [ -f "$handoff" ]; then
  echo
  python3 "$handoff" show || true
fi

exit "$stop"
