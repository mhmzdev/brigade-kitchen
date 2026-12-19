#!/usr/bin/env python3
"""no_force_push.py — PreToolUse hook: a force-push always stops for the human.

Antigravity sends the proposed tool call as JSON on stdin (toolCall.name,
toolCall.args.CommandLine) and reads a JSON decision from stdout. A shell
command that force-pushes gets `force_ask`, so the human is asked every time
and no cached permission lets it through. Every other command gets `{}`,
which leaves the normal permission checks in charge.

The agents' own rule is stricter (never force-push at all); this hook is the
backstop for when a model ignores it. Any error here prints `{}`: a broken
guard must not block ordinary work.

    no_force_push.py --selftest
"""

import json
import re
import shlex
import sys

REASON = ("Brigade Kitchen: this command force-pushes. The kitchen's rule is new commits on top, "
          "never a rewritten remote branch. Allow it only if you mean to.")
SEPARATORS = {"&&", "||", ";", "|", "&"}


def is_force_push(command_line):
    try:
        lexer = shlex.shlex(command_line, posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = re.split(r"\s+", command_line)

    segment = []
    for tok in tokens + [";"]:
        if tok not in SEPARATORS:
            segment.append(tok)
            continue
        if _segment_force_pushes(segment):
            return True
        segment = []
    return False


def _segment_force_pushes(seg):
    if "git" not in seg:
        return False
    rest = seg[seg.index("git") + 1:]
    if "push" not in rest:
        return False
    for arg in rest[rest.index("push") + 1:]:
        if arg == "--force" or arg.startswith("--force-with-lease") or arg.startswith("--force-if-includes"):
            return True
        if re.fullmatch(r"-[A-Za-z]*f[A-Za-z]*", arg):  # -f, -uf, -fu
            return True
        if arg.startswith("+") and len(arg) > 1:  # +refspec
            return True
    return False


def decide(payload):
    call = payload.get("toolCall") or {}
    if call.get("name") != "run_command":
        return {}
    command_line = (call.get("args") or {}).get("CommandLine") or ""
    if isinstance(command_line, str) and is_force_push(command_line):
        return {"decision": "force_ask", "reason": REASON}
    return {}


def selftest():
    blocked = [
        "git push --force",
        "git push -f origin main",
        "git push --force-with-lease origin 12-fix",
        "git push --force-with-lease=12-fix:abc origin 12-fix",
        "git push origin +12-fix",
        "git push origin +refs/heads/a:refs/heads/a",
        "git -C ../x push -uf origin 12-fix",
        "cd repo && git push --force",
        "git add -A; git commit -m x; git push -f",
    ]
    allowed = [
        "git push -u origin 12-fix",
        "git push origin 12-fix",
        "git commit -m 'never git push --force'",
        "git push origin 12-fix && echo done",
        "git fetch --force origin",
        "rm -f build.log && git push origin 12-fix",
        "npm test",
        "git commit -m '+1' && git push",
    ]
    bad = [c for c in blocked if not is_force_push(c)] + [c for c in allowed if is_force_push(c)]
    for c in bad:
        print(f"no_force_push selftest: wrong verdict for: {c}", file=sys.stderr)
    shaped = decide({"toolCall": {"name": "run_command", "args": {"CommandLine": "git push -f"}}})
    if shaped.get("decision") != "force_ask" or decide({"toolCall": {"name": "edit_file"}}) != {}:
        print("no_force_push selftest: wrong decision shape", file=sys.stderr)
        bad.append("shape")
    if bad:
        return 1
    print("no_force_push selftest: ok")
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())
    try:
        result = decide(json.load(sys.stdin))
    except Exception:  # fail open, as a hook that exits non-zero would
        result = {}
    print(json.dumps(result))
