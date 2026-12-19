#!/usr/bin/env python3
"""handoff.py — the sous chef's handoff: what a fresh session needs to carry on.

    handoff.py save        read the sous chef's notes on stdin and store them
    handoff.py show        print the stored notes, then the board as it is now
    handoff.py clear       remove the stored notes (the kitchen closed with nothing left)
    handoff.py --selftest  run the built-in test in a throwaway sandbox

A handoff has two halves, kept apart on purpose.

- The notes are what lives nowhere else: which tickets are on the line and at what stage, what the
  sous chef approved, what is waiting on the head chef, what the head chef decided. The sous chef
  writes them; this script only stores them.
- The board is never stored. `show` reads it fresh from git and gh every time: each station's
  branch, its commits ahead of the trunk, uncommitted files, whether it is pushed, and its pull
  request. A stored board would be stale by the time anyone read it.

The notes live inside the repository's git directory (<git dir>/brigade-kitchen/handoff.md), so they
are never committed, need no .gitignore line, and are the same file from the main checkout and from
every worktree. The previous notes are kept beside them as handoff.prev.md.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

STATION_RE = re.compile(r"^(?:[A-Za-z]+-)?\d+-[A-Za-z0-9][A-Za-z0-9._-]*$")


class GitFailed(RuntimeError):
    pass


def git(*args, cwd=None, check=True):
    """Run git and return the finished process. With check, a non-zero exit raises GitFailed."""
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and done.returncode:
        raise GitFailed(f"git {args[0]} failed: {done.stderr.strip()}")
    return done


def common_dir(cwd=None):
    p = git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd, check=False)
    if p.returncode != 0:
        sys.exit("handoff: not inside a git repository")
    return Path(p.stdout.strip())


def notes_path(cwd=None):
    return common_dir(cwd) / "brigade-kitchen" / "handoff.md"


def trunk_ref(root):
    """`origin/<trunk>`: what origin/HEAD points at, else origin/main, else origin/master, else None."""
    head = git("symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", cwd=root, check=False)
    if head.returncode == 0 and head.stdout.strip():
        return head.stdout.strip()
    for candidate in ("origin/main", "origin/master"):
        known = git("show-ref", "--verify", "--quiet", f"refs/remotes/{candidate}", cwd=root, check=False)
        if known.returncode == 0:
            return candidate
    return None


def worktrees(root):
    """[{path, branch}] for every worktree, the main checkout first."""
    found = []
    for block in git("worktree", "list", "--porcelain", cwd=root).stdout.split("\n\n"):
        fields = dict(line.partition(" ")[::2] for line in block.splitlines())
        if "worktree" in fields:
            branch = fields.get("branch", "")
            found.append({"path": Path(fields["worktree"]),
                          "branch": branch.replace("refs/heads/", "", 1) or None})
    return found


def pull_requests(root):
    """{branch: "PR #N open <url>"} for every PR gh can see, or None when gh cannot answer."""
    if not shutil.which("gh"):
        return None
    query = ["gh", "pr", "list", "--state", "all", "--limit", "100", "--json", "number,headRefName,state,url"]
    try:
        listing = subprocess.run(query, cwd=root, capture_output=True, text=True, timeout=30)
        if listing.returncode:
            return None
        newest_last = reversed(json.loads(listing.stdout))
        return {pr["headRefName"]: f"PR #{pr['number']} {pr['state'].lower()} {pr['url']}" for pr in newest_last}
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None


def board(cwd=None):
    """One line per station, read from git and gh now."""
    root = common_dir(cwd).parent
    ref = trunk_ref(root)
    if ref is None:
        return ["cannot tell the trunk branch (no origin/HEAD, origin/main or origin/master)"]
    wts = worktrees(root)
    main_branch = wts[0]["branch"]
    where = {w["branch"]: w["path"] for w in wts[1:] if w["branch"]}
    heads = git("for-each-ref", "--format=%(refname:short)", "refs/heads", cwd=root).stdout.split()
    stations = [b for b in heads if b != main_branch and (STATION_RE.match(b) or b in where)]
    if not stations:
        return [f"no stations (trunk {ref})"]
    prs = pull_requests(root)
    lines = [f"trunk {ref}"]
    for b in sorted(stations):
        ahead = git("rev-list", "--count", f"{ref}..{b}", cwd=root, check=False).stdout.strip() or "?"
        parts = [f"{ahead} commit(s) ahead"]
        path = where.get(b)
        if path is None:
            parts.append("no worktree")
        elif not path.is_dir():
            parts.append(f"worktree missing at {path}")
        else:
            dirty = len(git("status", "--porcelain", cwd=path, check=False).stdout.splitlines())
            parts.append(f"worktree {path}" + (f", {dirty} uncommitted file(s)" if dirty else ", clean"))
        remote = git("rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{b}", cwd=root, check=False)
        if remote.returncode != 0:
            parts.append("not pushed")
        else:
            unpushed = git("rev-list", "--count", f"origin/{b}..{b}", cwd=root, check=False).stdout.strip()
            parts.append("pushed" if unpushed in ("0", "") else f"pushed, {unpushed} commit(s) not pushed yet")
        parts.append("pull request: gh could not answer" if prs is None else prs.get(b, "no pull request"))
        lines.append(f"{b}: " + " · ".join(parts))
    return lines


def save(text, cwd=None):
    text = text.strip()
    if not text:
        sys.exit("handoff: nothing on stdin; write the notes and pipe them in")
    path = notes_path(cwd)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        shutil.copyfile(path, path.with_name("handoff.prev.md"))
    stamp = datetime.now(timezone.utc).astimezone().strftime("%Y-%m-%d %H:%M %Z")
    path.write_text(f"<!-- saved {stamp} -->\n{text}\n", encoding="utf-8")
    return path


def show(cwd=None, out=print):
    path = notes_path(cwd)
    if path.exists():
        body = path.read_text(encoding="utf-8")
        m = re.match(r"<!-- saved (.+?) -->\n", body)
        out(f"=== handoff notes, saved {m.group(1) if m else 'at an unknown time'} ===")
        out(body[m.end():].rstrip() if m else body.rstrip())
    else:
        out("=== no handoff notes saved ===")
    out("")
    out("=== the board now (from git and gh, not from the notes) ===")
    for line in board(cwd):
        out(line)
    return 0


def clear(cwd=None):
    path = notes_path(cwd)
    if path.exists():
        shutil.copyfile(path, path.with_name("handoff.prev.md"))
        path.unlink()
        print("handoff notes cleared (the last ones are kept as handoff.prev.md)")
    else:
        print("no handoff notes to clear")
    return 0


def selftest():
    sandbox = Path(tempfile.mkdtemp(prefix="bk-handoff-selftest.")).resolve()
    ident = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]

    def g(cwd, *args):
        return git(*ident, *args, cwd=cwd)

    def expect(msg, ok):
        if not ok:
            raise AssertionError(msg)

    try:
        origin, repo = sandbox / "origin.git", sandbox / "repo"
        git("init", "-q", "--bare", "-b", "main", str(origin))
        git("init", "-q", "-b", "main", str(repo))
        g(repo, "commit", "-q", "--allow-empty", "-m", "init")
        g(repo, "remote", "add", "origin", str(origin))
        g(repo, "push", "-q", "-u", "origin", "main")

        lines = []
        show(repo, lines.append)
        text = "\n".join(lines)
        expect("an empty kitchen did not say so", "no handoff notes saved" in text and "no stations" in text)

        wt = sandbox / "wt" / "GH-72-add-account"
        g(repo, "worktree", "add", "-q", "-b", "GH-72-add-account", str(wt), "origin/main")
        (wt / "a.txt").write_text("a\n")
        g(wt, "add", "-A")
        g(wt, "commit", "-q", "-m", "one")
        g(wt, "push", "-q", "-u", "origin", "GH-72-add-account")
        (wt / "b.txt").write_text("b\n")
        g(wt, "add", "-A")
        g(wt, "commit", "-q", "-m", "two")
        (wt / "scratch.txt").write_text("wip\n")
        odd = sandbox / "wt" / "odd"
        g(repo, "worktree", "add", "-q", "-b", "subagent-Line-Cook-73", str(odd), "origin/main")
        g(repo, "branch", "73-sms-bank", "origin/main")
        g(repo, "branch", "feat/unrelated", "origin/main")

        save("## Tickets\n- #72 building, plan approved\n", repo)
        path = save("## Tickets\n- #72 tasting, round 2\n", wt)  # from a worktree: the same file
        expect("notes are not inside the git directory", path == repo / ".git" / "brigade-kitchen" / "handoff.md")
        expect("the previous notes were not kept",
               "plan approved" in path.with_name("handoff.prev.md").read_text())
        expect("the notes file shows up in git status",
               "handoff" not in git("status", "--porcelain", cwd=repo).stdout)

        lines = []
        show(wt, lines.append)
        text = "\n".join(lines)
        row = next((l for l in lines if l.startswith("GH-72-add-account:")), "")
        expect("the newest notes were not shown", "tasting, round 2" in text and "plan approved" not in text)
        expect("commits ahead are wrong", "2 commit(s) ahead" in row)
        expect("uncommitted files were not counted", "1 uncommitted file(s)" in row)
        expect("unpushed commits were not counted", "pushed, 1 commit(s) not pushed yet" in row)
        expect("a station branch with no worktree is missing",
               any(l.startswith("73-sms-bank:") and "no worktree" in l and "not pushed" in l for l in lines))
        expect("a worktree on an oddly named branch is missing",
               any(l.startswith("subagent-Line-Cook-73:") for l in lines))
        expect("an unrelated branch is on the board", "feat/unrelated" not in text)
        expect("the trunk branch is on the board", not any(l.startswith("main:") for l in lines))
    except (AssertionError, GitFailed) as e:
        print(f"handoff selftest: FAIL: {e}", file=sys.stderr)
        return 1
    finally:
        shutil.rmtree(sandbox, ignore_errors=True)
    print("handoff selftest: ok")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "--selftest":
        sys.exit(selftest())
    if cmd == "save":
        print(f"handoff notes saved to {save(sys.stdin.read())}")
        sys.exit(0)
    if cmd == "show":
        sys.exit(show())
    if cmd == "clear":
        sys.exit(clear())
    sys.exit("usage: handoff.py save | show | clear | --selftest")
