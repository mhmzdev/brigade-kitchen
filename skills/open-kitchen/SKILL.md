---
name: open-kitchen
description: >-
  Check a repo is ready for the Brigade Kitchen and list the GitHub issues that
  could be worked on. Use when the user says "open the kitchen", "start the
  brigade", "which issues can we cook", or when the sous-chef agent starts.
---

## Instructions

1. From the repo the user is working in, run the preflight script that sits in
   this skill's directory:

   ```
   bash scripts/preflight.sh
   ```

   It changes nothing. It prints the trunk branch, the remote, whether `gh` is
   signed in, the check command if it can find one, any stations already on
   disk, the open issues, and the handoff notes from an earlier session if
   there are any.

2. If a line starts with `STOP`, the kitchen cannot open. Tell the user what
   that line says and how to fix it, and go no further.

3. If the check command line says `not found`, read the repo's `AGENTS.md` and
   `README.md` for one. If there is none, ask the user once.

4. Run the check once, before any work starts, where a cook would run it:

   ```
   bash scripts/try-check.sh "<the check command>"
   ```

   It makes a throwaway worktree of the trunk, runs the command there and
   removes the worktree. A check that passes in the main checkout can still
   fail in a fresh worktree: packages in a local virtualenv, a build folder, a
   `.env` file. If the last line starts with `STOP`, show the user the output
   above it and stop: every review would fail for the same reason. Carry on
   only when the user has fixed it, has given a command that passes (an
   absolute path to the right interpreter is the usual fix), or says to go
   ahead with the check known to be failing.

5. If the output has handoff notes, the kitchen was mid-service. Follow
   "Picking up from a handoff" in the `kitchen-handoff` skill before offering
   new tickets.

6. Show the user the open issues as a short list and ask which to work on. Two
   at a time is the default.

7. If you are not the `sous-chef` agent, tell the user to switch to it: the
   agent selector in the Antigravity app, `/agents` in the CLI, or
   `agy --agent sous-chef` from a terminal.
