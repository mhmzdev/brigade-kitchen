#!/usr/bin/env bash
# check.sh — the one command that says this plugin is well-formed.
#
# Checks the manifest, every agent file, every skill, the hooks file, and runs
# the scripts' own self-tests. Needs bash, python3 and git; nothing else.
# `agy plugin validate` is run too when the Antigravity CLI is installed.
set -u
cd "$(dirname "$0")/.."

# Built-in tool names listed in the Antigravity docs (antigravity.google/docs/hooks).
# A misspelled name in an agent's `tools` can hang the subagent, so add one here
# only after finding it in the docs.
KNOWN_TOOLS="read_file write_file edit_file search_web run_command manage_task schedule call_mcp_tool list_resources read_resource invoke_subagent define_subagent send_message manage_subagents ask_question generate_image"
NAME_RE='^[a-z0-9]+(-[a-z0-9]+)*$'

fail=0
bad() { echo "FAIL  $*"; fail=1; }

# Print the frontmatter of a markdown file (between the first two --- lines).
frontmatter() { awk 'NR==1{next} /^---$/{exit} {print}' "$1"; }
# Print one top-level scalar field; a folded value (>-) counts as set.
field() { printf '%s\n' "$1" | sed -n "s/^$2:[[:space:]]*//p" | head -n 1; }

# --- manifest ---------------------------------------------------------------
if python3 - <<'PY'
import json, re, sys
try:
    m = json.load(open("plugin.json"))
except Exception as e:
    sys.exit(f"FAIL  plugin.json: {e}")
errs = []
if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", m.get("name", "")):
    errs.append("name must be lowercase kebab-case")
for key in ("displayName", "description", "version", "author"):
    if not m.get(key):
        errs.append(f"missing {key}")
if len(m.get("suggestedPrompts", [])) > 3:
    errs.append("at most 3 suggestedPrompts")
allowed = {"$schema", "name", "displayName", "description", "version", "disabled", "logo",
           "suggestedPrompts", "skills", "author", "homepage", "repository", "license",
           "keywords", "extensions"}
for key in sorted(set(m) - allowed):
    errs.append(f"unknown field {key} (the schema allows no extra fields)")
try:
    json.load(open("hooks.json"))
except Exception as e:
    errs.append(f"hooks.json: {e}")
for e in errs:
    print(f"FAIL  plugin.json: {e}")
sys.exit(1 if errs else 0)
PY
then :; else fail=1; fi

# --- agents -----------------------------------------------------------------
agents=0
for f in agents/*.md; do
  [ -e "$f" ] || { bad "no agent files in agents/"; break; }
  agents=$((agents + 1))
  base="$(basename "$f" .md)"
  [ "$(head -n 1 "$f")" = "---" ] || { bad "$f: no frontmatter (first line must be ---)"; continue; }
  fm="$(frontmatter "$f")"
  name="$(field "$fm" name)"
  [ -n "$name" ] || bad "$f: missing name"
  [ -n "$(field "$fm" description)" ] || bad "$f: missing description"
  [ -z "$name" ] || [ "$name" = "$base" ] || bad "$f: name '$name' does not match file name '$base'"
  tools="$(printf '%s\n' "$fm" | awk '/^tools:/{t=1;next} t&&/^[[:space:]]*-/{sub(/^[[:space:]]*-[[:space:]]*/,"");print;next} t{t=0}')"
  # Seen on 2026-12-18: an agent with no `tools` list got read-only tools, no shell and no edits.
  [ -n "$tools" ] || bad "$f: no tools list (an agent without one cannot run commands or edit files)"
  for t in $tools; do
    case " $KNOWN_TOOLS " in *" $t "*) ;; *) bad "$f: unknown tool '$t'" ;; esac
  done
  body="$(awk 'c>=2{print} /^---$/{c++}' "$f" | tr -d '[:space:]')"
  [ -n "$body" ] || bad "$f: empty system prompt"
done

# --- skills -----------------------------------------------------------------
skills=0
for d in skills/*/; do
  [ -d "$d" ] || { bad "no skills in skills/"; break; }
  skills=$((skills + 1))
  dir="$(basename "$d")"
  f="${d}SKILL.md"
  [ -f "$f" ] || { bad "$d: no SKILL.md"; continue; }
  fm="$(frontmatter "$f")"
  name="$(field "$fm" name)"
  [ "$name" = "$dir" ] || bad "$f: name '$name' must match its folder '$dir'"
  [[ "$dir" =~ $NAME_RE ]] || bad "$f: skill name must be lowercase kebab-case"
  [ -n "$(field "$fm" description)" ] || bad "$f: missing description"
  # Every script a skill tells the agent to run must exist beside it.
  for s in $(grep -oE 'scripts/[A-Za-z0-9._-]+' "$f" | sort -u); do
    [ -f "${d}${s}" ] || bad "$f: names ${s}, which is not in ${d}"
  done
done

# --- hooks ------------------------------------------------------------------
for s in $(grep -oE '\./scripts/[A-Za-z0-9._-]+' hooks.json | sort -u); do
  [ -f "$s" ] || bad "hooks.json: names $s, which does not exist"
done

# --- self-tests -------------------------------------------------------------
python3 scripts/no_force_push.py --selftest || fail=1
python3 skills/close-kitchen/scripts/prune-stations.py --selftest || fail=1
python3 skills/kitchen-handoff/scripts/handoff.py --selftest || fail=1
bash -n skills/open-kitchen/scripts/preflight.sh || bad "preflight.sh: syntax error"
bash skills/open-kitchen/scripts/try-check.sh --selftest || fail=1

# --- the real loader, when it is here ---------------------------------------
if command -v agy >/dev/null 2>&1; then
  agy plugin validate . || fail=1
else
  echo "note  agy is not installed; skipped 'agy plugin validate'"
fi

if [ "$fail" -eq 0 ]; then
  echo "PASS  manifest, $agents agents, $skills skills, hooks, self-tests"
else
  exit 1
fi
