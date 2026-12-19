# Brigade Kitchen — notes for agents working on this repo

This file is for whoever changes the plugin itself. It is not part of the plugin: Antigravity loads
plugin rules only from `rules/`, so nothing here reaches a user's session.

## What this repo is

An Antigravity plugin. The repo root is the plugin root. A user installs it once and gets three
agents, three skills and one hook in every repo they open. Read `README.md` for what it does.

## Layout

| Path | What it is |
|---|---|
| `plugin.json` | The manifest. The schema allows no extra fields |
| `agents/<name>.md` | One agent each: frontmatter, then the system prompt |
| `skills/<name>/SKILL.md` | One skill each, with its scripts in `skills/<name>/scripts/` |
| `hooks.json` | Lifecycle hooks. Commands run with the plugin root as working directory |
| `scripts/` | The hook's script and this repo's own check |
| `docs/` | The guide (`guide.md`), and notes and decisions about the plugin (`README.md`) |
| `assets/` | The README banner and the plugin's logo |

## The check

```
bash scripts/check.sh
```

Run it after every change and before calling anything done. It validates the manifest, every agent
and skill file and the hooks file, and runs the scripts' self-tests. When the `agy` CLI is installed
it also runs `agy plugin validate`. That command warns that this root `AGENTS.md` is ignored; that is
expected.

## Rules

- **Never force-push.** New commits on top, merge instead of rebase, a new branch name for a fresh
  start. A refused push stops the work.
- **Never push to `trunk` and never merge a pull request.** `trunk` is the default branch. The human merges.
- **Exact tool names only.** A misspelled name in an agent's `tools` list can hang the subagent. Use
  only names in `KNOWN_TOOLS` in `scripts/check.sh`, and add one there only after finding it in the
  Antigravity docs.
- **Every script carries its own test.** A script gets a `--selftest` that builds a throwaway
  sandbox, and `scripts/check.sh` runs it. Do not change a script's behaviour without changing its
  test.
- **Scripts ask before they destroy.** Anything that removes a worktree or a branch has a
  `--dry-run`, and the skill that calls it shows the dry run to the human first.
- **Keep it general.** Nothing in `agents/` or `skills/` may assume a language, a test runner or a
  particular repo. What differs between repos comes from that repo's `AGENTS.md` or from the human.
- **Say what is untested.** Behaviour that has not been seen working in Antigravity is marked as
  such in `README.md` and `docs/`.

## Writing an agent file

```markdown
---
name: <same as the file name>
description: <when to use it; the planner reads this to decide>
mainAgent: <true if a human can select it>
subagent: <true if another agent can invoke it>
model: <inherit | flash_lite | flash | pro>   # used when invoked as a subagent
tools:                                        # always list them: without a list an agent
  - read_file                                 # gets no shell and no file edits
---
<the system prompt>
```

A subagent starts with no memory of its parent's conversation, so the parent's prompt must carry
everything it needs. A subagent that has sent its message goes idle and wakes, with its context, when
it is sent another.

## Reference

- Plugins: https://antigravity.google/docs/build-plugins
- Agents and subagents: https://antigravity.google/docs/subagents
- Skills: https://antigravity.google/docs/skills
- Hooks: https://antigravity.google/docs/hooks

Each page has a plain-text copy at the same address with `.md` added.
