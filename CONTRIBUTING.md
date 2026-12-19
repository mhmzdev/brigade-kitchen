# Contributing to Brigade Kitchen

Thank you for wanting to improve it. The plugin is small, so most changes touch one file.

## Set up

You need `git`, `python3`, the GitHub CLI (`gh`) and, to try your change for real, the
[Antigravity CLI](https://antigravity.google) (`agy`).

```bash
git clone https://github.com/<you>/brigade-kitchen
cd brigade-kitchen
bash scripts/check.sh        # must end with PASS
```

To try your copy in a repo of yours, install it for that repo only:

```bash
git clone /path/to/your/brigade-kitchen <your repo>/.agents/plugins/brigade-kitchen
cd <your repo> && agy --agent sous-chef
```

## Where things are

| You want to change | Edit |
|---|---|
| How the lead, a worker or the reviewer behaves | `agents/sous-chef.md`, `agents/line-cook.md`, `agents/taster.md` |
| What "open the kitchen", "close the kitchen" or "handoff" does | `skills/<name>/SKILL.md` and its `scripts/` |
| The force-push guard | `hooks.json` and `scripts/no_force_push.py` |
| What the repo's own check verifies | `scripts/check.sh` |

## Rules

- **One change per pull request**, against `trunk`. Branch name: `<issue number>-<short-slug>`.
- **Never force-push.** Add commits on top; merge `trunk` in instead of rebasing a pushed branch.
- **Every agent lists its tools.** An agent with no `tools` list gets no shell and no file edits.
  Use only the names in `KNOWN_TOOLS` in `scripts/check.sh`.
- **Every script carries its own test.** Give it a `--selftest` that builds a throwaway sandbox,
  and change the test whenever you change the behaviour. `scripts/check.sh` runs them all.
- **Scripts ask before they destroy.** Anything that removes a worktree or a branch has a
  `--dry-run`, and its skill shows the dry run to the human first.
- **Keep it general.** Nothing in `agents/` or `skills/` may assume a language, a test runner or a
  particular repo.
- **Say what is untested.** If you have not seen it work in Antigravity, write that in
  `docs/README.md` under "not yet seen working".

## Ideas

The README's [What is left out](README.md#what-is-left-out-and-where-to-start) table lists nine
projects, easiest first. Pick one, open an issue saying you are taking it, and ask there if you
get stuck.
