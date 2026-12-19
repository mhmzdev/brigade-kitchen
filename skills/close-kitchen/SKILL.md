---
name: close-kitchen
description: >-
  Clear the Brigade Kitchen's stations: remove the worktrees and local branches
  of tickets whose work has merged, and keep everything else. Use when the user
  says "close the kitchen", "clear the stations", "prune the worktrees", or at
  the end of a brigade session.
---

## Instructions

1. From the repo the user is working in, run the pruning script that sits in
   this skill's directory, as a dry run first:

   ```
   python3 scripts/prune-stations.py --dry-run
   ```

2. Show the user its output. Each line is one station: `remove` with the
   evidence that its work merged, or `keep` with the reason.

3. If anything is marked `remove`, ask the user whether to go ahead. Only on a
   yes, run it for real:

   ```
   python3 scripts/prune-stations.py
   ```

4. Report what was removed and what was kept, with the reasons.

## What it will and will not remove

A station is a worktree or a local branch named `<issue number>-<slug>`, with or
without a lettered prefix (`42-sms-unknown-bank`, `GH-42-sms-unknown-bank`): the
name a line cook gives its branch. It is removed only when all of these hold:

- Its work has merged: a merged pull request's head is the branch tip, or the
  tip is inside the trunk branch through a merge commit.
- The worktree is clean, untracked files included.
- The worktree is not locked and no process is working inside it.

It never touches a branch with another kind of name, the main checkout, or
anything on the remote. Never remove a station by hand that the script chose to
keep; tell the user the reason it printed.
