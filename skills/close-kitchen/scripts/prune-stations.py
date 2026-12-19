#!/usr/bin/env python3
"""prune-stations.py — remove the Brigade Kitchen stations whose work has merged.

    prune-stations.py              remove merged stations, print one line each
    prune-stations.py --dry-run    say what it would remove, touch nothing
    prune-stations.py --selftest   run the built-in test in a throwaway sandbox

A station is a git worktree, or a local branch, named `<issue number>-<slug>`, with
or without a lettered prefix (`42-sms-unknown-bank`, `GH-42-sms-unknown-bank`): the
name a line cook gives its branch. Run from the main checkout or from any
worktree of it; the main checkout is found from the common git dir.

A station is removed, with its local branch, only when all of these hold.
Otherwise it is kept and the reason printed.

- Its work has merged, judged by git and gh only. Either a merged pull
  request's head is the branch tip (covers squash and rebase merges), or the
  tip is inside origin/<trunk> but off the trunk's first-parent line (the
  second parent of a merge commit). A branch just cut from the trunk has its
  tip ON that line, so a new station with no commits is never taken for a
  merged one.
- `git status` in the worktree is clean, untracked files included.
- The worktree is not locked, and no process has its working directory in it.

Branches with any other name, the main checkout and everything on the remote
are never touched.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

STATION_NAME = re.compile(r"^(?:[A-Za-z]+-)?\d+-[A-Za-z0-9][A-Za-z0-9._-]*$")
FETCH_SECONDS = 25
GH_SECONDS = 30


class GitError(RuntimeError):
    pass


def run(cmd, cwd=None, seconds=None):
    """Run a command. Returns (exit code, stdout, stderr); 124 when it timed out or could not start."""
    try:
        done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=seconds)
    except (OSError, subprocess.TimeoutExpired) as e:
        return 124, "", str(e)
    return done.returncode, done.stdout, done.stderr


def git_try(cwd, *args, seconds=None):
    """A git command whose failure is an answer. Returns (ok, stdout)."""
    code, out, _ = run(["git", *args], cwd=cwd, seconds=seconds)
    return code == 0, out.strip()


def git_out(cwd, *args):
    """A git command that must work. Returns stdout; raises GitError otherwise."""
    code, out, err = run(["git", *args], cwd=cwd)
    if code != 0:
        raise GitError(f"git {' '.join(args)}: {err.strip()}")
    return out


@dataclass
class Worktree:
    path: Path
    tip: Optional[str] = None
    branch: Optional[str] = None
    locked: bool = False


def find_main_checkout(cwd=None):
    """The main checkout, found from the common git dir, so any worktree can ask."""
    ok, common = git_try(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    if not ok:
        sys.exit("prune-stations: not inside a git repository")
    return Path(common).parent


def find_trunk(root):
    """`origin/<trunk>`: what origin/HEAD points at, else origin/main, else origin/master, else None."""
    ok, head = git_try(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    if ok and head:
        return head
    for candidate in ("origin/main", "origin/master"):
        if git_try(root, "show-ref", "--verify", "--quiet", f"refs/remotes/{candidate}")[0]:
            return candidate
    return None


def list_worktrees(root):
    """Every worktree, the main checkout first. Porcelain output is one blank-line-separated block each."""
    found = []
    for block in git_out(root, "worktree", "list", "--porcelain").split("\n\n"):
        fields = {}
        for line in block.splitlines():
            key, _, value = line.partition(" ")
            fields[key] = value
        if "worktree" not in fields:
            continue
        branch = fields.get("branch")
        found.append(Worktree(
            path=Path(fields["worktree"]),
            tip=fields.get("HEAD"),
            branch=branch[len("refs/heads/"):] if branch and branch.startswith("refs/heads/") else branch,
            locked="locked" in fields,
        ))
    return found


def local_branches(root):
    """{branch name: tip sha} for every local branch."""
    listing = git_out(root, "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads")
    return {name: sha for sha, name in (line.split(" ", 1) for line in listing.splitlines())}


def merged_pr_heads(root):
    """{branch: (PR number, head sha)} for merged pull requests. None when gh cannot tell us."""
    if not shutil.which("gh"):
        return None
    code, out, _ = run(
        ["gh", "pr", "list", "--state", "merged", "--limit", "200", "--json", "number,headRefName,headRefOid"],
        cwd=root, seconds=GH_SECONDS)
    if code != 0:
        return None
    try:
        return {pr["headRefName"]: (pr["number"], pr["headRefOid"]) for pr in json.loads(out)}
    except (ValueError, KeyError, TypeError):
        return None


class MergeJudge:
    """Answers one question: has this branch tip merged into the trunk, and how do we know?"""

    def __init__(self, root, trunk):
        self.root, self.trunk = root, trunk
        self.trunk_line = set(git_out(root, "rev-list", "--first-parent", trunk).split())
        self.pr_heads = merged_pr_heads(root)

    def evidence(self, branch, tip):
        """"PR #N merged", "merged into <trunk>", or None."""
        number, head = (self.pr_heads or {}).get(branch, (None, None))
        if head is not None and head == tip:
            return f"PR #{number} merged"
        # Reachable from the trunk but not ON its first-parent line: it came in as the second
        # parent of a merge commit. A branch just cut from the trunk sits on that line.
        reachable, _ = git_try(self.root, "merge-base", "--is-ancestor", tip, self.trunk)
        if reachable and tip not in self.trunk_line:
            return f"merged into {self.trunk}"
        return None


def directories_in_use():
    """Resolved working directories of the other processes we are allowed to see."""
    mine = str(os.getpid())
    seen = set()
    if Path("/proc/self/cwd").exists():
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit() and entry.name != mine:
                try:
                    seen.add(os.path.realpath(os.readlink(entry / "cwd")))
                except OSError:
                    pass
        return seen
    if shutil.which("lsof"):
        _, out, _ = run(["lsof", "-a", "-d", "cwd", "-Fn", "-p", f"^{mine}"])
        seen.update(os.path.realpath(line[1:]) for line in out.splitlines() if line.startswith("n"))
    return seen


def someone_inside(path, in_use):
    """True when a process is working at or under `path`."""
    here = Path(os.path.realpath(path))
    return any(here == Path(d) or here in Path(d).parents for d in in_use)


def reason_to_keep(root, wt, evidence, in_use):
    """Why a station worktree must stay, or None when it may go. `in_use` is a zero-argument callable."""
    if evidence is None:
        return "not merged"
    if wt.locked:
        return "worktree is locked"
    if not wt.path.is_dir():
        return "worktree path is missing (git worktree prune would clear it)"
    if git_try(wt.path, "status", "--porcelain")[1]:
        return "uncommitted or untracked files"
    if someone_inside(wt.path, in_use()):
        return "a process is working inside it"
    return None


def prune(root, dry_run=False, out=print):
    trunk = find_trunk(root)
    if trunk is None:
        out("prune-stations: cannot tell the trunk branch (no origin/HEAD, origin/main or origin/master)")
        return 1
    code, _, _ = run(["git", "fetch", "--quiet", "origin"], cwd=root, seconds=FETCH_SECONDS)
    if code == 124:
        out("note: could not fetch origin in time; judging by what is on disk")

    judge = MergeJudge(root, trunk)
    if judge.pr_heads is None:
        out("note: gh could not list merged PRs; squash and rebase merges will not be seen")

    cache = []

    def in_use():  # asked for only when a station gets that far, and only once
        if not cache:
            cache.append(directories_in_use())
        return cache[0]

    verb = "would remove" if dry_run else "remove"
    counts = {"removed": 0, "kept": 0}
    main, *others = list_worktrees(root)
    spoken_for = {main.branch} | {wt.branch for wt in others if wt.branch}

    # 1. Stations that still have a worktree.
    for wt in others:
        if not wt.branch or not STATION_NAME.match(wt.branch):
            continue
        evidence = judge.evidence(wt.branch, wt.tip)
        keep = reason_to_keep(root, wt, evidence, in_use)
        if keep:
            out(f"keep    {wt.branch}  {wt.path}  ({keep})")
            counts["kept"] += 1
            continue
        out(f"{verb}  {wt.branch}  {wt.path}  ({evidence})")
        counts["removed"] += 1
        if not dry_run:
            git_out(root, "worktree", "remove", str(wt.path))
            git_out(root, "branch", "-D", wt.branch)

    # 2. Station branches whose worktree is already gone.
    for branch, tip in sorted(local_branches(root).items()):
        if branch in spoken_for or not STATION_NAME.match(branch):
            continue
        evidence = judge.evidence(branch, tip)
        if evidence is None:
            out(f"keep    {branch}  (branch only, not merged)")
            counts["kept"] += 1
            continue
        out(f"{verb}  {branch}  (branch only, {evidence})")
        counts["removed"] += 1
        if not dry_run:
            git_out(root, "branch", "-D", branch)

    if not any(counts.values()):
        out("no stations found")
    else:
        out(f"{'would remove' if dry_run else 'removed'} {counts['removed']}, kept {counts['kept']}")
    return 0


def selftest():
    sandbox = Path(tempfile.mkdtemp(prefix="bk-prune-selftest.")).resolve()
    ident = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]

    def g(cwd, *args):
        return git_out(cwd, *ident, *args)

    def expect(msg, ok):
        if not ok:
            raise AssertionError(msg)

    try:
        origin, repo = sandbox / "origin.git", sandbox / "repo"
        git_out(None, "init", "-q", "--bare", "-b", "main", str(origin))
        git_out(None, "init", "-q", "-b", "main", str(repo))
        g(repo, "commit", "-q", "--allow-empty", "-m", "init")
        g(repo, "remote", "add", "origin", str(origin))
        g(repo, "push", "-q", "-u", "origin", "main")
        stations = sandbox / "repo-stations"

        def station(branch, commit=True):
            path = stations / branch
            g(repo, "worktree", "add", "-q", "-b", branch, str(path), "origin/main")
            if commit:
                (path / f"{branch.replace('/', '-')}.txt").write_text("work\n")
                g(path, "add", "-A")
                g(path, "commit", "-q", "-m", branch)
            return path

        def land(branch):
            g(repo, "merge", "-q", "--no-ff", "-m", f"merge {branch}", branch)
            g(repo, "push", "-q", "origin", "main")

        merged = station("12-merged")
        prefixed = station("GH-18-prefixed")
        dirty = station("13-dirty")
        open_ = station("14-open")
        fresh = station("15-fresh", commit=False)
        other = station("feat/not-a-station")
        g(repo, "branch", "16-branch-only", "origin/main")
        (repo / "x.txt").write_text("x\n")
        g(repo, "checkout", "-q", "16-branch-only")
        g(repo, "add", "-A")
        g(repo, "commit", "-q", "-m", "16")
        g(repo, "checkout", "-q", "main")
        g(repo, "branch", "17-branch-open", "origin/main")
        for b in ("12-merged", "13-dirty", "16-branch-only", "feat/not-a-station", "GH-18-prefixed"):
            land(b)
        (dirty / "scratch.txt").write_text("left behind\n")

        lines = []
        prune(repo, dry_run=True, out=lines.append)
        expect("a dry run removed something", merged.is_dir())
        expect("the dry run did not name the merged station",
               any(l.startswith("would remove  12-merged") for l in lines))

        lines = []
        prune(repo, out=lines.append)
        text = "\n".join(lines)
        branches = local_branches(repo)
        expect("a merged, clean station was kept", not merged.exists() and "12-merged" not in branches)
        expect("a merged station with a lettered prefix was kept",
               not prefixed.exists() and "GH-18-prefixed" not in branches)
        expect("a merged station with untracked files was removed", dirty.is_dir() and "13-dirty" in branches)
        expect("an unmerged station was removed", open_.is_dir() and "14-open" in branches)
        expect("a station with no commits yet was removed", fresh.is_dir() and "15-fresh" in branches)
        expect("a branch with another kind of name was touched",
               other.is_dir() and "feat/not-a-station" in branches)
        expect("a merged station branch with no worktree was kept", "16-branch-only" not in branches)
        expect("an unmerged station branch with no worktree was removed", "17-branch-open" in branches)
        expect("the trunk branch was touched", "main" in branches)
        expect("the summary line is wrong", "removed 3, kept 4" in text)

        lines = []
        (dirty / "scratch.txt").unlink()
        prune(open_, out=lines.append)  # run from inside another worktree
        expect("running from a worktree did not find the main checkout",
               not dirty.exists() and "13-dirty" not in local_branches(repo))
    except (AssertionError, GitError) as e:
        print(f"prune-stations selftest: FAIL: {e}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    print("prune-stations selftest: ok")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Remove the Brigade Kitchen stations whose work has merged.")
    ap.add_argument("--dry-run", action="store_true", help="say what would be removed, touch nothing")
    ap.add_argument("--selftest", action="store_true", help="run the built-in test in a sandbox")
    args = ap.parse_args()
    if args.selftest:
        sys.exit(selftest())
    sys.exit(prune(find_main_checkout(), dry_run=args.dry_run))
