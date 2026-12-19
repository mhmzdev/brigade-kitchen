# Guide

The details behind the README: every install path, what your repo needs, and how each safety rule works.

## Install

You need `git`, the GitHub CLI (`gh`, signed in) and `python3`.

**With the Antigravity CLI:**

```bash
agy plugin install https://github.com/mhmzdev/brigade-kitchen
# or, from a clone:
agy plugin install /path/to/brigade-kitchen
```

**Without the CLI (the app alone):** put the folder where Antigravity looks for plugins.

```bash
git clone https://github.com/mhmzdev/brigade-kitchen ~/.gemini/config/plugins/brigade-kitchen
```

Use `<your repo>/.agents/plugins/brigade-kitchen` instead to enable it for one repo only. The plugin
takes effect in new conversations.

## What your repo needs

- An `origin` remote on GitHub, and open issues to work on.
- A check command: one command that says the tree is good (`make check`, `npm test`, …). Name it in
  your repo's `AGENTS.md`. The preflight guesses one from the Makefile or `package.json` if you have
  not, and the sous chef asks you if it finds none.
- A check that passes in a **fresh worktree**, not only in your main checkout. Cooks and tasters work
  in fresh worktrees, where a local `.venv` or `node_modules` does not exist. If yours needs one,
  give the command an absolute path, for example `/path/to/repo/.venv/bin/python tests/smoke.py`.

## Use

1. Open your repo in Antigravity and choose **sous-chef** as the agent: the agent selector in the
   app, `/agents` in the CLI, or `agy --agent sous-chef` from a terminal.
2. Say **"open the kitchen"**. It checks the repo is ready, runs your check command once in a fresh
   worktree of the trunk, and lists the open issues. If the check fails there, it stops before any
   cook starts.
3. Tell it which issues to cook. Two at a time is the default.
4. Answer what it brings you. It ends with pull request links; you review and merge.
5. Say **"close the kitchen"**. It removes the stations whose work has merged, after you say yes.

Three skills work from any agent as slash commands: `/open-kitchen`, `/close-kitchen` and
`/kitchen-handoff`.

## Handoff: clearing a session mid-service

The cooks are subagents of one conversation, so a new conversation cannot reach them and knows
nothing of what was approved or decided. Before you clear or compact, say **"handoff"**:

1. The sous chef tells every building cook to commit its work in progress.
2. It saves its notes: each ticket's stage and next step, what is waiting on you, what you decided.
3. In the next session, **"open the kitchen"** prints those notes beside the board as it is now, read
   fresh from git and GitHub, and the sous chef picks each ticket up from its branch.

The notes are kept inside the repo's `.git` directory, so they are never committed and need no
`.gitignore` line.

## Stations are worktrees

Each cook is started with `Workspace: branch`, which gives it an isolated git worktree. Its first
step is a fresh fetch and a new branch from the trunk, named `<issue number>-<slug>`, for example
`42-sms-unknown-bank`, or your repo's own pattern if its `AGENTS.md` names one (`GH-42-…`).

`/close-kitchen` clears them with one rule: a station goes only when its work has merged (a merged
PR's head is the branch tip, or the tip is in the trunk through a merge commit), the worktree is
clean, it is not locked, and no process is inside it. Everything else is kept and the reason
printed. Branches with any other name are never touched, and neither is the remote.

## The force-push guard

The plugin ships one hook. Before any shell command runs, it checks for a force-push
(`--force`, `-f`, `--force-with-lease`, `+refspec`). If it finds one, you are asked every time, even
if you have allowed `git push` before. The agents are told never to force-push; this is the
backstop.

The hook applies to every conversation while the plugin is enabled, not only the brigade's. Disable
the plugin (`/plugin disable brigade-kitchen`) if you do not want that.

## Layout

```
plugin.json                      the plugin manifest
agents/                          sous-chef, line-cook, taster
skills/open-kitchen/             preflight: is the repo ready, which issues are open
skills/close-kitchen/            prune the stations that have merged
skills/kitchen-handoff/          save and read the sous chef's handoff
hooks.json                       the force-push guard
scripts/no_force_push.py         the guard's logic
scripts/check.sh                 the check for this repo itself
docs/                            this guide, and notes on what has been seen working
assets/                          the banner and the plugin's logo
```
