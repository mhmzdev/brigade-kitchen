<p align="center">
  <img src="assets/banner.svg" alt="Brigade Kitchen: you talk to the sous chef, it runs two line cooks and a taster, and you get pull requests" width="100%">
</p>

<p align="center">
  <a href="LICENSE"><img alt="MIT licence" src="https://img.shields.io/badge/licence-MIT-34a853"></a>
  <img alt="Antigravity plugin" src="https://img.shields.io/badge/Antigravity-plugin-4285f4">
  <a href="#build-on-it"><img alt="Contributions welcome" src="https://img.shields.io/badge/contributions-welcome-fbbc04"></a>
</p>

**You talk to one agent. It runs the rest.** Brigade Kitchen is a plugin for
[Google Antigravity](https://antigravity.google) that puts one coding agent on each GitHub issue,
reviews every result, and hands you pull requests.

## Start in a minute

```bash
agy plugin install https://github.com/mhmzdev/brigade-kitchen
cd your-repo
agy --agent sous-chef
```

Then type three sentences:

| You say | It does |
|---|---|
| `open the kitchen` | Checks the repo and lists your open issues |
| `put two cooks on #12 and #15` | Starts two agents, each in its own folder |
| `close the kitchen` | Clears the work that has merged |

You need `git`, `python3`, the GitHub CLI (`gh`) and a repo with open issues and one test command.
No CLI? See the [guide](docs/guide.md#install).

## Who is in the kitchen

| | Role | Job | Can edit code? |
|---|---|---|---|
| 👤 | **Head chef** (you) | Pick issues, answer the hard questions, merge | |
| 🧑‍🍳 | **Sous chef** | Runs the line and talks to you | No |
| 🔪 | **Line cook** | Builds one issue on its own branch | Yes |
| 👅 | **Taster** | Reviews the branch and re-runs the tests | No |

## How one issue moves

```mermaid
sequenceDiagram
    actor You
    participant S as Sous chef
    participant C as Line cook
    participant T as Taster
    You->>S: cook issue 12
    S->>C: start in your own worktree
    C->>S: [plan]
    S->>C: [approved]
    Note over C: builds and commits locally
    C->>S: [handoff]
    S->>T: review this branch
    T->>S: pass or fail
    S->>C: [go]
    C->>S: [done] pull request link
    S->>You: pull request to merge
```

A cook that hits a real choice sends `[gate]`, and the question comes to you with a recommended
answer. A failed review sends `[fix]` back to the cook.

## What keeps it safe

- 🗂️ **One folder per cook.** Each works in its own git worktree, so two agents never overwrite each other.
- ✅ **The tests run first.** Once, in a fresh worktree, before any cook starts.
- 🚫 **No force-push.** A hook catches the command and asks you.
- 🔀 **You merge.** Agents open pull requests. Nobody merges but you.
- 📝 **Notes survive a restart.** Say `handoff` before you clear a session.

How each rule works is in the [guide](docs/guide.md).

## Build on it

Left out on purpose, so the first version could work. Each is a project you can take, easiest first.

| | Project | Start in |
|---|---|---|
| 🟢 | **See the last step work**: run it on your repo and report what happened | `docs/README.md` |
| 🟢 | **Clear abandoned stations** that Antigravity leaves behind | `skills/close-kitchen/scripts/prune-stations.py` |
| 🟢 | **A run report**: what each ticket cost and how long it took | a new skill |
| 🟡 | **A ticket board**: labels for planned, building, tasting, done | `agents/sous-chef.md` |
| 🟡 | **A new role**, such as a helper that looks things up before a cook asks | a new file in `agents/` |
| 🟡 | **Cooks with a memory**: notes every cook reads first and adds to last | `agents/line-cook.md` |
| 🔴 | **A live window**: a side panel showing every cook at work | a plugin sidecar |
| 🔴 | **The kitchen cooks itself**: file an issue here and let a cook build it | this repo |
| 🔴 | **Other trackers**: GitLab or Jira beside GitHub | `skills/open-kitchen/` |

To contribute: fork, branch from `trunk`, run `bash scripts/check.sh` until it says `PASS`, and open
a pull request. The rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

Found something that breaks? Unblock it by hand once, then fix the prompt or script so it cannot
happen again. That fix is the best pull request you can send.

## Status

Early. Seen working in Antigravity: the plugin loads, the kitchen opens, two cooks start in
parallel and a cook's question reaches you. Not seen yet: the push and pull request at the end, and
a handoff across a restart. The full list is in [docs/README.md](docs/README.md).

## More

- [Guide](docs/guide.md): install paths, what your repo needs, handoff, worktrees, the hook
- [Notes and decisions](docs/README.md): what has been observed, and why it is built this way
- [claude-code-brigade](https://github.com/mhmzdev/claude-code-brigade): the same idea as a Claude Code plugin

MIT licence.
