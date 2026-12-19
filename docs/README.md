# Docs

## Not yet seen working in Antigravity

Everything below comes from reading the Antigravity docs on 2026-12-18, not from a run. Check each
on the first real run and move it to the next section, or fix the plugin.

1. **The plugin loads.** Seen: `agy plugin validate` passes (agy 1.6.0 and 1.6.1) with one expected
   warning about the root `AGENTS.md`.
2. **A cook gets a worktree.** `invoke_subagent` with `Workspace: branch` is documented to create an
   isolated git worktree. Where it puts it, and what branch it starts on, is not documented; the
   cook makes its own branch from `origin/<trunk>` so neither matters.
3. **A cook waits.** After `[plan]` the cook should go idle and wake on the sous chef's
   `send_message`, with its context. The docs describe exactly this for idle subagents.
4. **A cook can push.** Subagents run shell commands under the `sandbox` policy by default. A
   `git push` or `gh pr create` may ask the human for permission; the request should bubble up to
   the main conversation.
5. **The taster can run the check.** It is allowed `read_file`, `run_command` and `send_message`
   only. If the check needs a tool outside those, widen the list in `agents/taster.md`.
6. **Worktree clean-up.** Antigravity removes a subagent's worktree when the subagent is killed. Our
   branch should survive that; `/close-kitchen` then clears it once it has merged.
7. **The hook fires for subagents.** Native hooks are documented to see tool calls; whether a
   subagent's `run_command` reaches a plugin hook has not been observed.
8. **What a run costs.** Cooks and the taster use the `flash` tier. The sous chef uses whatever
   model the conversation has selected.

## Seen working

First run, 2026-12-18, agy 1.6.0, on hisab-whatsapp:

- The plugin loads from `<repo>/.agents/plugins/brigade-kitchen` and `sous-chef` appears in `/agents`.
- `open the kitchen` runs the preflight and takes the check command from the repo's `AGENTS.md`.
- Two cooks started in parallel, each in its own worktree under
  `~/.gemini/antigravity-cli/worktrees/<session>/`, on a `subagent-…` branch cut from the trunk.
- A cook reaches the sous chef with `[gate]`, and the sous chef brings it to the human.

Second machine, 2026-12-19, agy 1.6.1: the plugin validates and loads from
`<repo>/.agents/plugins/brigade-kitchen`, and `try-check.sh` passes in a fresh worktree when the
check command uses the virtualenv's interpreter by absolute path.

Still not seen: a cook pushing and opening a pull request after `[go]`, and `/close-kitchen`
removing a station after a real merge.

## Seen failing, and fixed

- **A cook with no `tools` list could not work.** It got `read_file`, `search_web`, `send_message`,
  `manage_task`, `schedule` and `generate_image`: no shell, no edits. Every agent now lists its
  tools, and `scripts/check.sh` fails an agent that does not.

- **Both tasters failed for a reason no branch caused.** The check needed packages that were not
  installed, and nobody ran it until the tasting. `open-kitchen` now runs the check once in a
  throwaway worktree of the trunk (`try-check.sh`) and stops the kitchen if it fails there. Tried
  on hisab-whatsapp: the bare command stops, the virtualenv's interpreter passes.

## Handoff, not yet seen working

Built 2026-12-18 after the first run; the script is tested, the flow is not.

- Whether a cook answers `[checkpoint]` while it is mid-build, or only when it next goes idle.
- Whether a new conversation can still reach the old conversation's cooks. The skill assumes not.
- Whether a dead cook's worktree is still on disk in the next session. If it is, a resuming cook
  cannot switch to the branch and makes `<branch>-2` from it.
- `/compact` keeps the cooks attached, so a handoff before it is a safety net, not a need.

## Decisions

- **The handoff stores notes, never the board.** Stage, approvals and the head chef's decisions are
  written down; branches, commits and pull requests are read from git and gh when shown.
- **Notes live in `.git/brigade-kitchen/`.** Never committed, no `.gitignore` line in the user's
  repo, one file for the main checkout and every worktree.

- **Worktrees, not clones.** Stations are git worktrees made by Antigravity (`Workspace: branch`).
- **A ticket is a GitHub issue.** No ticket files in the repo.
- **Commit before the tasting, push after.** The cook commits locally so the taster can read the
  branch from its own worktree; the push waits for `[go]`. Fixes are new commits, never an amend.
- **Pruning needs evidence.** A station goes only when it merged by PR head or by merge commit,
  is clean, is unlocked and has nobody inside. Anything else is kept with its reason printed.
- **The force-push hook asks, it does not deny.** It runs in every conversation while the plugin is
  enabled, so the human keeps the last word.
