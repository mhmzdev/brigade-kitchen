# Brigade Kitchen

A kitchen brigade of agents for [Google Antigravity](https://antigravity.google). You talk to one
agent, the sous chef. It puts a line cook on each GitHub issue, each in its own git worktree, has a
taster review every branch, and brings you only the decisions that are yours.

It is an Antigravity plugin: install it once and it works in any repo, in the Antigravity app or
the `agy` CLI.

> **Status: early, and honest about it.** The scripts are tested (`bash scripts/check.sh`). In
> Antigravity, the plugin has been seen loading, opening the kitchen, starting two cooks in parallel
> worktrees and carrying a cook's question up to the human. The last step, push and pull request,
> and a handoff across a restart have not been seen working yet. [docs/README.md](docs/README.md)
> keeps the full list of what has and has not been observed.

**New here?** Read [The cast](#the-cast) and [How a ticket moves](#how-a-ticket-moves), then
[Install](#install). Want to build on it? Jump to [What is left out](#what-is-left-out-and-where-to-start).

## The cast

| Who | What it is | What it does |
|---|---|---|
| **Head chef** | You | Picks the tickets, decides what nobody has decided, merges |
| **Sous chef** | `sous-chef`, your main agent | Runs the line. Never edits code |
| **Line cook** | `line-cook`, a subagent | Builds one issue in its own worktree: plan, build, hand off, open the PR |
| **Taster** | `taster`, a subagent | Reviews one branch, re-runs the check, returns pass or fail. Read-only |

## How a ticket moves

```
you ──pick issues──▶ sous chef ──invoke_subagent (Workspace: branch)──▶ line cook
                         ▲                                                │
                         │◀──────────── [plan] ───────────────────────────┤
                         ├───────────── [approved] ──────────────────────▶│  builds, commits locally
                         │◀──────────── [gate] question ──────────────────┤
                         ├───────────── [answer] ────────────────────────▶│
                         │◀──────────── [handoff] branch ─────────────────┤
                         ├──invoke_subagent──▶ taster ──pass / fail──▶ sous chef
                         ├───────────── [fix] findings  or  [go] ────────▶│  pushes, opens the PR
you ◀──PR link────────── │◀──────────── [done] PR URL ────────────────────┘
```

Nothing is pushed until the taster passes the branch. Nothing is merged by an agent, ever.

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

## What your repo needs

- An `origin` remote on GitHub, and open issues to work on.
- A check command: one command that says the tree is good (`make check`, `npm test`, …). Name it in
  your repo's `AGENTS.md`. The preflight guesses one from the Makefile or `package.json` if you have
  not, and the sous chef asks you if it finds none.
- A check that passes in a **fresh worktree**, not only in your main checkout. Cooks and tasters work
  in fresh worktrees, where a local `.venv` or `node_modules` does not exist. If yours needs one,
  give the command an absolute path, for example `/path/to/repo/.venv/bin/python tests/smoke.py`.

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
docs/README.md                   what has been seen working, what has not, and the decisions
```

## What is left out, and where to start

The plugin is small on purpose: three roles, three skills, one hook. Each item below was left out
so the first version could work. Each one is a self-contained project, and a good first
contribution. They are ordered from easiest to hardest.

| # | What | Why it matters | Where to start |
|---|---|---|---|
| 1 | **See the last step work** | Push and pull request after `[go]` has not been observed in Antigravity | Run the kitchen on a repo of yours with one small issue, and write what happened in `docs/README.md` |
| 2 | **Clear abandoned stations** | Antigravity leaves `subagent-…` worktrees behind when a session ends; `/close-kitchen` only clears branches named `<number>-<slug>` | `skills/close-kitchen/scripts/prune-stations.py`: add the case, with a test in its `selftest()` |
| 3 | **A run report** | Nobody knows what a run cost or how long each ticket took | A new skill that reads the handoff notes and `gh` and prints one line per ticket |
| 4 | **A ticket board** | GitHub issues are the only board; there is no view of "planned, building, tasting, done" | Labels on the issue, set by the sous chef at each tagged message (`agents/sous-chef.md`) |
| 5 | **More roles** | Three roles today. A new one should be added only when a failure asks for it | A new file in `agents/`: for example a *commis* that looks things up in the repo's docs before a cook asks a question |
| 6 | **Cooks with a memory** | A cook starts fresh on every issue and relearns the repo each time | A notes file per repo, in `.git/brigade-kitchen/`, that every cook reads first and appends to last |
| 7 | **A live window** | You cannot see every cook at work in one place | Antigravity plugins can ship a side panel (a *sidecar*). Show each station, its stage and its last message |
| 8 | **The kitchen cooks itself** | Every fix to a prompt or a script is a ticket the kitchen could take | Install the plugin inside its own repo, file an issue here, open the kitchen and let a cook build it |
| 9 | **Other trackers** | Tickets are GitHub issues only | Put the `gh issue` calls behind one script, then add GitLab or Jira beside it |

Found something that breaks? That is the most useful contribution of all. The habit this project
runs on: unblock the run by hand once, then fix the prompt, skill or script so it cannot happen the
same way again, and open a pull request with that fix.

## Contributing

1. Fork the repo and make a branch from `trunk`, named `<issue number>-<short-slug>`.
2. Change one thing. Run `bash scripts/check.sh`; it must end with `PASS`.
3. Open a pull request against `trunk`. Say what you saw before, what you changed and how you
   checked it.

[CONTRIBUTING.md](CONTRIBUTING.md) has the rules for agent files and scripts, and
[AGENTS.md](AGENTS.md) is the same thing written for a coding agent working on this repo.

## Related

The same idea as a Claude Code plugin:
[claude-code-brigade](https://github.com/mhmzdev/claude-code-brigade).

## Licence

MIT
