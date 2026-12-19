---
name: kitchen-handoff
description: >-
  Save or read the sous chef's handoff, so a fresh session can carry on a
  Brigade Kitchen that is mid-service. Use when the user says "handoff", "hand
  over", "I'm going to clear you", "I'm going to compact", "save where we are",
  "pick up where we left off", or before a long session is cleared or compacted.
---

## Why

Line cooks are subagents of one conversation. A new conversation knows nothing
of them: not which tickets were on the line, not what was approved, not what the
head chef decided. The branches and pull requests survive; the rest has to be
written down.

A handoff has two halves:

- **The notes** are what lives nowhere else. You write them.
- **The board** is read fresh from git and GitHub every time it is shown:
  branches, commits, uncommitted files, pushes, pull requests. Never copy the
  board into the notes; it would be stale by the time anyone read it.

## Saving a handoff

1. **Checkpoint the cooks.** Send every cook that is building `[checkpoint]`.
   Each one commits its work in progress on its branch and replies
   `[checkpoint] <branch> <short sha>`. Work that is not committed is lost to
   the next session. Wait for every reply, or say which cook did not answer.

2. **Write the notes** and pipe them to the script in this skill's directory:

   ```
   python3 scripts/handoff.py save <<'NOTES'
   ## Tickets
   - #<issue> <title> — branch <branch> — stage: <stage> — next: <the one next step>

   ## Waiting on the head chef
   - <question, with your recommendation>   (or: nothing)

   ## Decided this session
   - <a decision the head chef made, and for which ticket>   (or: nothing)

   ## Repo
   - trunk: <branch> · check: <command>
   NOTES
   ```

   A stage is one of: `planning`, `plan approved, building`, `gate open`,
   `tasting, round <n>`, `fix sent, round <n>`, `go sent`, `PR open <url>`,
   `stopped: <why>`. For a failed tasting, copy the taster's numbered findings
   under the ticket: the next cook needs them.

   Write only what a fresh session could not find out for itself. No diffs, no
   file lists, nothing git or the issue already says.

3. **Show it back.** Run `python3 scripts/handoff.py show` and give the head
   chef the result, so they can see the notes agree with the board before the
   session ends.

## Picking up from a handoff

`open-kitchen` prints the handoff when there is one. To read it on its own:

```
python3 scripts/handoff.py show
```

Then, for each ticket in the notes, trust the board over the notes wherever
they disagree, and say that they did:

| The board says | Do |
|---|---|
| A pull request is open or merged | Nothing to build. Report the link |
| Pushed, no pull request | Invoke a `line-cook` to resume the branch and open the pull request |
| Commits ahead, not pushed | Invoke a `taster` on the branch first; then a `line-cook` to resume it, with the verdict |
| No commits ahead, or no branch | Start the ticket again from the plan, with the decisions in the notes |
| Uncommitted files in a worktree | Tell the head chef: that work was never checkpointed. Do not remove the worktree |

A cook that resumes gets the word `resume` and the branch name in its prompt,
along with the notes for its ticket. The cooks of the old session cannot be
reached; do not wait for them.

Take up every item under "Waiting on the head chef" with the head chef before
anything else.

## Closing with nothing left

When every ticket has a pull request and nothing is waiting, the notes have no
more use: `python3 scripts/handoff.py clear`.
